# Operating guide

[Home](../README.md) · [Headlamp evidence](headlamp.md) · [Engine evidence](powertrain.md)

## Start offline

Use a current desktop browser for the reader, Python 3.9+ for the two replay scripts and Node.js 22+ only if running the browser tests. No cloud account, backend, package manager or car is needed for the examples. Run commands from the repository root. Keep original reports outside the checkout.

| I have… | Use | Look for |
| --- | --- | --- |
| A diagnostic report | [Local browser reader](../web/index.html) | Which module owns a fault, its status and any commissioning result |
| A filtered observation | [Light reader](../tools/lights.py) | How much traffic was actually captured, and whether the file is complete |
| A saved powertrain session | [Powertrain reader](../tools/powertrain.py) | Which ECU replied, which monitor ran and how the UDS status differs from the generic result |

### Review a lamp report

1. Download and unpack the [source archive](https://github.com/dev1bms/w246-diagnostics/archive/refs/heads/main.zip). Open `web/index.html` on your computer. GitHub's file viewer shows the source code.
2. Select **Try sample** or import [report.txt](../examples/report.txt). The sample codes are invented. Check the right lamp, left lamp and front SAM separately.
3. For real data, redact a copy first. Preserve module headings, fault status and the result of initial startup. Paste extracted text for PDFs. For files, use TXT, LOG, simple CSV, JSON or project JSONL. The limit is ten files of 3 MB each.
4. Put the module in the first field of a CSV row with its fault. In JSON, keep the module and its fault together in one object. Keep each session in its own file.
5. Compare the candidate excerpts with the original. **Print findings** uses the browser print dialog. **Clear view** clears the displayed results.

Recognition uses English, German and Spanish patterns. A missing section may reflect an unfamiliar layout. A mention of SCN on a quote does not establish completed commissioning. The page processes text locally. Its masking rules cannot guarantee complete anonymization. Check file names and print headers too.

### Replay a light observation

```sh
python3 tools/lights.py examples/lights.jsonl
```

Expected result for the [fixture](../examples/lights.jsonl)

```text
Capture: complete
  POS: 3 filtered frames
  LOW: 3 filtered frames
First payload bytes: 01, 80
Adapter supply: 12.60 to 12.70 V
Dedicated high-beam window: unconfirmed
```

The input is UTF-8 JSON Lines, up to 1 MB. Each line is a separate object. A `phase` labels a batch. `obd_V` is a numeric socket reading. `frames_04B` contains pairs of elapsed seconds and a string with identifier `04B` plus six hex bytes. The summary uses the first payload byte only.

A complete recording needs an explicit final `{"end":"done","partial":false}` marker, voltage data and at least two frames in every batch. `high_window` is separate. A complete capture can still lack a high-beam observation. An incomplete observation exits with a nonzero status.

### Replay a powertrain session

```sh
python3 tools/powertrain.py examples/powertrain.jsonl
```

The [fixture](../examples/powertrain.jsonl) intentionally shows a transmission-only permanent-code reply and a confirmed engine UDS record. The summary should include `0A permanent | no engine reply` and `P200A-21 | status 0x6D`.

A file contains one completed session up to 5 MiB. The following two lines form a minimal example.

```jsonl
{"tx":"1902FF","rx":["7E8 07 59 02 FF 20 0A 21 6D"]}
{"end":"done"}
```

- `tx` is a saved hexadecimal request. `rx` is a list of classical CAN frame strings with the response identifier and ISO-TP length or sequence byte. The program opens no serial port.
- The parser handles `0101`, `03`, `07`, `0A`, `1901FF` and `1902FF` for the observed responder set. Other requests are skipped. It checks matching counts and masks when a count precedes a list.
- A missing engine response, a recorded zero count and a query absent from the log have different meanings. The reader rejects missing or reordered fragments, unfinished sessions and additional rows after the end marker. Never append a completion marker to salvage a partial capture.
- The engine case also documents measurements made by earlier tools. This reader does not decode all of the original live PIDs, freeze frames or Mode 06 tests.

## Optional USB checks

**Read this before connecting.** These features are experimental. The public code was exercised with simulated transports. Earlier local utilities recorded the field observations. Never use a laptop while driving. Park securely, select P where applicable, apply the parking brake, leave the engine off and close other diagnostic applications. Do not keep the ignition on for these examples or repeatedly trigger a failing lamp. Disconnect the adapter afterward to avoid drain.

### Browser adapter check

Use a desktop Chrome or Edge installation that supports Web Serial. Select only your known vLinker FS USB. The FTDI identifier `0403:6015` is shared with other devices. Cancel if uncertain.

The check uses 115200 baud. It expects `ELM327 v2.3` from `ATI` and `vLinker FS R2` from `STDI` before requesting socket voltage with `ATRV`. A response proves communication with the adapter only. The reader makes no ECU queries. If Web Serial is unavailable, the report reader still works.

### One passive observation on macOS

This optional path requires an interactive macOS terminal, the recognized vLinker FS and pySerial 3.5. Skip it unless the adapter and its behavior are known. The default commands above use offline replay only.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install pyserial==3.5
mkdir -p private
.venv/bin/python -m serial.tools.list_ports -v
```

Replace the entire placeholder path below with the exact callout port of your own device. Keep port listings private. Choose a new output file.

```sh
.venv/bin/python tools/lights.py --capture --port /dev/cu.usbserial-REPLACE --output private/sample.jsonl
```

1. Confirm the stationary conditions and type `PARKED` only if they hold. Leave lighting controls unchanged.
2. The script checks local USB metadata, adapter replies and socket voltage. It requires the adapter to acknowledge silent mode and a filter for `04B` before monitoring for about 2.4 seconds. It sends setup commands to the adapter and no diagnostic requests to vehicle modules.
3. The 12.0–13.3 V limits are conservative recording guards. They cannot establish battery health or voltage at the lamp. The program stops on unexpected replies. A quiet bus or a stopped capture is inconclusive.
4. Switch off the lights and ignition, disconnect the adapter and reinitialize it before a different diagnostic session. Some adapter settings can remain changed. Replay the saved file offline if desired.

There is no public active vehicle scanner, actuator routine, clearing function or coding client in this repository. A vehicle-specific local launcher used during the investigation is excluded. See [the decision record](references.md) for what would be needed to go further.
