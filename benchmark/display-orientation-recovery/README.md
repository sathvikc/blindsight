# Explicit orientation recovery diagnostics

Compare the installed 0.33.0 baseline from [9eb847ad](https://github.com/sathvikc/blindsight/tree/9eb847ad2e209e5b123b007af3c40fb4c6fd4f2e) and 0.33.1 source from [13037712](https://github.com/sathvikc/blindsight/tree/13037712340055b3793368fd0718cc6ed8763d8d). Run both in base-only Python 3.12.16 environments with Pillow 13.0.0, NumPy 2.5.5 and OpenCV 4.14.0.94. The files are synthetic, not external or private images.

```sh
python prepare.py /tmp/orientation-replay
cd /tmp/orientation-replay
/path/to/old-venv/bin/python /path/to/measure.py baseline.json
/path/to/new-venv/bin/python /path/to/measure.py candidate.json
```

All 13 fixture hashes replay exactly. [Baseline](baseline.json), [candidate](candidate.json). Successful JSON outputs are represented by canonical-content SHA-256 hashes; errors preserve type, reason, native retry flag, actual text, CLI exit and MCP structured-result absence. Nine malformed images' native full/crop succeed in this decoder. One early corrupt CRC raises a generic decoder error in both modes. The 18 metadata-specific display failures remain failures and now explain a conditional retry. No silent source-coordinate substitution.

For the separate [additional cross-format controls](additional.json), use the pinned development environment for the repository fixture helpers and preserve the actual interpreter paths (not resolved symlink targets):

```sh
python additional.py /path/to/blindsight /tmp/cross-format \
  /path/to/old-venv/bin/python /path/to/new-venv/bin/python
```

Eleven additional controls reproduced the recorded receipt byte-for-byte. TIFF failures carry a reason but no native-pixel suggestion. Generic alpha, unsupported format and missing ICC remain unchanged. [Coverage summary](coverage.json).
