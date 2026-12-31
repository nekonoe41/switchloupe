# SwitchLoupe Community Edition 1.0 Beta 4

> [!WARNING]
> **実機未検証の評価版です。** Linux ホスト上の模擬試験のみ実施。Windows GUI、実際の SSH 接続、SPI 通信、LAN96455S/F 実基板での採取・転送は未検証です。量産の合否判定には使えません。
>
> **Not tested on physical hardware.** Linux host and simulated tests only. Windows GUI, live SSH, SPI and on-board acquisition and forwarding remain unverified. Do not use for production acceptance.

[Beta 4 downloads](https://github.com/nekonoe41/switchloupe/releases/tag/v1.0.0-beta.4)

**Pre-release · v1.0.0-beta.4 · BSD-3-Clause · nekonoe41**

Read-only Linux DSA diagnostics for LAN9645x, with a Windows GUI, portable Python CLI and Japanese HTML reports. Independent project, unaffiliated with Microchip Technology Inc.

## インストール

1. Windows 11 x64 では Python 3.10 以上の 3 系（zlib 付き）を別途用意します。旧版の runtime フォルダは使いません。
2. SwitchLoupe-CE-1.0-Beta4-Portable.zip を新しいフォルダに展開します。組み込み済みの見本 DEMO.html と FAE-DEMO.html はブラウザだけで閲覧できます。
3. Check-Windows.cmd を実行後、Start.cmd からオフラインデモを選択します。Linux では展開先で `python3 -I -S -B switchloupe.pyz selftest` を実行できます。

## Changes since Beta 3

- SwitchLoupe branding, Windows icons and self-contained report logo.
- Run `switchloupe.cmd` on Windows or `python3 -I -S -B switchloupe.pyz` on Linux. Use SWITCHLOUPE_PYTHON for a custom interpreter.
- Existing Beta 3 snapshots remain readable. The original capture time and software version are preserved. New reports use the new schema identifier. Existing runs stay in their original folder.

## Runtime and licensing

- Separate Python prerequisite. No interpreter, Microsoft runtime DLLs, installers or drivers in the assets.
- Personal copyright notice and BSD-3-Clause text in source, Portable ZIP and switchloupe.pyz.
- Windows runtime selection via SWITCHLOUPE_PYTHON or PATH. Updated hardware and offline setup guides.

## Limitations

Linux host and simulated data tests only. Windows execution, GUI rendering, real SSH, SPI and forwarding remain unverified. Unsigned evaluation software. A successful collection does not certify hardware operation. Review FAE.html before sharing it. Do not post raw snapshots or captures in public issues.
