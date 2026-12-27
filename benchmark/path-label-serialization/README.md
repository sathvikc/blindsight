# Python filesystem path labels

```python
import json
from pathlib import Path
from blindsight import extract

descriptor = extract(Path("examples/images/qr_code.png"), modules=["stats"])
print(json.dumps(descriptor.to_json()))
```

The returned `source` is the path string supplied by the filesystem path protocol, not a Python object. Relative paths, Unicode, repeated separators in a literal string and symlink aliases are not resolved or rewritten. A custom path object's `__fspath__` is evaluated once, including for selected TIFF pages.

In 0.32.2, all nine accepted non-string path examples returned a non-serializable source; a tenth custom path failed on selected-page extraction because a second protocol call selected a different file. Version 0.32.3 returns exact serializable path labels in all 11 frozen positive cases, and the ten formerly accepted cases have identical non-source data. Seven negative controls refuse: previously accepted bytes, byte-backed paths and file-like inputs could not produce serializable source labels. They now fail explicitly. The filesystem API requires a string or str-backed PathLike; MCP URL and inline image transports are separate and unchanged.

## Reproduction

[Protocol](PROTOCOL.md) was frozen before implementation. [Base](base.json) and [candidate](candidate.json) receipts record actual source labels, exact non-source digests, JSON/text checks, call counts and errors. The four repository image fixtures are identified by byte hashes, and the small multi-page TIFF is authored by [exercise.py](exercise.py). No external image or private metadata is needed.

Run `exercise.py` in two isolated environments containing the 0.32.2 and 0.32.3 built wheels. Run [verify_installed.py](verify_installed.py) with the base and candidate virtual-env directories and a receipt output path, using the candidate environment's Python from outside the checkout. The verification includes actual CLI and MCP requests, not just direct calls to renderers.

The focused regression suite has 9 tests; 6 failed on 0.32.2 and all 9 passed on 0.32.3. Full suite: 1,662 passed (13 warnings) on Python 3.12 / Pillow 13.0.0. No changes to image decoding, coordinate frames, measurement modules or pairwise behavior are intended. This is a filesystem path contract correction, not a redaction or arbitrary plugin serialization guarantee.

The [installed receipt](installed.json) confirms all 11 fresh Python cases; 8 CLI JSON/text pairs; 32 identical MCP replies across 4 protocol/mode combinations (7 strict schema validations, plus the text-only read_text tool); 8 MCP text replies; 5 pairwise/color replies; 236 historical geometry replies and 8 archived descriptor payloads. The pre-README-pin wheels were 159,256 and 159,505 bytes, respectively; 45 of 49 members were byte-identical. The four changed members were the extractor, version module, package metadata and RECORD.
