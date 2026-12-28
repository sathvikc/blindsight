"""CLI destinations are independent of what the image analysis returned."""
from __future__ import annotations

import json
import sys
import os
import io
import errno
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from blindsight.cli import main


_MODES = ["descriptor", "color", "--locate-in", "--compare-to", "--find-occurrences-in",
          "--overlap-with", "--map-region", "--measure-retention"]


@pytest.fixture
def inputs(tmp_path):
    image = tmp_path / "plane.png"
    Image.new("RGB", (64, 64), (10, 20, 30)).save(image)
    location = tmp_path / "location.json"
    location.write_text(json.dumps({"status": "abstain", "reason": "insufficient_detail"}))
    return str(image), str(location)


def args(mode, inputs):
    raster, location = inputs
    if mode == "descriptor":
        return [raster, "-m", "stats"]
    if mode == "color":
        return [raster, "--measure-color", "#0a141e"]
    if mode in {"--map-region", "--measure-retention"}:
        return [location, mode, "0", "0", "1", "1"]
    return [raster, mode, raster]


@pytest.mark.parametrize("mode", _MODES)
@pytest.mark.parametrize("unusable", ["directory", "missing parent"])
def test_output_path_failure_is_a_cli_error(tmp_path, capsys, inputs, mode, unusable):
    dest = tmp_path if unusable == "directory" else tmp_path / "missing" / "result"
    assert main([*args(mode, inputs), "-o", str(dest)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: could not write output:")
    assert str(dest) in captured.err and "Traceback" not in captured.err
    assert not (tmp_path / "missing").exists()


@pytest.mark.parametrize("mode", _MODES)
@pytest.mark.parametrize("fmt", ["text", "json"])
def test_output_file_matches_stdout(tmp_path, capsys, inputs, mode, fmt):
    opts = [*args(mode, inputs), "-f", fmt]
    assert main(opts) == 0
    expected = capsys.readouterr().out
    assert expected.endswith("\n") and expected.strip()
    if fmt == "json":
        assert isinstance(json.loads(expected), dict)
    dest = tmp_path / "result"
    assert main([*opts, "-o", str(dest)]) == 0
    captured = capsys.readouterr()
    assert not captured.out and f"to {dest}" in captured.err
    assert dest.read_text() == expected


@pytest.mark.skipif(not sys.platform.startswith("linux") or not Path("/dev/full").exists(),
                    reason="requires Linux's always-full output device")
def test_write_or_close_failure_does_not_report_success(inputs, capsys):
    # Opening /dev/full succeeds; flushing the buffered write fails with ENOSPC.
    assert main([*args("descriptor", inputs), "-o", "/dev/full"]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "/dev/full" in captured.err
    assert captured.err.startswith("error: could not write output:") and "wrote " not in captured.err


def test_input_failure_does_not_create_output(tmp_path, capsys):
    out = tmp_path / "result"
    assert main([str(tmp_path / "absent.png"), "-m", "stats", "-o", str(out)]) == 1
    captured = capsys.readouterr()
    assert "image not found" in captured.err and not captured.out
    assert not out.exists()

@pytest.mark.parametrize("mode", _MODES)
def test_unbuffered_cli_stdout_reader_already_closed(inputs, mode):
    read_end, write_end = os.pipe()
    os.close(read_end)
    with os.fdopen(write_end, "wb", buffering=0) as out:
        command = [sys.executable, "-u", "-m", "blindsight", *args(mode, inputs)]
        result = subprocess.run(command, stdout=out, stderr=subprocess.PIPE, timeout=30)
    assert result.returncode == 1
    assert result.stderr.startswith(b"error: could not write stdout:")
    assert b"Traceback" not in result.stderr and b"wrote " not in result.stderr


@pytest.mark.parametrize("stream_mode", ["write", "line-buffer flush"])
def test_stdout_os_error_preserves_host_stream(inputs, monkeypatch, capsys, stream_mode):
    class Gone(io.RawIOBase):
        def writable(self):
            return True

        def write(self, data):
            raise BrokenPipeError(errno.EPIPE, "reader closed")

    # The text wrapper flushes on the newline; the raw stream fails then, not
    # when print initially submits the result to the buffer.
    class WriteFailure(io.StringIO):
        def write(self, data):
            raise OSError(errno.EIO, "output failed")

    stream = (io.TextIOWrapper(io.BufferedWriter(Gone()), encoding="utf-8", line_buffering=True)
              if stream_mode == "line-buffer flush" else WriteFailure())
    with monkeypatch.context() as scoped:
        scoped.setattr(sys, "stdout", stream)
        assert main(args("descriptor", inputs)) == 1
        assert sys.stdout is stream and not stream.closed
    assert capsys.readouterr().err.startswith("error: could not write stdout:")
    if stream_mode == "line-buffer flush":
        # Only the caller owns the stream. Closing it retries the failed flush.
        try:
            stream.close()
        except BrokenPipeError:
            pass
    else:
        stream.close()

@pytest.mark.parametrize("mode", ["--map-region", "--measure-retention"])
def test_text_respects_stdout_encoding_without_traceback(tmp_path, mode):
    source = tmp_path / "location.json"
    source.write_text(json.dumps({"status": "abstain", "reason": "café"}))
    command = [sys.executable, "-m", "blindsight", str(source), mode, "0", "0", "1", "1"]
    def invoke(encoding, extra=()):
        return subprocess.run([*command, *extra], env={**os.environ, "PYTHONIOENCODING": encoding},
                              capture_output=True, timeout=30)
    failed = invoke("ascii")
    assert failed.returncode == 1 and not failed.stdout
    assert failed.stderr.startswith(b"error: could not write stdout:") and b"Traceback" not in failed.stderr
    good = invoke("utf-8")
    assert good.returncode == 0 and "café".encode() in good.stdout and not good.stderr
    # JSON uses escaped Unicode and is valid even on an ASCII stdout.
    encoded = invoke("ascii", ["-f", "json"])
    assert encoded.returncode == 0 and json.loads(encoded.stdout)["location_reason"] == "café"


@pytest.mark.parametrize("mode", ["--map-region", "--measure-retention"])
def test_utf8_file_rejects_unpaired_surrogate_without_echoing_input(tmp_path, capsys, mode):
    source = tmp_path / "location.json"
    source.write_text(json.dumps({"status": "abstain", "reason": "private-" + chr(0xD800)}))
    dest = tmp_path / "out.txt"
    opts = [str(source), mode, "0", "0", "1", "1", "-o", str(dest)]
    assert main(opts) == 1
    captured = capsys.readouterr()
    assert not captured.out and str(dest) in captured.err and "UTF-8" in captured.err
    assert "private-" not in captured.err and "Traceback" not in captured.err
    # The JSON output is escaped and still round-trips without changing the data.
    assert main([*opts, "-f", "json"]) == 0
    assert json.loads(dest.read_text())["location_reason"] == "private-" + chr(0xD800)


def test_ascii_stdout_failure_keeps_the_callers_buffer_usable(tmp_path, monkeypatch, capsys):
    source = tmp_path / "location.json"
    source.write_text(json.dumps({"status": "abstain", "reason": "café"}))
    opts = [str(source), "--map-region", "0", "0", "1", "1"]
    raw = io.BytesIO()
    with io.TextIOWrapper(raw, encoding="ascii", write_through=True) as stream:
        with monkeypatch.context() as scoped:
            scoped.setattr(sys, "stdout", stream)
            assert main(opts) == 1
            assert not raw.getvalue()
            assert main([*opts, "-f", "json"]) == 0
        assert json.loads(raw.getvalue())["location_reason"] == "café"
        assert not stream.closed
    assert capsys.readouterr().err.startswith("error: could not write stdout:")
