import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from classic import session


class ProtonResolution(unittest.TestCase):
    def test_newest_ge_proton_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("GE-Proton9-27", "GE-Proton11-14"):
                folder = Path(tmp) / name
                folder.mkdir()
                (folder / "proton").write_text("x", encoding="utf-8")
            found = session._ge_protons(tmp)
            self.assertEqual([path.parent.name for path in found], ["GE-Proton11-14", "GE-Proton9-27"])

    def test_missing_root_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(session._ge_protons(str(Path(tmp) / "absent")), [])

    def test_environment_root_is_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "GE-Proton11-14"
            folder.mkdir()
            (folder / "proton").write_text("x", encoding="utf-8")
            with mock.patch.dict(os.environ, {"DEADLOCK_CLASSIC_PROTON_ROOT": tmp}):
                self.assertEqual(session._ge_protons(), [folder / "proton"])


if __name__ == "__main__":
    unittest.main()
