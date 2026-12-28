"""One new process per installed public interface/fixture; diagnostic counters only."""

import atexit
import json
import os
from pathlib import Path
import runpy
import sys
from collections import Counter
from functools import wraps

mode, source, name, trace_file, enable_plugins = sys.argv[1:]
events = Counter()
commands = []


def audit(what, args):
    if what == "subprocess.Popen":
        exe, argv, *_ = args
        commands.append(
            [
                Path(str(exe)).name,
                *[
                    x
                    for x in argv
                    if x in ("--version", "--list-langs", "--psm", "6", "tsv")
                ],
            ]
        )
    if what == "socket.connect":
        events["python_socket_connect"] += 1


sys.addaudithook(audit)


def tracing(frame, event, arg):
    if event != "call":
        return
    module = frame.f_globals.get("__name__")
    fn = frame.f_code.co_name
    if (module, fn) in {
        ("blindsight.plugins", "discover"),
        ("pytesseract.pytesseract", "image_to_data"),
    }:
        events[f"{module}.{fn}"] += 1


sys.setprofile(tracing)
import cv2


def instrument(obj, field):
    original = getattr(obj, field)

    @wraps(original)
    def intercepted(*args, **kwargs):
        events["cv2." + field] += 1
        return original(*args, **kwargs)

    setattr(obj, field, intercepted)


instrument(cv2, "CascadeClassifier")
for attr in dir(cv2.dnn):
    if attr.startswith("readNet"):
        instrument(cv2.dnn, attr)


@atexit.register
def finish():
    Path(trace_file).write_text(
        json.dumps({"counts": dict(events), "processes": commands})
    )


os.environ.pop("BLINDSIGHT_ENABLE_PLUGINS", None)
if enable_plugins == "yes":
    os.environ["BLINDSIGHT_ENABLE_PLUGINS"] = "1"
if mode == "python":
    from blindsight import extract

    print(
        json.dumps(
            extract(
                source, modules=[name], enable_plugins=enable_plugins == "yes"
            ).to_json()
        )
    )
elif mode == "cli":
    app = str(Path(sys.executable).with_name("blindsight"))
    sys.argv = [app, source, "-m", name, "-f", "json"] + (
        ["--enable-plugins"] if enable_plugins == "yes" else []
    )
    runpy.run_path(app, run_name="__main__")
else:
    app = str(Path(sys.executable).with_name("blindsight-mcp"))
    sys.argv = [app]
    runpy.run_path(app, run_name="__main__")
