# Build and verification • 1.0.0-beta.5

Use a clean source directory and a new output directory. Python 3.10+ (3.x) with zlib is required. No pip packages, network access or hardware are needed. Run these commands from the directory containing build.py.

```sh
python3 -B -m unittest discover -v
python3 -B build.py --dest out
python3 -B check_package.py out/SwitchLoupe-CE-1.0-Beta5-Portable.zip
```

On Windows use `py -3` instead of `python3`. The package build selects named files, fixes ZIP timestamps and includes the BSD license in the application archive as well as the distribution. Build hashes can vary with Python and zlib versions. The supplied regression logs use Linux and Python 3.12.16.

## Windows smoke test

1. Extract the Portable ZIP to a new directory. Check-Windows.cmd checks included files, the Python CLI and a GUI demo. The Windows PowerShell execution policy must permit the reviewed script. Do not bypass organizational controls.
2. Confirm the title shows Beta 5. Open Hardware.html from the GUI. Compare examples/normal.json with examples/fault.json. Inspect lan2 and the 128-count CRC increase on lan3.
3. Preview the FAE export. Confirm port aliases, the absence of raw MAC addresses and the presence of VLAN IDs. Do not send the original snapshot.
4. To test failure handling in a fresh command prompt, set SWITCHLOUPE_PYTHON to a nonexistent absolute path. The CLI selftest should exit with 4 and display installation guidance. Clear the variable before testing normal startup.

## Scope

test_batch.py substitutes synthetic commands and paths for the collector's shell batch. test_collect.py uses simulated command output. check_package.py extracts the ZIP into a path containing spaces and Japanese characters, checks file hashes and executable entry points, then regenerates the demo reports. On Windows the package test additionally invokes the CMD wrappers and WinForms demo. Those checks are skipped on Linux. No test connects to a real SSH host or physical switch. Consult HARDWARE.md for target setup.

Recheck Hardware.html after editing HARDWARE.md. Keep customer captures, machine identifiers and locally generated results out of releases.

## GitHub pre-release

Use repository name `switchloupe`, description **Read-only Ethernet switch diagnostics for LAN9645x and KSZ9477/9567/9897 Linux DSA • Windows GUI and Python CLI**, and tag `v1.0.0-beta.5`. Use the release notes as the draft body. Mark the release as a pre-release. Attach the Portable ZIP, tested Source ZIP and SHA256SUMS text from the same build. GitHub-generated archives have different hashes. Do not include local runs, captures or a Python runtime.
