"""Offline-only checks for the passive observer. No USB library is needed."""

from contextlib import redirect_stdout
import io
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import lights


SAMPLE = "04B 91 02 03 04 05 06"


class Replay:
    """A synthetic stream with split frames and a virtual clock."""

    def __init__(self, **overrides):
        self.writes = []
        self.pending = b""
        self.elapsed = 0.0
        self.responses = {
            "ATI": b"ATI\rELM327 v2.3\r>",
            "STDI": b"vLinker FS R2\r>",
            "ATRV": b"12.5V\r>",
            "ATMA": (SAMPLE + "\r\n").encode() * 3,
            "interrupt": b"\rSTOPPED\r>",
            **overrides,
        }

    def write(self, data):
        if data == b"\x7f":
            command = "interrupt"
        else:
            assert data.endswith(b"\r") and data.count(b"\r") == 1
            command = data[:-1].decode("ascii")
            assert command in lights.COMMANDS
        self.writes.append(command)
        self.pending += self.responses.get(command, b"OK\r>")
        return len(data)

    def read(self, length):
        self.elapsed += 0.01
        n = min(length, 7)
        data, self.pending = self.pending[:n], self.pending[n:]
        return data

    def run(self):
        monitor = lights.Monitor(self)
        self.events = []
        with patch.object(lights, "time") as clock:
            clock.monotonic.side_effect = lambda: self.elapsed
            return monitor.record(lambda **event: self.events.append(event))


class MonitorTests(unittest.TestCase):
    def test_adapter_allowlist_and_order(self):
        replay = Replay()
        self.assertTrue(replay.run())
        self.assertEqual(replay.writes, [
            "ATI", "STDI", "ATRV", "ATE0", "ATL0", "ATS1", "ATH1", "ATM0",
            "ATSP6", "ATCAF0", "ATCSM1", "ATCRA04B", "ATMA", "interrupt",
            "ATRV", "ATCRA", "ATCAF1",
        ])
        self.assertEqual(len(replay.events[1]["frames_04B"]), 3)
        self.assertEqual(replay.events[0], {"phase": "OBS", "obd_V": 12.5})

    def test_nonallowlisted_or_premature_commands_are_blocked(self):
        replay = Replay()
        for request in ("", "UNLISTED", "ATI\r", "ATMA"):
            with self.subTest(request=request), self.assertRaises(lights.Stop):
                lights.Monitor(replay).send(request)
        self.assertEqual(replay.writes, [])

    def test_identity_voltage_and_setup_failures(self):
        for command, data in [
            ("ATI", b"OTHER\r>"), ("STDI", b"?\r>"), ("ATRV", b"11.9V\r>"),
            ("ATRV", b"14.0V\r>"), ("ATRV", b"Bad\r>"), ("ATCSM1", b"?\r>"),
            ("ATCRA04B", b"?\r>"), ("ATCSM1", b"OK\r>extra"), ("ATI", b""),
        ]:
            with self.subTest(command=command, data=data):
                replay = Replay(**{command: data})
                with self.assertRaises(lights.Stop):
                    replay.run()
                self.assertNotIn("ATMA", replay.writes)

    def test_no_retry_after_missing_stop_prompt(self):
        replay = Replay(interrupt=b"STOPPED\r")
        with self.assertRaises(lights.Stop):
            replay.run()
        self.assertEqual(replay.writes[-1], "interrupt")
        self.assertEqual(replay.writes.count("ATMA"), 1)

    def test_stop_confirmation_required(self):
        replay = Replay(interrupt=b"\r>")
        with self.assertRaises(lights.Stop):
            replay.run()
        self.assertEqual(replay.writes[-1], "interrupt")

    def test_adapter_ended_monitoring(self):
        replay = Replay(ATMA=b"ERROR\r>")
        with self.assertRaises(lights.Stop):
            replay.run()
        self.assertEqual(replay.writes[-1], "ATMA")

    def test_bad_filter_or_malformed_stream(self):
        for stream in (b"100 00\r", b"04B 01\r", b"A" * 70, (SAMPLE + "\r").encode() * 21):
            with self.subTest(stream=stream[:15]):
                replay = Replay(ATMA=stream)
                with self.assertRaises(lights.Stop):
                    replay.run()
                self.assertEqual(replay.writes.count("interrupt"), 1)

    def test_no_frames_is_inconclusive(self):
        self.assertFalse(Replay(ATMA=b"").run())

    def test_usb_identity_requires_one_matching_device(self):
        port = "/dev/cu.usbserial-SYNTHETIC"
        device = SimpleNamespace(device=port, vid=0x0403, pid=0x6015, product="vLinker FS")
        lights.check_port(port, [device])
        for bad in ([], [device, device], [SimpleNamespace(device=port, vid=0, pid=0)]):
            with self.assertRaises(lights.Stop):
                lights.check_port(port, bad)
        device.product = "Unrelated FTDI serial adapter"
        with self.assertRaises(lights.Stop):
            lights.check_port(port, [device])


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"phase": "LOW", "obd_V": 12.5},
            {"phase": "LOW", "frames_04B": [[0.1, SAMPLE], [0.6, SAMPLE]]},
            {"phase": "LOW", "obd_V": 12.4},
            {"end": "done", "partial": False, "high_window": False},
        ]

    def parse(self):
        return lights.parse_log(map(json.dumps, self.rows))

    def test_roundtrip(self):
        self.assertEqual(self.parse(), {
            "complete": True, "batches": [("LOW", 2)], "first_bytes": ["91"],
            "volts": (12.4, 12.5), "high_window": False,
        })

    def test_metadata_does_not_override_observations(self):
        self.rows[1]["frames_04B"].clear()
        self.rows.insert(-1, {"count": 999, "first_bytes": ["00"]})
        self.assertFalse(self.parse()["complete"])
        self.assertFalse(self.parse()["first_bytes"])

    def test_missing_or_interrupted_end_marker(self):
        self.rows.pop()
        self.assertFalse(self.parse()["complete"])
        self.rows.append({"end": "stopped", "partial": True})
        self.assertFalse(self.parse()["complete"])

    def test_invalid_records(self):
        for bad in ({"obd_V": True}, {"obd_V": float("nan")}, {"frames_04B": [[1, "ignored"]]},
                    {"frames_04B": [[-1, SAMPLE]]}, {"frames_04B": [None]}, []):
            with self.subTest(row=bad), self.assertRaises(lights.Stop):
                lights.parse_log([json.dumps(bad)])

    def test_mixed_sessions_rejected(self):
        self.rows.extend(self.rows.copy())
        with self.assertRaises(lights.Stop):
            self.parse()

    def test_no_free_text_echoed(self):
        self.rows[1]["phase"] = "private content"
        out = io.StringIO()
        with redirect_stdout(out):
            lights.display(self.parse())
        self.assertNotIn("private content", out.getvalue())

    def test_default_does_not_open_hardware(self):
        with patch.object(lights, "capture") as capture, redirect_stdout(io.StringIO()):
            self.assertEqual(lights.main([]), 0)
            capture.assert_not_called()


if __name__ == "__main__":
    unittest.main()
