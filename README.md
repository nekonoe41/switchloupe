<img src="assets/switchloupe.png" width="96" alt="SwitchLoupe">

# SwitchLoupe Community Edition 1.0 Beta 5.1

> [!WARNING]
> **実機未検証の評価版です。** Linux ホスト上の模擬試験のみ実施。Windows GUI、実際の SSH 接続、SPI / I²C 通信、LAN9645x・KSZ 実基板での採取・転送は未検証です。量産の合否判定には使えません。
>
> **Not tested on physical hardware.** Linux host and simulated tests only. Windows GUI, live SSH, SPI, I²C and on-board acquisition and forwarding remain unverified. Do not use for production acceptance.

**[KSZ9477 実機評価ガイド](KSZ9477.md)** ・ Beta 5.1 開発版。新機能はこのブランチを [ビルド](BUILD.md) して使用してください。既存の Beta 5 リリースには含まれません。

- `switchloupe.cmd preflight --ssh ksz-lab` で KSZ9477 の採取環境を事前確認。READY は環境チェックのみ。REVIEW / BLOCKED は終了値 3。
- `switchloupe.cmd map-port on/snapshot.json off/snapshot.json back/snapshot.json` で接続・切断・復帰から対応候補を表示。UNKNOWN は終了値 3。結果は内部保管。
- GUI の「KSZ9477 評価」から同梱ガイドを開けます。新しい 2 コマンドは CLI 専用です。

