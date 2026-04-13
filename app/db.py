import json
import sqlite3
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import List, Optional


@dataclass
class Note:
    id: int
    title: str
    content_html: str
    color: str
    always_on_top: int
    created_at: str
    updated_at: str


class NotesDB:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self._init_tables()

    def _init_tables(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              title TEXT NOT NULL DEFAULT '',
              content_html TEXT NOT NULL DEFAULT '',
              color TEXT NOT NULL DEFAULT 'yellow',
              always_on_top INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        self.conn.commit()

    def list_notes(self, keyword: str = "") -> List[Note]:
        if keyword.strip():
            rows = self.conn.execute(
                """
                SELECT * FROM notes
                WHERE title LIKE ? OR content_html LIKE ?
                ORDER BY updated_at DESC
                """,
                (f"%{keyword}%", f"%{keyword}%"),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM notes ORDER BY updated_at DESC"
            ).fetchall()
        return [Note(**dict(row)) for row in rows]

    def get_note(self, note_id: int) -> Optional[Note]:
        row = self.conn.execute(
            "SELECT * FROM notes WHERE id = ?", (note_id,)
        ).fetchone()
        return Note(**dict(row)) if row else None

    def create_note(self) -> Note:
        now = datetime.utcnow().isoformat()
        cursor = self.conn.execute(
            """
            INSERT INTO notes (title, content_html, color, always_on_top, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("New Note", "", "yellow", 0, now, now),
        )
        self.conn.commit()
        return self.get_note(int(cursor.lastrowid))

    def update_note(
        self,
        note_id: int,
        title: Optional[str] = None,
        content_html: Optional[str] = None,
        color: Optional[str] = None,
        always_on_top: Optional[int] = None,
    ) -> Optional[Note]:
        old = self.get_note(note_id)
        if not old:
            return None
        now = datetime.utcnow().isoformat()
        self.conn.execute(
            """
            UPDATE notes
            SET title = ?, content_html = ?, color = ?, always_on_top = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                title if title is not None else old.title,
                content_html if content_html is not None else old.content_html,
                color if color is not None else old.color,
                always_on_top if always_on_top is not None else old.always_on_top,
                now,
                note_id,
            ),
        )
        self.conn.commit()
        return self.get_note(note_id)

    def delete_note(self, note_id: int) -> None:
        self.conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        self.conn.commit()

    def export_json(self, file_path: Path) -> None:
        notes = [asdict(n) for n in self.list_notes("")]
        file_path.write_text(json.dumps({"notes": notes}, ensure_ascii=False, indent=2), encoding="utf-8")

    def import_json(self, file_path: Path) -> None:
        payload = json.loads(file_path.read_text(encoding="utf-8"))
        notes = payload.get("notes", [])
        self.conn.execute("DELETE FROM notes")
        for n in notes:
            self.conn.execute(
                """
                INSERT INTO notes
                (id, title, content_html, color, always_on_top, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    n.get("id"),
                    n.get("title", "Imported Note"),
                    n.get("content_html", ""),
                    n.get("color", "yellow"),
                    int(n.get("always_on_top", 0)),
                    n.get("created_at", datetime.utcnow().isoformat()),
                    n.get("updated_at", datetime.utcnow().isoformat()),
                ),
            )
        self.conn.commit()
