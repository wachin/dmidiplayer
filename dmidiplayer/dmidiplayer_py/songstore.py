"""Persistent per-song configuration and opened-file history.

The C++ player saves a small ``.cfg`` file per song.  The Python port keeps
those files for compatibility, but uses a SQLite database as the authoritative
store so that thousands of songs can be remembered without relying on a
basename that may collide with another directory.

The database contains:

``files``
    Every successfully loaded MIDI/KAR file, keyed by its absolute path, with
    first/last-open timestamps and an open counter.

``song_settings``
    The serialized per-song settings (volume, mute/solo, program, labels,
    transpose, tempo and encoding), keyed by the same absolute path.
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path


class SongSettingsStore:
    """Small SQLite-backed store for song settings and file history."""

    DATABASE_NAME = "song-settings.sqlite3"

    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)
        self.path = self.directory / self.DATABASE_NAME
        self._connection: sqlite3.Connection | None = None

    def _connect(self) -> sqlite3.Connection:
        if self._connection is None:
            self.directory.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.path)
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA synchronous=NORMAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS files (
                    path TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    first_opened REAL NOT NULL,
                    last_opened REAL NOT NULL,
                    open_count INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS song_settings (
                    path TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                PRAGMA user_version = 1;
                """
            )
            connection.commit()
            self._connection = connection
        return self._connection

    @staticmethod
    def _key(file_name: str | Path) -> str:
        return str(Path(file_name).expanduser().resolve())

    def record_opened(self, file_name: str | Path) -> None:
        """Remember an opened file and increase its open counter."""
        connection = self._connect()
        key = self._key(file_name)
        now = time.time()
        connection.execute(
            """
            INSERT INTO files(path, name, first_opened, last_opened, open_count)
            VALUES (?, ?, ?, ?, 1)
            ON CONFLICT(path) DO UPDATE SET
                name = excluded.name,
                last_opened = excluded.last_opened,
                open_count = open_count + 1
            """,
            (key, Path(key).name, now, now),
        )
        connection.commit()

    def save_settings(self, file_name: str | Path, content: str) -> None:
        """Store the serialized song settings for an absolute path."""
        connection = self._connect()
        connection.execute(
            """
            INSERT INTO song_settings(path, content, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET
                content = excluded.content,
                updated_at = excluded.updated_at
            """,
            (self._key(file_name), content, time.time()),
        )
        connection.commit()

    def load_settings(self, file_name: str | Path) -> str | None:
        """Return the stored settings text for the path, or None."""
        connection = self._connect()
        row = connection.execute(
            "SELECT content FROM song_settings WHERE path = ?",
            (self._key(file_name),),
        ).fetchone()
        return str(row[0]) if row else None

    def known_files(self) -> list[dict[str, object]]:
        """Return the complete opened-file history, newest first."""
        connection = self._connect()
        rows = connection.execute(
            """
            SELECT path, name, first_opened, last_opened, open_count
            FROM files
            ORDER BY last_opened DESC
            """
        ).fetchall()
        return [
            {
                "path": row[0],
                "name": row[1],
                "first_opened": row[2],
                "last_opened": row[3],
                "open_count": row[4],
            }
            for row in rows
        ]

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None
