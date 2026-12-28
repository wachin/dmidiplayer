from __future__ import annotations

import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path

from drumstick_py.utils import dumprmi, dumpsmf, dumpwrk, sysinfo
from tests.test_smf_parser import rmid_data, smf_data, varlen


def minimal_smf() -> bytes:
    track = b"".join(
        [
            varlen(0), b"\xff\x03\x05Hello",
            varlen(0), b"\x90\x3c\x64",
            varlen(480), b"\x80\x3c\x00",
            varlen(0), b"\xff\x2f\x00",
        ]
    )
    return smf_data(0, 480, [track])


class DrumstickCliUtilityTest(unittest.TestCase):
    def test_dumpsmf_prints_header_and_events(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "sample.mid"
            path.write_bytes(minimal_smf())
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(dumpsmf.main([str(path)]), 0)
            text = output.getvalue()
            self.assertIn("SMF Header", text)
            self.assertIn("Note On", text)
            self.assertIn("Note Off", text)

    def test_dumpwrk_accepts_standard_midi_and_verbose(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "sample.mid"
            path.write_bytes(minimal_smf())
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(dumpwrk.main(["--verbose", str(path)]), 0)
            self.assertIn("SMF Header", output.getvalue())

    def test_dumprmi_prints_embedded_midi(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "sample.rmi"
            path.write_bytes(rmid_data(minimal_smf()))
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(dumprmi.main([str(path)]), 0)
            self.assertIn("SMF Header", output.getvalue())

    def test_dumprmi_extract_writes_midi(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            old = Path.cwd()
            path = Path(tmpdir) / "sample.rmi"
            path.write_bytes(rmid_data(minimal_smf()))
            try:
                import os

                os.chdir(tmpdir)
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(dumprmi.main(["--extract", str(path)]), 0)
                self.assertTrue((Path(tmpdir) / "sample.mid").exists())
            finally:
                os.chdir(old)

    def test_utility_launchers_are_present(self) -> None:
        root = Path(__file__).resolve().parents[1] / "drumstick"
        for name in (
            "dumpsmf", "dumpwrk", "dumprmi", "dumpmid", "playsmf",
            "metronome", "sysinfo", "drumgrid", "guiplayer", "vpiano",
        ):
            launcher = root / f"drumstick-{name}-py"
            self.assertTrue(launcher.is_file(), launcher)
            self.assertTrue(launcher.stat().st_mode & 0o111, launcher)

    def test_root_launchers_and_utility_dispatcher(self) -> None:
        root = Path(__file__).resolve().parents[1]
        names = ["dmidiplayer_py.sh", "drumstick_py.sh"]
        names.extend(
            f"drumstick-{name}.sh"
            for name in (
                "dumpsmf", "dumpwrk", "dumprmi", "dumpmid", "playsmf",
                "metronome", "sysinfo", "drumgrid", "guiplayer", "vpiano",
            )
        )
        for name in names:
            launcher = root / name
            self.assertTrue(launcher.is_file(), launcher)
            self.assertTrue(launcher.stat().st_mode & 0o111, launcher)
        result = subprocess.run(
            [str(root / "drumstick_py.sh"), "--list"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("vpiano", result.stdout.splitlines())
        result = subprocess.run(
            [str(root / "dmidiplayer_py.sh"), "--help"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("dmidiplayer PyQt6 port", result.stdout)

    def test_sysinfo_prints_driver_summary(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(sysinfo.main([]), 0)
        text = output.getvalue()
        self.assertIn("Output drivers", text)
        self.assertIn("Input drivers", text)


if __name__ == "__main__":
    unittest.main()
