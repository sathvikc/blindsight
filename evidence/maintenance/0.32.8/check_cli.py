"""Compare two installed CLI binaries. Writes fixtures only inside a temporary directory."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image


def main(before: str, after: str):
    bins = [str(Path(exe).resolve()) for exe in (before, after)]
    receipts = []
    with TemporaryDirectory() as work:
        root = Path(work)
        Image.new("RGB", (64, 64), (10, 20, 30)).save(root / "plane.png")
        (root / "location.json").write_text('{"status":"abstain","reason":"insufficient_detail"}')
        cases = {
            "descriptor": ["plane.png", "-m", "stats"],
            "color": ["plane.png", "--measure-color", "#0a141e"],
            **{x: ["plane.png", "--" + x, "plane.png"] for x in [
                "locate-in", "compare-to", "find-occurrences-in", "overlap-with"]},
            **{x: ["location.json", "--" + x, "0", "0", "1", "1"]
               for x in ["map-region", "measure-retention"]},
        }
        def run(exe, args):
            return subprocess.run([exe, *args], cwd=work, capture_output=True, timeout=30)
        for name, args in cases.items():
            item = {"mode": name, "file_errors": [], "successful_controls": []}
            for path in [".", "missing/out"]:
                old, new = [run(exe, [*args, "-o", path]) for exe in bins]
                assert old.returncode == new.returncode == 1 and not old.stdout and not new.stdout
                assert new.stderr.startswith(b"error: could not write output:")
                assert path.encode() in new.stderr and b"Traceback" not in new.stderr
                item["file_errors"].append({"path": path, "old_traceback": b"Traceback" in old.stderr,
                                            "new_error": new.stderr.decode().strip()})
            old_new = []
            for exe in bins:
                read_end, write_end = os.pipe()
                os.close(read_end)
                with os.fdopen(write_end, "wb", buffering=0) as stream:
                    result = subprocess.run([exe, *args], cwd=work, stdout=stream, stderr=subprocess.PIPE,
                                            timeout=30, env={**os.environ, "PYTHONUNBUFFERED": "1"})
                old_new.append(result)
            old_pipe, new_pipe = old_new
            assert old_pipe.returncode == new_pipe.returncode == 1
            assert new_pipe.stderr.startswith(b"error: could not write stdout:") and b"Traceback" not in new_pipe.stderr
            item["unbuffered_closed_pipe"] = {
                "old_traceback": b"Traceback" in old_pipe.stderr,
                "new_error": new_pipe.stderr.decode().strip(),
            }
            if name in {"map-region", "measure-retention"}:
                def encoded_run(exe, opts, encoding):
                    return subprocess.run([exe, *opts], cwd=work, capture_output=True, timeout=30,
                                          env={**os.environ, "PYTHONIOENCODING": encoding})
                accent = root / "accent.json"
                accent.write_text(json.dumps({"status": "abstain", "reason": "café"}))
                accented = ["accent.json", *args[1:]]
                old_encoded, new_encoded = [encoded_run(exe, accented, "ascii") for exe in bins]
                assert old_encoded.returncode == new_encoded.returncode == 1
                assert b"Traceback" not in old_encoded.stderr and b"Traceback" not in new_encoded.stderr
                assert new_encoded.stderr.startswith(b"error: could not write stdout:")
                old_utf8, new_utf8 = [encoded_run(exe, accented, "utf-8") for exe in bins]
                assert old_utf8.returncode == new_utf8.returncode == 0 and old_utf8.stdout == new_utf8.stdout
                item["ascii_stdout"] = new_encoded.stderr.decode().strip()
                item["utf8_bytes_unchanged"] = len(new_utf8.stdout)
                accent.write_text(json.dumps({"status": "abstain", "reason": "private-" + chr(0xD800)}))
                f = run(bins[1], [*accented, "-o", "result"])
                assert f.returncode == 1 and b"Traceback" not in f.stderr and b"private" not in f.stderr
                item["unencodable_file"] = f.stderr.decode().strip()
            for fmt in ["text", "json"]:
                opt = [*args, "-f", fmt]
                old, new = [run(exe, opt) for exe in bins]
                assert old.returncode == new.returncode == 0 and old.stdout == new.stdout
                assert old.stdout.strip() and not old.stderr and not new.stderr
                for exe in bins:
                    result = run(exe, [*opt, "-o", "result"])
                    assert result.returncode == 0 and not result.stdout
                    assert (root / "result").read_bytes() == old.stdout
                    assert result.stderr.startswith(b"wrote ")
                item["successful_controls"].append({"format": fmt, "equal_bytes": len(old.stdout)})
            receipts.append(item)
        return receipts


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:]), indent=2))
