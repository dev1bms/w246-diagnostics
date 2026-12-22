"""Synthetic exchanges only. Run from the repository root with unittest."""
import unittest
from pathlib import Path

from tools import powertrain as pt


def capture(*exchanges):
    return pt.summarize([*exchanges, {"end": "done"}])


class PowertrainTests(unittest.TestCase):
    def test_example_separates_emissions_and_uds(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "powertrain.jsonl"
        report = pt.read_capture(path)
        self.assertIn("MIL off | DTC count 0", report)
        self.assertIn("  complete | components, EGR", report)
        self.assertIn("incomplete | NMHC, NOx/SCR, boost, exhaust gas sensor, DPF", report)
        self.assertIn("0A permanent | no engine reply", report)
        self.assertIn("P200A-21 | status 0x6D | last test failed, pending, confirmed", report)
        self.assertIn("failed since clear, incomplete this cycle", report)
        self.assertNotIn("failed this cycle", report)
        self.assertNotIn("warning requested", report)
        self.assertNotIn("P0672-13", report)

    def test_non_diesel_and_mil_count(self):
        result = pt.readiness(bytes.fromhex("82 04 FF 00"))
        self.assertIn("MIL on | DTC count 2", result)
        self.assertIn("diesel monitor mapping unavailable", result)
        self.assertNotIn("DPF", result)

    def test_unsupported_monitors_are_not_ready(self):
        result = pt.readiness(bytes.fromhex("00 08 00 FF"))
        self.assertNotIn("components", result)
        self.assertNotIn("boost", result)

    def test_uds_codes_and_padding(self):
        result = capture({"tx": "1902FF", "rx": [
            "7E8 03 7F 19 78",
            "7E8 10 0B 59 02 FF 20 0A 21",
            "7E8 21 68 06 72 13 E8 AA AA",
        ]})
        self.assertIn("P200A-21 | status 0x68 | confirmed, failed since clear", result)
        self.assertIn("P0672-13 | status 0xE8", result)
        self.assertIn("warning requested", result)
        self.assertNotIn("last test failed", result)
        self.assertNotIn("pending", result.split("Manufacturer fault memory")[1])

    def test_status_mask_and_alias_scope(self):
        result = pt.uds("7E9", bytes.fromhex("7F 20 0A 21 C0"))
        self.assertIn("0x200A21", result)
        self.assertNotIn("warning requested", result)
        self.assertIn("incomplete this cycle", result)

    def test_interleaved_sources(self):
        messages = pt.positives("1902FF", [
            "7E8 10 0B 59 02 FF 20 0A 21",
            "7E9 03 59 02 7F",
            "7E8 21 68 06 72 13 E8",
        ])
        self.assertEqual(messages["7E9"], b"\x7F")
        self.assertEqual(len(messages["7E8"]), 9)

    def test_malformed_frames(self):
        first = "7E8 10 0B 59 02 FF 20 0A 21"
        for frames in (
            [], None, [None], ["NO DATA"], ["7E8 02 59"],
            ["7E8 00 01 02"], ["7E8 21 00"], [first], [first, first],
            ["7E8 10 03 59 02 FF 00 00 00"],
            [first, "7E8 22 68 06 72 13 E8"],
            [first, "7E8 21 68 06", "7E8 22 72 13 E8"],
            ["7E8 03 7F 19 78"], ["7E8 03 7F 19 11"],
            ["7E8 03 59 01 FF"], ["7E8 03 59 02 FF"] * 2,
        ):
            with self.subTest(frames=frames), self.assertRaises(pt.CaptureError):
                pt.positives("1902FF", frames)

    def test_uds_count_or_mask_mismatch(self):
        for expected in [(0xFF, 2), (0x01, 1)]:
            with self.subTest(expected=expected), self.assertRaises(pt.CaptureError):
                pt.uds("7E8", bytes.fromhex("FF 06 72 13 E8"), expected)

    def test_malformed_dtc_list(self):
        with self.assertRaises(pt.CaptureError):
            pt.eobd_codes(bytes.fromhex("02 06 72"))
        with self.assertRaises(pt.CaptureError):
            pt.uds("7E8", bytes.fromhex("FF 06 72 13"))

    def test_eobd_count_and_families(self):
        data = bytes.fromhex("04 06 72 41 23 81 23 C1 23")
        self.assertEqual(pt.eobd_codes(data), "P0672, C0123, B0123, U0123")

    def test_missing_and_empty_are_separate(self):
        result = capture({"tx": "03", "rx": ["7E9 02 43 00"]},
                         {"tx": "03", "rx": ["7E8 02 43 00"]})
        self.assertIn("no engine reply -> 0 codes returned", result)
        self.assertIn("07 pending | not recorded", result)
        self.assertIn("No DTC list recorded", result)

    def test_interrupted_and_unrelated_sessions(self):
        row = {"tx": "07", "rx": ["7E8 02 47 00"]}
        done = {"end": "done"}
        for rows in ([row], [row, {"end": "incomplete"}], [row, done, row, done],
                     [dict(row, prompt=False), done], [{"tx": "UNRELATED"}, done]):
            with self.subTest(rows=rows), self.assertRaises(pt.CaptureError):
                pt.summarize(rows)

    def test_sensitive_inputs_are_not_repeated(self):
        with self.assertRaises(pt.CaptureError) as err:
            capture({"tx": "03", "rx": ["private text"]})
        self.assertNotIn("private", str(err.exception))
        result = capture({"private": "unrelated text", "tx": "03", "rx": ["7E8 02 43 00"]})
        self.assertNotIn("unrelated", result)


if __name__ == "__main__":
    unittest.main()
