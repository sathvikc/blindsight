"""Check experiment boundaries and package content independently of scoring."""
from __future__ import annotations

import argparse
from email.parser import BytesParser
import json
from pathlib import Path
import re
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image

from candidate import measure
from prepare import HERE, digest


def boundaries():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        ref = root / "ref.png"
        query = root / "query.png"
        base = Image.new("RGB", (512, 512), "#888888")
        base.save(ref)
        output = {}

        def check(name, reason):
            result = measure(query, ref)
            assert result == dict(status="abstain", reason=reason, regions=[])
            output[name] = reason

        base.resize((512, 511)).save(query)
        check("mismatch", "size_mismatch")
        Image.new("RGBA", base.size, (255, 255, 255, 0)).save(query)
        check("alpha", "nonopaque_image")
        base.save(query, transparency=(136, 136, 136))
        check("key", "nonopaque_image")
        other = Image.new("RGB", base.size, "black")
        base.save(query, save_all=True, append_images=[other])
        check("apng", "animated_image")
        other.save(query)
        check("global", "widespread_difference")
        spots = base.copy()
        for i in range(36):
            x, y = i % 6 * 80, i // 6 * 80
            spots.paste((148, 136, 136), (x, y, x + 24, y + 24))
        spots.save(query)
        data = measure(query, ref)
        assert data["count"] == 36 and data["truncated"] and len(data["regions"]) == 32
        output["limit"] = [data["count"], len(data["regions"])]
        for w, h in [(2049, 80), (1920, 1081)]:
            Image.new("RGB", (w, h)).save(query)
            assert measure(query, query)["reason"] == "input_cap"
            output[f"{w}x{h}"] = "input_cap"
        return output


def contents(root):
    wheel, = root.glob("*.whl")
    sdist, = root.glob("*.tar.gz")
    with ZipFile(wheel) as z:
        payload = {key: z.read(key) for key in z.namelist()}
    with tarfile.open(sdist) as archive:
        source = {m.name: archive.extractfile(m).read() for m in archive if m.isfile()}
    hashes = {p.name: digest(p) for p in (wheel, sdist)}
    return payload, source, hashes


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    wheel, source, hashes = contents(args.before)
    new_wheel, new_source, current = contents(args.after)
    assert wheel == new_wheel and source == new_source
    assert not any("grid-tints" in key for key in [*wheel, *source])
    metadata, = [v for k, v in wheel.items() if k.endswith(".dist-info/METADATA")]
    info = BytesParser().parsebytes(metadata)
    links = re.findall(rb'\]\(([^)]+)\)', metadata)
    assert links and all(url.startswith((b"https://", b"#")) for url in links)
    originals = json.loads((HERE / "sources.json").read_text())
    for field in ("url", "sha256"):
        assert len(set(row[field] for row in originals)) == len(originals)
    print(json.dumps(dict(boundaries=boundaries(), version=info["Version"],
                          dependencies=info.get_all("Requires-Dist"), checked_links=len(links),
                          wheel_members_equal=len(wheel), sdist_files_equal=len(source),
                          baseline=hashes, archive=current), indent=2))
