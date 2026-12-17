import io
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from mind import Mind
from tools import memory_context, tool_remember


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            "CREATE TABLE memories(id INTEGER PRIMARY KEY, fact TEXT, category TEXT, created_at REAL, updated_at REAL)"
        )

    def q(self, sql):
        return [dict(row) for row in self.conn.execute(sql)]


class MemoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "memory"
        self.db = Store()

    def test_partial_migration_rebuild_and_export(self):
        self.db.conn.executemany(
            "INSERT INTO memories VALUES (?,?,'general',1,2)",
            [(1, "Blue"), (2, "A\nsecond line")],
        )
        self.db.conn.commit()
        first = Mind(self.db, self.root)
        (self.root / "manifest.json").unlink()
        (self.root / "long/2.md").unlink()
        mind = Mind(self.db, self.root)
        self.assertEqual(len(mind.all()), 2)
        self.assertEqual(first.all(), mind.all())
        mind.save("Green", mid=1)
        self.assertNotIn("Blue", mind.context("", 8))
        mind.remove(2)
        path = self.root / "long/1.md"
        path.write_text(path.read_text().replace("Green", "Purple"))
        self.assertIn("Purple", mind.context("", 8))
        archive = zipfile.ZipFile(io.BytesIO(mind.export()))
        self.assertEqual(set(archive.namelist()), {"manifest.json", "long/1.md"})
        subprocess.run(
            ["git", "clone", "-q", str(self.root), str(self.root.parent / "copy")],
            check=True,
        )
        self.assertEqual(Mind(Store(), self.root.parent / "copy").all(), mind.all())
        self.assertEqual(self.db.q("SELECT fact FROM memories"), [dict(fact="Purple")])

    def test_grounded_attribution(self):
        mind = Mind(self.db, self.root)
        text = "I finished my presentation. I felt relieved."
        self.assertTrue(mind.record_feeling(text))
        self.assertFalse(mind.record_feeling(text))
        self.assertFalse(mind.record_feeling("I gave a talk and I was not happy."))
        self.assertFalse(mind.grounded("I felt relieved about my garden."))
        self.assertIn(
            "you finished your presentation",
            mind.grounded("I felt relieved after the presentation."),
        )
        self.assertFalse(mind.grounded("I'm back."))

    def test_seven_day_context_and_registers(self):
        self.db.mind = Mind(self.db, self.root)
        mind = self.db.mind
        m = mind.save(
            "The recital was on Tuesday.", affect="User felt relieved. Mia felt glad."
        )
        path = self.root / "long" / (str(m["id"]) + ".md")
        path.write_text(
            path.read_text().replace(
                str(m["updated_at"]), str(m["updated_at"] - 7 * 86400)
            )
        )
        mind.save("Recital schedule with the Tuesday deadline.")
        cue = "I'm still relieved about the recital schedule."
        self.assertIn("Tuesday. (User felt relieved", memory_context(self.db, 1, cue))
        self.assertIn(
            "deadline",
            memory_context(self.db, 1, "Check the recital schedule and deadline"),
        )
        tool_remember(self.db, "The bench is oak.")
        prompt = memory_context(self.db, 8, "Hello again")
        self.assertIn("Tuesday", prompt)
        self.assertIn("relieved", prompt)
        self.assertIn("oak", prompt)


if __name__ == "__main__":
    unittest.main()
