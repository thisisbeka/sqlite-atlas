from contextlib import redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

import atlas


class TestAtlas(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.db = Path(work.name) / "demo #1.db"
        self.execute("""
            CREATE TABLE parent(a INTEGER, b TEXT, PRIMARY KEY(a,b));
            CREATE TABLE child(k, v, col AS (k+1) STORED,
                FOREIGN KEY(k,v) REFERENCES parent(a,b) ON DELETE CASCADE);
            CREATE INDEX small ON child(k) WHERE k<10;
            CREATE VIEW vals AS SELECT v FROM child;
            CREATE TRIGGER hook AFTER INSERT ON child BEGIN SELECT 1; END;
            INSERT INTO child (k, v) VALUES(8, 'sample-private-row');
        """)

    def execute(self, sql):
        con = sqlite3.connect(self.db)
        try:
            con.executescript(sql)
        finally:
            con.close()

    def cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            status = atlas.main([str(a) for a in args])
        return status, out.getvalue()

    def test_no_row_data_or_mutations(self):
        raw = self.db.read_bytes()
        status, result = self.cli("show", self.db, "--json")
        self.assertEqual(status, 0)
        self.assertNotIn("sample-private-row", result)
        self.assertEqual(len(json.loads(result)), 5)
        self.assertEqual(raw, self.db.read_bytes())

    def test_generated_and_fk(self):
        obj = next(o for o in atlas.inspect(self.db) if o["name"] == "child")
        self.assertEqual(obj["columns"][-1]["hidden"], 3)
        self.assertEqual([fk["to"] for fk in obj["relations"]], ["a", "b"])
        self.assertEqual(obj["indexes"][0]["partial"], 1)

    def test_markdown_details(self):
        _, result = self.cli("show", self.db)
        for word in ("CASCADE", "хранимое", "Представление", "частичный", "Триггер"):
            self.assertIn(word, result)

    def test_escaped_identifiers(self):
        self.execute("""CREATE TABLE "O'Reilly" ("<a>|b" TEXT);""")
        report = atlas.markdown(atlas.inspect(self.db))
        self.assertIn("&lt;a&gt;&#124;b", report)
        self.assertIn("O'Reilly", report)

    def test_empty_diff(self):
        self.assertEqual(self.cli("diff", self.db, self.db), (0, ""))

    def test_changed_objects(self):
        original = self.db.with_name("original.db")
        original.write_bytes(self.db.read_bytes())
        self.execute("DROP VIEW vals; ALTER TABLE child ADD x TEXT; CREATE TABLE log(t);")
        status, diff = self.cli("diff", original, self.db)
        self.assertEqual(status, 1)
        for label in ('- VIEW "vals"', '~ TABLE "child"', '+ TABLE "log"'):
            self.assertIn(label, diff)

    def test_missing_database(self):
        absent = self.db.with_name("absent")
        self.assertEqual(self.cli("show", absent)[0], 2)
        self.assertFalse(absent.exists())

    def test_invalid_database(self):
        self.db.write_bytes(b"x" * 200)
        self.assertEqual(self.cli("show", self.db)[0], 2)
