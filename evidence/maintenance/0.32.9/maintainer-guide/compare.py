"""Compare the built artifacts from two checkouts. Pass both dist directories."""
from email.parser import BytesParser
from email.policy import compat32
import json
from pathlib import Path
import sys
import tarfile
import zipfile


def wheel(path):
    file, = Path(path).glob("*.whl")
    with zipfile.ZipFile(file) as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    meta, = [name for name in entries if name.endswith(".dist-info/METADATA")]
    info = BytesParser(policy=compat32).parsebytes(entries[meta])
    return file.stat().st_size, entries, info


def source(path):
    file, = Path(path).glob("*.tar.gz")
    with tarfile.open(file) as archive:
        members = {m.name: archive.extractfile(m).read() for m in archive if m.isfile()}
    return file.stat().st_size, members


def changed(old, new):
    assert old.keys() == new.keys(), "archive membership changed"
    return sorted(name for name in old if old[name] != new[name])


def compare(base, candidate):
    before_size, before, old = wheel(base)
    after_size, after, new = wheel(candidate)
    bsize, bfiles = source(base)
    asize, afiles = source(candidate)
    assert old["Version"] == new["Version"] == "0.32.9"
    assert old.get_all("Requires-Dist") == new.get_all("Requires-Dist")
    assert old.get("Requires-Python") == new.get("Requires-Python")
    fields = sorted(set(old.keys()) | set(new.keys()))
    assert [f for f in fields if old.get_all(f) != new.get_all(f)] == ["Summary"]
    assert old.get_payload() != new.get_payload(), "expected the edited README"
    changes = changed(before, after)
    assert all(n.endswith((".dist-info/METADATA", ".dist-info/RECORD")) for n in changes)
    assert len(changes) == 2
    src_changes = changed(bfiles, afiles)
    assert all(n.partition("/")[2] in {"README.md", "pyproject.toml", "PKG-INFO",
                                       "blindsight.egg-info/PKG-INFO", "AGENTS.md"}
               for n in src_changes), src_changes
    return {
        "version": old["Version"], "wheel_bytes": [before_size, after_size],
        "wheel_members": len(after), "wheel_changed_members": changes,
        "runtime_files_with_identical_bytes": sum(n.startswith("blindsight/") for n in after),
        "requires_python_and_dependencies_unchanged": True,
        "summary": [old["Summary"], new["Summary"]], "long_description_changed": True,
        "sdist_bytes": [bsize, asize], "sdist_changed_member_contents": src_changes,
    }


if __name__ == "__main__":
    print(json.dumps(compare(*sys.argv[1:]), indent=2))
