"""Run one frozen benchmark against a *committed*, clean Blindsight revision.

This script is intentionally not called when building the holdout. Do not use
its output to adjust a candidate and then call the same cases a new holdout.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from statistics import median
import subprocess
import sys
import time
from pathlib import Path

RETAIL = {'EAN-13', 'EAN-8', 'UPC-A', 'UPC-E'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checkout_ref(path):
    return subprocess.check_output(['git', '-C', str(path), 'rev-parse', 'HEAD'], text=True).strip()


def check_fixture(root, row):
    path = root / row['file']
    if not path.resolve().is_relative_to(root.resolve()) or not path.is_file() or path.is_symlink():
        raise ValueError(f"Missing or unsafe fixture path {row['file']}")
    if sha(path) != row['sha256']:
        raise ValueError(f"Fixture changed: {row['file']}")
    return path


def compare(expected, pairs):
    expected, observed = Counter(map(tuple, expected)), Counter(map(tuple, pairs))
    # Strict pair/multiset matching. Report UPC-A/EAN-13 zero representation
    # as a secondary diagnostic only; don't inflate the joint primary score.
    hit = expected & observed
    missing, excess = expected - observed, observed - expected
    aliases = sum(min(count, excess.get(('EAN-13','0'+value), 0))
                  for (kind,value),count in missing.items() if kind == 'UPC-A')
    aliases += sum(min(count, excess.get(('UPC-A',value[1:]), 0))
                   for (kind,value),count in missing.items()
                   if kind == 'EAN-13' and value.startswith('0'))
    return {'expected':sum(expected.values()), 'matched':sum(hit.values()),
            'exact_multiset':expected == observed, 'missing':sum(missing.values()),
            'excess':sum(excess.values()), 'unexpected_retail':sum(n for (k,_),n in excess.items() if k in RETAIL),
            'representation_aliases':aliases,
            'empty':not observed}


def redact(expected, pairs):
    allowed = {tuple(pair) for pair in expected}
    return [[kind, value if (kind,value) in allowed else 'sha256:' + hashlib.sha256(value.encode('utf-8')).hexdigest()]
            for kind,value in pairs]


def summarize(results):
    groups = {}
    for name in sorted({row['group'] for row in results}):
        items = [row for row in results if row['group'] == name]
        times = sorted(median(row['times_ms']) for row in items)
        groups[name] = {
            'images': len(items),
            **{key: sum(row[key] for row in items) for key in
               ('expected','matched','missing','excess','unexpected_retail','representation_aliases')},
            'exact_target_multiset_images': sum(row['exact_multiset'] for row in items),
            'empty_images':sum(row['empty'] for row in items),
            'unstable_images':sum(not row['stable'] for row in items),
            'status_counts':dict(sorted(Counter(json.dumps(row['status'],sort_keys=True) for row in items).items())),
            'median_ms':round(median(times),3),
            'p95_ms':round(times[math.ceil(.95*len(times))-1],3),
        }
    return groups


def run(args):
    rows = json.loads(args.manifest.read_text(encoding='utf-8'))
    fixtures = [(row, check_fixture(args.fixtures, row)) for row in rows]
    fixtures = [(row,path) for row,path in fixtures if not row['group'].startswith('excluded')]
    if not fixtures:
        raise ValueError('No included fixtures')
    checkout = args.checkout.resolve()
    if checkout_ref(checkout) != args.revision:
        raise ValueError('Wrong checkout revision')
    if subprocess.run(['git','-C',str(checkout),'diff','--quiet','HEAD','--']).returncode:
        raise ValueError('Modified tracked source')
    sys.path.insert(0, str(checkout))
    import blindsight
    import cv2
    if not Path(blindsight.__file__).resolve().is_relative_to(checkout):
        raise ValueError('Wrong import location')
    cv2.setNumThreads(1)
    options = {'codes_backend':'zxing'} if args.mode == 'zxing' else {}

    def trial(path):
        start = time.perf_counter_ns()
        desc = blindsight.extract(str(path), modules=['codes'], **options)
        desc.to_text()
        entry = desc.to_json()['modules']['codes']
        pairs = sorted((c['type'],c['value']) for c in entry['data'].get('codes', [])) if entry['available'] else []
        status = entry['data'].get('status', {}) if entry['available'] else {'module':'unavailable'}
        return pairs, status, (time.perf_counter_ns()-start)/1e6

    trial(fixtures[0][1])
    results = []
    for row,path in fixtures:
        trials = [trial(path) for _ in range(3)]
        pairs,status,_ = trials[0]
        stats = compare(row['expected'], pairs)
        results.append({'file':row['file'], 'group':row['group'], **stats, 'status':status,
                        'returned':redact(row['expected'],pairs),
                        'stable':all((p,s)==(pairs,status) for p,s,_ in trials),
                        'times_ms':[round(t,3) for _,_,t in trials]})
    report = {'revision':args.revision, 'backend':args.mode, 'fixture_manifest_sha256':sha(args.manifest),
              'python':sys.version, 'opencv':cv2.__version__,
              'groups':summarize(results), 'results':results}
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2); stream.write('\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest', type=Path)
    p.add_argument('fixtures', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--checkout', type=Path, required=True)
    p.add_argument('--revision', required=True, help='exact committed SHA')
    p.add_argument('--mode', choices=['opencv','zxing'], required=True)
    run(p.parse_args())
