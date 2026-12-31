# SwitchLoupe | LAN9645x / KSZ の実機診断に必要なもの

実機未検証。KSZ9477 / KSZ9567 / KSZ9897 は Linux DSA の SPI または I²C 構成が対象です。SPI 配線の説明は SPI 使用時のみ適用します。I²C は回路図と DT でバス番号、アドレス、SCL / SDA とドライバを照合してください。どちらも CPU ポートの配線と管理経路は別です。バス走査やレジスタへの直接アクセスは行いません。

**Windows PC に USB-SPI アダプタは不要です。** 実機を診断する場合、管理バスを制御するのは基板上の Linux ホストです。Community Edition はその Linux に問い合わせます。外部の SPI アダプタで IC に直接アクセスする機能はありません。

## 手元の構成で何ができるか

| 目的 | 用意するもの | 確認できる範囲 |
|---|---|---|
| 画面の確認・使い方の練習 | Windows 11 x64 PC、配布 ZIP、Python 3.10 以上（見本 HTML のみなら不要） | 合成データ。基板・SSH・ネット接続は不要 |
| 顧客の採取済み記録を読む | PC と Community 形式の snapshot.json。比較時は 2 件 | 採取時の Linux 状態。原本は社内保管用 |
| 手持ちの LAN96455S/F を診断 | Managed モードの対象基板 1 台、仕様に合う電源、起動媒体、Linux ホストと対応 BSP、管理用ネットワーク、PC | DSA ポート、VLAN、リンク、取得可能な統計 |
| SSH を使わずに診断 | 上記の基板側一式、対象上の Python 3.10 以上と zlib、ローカル操作手段、結果の持出し経路 | ローカル採取。PC からの SSH は不要 |
| 転送とタグを外部観測 | 通信する端末 2 台または複数 NIC の試験機、ケーブル、各観測点のキャプチャ手段 | 保存した Ethernet PCAP / PCAPNG のフロー照合。SPI 不要。内部設定は取得不可 |

## 配線とソフトウェア

1. **基板の管理経路（SPI の場合）**　回路図で Linux SoC の SPI コントローラと IC のクロック、チップセレクト、送受信、基準 GND を確認します。電源、I/O 電圧、リセット、基準クロック、起動時ストラップは実際の型番と基板 Rev の設計資料を優先します。既存の SPI バスへ第 2 のマスタを追加しないでください。
2. **データ経路**　CPU ポートと Linux 側 Ethernet MAC の接続、PHY、各外部コネクタの対応を回路図と Device Tree で突合します。SPI は管理用です。下記の評価例ではホストとのフレーム転送に RGMII を使います。LAN96455 の独自基板では実設計を確認してください。
3. **対象 Linux**　対応するカーネル、DTB、rootfs を用意し、対象の DSA ドライバがバインドされた状態で起動します。sh、sysfs、procfs、iproute2 の ip と bridge（JSON 対応）、cat、grep、head、readlink、tr、uname を確認します。devlink、ethtool、tc や SPI 統計が不足すると一部の結果は未取得になります。専用カーネルパッチと対象側 Python は SSH 採取では不要です。
4. **Windows 側**　GUI は Windows PowerShell 5.1、WinForms と別途導入した Python 3.10 以上の 3 系（zlib 付き） を使用します。実機には Windows OpenSSH Client、対象側 SSH サーバー、登録済みホスト鍵、非対話で接続可能な認証環境が必要です。管理用 Ethernet の例では PC の NIC 1 口と適切な LAN ケーブルを使用します。可能なら評価対象の VLAN に依存しない管理経路を確保してください。
5. **リンク試験**　確認したいポートに対応するケーブルと既知の正常な通信相手を接続します。未接続ポートの Link Down は故障とは限りません。必要に応じてシリアルコンソールを起動ログの採取に使います。PC の USB-UART と USB-SPI は用途が異なります。

## 新規に評価環境を用意する場合

Microchip の Managed 評価構成例は **SAMA7D65 Curiosity（EA89C15A）と EV14H52A（LAN96459F EDS2）** です。対応する EDS2、電源、起動媒体と、その組合せおよび基板 Rev に合う BSP を確認してください。娘基板単体では Linux は動きません。

この例は **9 ポートの LAN96459F** です。5 ポートの LAN96455S/F の品種・配線・DT・量産試験に関する確認は実際の対象基板で行います。EV03E14A はスタンドアロンの Unmanaged 評価例です。いずれも本ソフトでの実機動作を確認した製品リストではありません。

## 最初の切り分け

対象 Linux で読み取り可能なアカウントを使い、次の順で確認します。

```sh
uname -r
ip -j -d link show
devlink -j port show
bridge -j vlan show
```

| 症状 | 次に確認すること |
|---|---|
| SSH 接続失敗 | 管理 IP への経路、OpenSSH、登録済みホスト鍵、鍵認証、sh の実行権限。IC の故障は判断できません |
| NO_DEVICE | Managed 起動、電源、リセット、管理バス、DTB、ドライバ、DSA のネットワーク IF。CE は sysfs に 管理デバイスと対応 IC の識別情報が見える構成を対象にします |
| PARTIAL | 診断の注意欄でツール不足、権限、非対応機能を確認。VLAN 行なしと所属なしを区別します |
| ポート番号が不明 | devlink と phys_port_name、DT、回路図を照合。Linux IF 名からコネクタ番号を推定しません |
| Linux 設定は合うが通信できない | 送受信端末とタグ、許可・遮断の両方向を確認。必要なら TAP または検証済みのミラーで記録します。別端末での送信キャプチャはタグオフロードに注意してください |

外部観測で遮断まで確認する場合は、送信側と許可側に加え遮断側にも観測点が必要です。時刻比較には共通の校正済み時計と誤差上限が必要です。CE 自体は試験フレームを送信しません。

## 一次資料

- [Microchip DS00006594A §1.2 管理モード](https://onlinedocs.microchip.com/oxy/GUID-DD2492A7-AC89-4ABA-A1C1-22E9A6F7E1C2-en-US-1/GUID-66EA40A0-24E0-40F2-9E9C-B51BBBC49A59.html)
- [§2.1 Linux DSA と BSP](https://onlinedocs.microchip.com/oxy/GUID-DD2492A7-AC89-4ABA-A1C1-22E9A6F7E1C2-en-US-1/GUID-EF1FA426-3AE6-4EF4-B141-53D8DC1E0FB9.html)
- [§3 評価ボードの選択](https://onlinedocs.microchip.com/oxy/GUID-DD2492A7-AC89-4ABA-A1C1-22E9A6F7E1C2-en-US-1/GUID-96FC022B-436A-44F0-9511-A75060F0ADBB.html)
- [§3.2 EV14H52A の管理・データ接続](https://onlinedocs.microchip.com/oxy/GUID-DD2492A7-AC89-4ABA-A1C1-22E9A6F7E1C2-en-US-1/GUID-978C8FE7-D15B-41B2-ACD4-A09D7217A905.html)
- [SAMA7D65 Curiosity Kit User Guide](https://ww1.microchip.com/downloads/aemDocuments/documents/MPU32/ProductDocuments/UserGuides/SAMA7D65-Curiosity-User-Guide-EA89C15A-DS50003708.pdf)

参照日 2026-12-31 JST
