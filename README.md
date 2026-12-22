# W246 Diagnostics

[![Offline tests](https://github.com/dev1bms/w246-diagnostics/actions/workflows/checks.yml/badge.svg)](https://github.com/dev1bms/w246-diagnostics/actions/workflows/checks.yml) [![License](https://img.shields.io/badge/license-MIT-117967)](LICENSE)

A small, read-only toolkit and field notebook for a **2018 Mercedes-Benz B 200 d**. It started with two questions. Why did the right high beam and white running light flash and go dark? Why did the intake flap code persist after the check-engine light went out?

[Try the tools](#try-it-without-a-car) · [Headlamp case](docs/headlamp.md) · [Engine case](docs/powertrain.md) · [Evidence and sources](docs/references.md) · [Contribute](CONTRIBUTING.md)

![A selected CAN payload appeared 12 times before wiring work and 10 times after the right low beam recovered. The packet alone cannot verify light output.](docs/assets/observations.svg)

## What we learned

| Question | Strongest evidence | Remaining uncertainty |
| --- | --- | --- |
| Did the right lamp recover? | The low beam and turn signal worked after wiring repairs. The high beam and white strip flashed three or four times, then stopped. | The right controller's fault memory and commissioning state are still unknown. |
| Did the glow plug fault return? | `P0672-13` was absent from three post-replacement engine readings. | A short stationary check cannot establish cold-start reliability. |
| Did the intake flap fault return? | All three readings contained `P200A-21` with UDS status `0x6D`, including at idle. | The monitor had yet to complete in that cycle. The time of the last failure is unknown. |
| Was the vehicle ready for inspection? | The engine reported MIL off, zero generic DTCs and five incomplete diesel monitors. | Inspection outcome, exhaust opacity and roadworthiness remain unknown. |

**The headlamp fault is open.** No tool here codes, flashes, actuates or clears a vehicle module. None has established a diagnostic connection to the right headlamp.

## Try it without a car

**Browser** · [Download the project](https://github.com/dev1bms/w246-diagnostics/archive/refs/heads/main.zip), extract it, open [web/index.html](web/index.html) locally and click **Try sample**. Check how the reader separates the right lamp, left lamp and front SAM. No installation, account or USB connection is needed.

**Terminal** · Python 3.9 or newer, standard library only for replay.

```sh
git clone https://github.com/dev1bms/w246-diagnostics.git
cd w246-diagnostics
python3 tools/lights.py examples/lights.jsonl
python3 tools/powertrain.py examples/powertrain.jsonl
```

The lights reader finds three samples in each of two stages. The powertrain reader shows why we checked both diagnostic layers.

```text
0101 readiness | MIL off | DTC count 0
03 stored | 0 codes returned
07 pending | 0 codes returned
0A permanent | no engine reply
```

The same synthetic session also contains a manufacturer record.

```text
P200A-21 | status 0x6D | last test failed, pending, confirmed, failed since clear, incomplete this cycle
```

The examples are hand-built. They preserve the relevant byte patterns without publishing an owner's logs.

## Choose a tool

| Tool | Works offline | Optional USB access |
| --- | --- | --- |
| [Headlamp report reader](web/index.html) | Extracts candidate fault and commissioning lines from saved reports. Also reviews project logs. | Checks the vLinker FS identity and its supply voltage through Web Serial. |
| [Light observations](tools/lights.py) | Summarizes `04B` frames, voltage and capture completeness. | On macOS, requests a short silent observation of one filtered identifier. |
| [Powertrain reader](tools/powertrain.py) | Decodes selected EOBD and UDS responses, including multi-frame data. | None. It processes existing logs only. |

Read the [operating guide](docs/usage.md) before connecting anything. The published code was tested with fixtures and simulated transports. Earlier local versions recorded the vehicle observations. **Keep the vehicle parked. Never operate a diagnostic tool while driving.**

## Help resolve the case

The most useful next contribution is a **redacted, equipment-matched report** that identifies the two headlamp controllers and front SAM, distinguishes current from stored faults, and records the result of initial startup. An annotated counterexample is equally welcome. See the [evidence checklist](docs/headlamp.md#what-would-resolve-the-case) and [contribution guide](CONTRIBUTING.md) before opening an issue.

[MIT license](LICENSE) · Independent project. Mercedes-Benz, XENTRY, Vgate and XTOOL are names of their respective owners. No affiliation or endorsement is implied.
