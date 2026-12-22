# Case 01 · The right high beam and white strip

[Project home](../README.md) · [Engine case](powertrain.md) · [Sources](references.md)

**Open question** — Why do two functions start briefly and then stop while the low beam stays on?

The vehicle is a European 2018 B 200 d, model 246.208. Left and right are always from the driver's seat. Observations below apply to this car. The light option, exact controller variant and initial startup record still need independent confirmation.

## Repair history

1. The original right headlamp lens broke and water entered the assembly. The owner reported that a battery drain stopped when the lamp was disconnected. No current measurement is available.
2. The housing and controller were replaced separately. The right lamp was initially dark.
3. A specialist reported modifications to the wiring. Wiring work restored the low beam and amber indicator. The white strip still failed to stay on.
4. Closer observation distinguished a brief start followed by shutdown from a lamp that never illuminates. The high beam and white strip each flashed about three or four times before going dark.

### What the driver saw

| Function | Left | Right |
| --- | --- | --- |
| Low beam | Steady | Steady, including during high-beam flicker |
| High beam | Steady | Flashes and cuts out. The blue indicator stays on. |
| White eyebrow | Steady white | Flashes and cuts out |
| Turn indicator | Works | Works |

No lighting warning appeared on the cluster. No visible condensation was reported during the later check. Neither observation rules out stored faults or earlier water damage. The strip's daytime-running and position-light modes were not independently verified. The blue telltale alone cannot confirm electrical delivery to the LED.

### Parts that were recorded

| Label | Earlier part | Replacement |
| --- | --- | --- |
| Lamp | `A2469066201` | `AL 130702434701` |
| Controller | `A2189007307` | `A2189007306` |
| Hardware | `A2189015801` | `A2189012501` |
| Software | `A2189021306` | `A2189025303` |

The lamp markings use different numbering systems. The replacement controller number also appeared on a declined estimate with a coding line. This identifies a proposed part. It cannot prove the work was done, the installed part is a valid supersession for this car, or its data match the lamp. Verify all of these against the vehicle configuration.

## Working model of the system

If the data card and applicable wiring diagram confirm the static LED arrangement associated with option **631 or 632**, the following component names are useful search keys for a diagnostic report.

```mermaid
flowchart TD
    L["E1n9 · Left controller"] -->|CAN synchronization| R["E2n9 · Right controller"]
    R --> H["E2e1 · High beam"]
    R --> B["E2e2 · Low beam"]
    R --> W["E2e25 · Running, position and turn lights"]
```

This is a functional sketch, omitting power, grounds and other networks. These labels are workshop component references. They do not give diagnostic CAN addresses. An earlier theory involving `E2n7` and a LIN connection was set aside because its applicability to this configuration was never established. Other variants may use different hardware.

## What the adapter recorded

The USB adapter identified as a vLinker FS R2. The initial unfiltered stream overflowed. A later census saw 72 identifiers in each of windows C1–C3 and 71 in C4. The switch positions were unconfirmed. Identifier `319` reappeared with a longer window, so its earlier absence gave no reliable evidence of an offline module.

A filtered comparison kept only six-byte payloads on identifier `04B`. These are aggregate observations from the earlier tools. The public [example](../examples/lights.jsonl) is synthetic.

| Period | Prompt or condition | Payload in hex | Samples | Adapter supply |
| --- | --- | --- | ---: | ---: |
| Before wiring repair | Lights off | `01 01 0C 06 FF 04` | 12 | 12.3 V |
| Before wiring repair | Low | `80 01 0C 06 FF 04` | 12 | 12.3 V |
| Before wiring repair | Hazards | `04 01 0C 06 FF 04` | 12 | 12.3 V |
| After repair, A | POS | `01 01 0C 06 FF 04` | 5 | 12.7 V |
| After repair, A | LOW | `80 01 0C 06 FF 04` | 5 | 12.7 V |
| After repair, B | POS | `80 01 0C 06 FF 04` | 5 | 12.6 V |
| After repair, B | LOW | `08 01 0C 06 FF 04` | 5 | 12.6 V |

Each later session included four adapter voltage readings, bracketing the two stages. The dedicated high-beam window was skipped in both sessions. POS and LOW were prompts in the recorder. They cannot establish the actual switch position or the moment the light went out. No synchronized optical measurement was made.

![Two groups of matching payloads across the wiring repair](assets/observations.svg)

The selected `80` payload occurred 12 times while the right low beam was reported out and 10 times after its recovery. The packet alone cannot establish successful output. `08` remains undecoded. The data do not identify the sender, isolate the right side or show a protection event. Voltage was sampled at the diagnostic socket. A drop local to the lamp could have been missed.

## What would resolve the case

A useful next report would answer the questions below in order. Retain the original privately before clearing anything. A qualified technician with the correct equipment should perform electrical checks and any guided commissioning.

| Check | Evidence to collect | How it changes the diagnosis |
| --- | --- | --- |
| 1. Confirm equipment | Data card, housing compatibility, approved controller supersessions and actual software identification | Determines which wiring diagram and startup procedure apply. |
| 2. Run a quick test | Both headlamp controllers and front SAM, including communication, current and stored DTCs, frequencies and environmental data | Distinguishes an unreachable controller from one reporting a specific fault. |
| 3. Compare live values | Requested and actual states on both sides, enable conditions, output inhibition and temperature or protection flags if available | A missing request points upstream. A received request with shutdown directs attention to that output. |
| 4. Check the repaired circuit | Connector condition, pin assignments, supply and ground voltage drop under load, prior water damage | A steady low beam cannot exclude a separate poor contact, damaged branch or failing supply. |
| 5. Verify startup | Initial startup status, variant data and any record of transfer or SCN coding | If the correct part lacks setup, follow the applicable guided procedure. If startup and supply are sound, isolate the driver and LED loads using the workshop test plan. |

The workshop procedure indexed as `AR82.10-P-4660NKB` describes saving original basic data before removal and later steps involving SCN coding, data transfer and initial startup where applicable. If original data are missing, determine the approved recovery path with the correct vehicle-specific instructions and stabilized supply. Do not copy the left module's data to the right or assume that a flash will fix a wiring defect.

**Definition of a successful repair** — Verify both sides separately for low beam, high beam, white position light, daytime running light and indicators under the correct enabling conditions. Check aim with appropriate equipment. Repeat after an ignition cycle and reread the affected modules for returning faults. A clear dashboard or successful coding message alone is insufficient.

Until verified, treat the fault as unresolved. Avoid driving in conditions that depend on the affected functions. Do not repeatedly provoke the shutdown for a recording.

[Read a report locally](usage.md) · [Submit a safe observation](../CONTRIBUTING.md)
