# SwitchLoupe Community Edition 1.0 Beta 5.1

> [!WARNING]
> **実機未検証の評価版です。** Linux ホスト上の模擬試験のみ実施。Windows GUI、実際の SSH 接続、SPI / I²C 通信、LAN9645x・KSZ 実基板での採取・転送は未検証です。量産の合否判定には使えません。
>
> **Not tested on physical hardware.** Linux host and simulated tests only. Windows GUI, live SSH, SPI, I²C and on-board acquisition and forwarding remain unverified. Do not use for production acceptance.

[Previous Beta 5 downloads](https://github.com/nekonoe41/switchloupe/releases/tag/v1.0.0-beta.5)

**Development build · 1.0.0-beta.5.1 · BSD-3-Clause · nekonoe41**

Read-only Linux DSA diagnostics for LAN9645x and KSZ9477/9567/9897, with a Windows GUI, portable Python CLI and Japanese HTML reports. Independent project, unaffiliated with Microchip Technology Inc.

## インストール

1. Windows 11 x64 では Python 3.10 以上の 3 系（zlib 付き）を別途用意します。旧版の runtime フォルダは使いません。
2. SwitchLoupe-CE-1.0-Beta5.1-Portable.zip を新しいフォルダに展開します。組み込み済みの見本 DEMO.html と FAE-DEMO.html はブラウザだけで閲覧できます。
3. Check-Windows.cmd を実行後、Start.cmd からオフラインデモを選択します。Linux では展開先で `python3 -I -S -B switchloupe.pyz selftest` を実行できます。

## Changes since Beta 5

- KSZ9477 read-only preflight with checks for sysfs, iproute2 JSON, driver, management bus and CRC visibility.
- Offline map-port uses three original snapshots. A unique up/down/up pattern suggests a candidate, never a certified connector number.
- [KSZ9477 evaluation guide](KSZ9477.md) and offline GUI shortcut. This development build has no new release tag.

## Changes in Beta 5

- Experimental KSZ9477, KSZ9567 and KSZ9897 Linux DSA support over SPI or I²C alongside LAN9645x over SPI. LAN937x is out of scope.
- Automatic Linux device identification from Device Tree and driver information. This does not verify physical silicon IDs.
- Normalized MIB values and differences in local and FAE reports. Conflicting aliases are flagged and excluded from deltas.
- Bring-up Doctor in CLI, JSON and HTML with link, bus, VLAN and counter checks. No active forwarding tests.
- Try `python3 -I -S -B switchloupe.pyz demo --model KSZ9477 --out ksz-demo` in the extracted directory. The GUI demo and packaged examples also use KSZ9477.
- Existing Beta 3 and Beta 4 snapshots remain readable. Check disclosure of model, bus, counters and VLAN IDs before sharing the FAE report.

## Runtime and licensing

- Separate Python prerequisite. No interpreter, Microsoft runtime DLLs, installers or drivers in the assets.
- Personal copyright notice and BSD-3-Clause text in source, Portable ZIP and switchloupe.pyz.
- Windows runtime selection via SWITCHLOUPE_PYTHON or PATH. Updated hardware and offline setup guides.

## Limitations

Linux host and simulated data tests only. Windows execution, GUI rendering, real SSH, SPI, I²C and forwarding remain unverified. Unsigned evaluation software. A successful collection does not certify hardware operation. Review FAE.html before sharing it. Do not post raw snapshots or captures in public issues.
