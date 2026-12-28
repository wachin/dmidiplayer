from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dmidiplayer_py.songstore import SongSettingsStore


class SongSettingsStoreTest(unittest.TestCase):
    def test_history_is_incremental_and_keyed_by_full_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store = SongSettingsStore(Path(tmpdir) / ".dmidiplayer")
            first = Path(tmpdir) / "first.mid"
            second = Path(tmpdir) / "nested" / "first.mid"
            first.write_bytes(b"")
            second.parent.mkdir()
            second.write_bytes(b"")

            store.record_opened(first)
            store.record_opened(first)
            store.record_opened(second)

            history = store.known_files()
            self.assertEqual(len(history), 2)
            self.assertEqual({row["path"] for row in history}, {str(first), str(second)})
            by_path = {row["path"]: row for row in history}
            self.assertEqual(by_path[str(first)]["open_count"], 2)
            self.assertEqual(by_path[str(first)]["name"], "first.mid")
            store.close()

    def test_settings_for_same_basename_do_not_collide(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store = SongSettingsStore(Path(tmpdir) / ".dmidiplayer")
            first = Path(tmpdir) / "one" / "song.mid"
            second = Path(tmpdir) / "two" / "song.mid"
            first.parent.mkdir()
            second.parent.mkdir()

            store.save_settings(first, "first settings")
            store.save_settings(second, "second settings")

            self.assertEqual(store.load_settings(first), "first settings")
            self.assertEqual(store.load_settings(second), "second settings")
            store.close()

    def test_missing_settings_return_none(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store = SongSettingsStore(Path(tmpdir) / ".dmidiplayer")
            self.assertIsNone(store.load_settings(Path(tmpdir) / "unknown.mid"))
            store.close()
