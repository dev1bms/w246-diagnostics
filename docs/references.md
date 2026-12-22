# Evidence, decisions and references

[Home](../README.md) · [Lamp case](headlamp.md) · [Powertrain case](powertrain.md)

## Evidence boundaries

| Evidence | What it can support | Limit |
| --- | --- | --- |
| Driver observations and repair history | Which functions failed and how the symptom changed | No synchronized optical trace or measured lamp current |
| Component markings and estimate | Part numbers for subsequent verification | No confirmation of an approved substitution or completed coding |
| Filtered traffic and adapter readings | Counts, bytes and socket voltage in short windows | No confirmed right-controller session, output current or coding state |
| Engine responses | Fault flags and readiness at the time of each scan | No prediction of inspection outcome |
| Published examples | Repeatable parser behavior and safe regression tests | All are synthetic. They cannot serve as new vehicle evidence. |

The archive deliberately excludes owner records, account information, private correspondence, repair documents, raw captures and proprietary workshop files. The tables summarize the useful evidence. The code is a small, independent implementation.

## Workshop reference index

Use [Mercedes-Benz XENTRY WIS](https://b2bconnect.mercedes-benz.com/gb/shop/workshop-solutions/xentry-wis) to check applicability against the specific vehicle and equipment. These identifiers help a technician find the relevant documents. Access may require a subscription.

| Reference | Why it was considered |
| --- | --- |
| `GF82.10-P-9998KN` | Exterior lighting component names and functional organization |
| `GF82.10-P-2020KN` | Headlamp operation and coordination between sides |
| `PE82.10-P-2000-97IAC` | Candidate wiring diagram for verifying variant, supplies and connections |
| `AR82.10-P-4660NKB` | Replacement workflow, especially step 1 and steps 9–11 involving preservation of original data and guided startup |

Consult the [W246 owner's manual](https://static.oneweb.mercedes-benz.com/css-oom-assets/en-bd/pdf/mercedes-b-class-hatchback-2017-august-w246-owners-manual-1.pdf) for the diagnostic socket, battery precautions, lights and tyre pressure. Editions and equipment vary by market.

## Paths explored

| Route | Finding and decision |
| --- | --- |
| Existing USB adapter | [Vgate vLinker FS USB](https://www.vgatemall.com/products-detail/i-19/) identifies the adapter family. Reading standard emissions information and receiving filtered frames did not prove access to a lighting controller. |
| Local browser tool | [Web Serial](https://developer.chrome.com/docs/capabilities/serial) can open a selected serial device in a supported browser. The browser implementation stops at identity and supply voltage. |
| Independent diagnostic coverage | [XTOOL Mercedes-Benz coverage list, B-Class 242/246](https://www.xtooltech.com/official/pack_pdf/PS_BENZ/PS_BENZ_V21_80_EN.pdf#page=184) includes right headlamp terminology such as SG SW R. Coverage by a particular vendor does not imply support on this cable or all vehicle variants. |
| Changing the computer to Windows | [XENTRY Pass Thru EU FAQ](https://b2bconnect.mercedes-benz.com/es/help/faq/software/xentry-pass-thru-eu) explains licensing, online requirements and compatible equipment. A supported operating system alone cannot provide diagnostic entitlement or prove interface compatibility. |
| Owner account and remote data | [Mercedes-Benz ID](https://www.mercedes-benz.es/passengercars/services/mercedes-me-id.html) and the [XENTRY data diagnostic package](https://developer.mercedes-benz.com/products/xentry_data_diagnostic_package/) serve different purposes. The owner portal did not recognize the identifier despite a match with the vehicle records. A support inquiry was sent. Pairing remained unconfirmed, with no evidence it would enable lamp coding. |
| Building more software | Protocol and description readers help interpret supported data. They do not supply a verified diagnostic description, coding data or approved commissioning path for this car. The immediate useful deliverable was an offline reader with reproducible tests. |

## Technical background

- [Linux ISO-TP documentation](https://docs.kernel.org/networking/iso15765-2.html) describes transport and frame types. The offline implementation handles a narrow subset of recorded classical CAN exchanges.
- [udsoncan DTC implementation](https://udsoncan.readthedocs.io/en/v1.20.1/_modules/udsoncan/common/dtc.html) provides a cross-check for the UDS status flags. The availability mask matters when reading a controller's status byte.
- [EPA diesel OBD readiness guide, Table 2](https://www.epa.gov/system/files/documents/2022-08/diesel-obd-im-readiness-14k-pounds-gwr-best-practices.pdf#page=5) helps interpret compression-ignition PID 01 bits. It does not define Spanish inspection policy.
- [Spanish ITV inspection manual, edition 7.9](https://cpage.mpr.gob.es/VisorPublicaciones/visordocumentosicopo.aspx?IDPUBLICACION=001921726&NIPO=217240133&SUBNIPO=0001) provides historical inspection context. Verify the applicable edition and vehicle category before making any compliance decision.

## Related open-source work

[udsoncan](https://github.com/pylessard/python-udsoncan), [odxtools](https://github.com/mercedes-benz/odxtools), [OpenVehicleDiag](https://github.com/rnd-ash/OpenVehicleDiag) and [ecu_diagnostics](https://github.com/rnd-ash/ecu_diagnostics) are useful starting points for studying protocols and diagnostic data formats. No external diagnostic databases are redistributed here.

A productive next step would be a synthetic regression case derived from a legally obtained and carefully redacted quick test. Keep actual module identity, fault status, measured output and commissioning outcome separate. See [Contributing](../CONTRIBUTING.md).
