"""Host-side backup publication checks using synthetic exports."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_dev import dev

SPEC = importlib.util.spec_from_file_location("backup", Path(__file__).parents[1] / "scripts/backup.py")
backup = importlib.util.module_from_spec(SPEC)
with patch.dict(sys.modules, {"dev": dev}):
    SPEC.loader.exec_module(backup)


class BackupTests(unittest.TestCase):
    def test_both_exports_are_required_for_a_complete_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)

            def export(*args, stream_to):
                self.assertEqual(args[:2], ("exec", "-T"))
                stream_to.write(b"sample" * 200)

            with patch.object(dev, "compose", side_effect=export):
                result = backup.backup(directory)
            self.assertEqual(list(directory.iterdir()), [result])
            self.assertEqual({path.name for path in result.iterdir()}, {"database.sql", "wordpress.tar.gz"})
            self.assertNotIn(".incomplete", result.name)

    def test_failed_second_export_stays_incomplete(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)

            def export(*args, stream_to):
                if args[2] != "db":
                    raise RuntimeError("Synthetic archive error")
                stream_to.write(b"sample" * 200)

            with patch.object(dev, "compose", side_effect=export), self.assertRaisesRegex(
                RuntimeError, "Synthetic archive error"
            ):
                backup.backup(directory)
            entries = list(directory.iterdir())
            self.assertEqual(len(entries), 1)
            self.assertTrue(entries[0].name.endswith(".incomplete"))
