#!/usr/bin/env python3
"""Summarize a W246 lights log offline or take one short, filtered observation.

Capture sends only adapter commands. It cannot identify a headlamp ECU, read its
faults or determine whether the light works. The adapter voltage is measured at
the diagnostic connector. Phase names are labels supplied by the recording tool.
"""

import argparse
import json
import os
from pathlib import Path
import re
import sys
import time

FRAME = re.compile(r"04B(?: [0-9A-F]{2}){6}")
SETUP = ("ATE0", "ATL0", "ATS1", "ATH1", "ATM0", "ATSP6", "ATCAF0", "ATCSM1", "ATCRA04B")
COMMANDS = frozenset((*SETUP, "ATI", "STDI", "ATRV", "ATMA", "ATCRA", "ATCAF1"))
PHASES = {"POS", "LOW", "LOW_2", "HIGH_WINDOW", "OBS"}
NOTICE = "04B cannot establish lamp output, fault status or coding. OBD voltage is local to the adapter."


class Stop(Exception):
    """Stop without retrying when the connection or data are uncertain."""


def parse_log(stream):
    """Parse only recognized observations. Never print arbitrary log text."""
    voltages, samples, labels = [], [], []
    final = None
    size = 0
    for line in stream:
        size += len(line)
        if size > 1_000_000:
            raise Stop("Log exceeds the size limit.")
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or final is not None:
            raise Stop("Unexpected record or data after the end marker.")
        if "end" in row:
            final = row
        if "obd_V" in row:
            value = row["obd_V"]
            if type(value) not in (int, float) or not 0 <= value <= 30:
                raise Stop("Invalid voltage.")
            voltages.append(value)
        if "frames_04B" not in row:
            continue
        phase = row.get("phase")
        batch = row["frames_04B"]
        if not isinstance(batch, list) or len(batch) > 20:
            raise Stop("Unexpected frame batch.")
        label = phase if isinstance(phase, str) and phase in PHASES else "unlabelled"
        labels.append((label, len(batch)))
        for item in batch:
            if not isinstance(item, list) or len(item) != 2:
                raise Stop("Invalid sample.")
            elapsed, frame = item
            if (type(elapsed) not in (int, float) or not 0 <= elapsed <= 60
                    or not isinstance(frame, str) or not FRAME.fullmatch(frame)):
                raise Stop("Unexpected sample format or identifier.")
            samples.append(frame.split()[1])
    if not labels and not voltages:
        raise Stop("No recognized 04B observations or voltage readings.")
    complete = bool(final and final.get("end") == "done" and final.get("partial") is False
                    and labels and voltages and all(count >= 2 for _, count in labels))
    return {
        "complete": complete,
        "batches": labels,
        "first_bytes": sorted(set(samples)),
        "volts": (min(voltages), max(voltages)) if voltages else None,
        "high_window": bool(final and final.get("high_window") is True),
    }


def display(data):
    print("Capture:", "complete" if data["complete"] else "incomplete or insufficient")
    for phase, count in data["batches"]:
        print(f"  {phase}: {count} filtered frames")
    print("First payload bytes:", ", ".join(data["first_bytes"]) or "none")
    if data["volts"]:
        low, high = data["volts"]
        print(f"Adapter supply: {low:.2f} to {high:.2f} V")
    print("Dedicated high-beam window:", "recorded" if data["high_window"] else "unconfirmed")
    print(NOTICE)


def check_port(port, devices):
    if not re.fullmatch(r"/dev/cu\.usbserial-[A-Za-z0-9]+", port):
        raise Stop("Select the known USB serial callout device.")
    matches = [d for d in devices if d.device == port]
    if len(matches) != 1:
        raise Stop("Requested port missing or ambiguous.")
    d = matches[0]
    if (d.vid, d.pid) != (0x0403, 0x6015) or (d.product or "").strip().upper() != "VLINKER FS":
        raise Stop("USB identity does not match the supported vLinker FS.")


