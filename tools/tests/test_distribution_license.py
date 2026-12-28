"""The release check rejects drift in machine-readable metadata or actual terms."""
from email.message import Message
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_distribution import check_license


class LicenseChecks(unittest.TestCase):
    def test_matching_license(self):
        headers = Message()
        headers["License-Expression"] = "MIT"
        headers["License-File"] = "LICENSE"
        check_license(headers, b"known terms", b"known terms", "test")

    def test_refuse_missing_conflicting_or_changed_license(self):
        cases = [
            ([("License", "MIT"), ("License-File", "LICENSE")], b"known terms"),
            ([("License-Expression", "MIT"), ("License-Expression", "MIT"),
              ("License-File", "LICENSE")], b"known terms"),
            ([("License-Expression", "MIT"), ("License", "MIT"),
              ("License-File", "LICENSE")], b"known terms"),
            ([("License-Expression", "MIT")], b"known terms"),
            ([("License-Expression", "MIT"), ("License-File", "LICENSE")], b"different terms"),
        ]
        for fields, contents in cases:
            with self.subTest(fields=fields, contents=contents):
                headers = Message()
                for key, value in fields:
                    headers[key] = value
                with self.assertRaises(SystemExit):
                    check_license(headers, contents, b"known terms", "test")
