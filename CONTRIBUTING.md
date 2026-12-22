# Contributing to W246 Diagnostics

The most useful contributions make a specific claim easier to check. Evidence that contradicts a case note is welcome. Start with the [open headlamp questions](docs/headlamp.md#what-would-resolve-the-case) or the [engine status analysis](docs/powertrain.md).

## Share an observation safely

Use the [observation template](.github/ISSUE_TEMPLATE/evidence.md). Describe the series, approximate year, verified equipment option if known, which side you mean and what changed. Include the comparison side, units, sample count and any missing steps. Distinguish the driver's observation from the instrument reading.

**Before posting anything publicly**

- Remove the vehicle identification number, even when encoded as hex or split over frames. Omit plates, serial numbers, owner details, contact information, timestamps, location, local paths and account identifiers.
- Keep original reports, images, invoices, certificates, logs and network captures private. Check filenames, metadata, comments and Git history. Do not upload proprietary manuals, firmware or diagnostic databases.
- Create a small synthetic example from scratch. Change irrelevant values, label it as synthetic and keep only the fields needed to reproduce the behavior. A screenshot is rarely necessary.
- Do not ask a driver to trigger a malfunction or collect data while driving. Avoid guessing CAN addresses or requesting access credentials. This project focuses on offline analysis and limited adapter checks.

## Useful first changes

| Area | Small contribution | Acceptance check |
| --- | --- | --- |
| Report reader | Add a verified local-language module heading | A synthetic positive case and a similar unrelated heading that must be ignored |
| Powertrain | Add an example of a partial response or a different status mask | Missing data cannot become a zero count, and unsupported flags stay hidden |
| Lighting | Document a verified trim difference or missing observation | Record applicability and cite a permissible source |
| Documentation | Correct a technical claim | State what evidence changed the conclusion and what remains uncertain |

## Run the checks

Python 3.9+ and Node.js 22+ are sufficient. From a Git checkout, stage only the intended files before running the release check. Run the tests on the same content you staged.

```sh
python3 -m unittest discover -s tests -v
node --test tests/web.test.cjs
python3 tools/lights.py examples/lights.jsonl
python3 tools/powertrain.py examples/powertrain.jsonl
git diff --cached --check
python3 tools/check_release.py
```

The release check reads the **Git index**, including previously tracked files. It checks file types, selected patterns, relative Markdown links and SVG syntax. It cannot certify anonymity. Review the diff yourself before committing. The unit tests use fake transports and never require a car.

Keep changes focused. Explain the prior behavior, provide a minimal reproduction, include a regression test and state any equipment assumptions. By contributing, you agree to license your original submission under the [MIT license](LICENSE).
