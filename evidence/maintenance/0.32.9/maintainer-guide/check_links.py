"""Check this wheel's project-owned README links against the matching checkout."""
from email.parser import BytesParser
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def check(wheel):
    with ZipFile(wheel) as archive:
        metadata, = [n for n in archive.namelist() if n.endswith("/METADATA")]
        body = BytesParser().parsebytes(archive.read(metadata)).get_payload()
    urls = re.findall(r"\[[^\]]*\]\(([^)]+)\)", body)
    pattern = (r"https://(?:github\.com/sathvikc/blindsight/blob/|"
               r"raw\.githubusercontent\.com/sathvikc/blindsight/)"
               r"([0-9a-f]{40})/([^#]+)(?:#(.+))?")
    for url in urls:
        match = re.fullmatch(pattern, url)
        assert match, url
        sha, path, anchor = match.groups()
        obj = sha + ":" + path
        assert git("rev-parse", obj) == git("rev-parse", "HEAD:" + path), url
        if anchor:
            headings = [s.lstrip("#").strip().lower().replace(" ", "-")
                        for s in git("show", obj).splitlines() if s.startswith("#")]
            assert anchor in headings, url
    assert len(urls) == 27
    return len(urls)


if __name__ == "__main__":
    print(check(Path(sys.argv[1])), "pinned README targets match the checkout")
