from __future__ import annotations

import os
import unittest
from unittest import mock

from drumstick_py.rt import AlsaSequencerOutput, MidiConnection, MidiEvent, MidiOutputError


class AlsaSubscriptionsTest(unittest.TestCase):
    def test_disconnect_all_uses_active_connections(self) -> None:
        """disconnect_all() should consult connected_connections() first.

        ALSA subscriptions can be created outside this process. Even without
        ALSA available, we can verify disconnect_all delegates to
        connected_connections() rather than internal bookkeeping.
        """

        output = AlsaSequencerOutput.__new__(AlsaSequencerOutput)
        c1 = MidiConnection(driver="alsa", name="128:0 Test: Port", client=128, port=0)
        c2 = MidiConnection(driver="alsa", name="129:1 Other: Port", client=129, port=1)
        disconnected: list[MidiConnection] = []

        with mock.patch.object(output, "connected_connections", return_value=[c1, c2]):
            with mock.patch.object(output, "disconnect_from", side_effect=lambda conn: disconnected.append(conn)):
                output.disconnect_all()

        self.assertEqual(disconnected, [c1, c2])

    def test_reset_for_new_song_sends_gm_reset_only_to_qsynth(self) -> None:
        class OutputStub:
            def __init__(self, connections):
                self._connections = connections
                self.events = []

            def connected_connections(self):
                return self._connections

            def send_event(self, event):
                self.events.append(event)

        fluid = OutputStub(
            [MidiConnection(driver="alsa", name="128:0 FLUID Synth (1): Synth input port")]
        )
        AlsaSequencerOutput.reset_for_new_song(fluid)
        self.assertEqual(len(fluid.events), 1)
        event = fluid.events[0]
        self.assertEqual(event.kind, "sysex")
        self.assertEqual(event.data, bytes.fromhex("f07e7f0901f7"))

        hardware = OutputStub(
            [MidiConnection(driver="alsa", name="129:0 Hardware Synth: MIDI")]
        )
        AlsaSequencerOutput.reset_for_new_song(hardware)
        self.assertEqual(hardware.events, [])

    def test_connected_connections_queries_kernel_state(self) -> None:
        if not os.path.exists("/dev/snd/seq"):
            self.skipTest("ALSA sequencer device (/dev/snd/seq) not available")

        try:
            output = AlsaSequencerOutput("dmidiplayer test")
        except MidiOutputError as exc:
            self.skipTest(str(exc))

        try:
            connections = output.connected_connections()
        finally:
            output.close()

        self.assertIsInstance(connections, list)