class Monitor:
    def __init__(self, link):
        self.link = link
        self.idle = True
        self.ready = False
        self.changed = False

    def send(self, command):
        if not self.idle or command not in COMMANDS or (command == "ATMA" and not self.ready):
            raise Stop("Adapter command blocked.")
        time.sleep(0.045)
        self.idle = False
        data = (command + "\r").encode("ascii")
        if self.link.write(data) != len(data):
            raise Stop("Incomplete USB write.")

    def receive(self, deadline):
        pending = bytearray()
        while time.monotonic() < deadline:
            chunk = self.link.read(128)
            pending.extend(chunk)
            if len(pending) > 1024:
                raise Stop("Oversized USB response.")
            if b">" in pending:
                body, extra = pending.split(b">", 1)
                if extra.strip():
                    raise Stop("Extra USB data after prompt.")
                self.idle = True
                return [s.strip().upper() for s in body.decode("ascii").splitlines() if s.strip()]
        raise Stop("No USB prompt. End this session.")

    def ask(self, command, expected="OK"):
        if command == "ATMA":
            raise Stop("Monitoring requires an explicit deadline.")
        self.send(command)
        reply = self.receive(time.monotonic() + 1.5)
        if reply[:1] == [command]:
            reply.pop(0)
        if len(reply) != 1 or (expected is not None and reply[0] != expected):
            raise Stop(f"Unexpected reply to {command}.")
        return reply[0]

    def voltage(self):
        value = self.ask("ATRV", None)
        if not re.fullmatch(r"\d{1,2}\.\d ?V", value):
            raise Stop("Unrecognized adapter voltage.")
        volts = float(value[:-1])
        # Conservative recording limits, not battery health thresholds.
        if not 12.0 <= volts <= 13.3:
            raise Stop("Supply outside the recording range. Stop here.")
        return volts

    def listen(self):
        self.send("ATMA")
        self.ready = False
        start = time.monotonic()
        frames = []
        pending = b""
        monitoring = True
        try:
            while time.monotonic() - start < 2.4:
                data = self.link.read(128)
                if b">" in data:
                    # An unexpected prompt means we can no longer assume monitoring.
                    monitoring = False
                    raise Stop("Unexpected end of monitoring.")
                pending += data.replace(b"\n", b"\r")
                while b"\r" in pending:
                    raw, pending = pending.split(b"\r", 1)
                    frame = " ".join(raw.decode("ascii").upper().split())
                    if not frame:
                        continue
                    if not FRAME.fullmatch(frame) or len(frames) >= 20:
                        raise Stop("Unexpected traffic or frame format.")
                    frames.append([round(time.monotonic() - start, 3), frame])
                if len(pending) > 64:
                    raise Stop("Oversized frame.")
        finally:
            if monitoring:
                self.interrupt(pending)
        return frames

    def interrupt(self, pending):
        # One local interrupt byte. A bare carriage return could repeat a command.
        if self.link.write(b"\x7f") != 1:
            raise Stop("Failed to interrupt monitoring.")
        tail = self.receive(time.monotonic() + 1.25)
        self.idle = False
        if not tail or tail[-1] != "STOPPED":
            raise Stop("Missing STOPPED acknowledgment.")
        # A frame cut off at the deadline is excluded from the sample.
        if len(tail) > 1:
            tail[0] = pending.decode("ascii") + tail[0]
            if not all(FRAME.fullmatch(" ".join(s.split())) for s in tail[:-1]):
                raise Stop("Unexpected end of stream.")
        self.idle = True

    def record(self, save):
        self.ask("ATI", "ELM327 V2.3")
        self.ask("STDI", "VLINKER FS R2")
        save(phase="OBS", obd_V=self.voltage())
        try:
            for command in SETUP:
                self.ask(command)
                if command == "ATCAF0":
                    self.changed = True
            self.ready = True
            frames = self.listen()
            save(phase="OBS", frames_04B=frames)
            save(phase="OBS", obd_V=self.voltage())
        finally:
            if self.idle and self.changed:
                self.ask("ATCRA")
                self.ask("ATCAF1")
        return len(frames) >= 2


def capture(port, output):
    if sys.platform != "darwin" or not sys.stdin.isatty():
        raise Stop("Capture requires an interactive macOS terminal.")
    if output.suffix.lower() != ".jsonl":
        raise Stop("Choose a new .jsonl file in a private folder.")
    try:
        import serial
        from serial.tools.list_ports import comports
    except ImportError:
        raise Stop("Capture requires pyserial 3.5.") from None
    check_port(port, comports())
    print("One short observation only. Park safely, apply the parking brake and keep the engine off.")
    print("Keep the controls unchanged. Do not reproduce flicker. Close all other diagnostic tools.")
    print("This changes adapter settings. Disconnect after use and reinitialize before other diagnostics.")
    if input("Type PARKED to confirm and start: ").strip() != "PARKED":
        raise Stop("Cancelled.")
    check_port(port, comports())
    fd = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        def save(**fields):
            print(json.dumps(fields), file=out, flush=True)

        save(scope="passive_04B_and_adapter_supply_only")
        try:
            with serial.Serial(port, baudrate=115200, timeout=0.05, write_timeout=0.4,
                               exclusive=True) as link:
                if link.in_waiting:
                    raise Stop("The port is already receiving data.")
                complete = Monitor(link).record(save)
        except (Exception, KeyboardInterrupt):
            save(end="stopped", partial=True, high_window=False)
            raise
        finally:
            print("Switch off the lights and ignition. Disconnect the adapter.")
        save(end="done", partial=not complete, high_window=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("log", nargs="?", type=Path, help="summarize one local JSONL file offline")
    parser.add_argument("--capture", action="store_true", help="take one passive sample on macOS")
    parser.add_argument("--port", help="exact USB serial callout path for the vLinker FS")
    parser.add_argument("--output", type=Path, help="new private JSONL file, never overwritten")
    args = parser.parse_args(argv)
    if args.capture:
        if not args.port or not args.output or args.log:
            parser.error("Capture needs --port and --output without an input file.")
    elif args.port or args.output:
        parser.error("Port and output apply to --capture only.")
    elif not args.log:
        parser.print_help()
        return 0
    try:
        if args.capture:
            capture(args.port, args.output)
        path = args.output if args.capture else args.log
        if not path.is_file() or path.stat().st_size > 1_000_000:
            raise Stop("Select a regular log file up to 1 MB.")
        with path.open(encoding="utf-8-sig") as src:
            result = parse_log(src)
        display(result)
        return 0 if result["complete"] else 1
    except Stop as exc:
        print(f"Stopped. {exc}", file=sys.stderr)
    except (OSError, EOFError, ValueError, RecursionError, KeyboardInterrupt):
        print("Stopped. Check the connection, permissions or log format.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
