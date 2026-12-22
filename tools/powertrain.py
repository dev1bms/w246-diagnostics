"""Read the powertrain subset of a saved W246 JSONL capture, offline.

Each exchange has a hex request in 'tx' and an 'rx' list of classical CAN
frames, including the 11-bit response ID and ISO-TP length/sequence byte.
A final {"end":"done"} marks a completed capture, not a successful inspection.
"""

import argparse
import json
import re
from pathlib import Path

ENGINE = "7E8"  # Specific to the observed vehicle.
RESPONDERS = {ENGINE, "7E9", "7EB", "7ED"}
MODES = {"03": "stored", "07": "pending", "0A": "permanent"}
REQUESTS = {"0101", "1901FF", "1902FF", *MODES}
FRAME = re.compile(r"[0-9A-F]{3}(?: [0-9A-F]{2}){2,8}")
MAX_BYTES = 5 * 1024 * 1024
STATUS = (
    "last test failed", "failed this cycle", "pending", "confirmed",
    "incomplete since clear", "failed since clear", "incomplete this cycle",
    "warning requested",
)
# These two renderings were identified in this vehicle's diagnostic history.
# Preserve raw UDS identifiers for every other code or responder.
KNOWN = {b"\x20\x0a\x21": "P200A-21", b"\x06\x72\x13": "P0672-13"}


class CaptureError(ValueError):
    """A fixed, safe diagnostic message with no input data."""


def require(ok, message):
    if not ok:
        raise CaptureError(message)


def reassemble(lines):
    """Return complete messages in one exchange, keeping each source separate."""
    require(isinstance(lines, list) and lines, "missing response frames")
    pending, messages = {}, []
    for line in lines:
        require(isinstance(line, str), "invalid frame")
        line = " ".join(line.upper().split())
        require(FRAME.fullmatch(line), "invalid or missing classical CAN frame")
        source, rest = line.split(" ", 1)
        require(source in RESPONDERS, "unsupported response ID")
        data = bytes.fromhex(rest)
        first = data[0]
        if 1 <= first <= 7:
            require(source not in pending and len(data) > first, "bad single frame")
            messages.append((source, data[1:first + 1]))
        elif first >> 4 == 1:
            size = ((first & 15) << 8) | data[1]
            require(source not in pending and len(data) == 8 and size > 7,
                    "bad first frame")
            pending[source] = (size, bytearray(data[2:]), 1)
        elif first >> 4 == 2:
            require(source in pending, "orphan consecutive frame")
            size, buf, sequence = pending[source]
            require(first & 15 == sequence, "missing or reordered frame")
            buf.extend(data[1:])
            if len(buf) >= size:
                messages.append((source, bytes(buf[:size])))
                del pending[source]
            else:
                require(len(data) == 8, "truncated consecutive frame")
                pending[source] = (size, buf, (sequence + 1) % 16)
        else:
            raise CaptureError("unsupported transport frame")
    require(not pending, "incomplete multiframe response")
    return messages


def positives(tx, lines):
    """Match the request service, skip interim 0x78 responses, reject timeouts."""
    request = bytes.fromhex(tx)
    prefix = bytes([request[0] + 0x40]) + request[1:2]
    waiting, replies = set(), {}
    for source, data in reassemble(lines):
        require(source not in replies, "duplicate final response")
        if data == bytes([0x7F, request[0], 0x78]):
            waiting.add(source)
            continue
        require(data.startswith(prefix), "negative or mismatched response")
        waiting.discard(source)
        replies[source] = data[len(prefix):]
    require(not waiting, "no final response after response pending")
    return replies


def readiness(data):
    """Decode SAE J1979 mode 01 PID 01, with diesel monitor names only."""
    require(len(data) == 4, "bad PID 01 length")
    a, b, supported, unfinished = data
    text = f"MIL {'on' if a & 128 else 'off'} | DTC count {a & 127}"
    if not b & 8:
        return text + " | diesel monitor mapping unavailable"
    # EPA Diesel OBD Readiness, Table 2. C2/C4 are reserved in this mapping.
    names = ("NMHC", "NOx/SCR", None, "boost", None, "exhaust gas sensor", "DPF", "EGR")
    monitors = {}
    for bit, name in enumerate(("misfire", "fuel system", "components")):
        if b & (1 << bit):
            monitors[name] = bool(b & (16 << bit))
    for bit, name in enumerate(names):
        if name and supported & (1 << bit):
            monitors[name] = bool(unfinished & (1 << bit))
    for flag, label in ((False, "complete"), (True, "incomplete")):
        values = [name for name, state in monitors.items() if state == flag]
        text += f"\n  {label} | " + (", ".join(values) or "none reported")
    return text


