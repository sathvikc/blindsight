# Local crop entrypoint parity

This checks the library's existing MCP region behavior against the new local Python and CLI options; it does not change the detector. The baseline is commit [22472e5b](https://github.com/sathvikc/blindsight/tree/22472e5b5047454d4b8d76fa01829e59464be308), version 0.32.13. The candidate source is [800293c9](https://github.com/sathvikc/blindsight/tree/800293c9f867da14b9638fd5525b64d9c6af2c49), version 0.33.0.

Download the primary [NIST SP 1230-2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.1230-2.pdf) and [blank FDA Form 3500](https://www.fda.gov/media/76299/download). The replay validates their exact hashes before rendering. Existing repository examples serve as the photograph, EXIF and ICC controls. The script generates two small GIF/TIFF frame/page controls; no source scans are committed.

Install each wheel into a separate Python environment with matching NumPy 2.5.5, Pillow 13.0.0, OpenCV 4.14.0.94 and pytesseract 0.3.13. The replay runner uses PyMuPDF 1.26.6 for evaluation only. Exact OCR can vary with Tesseract and system fonts; the measured environment was Python 3.12.16 and Tesseract 5.5.0.

```sh
python benchmark/local-crop-parity/replay.py /tmp/crop-replay /path/to/blindsight \
  /path/to/NIST.SP.1230-2.pdf /path/to/FDA3500.pdf \
  /path/to/old-venv/bin/python /path/to/new-venv/bin/python
```

The output `receipt.json` records complete descriptor hashes and explicit provenance. Compare it with the checked-in [receipt](receipt.json). All eight cases matched old and new full and MCP crop descriptors, and Python and CLI returned the same crop payload as MCP. The script runs original entry points, including MCP's stdio JSON-RPC negotiation. The installed six-case first run was repeated identically before the frame and page cases were added.

Portability follow-up (0.33.1 evidence only): preserve a supplied virtual environment interpreter path instead of resolving its symlink. Replayed all eight cases with two actual symlinked venv interpreters, each importing its own installed wheel and the pinned evaluation dependencies. The earlier receipt remained byte-for-byte identical.