[Previous Beta 5 downloads](https://github.com/nekonoe41/switchloupe/releases/tag/v1.0.0-beta.5)

**See inside your Ethernet switch.**

**BSD-3-Clause** · Copyright (c) 2026, nekonoe41 · [License](LICENSE) · [Release notes](RELEASE_NOTES.md)

Read-only diagnostics for LAN9645x and KSZ9477/9567/9897 Linux DSA systems. Compare VLAN membership, links and counters, then review a pseudonymized report before sharing it with your FAE.

LAN9645x・KSZ9477・KSZ9567・KSZ9897 を対象に、スイッチの状態を Linux から読み取る評価用ツールです。日本語の Windows GUI、CLI、保存データの比較と PCAP 照合を含みます。設定変更、試験送信、量産合否判定は行いません。

**[ハードウェアと配線のチェックリスト](HARDWARE.md)** ・ [ビルド手順](BUILD.md) ・ [ホスト試験ログ](evidence/tests.log)

## Bring-up Doctor

Bring-up Doctor は Linux の DT と管理経路から IC を自動識別します。実チップ ID は未読です。CRC・アライメント・破棄は累計です。別名の値が違う場合は合算せず未判定とします。FAE 版にも型番・バス種別・統計・VID が残ります。共有前に確認してください。LAN937x は対象外です。

| 対象 | 管理経路 | 判定根拠 |
|---|---|---|
| LAN9645x | SPI | DT または系列ドライバ。S/F・搭載品種は推定しません |
| KSZ9477 / KSZ9567 / KSZ9897 | SPI または I²C | DT 先頭の compatible、KSZ ドライバ、sysfs のバス経路 |

同一系列の共通ドライバ名だけでは KSZ を決めません。DT 記載と実装部品が異なる場合や BSP 独自のドライバ名では誤差・未検出があり得ます。BOM と照合してください。I²C バスのエラー統計は採取しません。

- `snapshot.json` の各ポートに `model`, `bus`, `evidence`, `mib`, `mib_conflicts` を追加。生の `stats` は原本に保持します。旧記録は識別情報なしと表示します。
- `rx_crc_err` → `rx_crc_errors`、`rx_align_err` → `rx_align_errors`。同値の別名は一度だけ表示。破棄と OS ドロップは分離します。増分は同一起動・順序とポート対応が確認できる場合のみ表示し、減少は未判定です。
- `doctor` に観測・注意点・次の確認手順を収録。実転送は未確認のままです。COLLECTED は採取状態で、機器の正常判定ではありません。
- Linux v6.12 の [SPI](https://github.com/torvalds/linux/blob/v6.12/drivers/net/dsa/microchip/ksz_spi.c)、[I²C](https://github.com/torvalds/linux/blob/v6.12/drivers/net/dsa/microchip/ksz9477_i2c.c)、[MIB](https://github.com/torvalds/linux/blob/v6.12/drivers/net/dsa/microchip/ksz_common.c) を参照。

## クイックスタート

配布用 **SwitchLoupe-CE-1.0-Beta5.1-Portable.zip** を全展開します。まず **DEMO.html** をブラウザで開くと、実機や Python がなくても正常時と異常時の差を確認できます。**FAE-DEMO.html** は共有用の表示例です。

Beta 3 / 4 の原本はコピーせず直接読み込めます。再出力は新しい保存先を使ってください。新しい GUI の保存先は `%LOCALAPPDATA%\SwitchLoupe-Community\runs` です。旧フォルダは移動しません。

## 何が必要？

| 用途 | 構成 |
|---|---|
| デモと記録の比較 | PC と Python 3.10 以上。実機・ネットワーク・SPI 不要 |
| Windows からの実機診断 | Windows 11 x64、Python 3.10 以上と OpenSSH、管理用ネットワーク、Linux 搭載の対象基板、電源・起動媒体、対応する BSP と DT |
| Linux 上で直接採取 | 対象基板上の Python 3.10 以上と zlib。SSH は不要 |
| 管理バス未配線や Unmanaged 基板 | 外部で記録した PCAP / PCAPNG の照合のみ。内部状態の取得はできません |

**基板の管理経路は LAN9645x が SPI、対応 KSZ は SPI または I²C です。** Windows 用 USB-SPI アダプタは使いません。参考構成の EV14H52A は LAN96459F 搭載で、LAN96455 の実機確認には対象の 5 ポート基板が必要です。

```mermaid
flowchart LR
 PC[Windows PC] -->|SSH| Linux[Linux DSA]
 Linux -->|SPI or I2C| IC[LAN9645x / KSZ]
 Linux <-->|CPU ポート| IC
 IC <-->|Ethernet| Peer[通信相手]
```

## Windows 配布版

[Python 3](https://www.python.org/downloads/windows/)（3.10 以上、zlib 付き）を別途用意し、Portable ZIP を新しいフォルダに全展開します。Python 実行環境は配布物に含めていません。pip は不要です。ソース版から作る場合は [BUILD.md](BUILD.md) を参照してください。

Windows では PATH 上の py -3、python.exe の順で確認します。特定の実行ファイルを使う場合は PowerShell で次のように指定します。パスは実際のものに変更してください。

```powershell
$env:SWITCHLOUPE_PYTHON = 'C:\Python314\python.exe'
.\switchloupe.cmd selftest
```

1. Guide.html の「必要なハードと配線」を確認します。
2. Check-Windows.cmd で整合性とオフライン起動を確認します。
3. Start.cmd で「オフラインデモ」を実行します。正常時との差分は examples の normal.json と fault.json を順に選びます。
4. ホスト鍵を確認済みで非対話認証が可能な SSH 接続先を指定して診断します。設定変更は不要です。

## ソースから試す

Python 3.10 以上の標準ライブラリで動作します。以下は実機へ接続しません。

```sh
python3 -B . selftest
python3 -B . demo --model KSZ9477 --case fault --out ksz-demo
python3 -B . demo --case normal --out normal
python3 -B . demo --case fault --out fault
python3 -B . diff normal/snapshot.json fault/snapshot.json --out comparison
python3 -B . pcap examples/pcap/probe-leak.json
```

comparison/report.html を開き、lan2 のリンクと VID、lan3 の CRC 増分を確認します。PCAP 例は模擬結果です。

## 実機と共有

```sh
python3 -B . diagnose --ssh lab-switch --out run01
```

lab-switch を登録済みの接続先に変更します。対象 Linux で実行する場合は --ssh lab-switch を --local に変更します。採取に必要な iproute2、ethtool 等は [準備手順](HARDWARE.md) を参照してください。

- report.html と snapshot.json は内部保管用です。外部提出には FAE.html を確認します。仮名化後も VID、構成、統計が残ります。自動送信しません。
- 終了値 0 は処理完了で、デモを含みます。2 は構文エラーまたは PCAP 不一致、3 は一部未確認・未検出、4 は処理停止です。INCOMPLETE が残る出力は使用しません。
- Linux 上でのホスト・模擬試験のみ。Windows 実行、実 SSH、実 SPI / I²C、基板転送、ASIC への反映は未確認。未署名の評価版です。Microchip の公式製品ではありません。

## License and attribution

[BSD-3-Clause](LICENSE) · [NOTICE](NOTICE.txt). This is an independent personal project. It is not affiliated with, endorsed by or supported by Microchip Technology Inc. Please keep confidential information and diagnostic originals out of public issues.

## Release verification

Compare the Portable ZIP hash with the release SHA256SUMS before extraction. In PowerShell, run the following from the download folder.

```powershell
Get-FileHash .\SwitchLoupe-CE-1.0-Beta5.1-Portable.zip -Algorithm SHA256
```

[Package checks](evidence/package.log) · [Host tests](evidence/tests.log) · [Hardware](HARDWARE.md)
