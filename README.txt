SwitchLoupe Community Edition 1.0 Beta 4   |   1.0.0-beta.4   |   Windows 11 x64
2026-12-31   評価用・未署名   /   Microchip 公式製品ではありません

必要機材と配線の確認は Hardware.html を開いてください。

00  Python 3.10 以上の 3 系（zlib 付き）を別途用意してください。pip は不要です。
    py -3 または PATH 上の python.exe を使用します。詳細は Guide.html を参照。
01  新しい短いパスに、ZIP をすべて展開してください。
02  Guide.html を開いてください。実機なしで DEMO.html も確認できます。
03  Check-Windows.cmd でオフライン自己試験を実施してください。
04  Start.cmd を起動し「オフラインデモ」で確認してください。

実機は Windows → SSH → 対象 Linux → SPI → LAN96455 の構成です。
Windows PC に USB-SPI は不要です。基板上の SPI と Linux DSA が必要です。
デモ、保存データの再表示・比較、保存済み PCAP の照合には SPI は不要です。
GUI 起動が組織の実行ポリシーで制限されている場合は管理者に確認してください。
利用が認められた環境で switchloupe.cmd selftest から CLI でも利用できます。

外部に渡す候補は、開示可能な内容か確認した FAE.html だけです。
元の snapshot.json と report.html は内部保管用です。自動送信はありません。
この版では設定変更、直接レジスタ操作、試験パケット送信、量産合否判定は行いません。
Windows と基板での実動作は未確認です。検証済み環境と限界は Guide.html を参照。

Copyright (c) 2026, nekonoe41　BSD-3-Clause　LICENSE と NOTICE.txt を参照。
