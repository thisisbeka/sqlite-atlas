"""Create two small databases in the current directory, refusing to overwrite."""
from pathlib import Path
import sqlite3

SCHEMA = """
CREATE TABLE room (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE
);

CREATE TABLE booking (
  id INTEGER PRIMARY KEY,
  room_id INTEGER NOT NULL REFERENCES room(id) ON DELETE CASCADE,
  starts_at TEXT NOT NULL,
  duration_min INTEGER DEFAULT 30 CHECK(duration_min > 0)
);
"""

UPDATE = """
ALTER TABLE booking ADD COLUMN organizer TEXT;
CREATE INDEX by_room ON booking(room_id, starts_at);
CREATE VIEW upcoming AS SELECT name, starts_at FROM booking
  JOIN room ON room.id = booking.room_id
  WHERE starts_at >= datetime('now');
"""

if __name__ == "__main__":
    for name, script in (("before.db", SCHEMA), ("after.db", SCHEMA + UPDATE)):
        path = Path(name)
        path.touch(exist_ok=False)
        db = sqlite3.connect(path)
        try:
            db.executescript(script)
        finally:
            db.close()
        print(path)
