"""Print one CSV row per TIFF file and host; fail if the files differ across hosts."""
import csv
import json
import sys


def report(files, out):
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(("python", "pillow", "libtiff", "file", "sha256", "before", "after",
                     "tag_after", "decoded_pixels_exact", "native", "display"))
    original = None
    for file in files:
        with open(file) as stream:
            host = json.load(stream)
        inputs = {r["file"]: r["sha256"] for r in host["files"]}
        assert len(inputs) == 32
        if original is None:
            original = inputs
        assert inputs == original
        for r in host["files"]:
            sizes = ["x".join(map(str, r[k])) for k in ("before", "after")]
            outcomes = [r["public_outputs"][k] for k in ("native", "display")]
            writer.writerow((host["python"], host["pillow"], host["libtiff"], r["file"],
                             r["sha256"], *sizes, r["decoder_postload_tag"],
                             r["decoder_pixels_exact"], *outcomes))


if __name__ == "__main__":
    report(sys.argv[1:], sys.stdout)