def eobd_codes(data):
    require(data and len(data) == 1 + data[0] * 2, "invalid EOBD code count")
    codes = []
    for i in range(1, len(data), 2):
        a, b = data[i:i + 2]
        codes.append(f"{'PCBU'[a >> 6]}{a & 63:02X}{b:02X}")
    return ", ".join(codes) or "0 codes returned"


def uds(source, data, expected=None):
    """Decode a 59 02 body using the responder's status availability mask."""
    require(data and len(data) % 4 == 1, "invalid UDS record length")
    mask, count = data[0], len(data) // 4
    if expected is not None:
        require(expected == (mask, count), "UDS mask or count changed between replies")
    noun = "record" if count == 1 else "records"
    out = [f"{source} UDS | {count} {noun} | available 0x{mask:02X}"]
    for i in range(1, len(data), 4):
        code, raw = data[i:i + 3], data[i + 3]
        name = KNOWN.get(code) if source == ENGINE else None
        key = name or f"0x{code.hex().upper()}"
        flags = [label for bit, label in enumerate(STATUS) if raw & mask & (1 << bit)]
        out.append(f"  {key} | status 0x{raw:02X} | " +
                   (", ".join(flags) or "no supported flags set"))
    return "\n".join(out)


def summarize(rows):
    """Use one session only. Retain changes across repeated samples."""
    observations = {tx: [] for tx in ("0101", *MODES)}
    counts, records = {}, []
    ended = False
    for row in rows:
        require(isinstance(row, dict) and not ended, "invalid row or multiple sessions")
        if "end" in row:
            require("tx" not in row and row["end"] == "done" and not row.get("partial"),
                    "capture was interrupted or partial")
            ended = True
            continue
        tx = row.get("tx")
        if not isinstance(tx, str) or tx.upper() not in REQUESTS:
            continue
        tx = tx.upper()
        require(row.get("prompt", True) is True, "incomplete exchange")
        replies = positives(tx, row.get("rx"))
        if tx in observations:
            decode = readiness if tx == "0101" else eobd_codes
            decoded = {source: decode(data) for source, data in replies.items()}
            value = decoded.get(ENGINE, "no engine reply")
            if not observations[tx] or observations[tx][-1] != value:
                observations[tx].append(value)
        elif tx == "1901FF":
            for source, data in replies.items():
                require(len(data) == 4, "invalid UDS count response")
                counts[source] = (data[0], int.from_bytes(data[2:], "big"))
        else:
            for source, data in replies.items():
                records.append(uds(source, data, counts.pop(source, None)))
    require(ended, "missing completion marker")
    require(records or counts or any(observations.values()), "no supported diagnostic replies")
    result = ["Engine EOBD (7E8)"]
    for tx, values in observations.items():
        name = MODES.get(tx, "readiness")
        result.append(f"{tx} {name} | " + (" -> ".join(values) or "not recorded"))
    result.extend(["", "Manufacturer fault memory (UDS)"])
    result.extend(records or ["No DTC list recorded."])
    for source in sorted(counts):
        result.append(f"{source} count only | DTC list missing")
    result.append("\nThis capture cannot establish roadworthiness or headlamp status.")
    return "\n".join(result)


def read_capture(path):
    require(path.is_file(), "expected a regular file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    require(len(data) <= MAX_BYTES, "capture exceeds 5 MiB")
    try:
        return summarize(json.loads(line) for line in data.decode("utf-8-sig").splitlines()
                         if line.strip())
    except CaptureError:
        raise
    except (ValueError, RecursionError) as exc:
        raise CaptureError("invalid UTF-8 JSONL") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="one completed JSONL capture")
    try:
        summary = read_capture(parser.parse_args().capture)
    except OSError:
        parser.error("could not read capture")
    except CaptureError as exc:
        parser.error(str(exc))
    print(summary)


if __name__ == "__main__":
    main()
