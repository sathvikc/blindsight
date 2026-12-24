"""Generate a simple local sample and print its actual measured marks."""
import argparse
from pathlib import Path

import cv2
import numpy as np

from blindsight import extract

parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path, help="path for a generated PNG sample")
args = parser.parse_args()
image = np.full((420, 560, 3), 248, dtype=np.uint8)
ink = (25, 25, 25)
for i in range(5):
    x, y = 36, 36 + 67 * i
    cv2.rectangle(image, (x, y), (x + 29, y + 29), ink, 2, cv2.LINE_AA)
    if i in (1, 3):
        cv2.polylines(image, [np.int32([[x+7,y+13],[x+13,y+22],[x+23,y+6]])], False, ink, 2, cv2.LINE_AA)
    cv2.putText(image, f"Fixture item {i + 1}", (x+55,y+22), cv2.FONT_HERSHEY_SIMPLEX, .65, ink, 1, cv2.LINE_AA)
if not cv2.imwrite(str(args.output), image):
    raise RuntimeError("could not write sample")
result = extract(str(args.output), modules=["control_marks"]).get("control_marks")
if not result.available:
    raise RuntimeError(result.note)
print([c["state"] for c in result.data["controls"]])
