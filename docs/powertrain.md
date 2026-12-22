# Case 02 · Why a clear dashboard and an intake fault can coexist

[Project home](../README.md) · [Headlamp case](headlamp.md) · [Sources](references.md)

**Vehicle** — European 2018 B 200 d, 246.208, OM651.930 diesel. The observations came from two engine-off checks and a third check at idle after glow plug replacement. These are stationary snapshots of one vehicle.

## Before and after

| Signal | Earlier evidence | Three post-replacement sessions |
| --- | --- | --- |
| Glow circuit | `P0672-13`, cylinder 2, associated with a warning request | Absent from all three engine fault lists |
| NOx history | `P2200-11`, `P2200-13` and `P2204-00` | Absent from all three engine fault lists |
| Intake runner / flap | `P200A-21`, earlier status `0x68` | Present with `0x6D` in all three sessions |
| Engine warning | Earlier request | MIL off, generic fault count zero |

An earlier freeze frame showed roughly 772 rpm and 51 °C coolant. It cannot establish when the intake fault last occurred. The later idle sample showed about 770 rpm, 35 °C coolant and 294 bar rail pressure. Socket readings were 12.2–12.3 V before starting and about 14.9 V at idle. PID `42` reported 14.835 V at the control module. None of these readings measures the right lamp's supply under load.

## Two views of one engine

The generic emissions queries and the manufacturer fault list cover different sets of information. Read them side by side and preserve the source of each response.

| Query | What came back | Interpretation |
| --- | --- | --- |
| `01 01` | Data bytes `00 0C EB 6B` from `7E8` | MIL off, count zero, compression ignition |
| `03` and `07` | Explicit zero counts from the four observed responders | No generic stored or pending entries in these replies |
| `0A` | Only `7E9` replied | Engine permanent codes unknown. A transmission reply cannot substitute for an engine reply. |
| `19 02 FF` | `59 02 FF 20 0A 21 6D` from `7E8` | One engine record, `P200A-21` |

### Read the status byte

In the UDS reply, `59 02` identifies the response, `FF` is the status availability mask, `20 0A 21` is the three-byte DTC and `6D` is its status. The example below can be reproduced [offline](usage.md#replay-a-powertrain-session).

| Bit | Value in `0x6D` | Meaning |
| ---: | :---: | --- |
| 0 | 1 | Last test result failed |
| 1 | 0 | Failure during this operating cycle is not flagged |
| 2 | 1 | Pending |
| 3 | 1 | Confirmed |
| 4 | 0 | Test has completed since the last clear |
| 5 | 1 | Failed since the last clear |
| 6 | 1 | Test incomplete during this operating cycle |
| 7 | 0 | No warning indicator request for this record |

**The record persisted.** Bits 1 and 6 prevent us from calling this a newly observed failure during the idle check. The status change from `0x68` to `0x6D` does not date the failure or demonstrate that glow plug replacement caused it. No clearing command was issued during this investigation.

### Other observed responders

| Source in these logs | Observation |
| --- | --- |
| `7E9` · transmission | Status bytes `40` and `50` did not set the failed, pending or confirmed flags. |
| `7EB` · fuel pump | Earlier low-voltage-related record `B210D-00`, status `2C`. It does not identify the cause of the lighting fault. |
| `7ED` | No DTC in the received list. |

These assignments are local to the recorded sessions. The public decoder gives names to two known engine records and keeps other UDS identifiers in hex to avoid guessing their meaning.

## Readiness and inspection limits

The supported comprehensive components and EGR checks were complete. Five diesel monitor groups were incomplete.

- Non-methane hydrocarbon catalyst
- NOx / SCR aftertreatment
- Boost pressure
- Exhaust gas sensor
- Particulate filter

The counters showed about 2 km and zero warm-ups since clearing. The counters alone cannot say who cleared the memory or why. Mode `06` contained 21 test records across seven groups. Seven entries with all-zero limits were excluded from any judgment about performance.

The observations do not establish an ITV result. They do not measure smoke opacity or verify headlights, tyres, brakes, ABS, airbags or the rest of the vehicle. A separate rear tyre pressure monitoring warning was reported. Check cold pressures against the vehicle placard with a gauge before assuming a sensor-only issue. Resolve the warning and lighting fault independently.

## What to check next

Retain the original fault data. Compare requested intake runner position with measured feedback and inspect the actuator circuit, connector and linkage under the applicable guided test plan. Record enable conditions and repeat the fault read after a completed monitor. Look for an actual new failure before identifying a defective component. A future cold-start check would also be more informative about the glow circuit than this short idle test.

[Replay the example](../examples/powertrain.jsonl) · [How to contribute evidence](../CONTRIBUTING.md)
