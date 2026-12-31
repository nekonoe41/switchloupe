"""Static Japanese diagnostics report. No browser code or network dependencies."""
import json
import base64
from pathlib import Path

# Both the source tree and the standalone zipapp carry the same icon.
def embedded_mark():
    path = str(Path(__file__).with_name("assets") / "mark.png")
    raw = __loader__.get_data(path) if hasattr(__loader__, "get_data") else Path(path).read_bytes()
    return base64.b64encode(raw).decode("ascii")

from html import escape

HEAD = """<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';img-src data:;style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SwitchLoupe | 診断レポート</title>
<style>
*{box-sizing:border-box}
body{margin:0;color:#1c3543;background:#f3f6f7;font:14px/1.65 "Segoe UI","Yu Gothic UI",Meiryo,sans-serif;overflow-wrap:anywhere}
main,header>div,footer{max-width:1180px;margin:auto;padding:22px clamp(14px,4vw,44px)}
header{background:white;border-top:5px solid #007b73;border-bottom:1px solid #d6e1e4}
.bar,.brand,.row{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
.bar{justify-content:space-between}
.brand{font-weight:700;font-size:21px;letter-spacing:-.5px}
.logo{width:42px;height:42px;border-radius:9px}

small,.sub,footer{font-size:13px;color:#48626e;font-weight:400;letter-spacing:0}
h1{margin:20px 0 3px;font-size:clamp(23px,4vw,31px);line-height:1.35;letter-spacing:.01em}
h2{margin:0 0 12px;font-size:18px;line-height:1.4}
h3{margin:15px 0 5px;font-size:15px}
p{margin:6px 0}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:20px}
.metric,section{padding:18px;background:white;border:1px solid #dae4e7;border-radius:12px}
.metric{display:flex;flex-direction:column;gap:4px}
.metric b{font:600 27px/1.3 "Segoe UI",sans-serif;font-variant-numeric:tabular-nums}
section{margin-bottom:16px}
.badge{display:inline-block;border-radius:6px;padding:4px 10px;background:#e5edf2;color:#33586f;font-weight:700;font-size:12px;white-space:nowrap}
.good{background:#d9f5eb;color:#086446}.bad{background:#ffe4de;color:#a33424}.warn{background:#fff0cc;color:#83500c}
.notice{background:#e5f2f2;border-left:4px solid #008179;padding:11px 15px;margin-bottom:18px;border-radius:0 8px 8px 0}
.scroll{overflow:auto;margin:8px 0;border:1px solid #dce5e8;border-radius:8px}
table{width:100%;font-variant-numeric:tabular-nums;border-collapse:collapse;text-align:left}
th,td{padding:10px 12px;vertical-align:top;border-bottom:1px solid #e3eaed;min-width:5em}
thead th{background:#f2f7f9;font-size:12px;color:#3c5967;white-space:nowrap}
tr:last-child td,tr:last-child th{border:0}
.matrix td,.matrix th{text-align:center}
.matrix th{min-width:7em}
.matrix th:first-child{position:sticky;left:0;background:#f2f7f9}
code,pre{font:13px/1.6 Consolas,monospace}
pre{white-space:pre-wrap;margin:6px 0;background:#f4f8fa;padding:12px;border-radius:8px}
details{padding:8px 0;border-top:1px solid #e3eaed}
summary{color:#00665f;font-weight:600;cursor:pointer}
footer{padding-top:0}
@media(max-width:680px){.metrics{grid-template-columns:1fr 1fr;gap:8px}.metric,section{padding:12px}.brand small{font-size:11px}}
@media print{body{background:white;font-size:10pt}main,header>div,footer{padding:6px}section,.metric{padding:8px}tr,.metrics{break-inside:avoid}h2{break-after:avoid}.scroll{overflow:visible}td,th,.matrix th{min-width:0;white-space:normal;padding:4px;font-size:9pt}.matrix th:first-child{position:static}}
</style></head><body>"""
MARK = embedded_mark()


def text(value):
    if value is None or value == "":
        return "未取得"
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False, indent=2)
    return escape(str(value), quote=True)


def pill(value, tone=""):
    return '<span class="badge ' + tone + '">' + text(value) + '</span>'


def grid(labels, rows, matrix=False):
    cols = ''.join('<th scope="col">'+text(n)+'</th>' for n in labels)
    parts = ['<div class="scroll"><table' + (' class="matrix"' if matrix else '') +
             '><thead><tr>' + cols + '</tr></thead><tbody>']
    for cells in rows:
        parts.append('<tr><th scope="row">'+cells[0]+'</th>'+
                     ''.join('<td>'+cell+'</td>' for cell in cells[1:])+'</tr>')
    parts.append('</tbody></table></div>')
    return ''.join(parts)


def state(value, yes, no, tone=""):
    return pill(yes, "good") if value is True else pill(no, tone) if value is False else pill("未確認")


def membership(data, vid):
    if data is None:
        return pill("未取得")
    if vid not in data:
        return '—'
    cell = data[vid]
    if not isinstance(cell, dict) or type(cell.get("untagged")) is not bool or type(cell.get("pvid")) is not bool:
        return pill("未確認")
    return pill(("U" if cell["untagged"] else "T") + ("/P" if cell["pvid"] else ""),
                "good" if cell["untagged"] else "")


def count(r, key):
    raw = r.get(key)
    return len(raw) if isinstance(raw, list) else r.get(key + "_count")


def raw_panel(label, data):
    if data is None:
        return '<p class="sub">'+text(label)+'　未取得</p>'
    return '<details><summary>'+text(label)+'</summary><pre>'+text(data)+'</pre></details>'


def render(r):
    ports = r.get("ports") or {}
    shared = bool(r.get("shared"))
    demo = r.get("mode") == "DEMO"
    diff = "diff" in r
    findings = r.get("findings") or []
    warnings = r.get("warnings") or []
    status = r.get("status")
    label = {"COLLECTED":"採取完了", "PARTIAL":"一部未取得", "NO_DEVICE":"対象未検出"}.get(status, "採取状態未確認")
    title = "診断結果の比較" if diff else "スイッチ診断"
    parts = [
        HEAD,
        '<header><div><div class="bar"><div class="brand"><img alt="" width="42" height="42" class="logo" src="data:image/png;base64,'+MARK+'">'
        'SwitchLoupe <small>Community Edition　1.0 Beta 5.1 ・ 実機未検証</small></div><div class="row">',
        pill("DEMO ・ 模擬データ","warn") if demo else pill(r.get("mode")),
        pill("FAE 共有用" if shared else "ローカル保管用"),
        '</div></div><h1>'+title+'</h1><div class="bar"><div class="sub">'+text(r.get("time"))+
        '　/　Linux '+text(r.get("kernel"))+'　/　OS 情報 '+text(r.get("bsp"))+'</div>',
        pill(label, "" if status == "COLLECTED" else "warn"),
        '</div></div></header><main><div class="notice">',
        '<b>模擬例です。実機の状態を示しません。</b> ' if demo else '',
        'Linux DSA の観測結果です。採取状況は機器の合否を示しません。ASIC への反映と実際の転送は未検証です。',
        '<br>共有前に VID・構成・統計などの開示範囲を確認してください。' if shared else
        '<br>機器識別情報やアドレスを含む場合があります。外部提出には FAE 共有用を確認してください。',
        '</div>'
    ]
    add = parts.append
    vids = sorted({v for p in ports.values() for v in (p.get("vlans") or {})},
                  key=lambda v:(int(v) if str(v).isdigit() and len(str(v)) < 6 else 99999, str(v)))
    known = sum(type(p.get("link")) is bool for p in ports.values())
    up = sum(p.get("link") is True for p in ports.values())
    available = sum(p.get("vlans") is not None for p in ports.values())
    add('<div class="metrics">')
    for key, number in [("検出ポート",len(ports)),("リンク UP / 判明",f"{up} / {known}"),
                        ("観測した VID",len(vids) if available else "—"),("確認候補",len(findings))]:
        add('<div class="metric"><small>'+key+'</small><b>'+text(number)+'</b></div>')
    add('</div>')
    add('<section><h2>Bring-up Doctor</h2><p class="sub">実機未検証。IC は Linux の申告値です。DT は Device Tree、driver は系列推定、DEMO は合成例です。観測は合格を意味しません。</p>')
    add(grid(['状態','対象','項目','観測値','次の確認'], [
        [pill(c['level'],'warn' if c['level']=='要確認' else '')]+[text(c[k]) for k in ('target','item','observation','action')]
        for c in r.get('doctor',[])]))
    add('</section>')
    if diff:
        add('<section><h2>基準データからの変化</h2>')
        if r["diff"]:
            add('<ul>'+''.join('<li>'+text(x)+'</li>' for x in r["diff"])+'</ul>')
        else:
            add('<p>比較対象の項目に差はありません。</p>')
        add('<p class="sub">採取元・再起動・カウンタのリセットを確認してから差を解釈してください。</p></section>')
    if not ports:
        add('<section><h2>ポート情報がありません</h2><p>接続先、対象の Linux DSA ドライバ、Device Tree と SPI / I²C 接続、採取権限を確認してください。</p></section>')
    if findings or warnings:
        add('<section><h2>最初に確認する項目</h2>')
        rows = [(pill("確認候補","warn"), text(x)) for x in findings]
        rows += [(pill("採取の注意"),text(x)) for x in warnings]
        add(grid(["分類","内容"], rows))
        add('</section>')
    if ports:
        add('<section><h2>ポートとリンク状態</h2>')
        rows = []
        for name,p in ports.items():
            rows.append((text(name), text(p.get("device")), text(p.get("index")),
                         state(p.get("admin"),"UP","DOWN"),
                         state(p.get("link"),"UP","DOWN","warn" if p.get("admin") is True else ""),
                         text(p.get("speed")),text(p.get("duplex")),text(p.get("autoneg")),
                         text(p.get("bridge") or "—"),text(p.get("protocol") or "—")))
        add(grid(["IF","デバイス","物理番号","管理","リンク","速度","Duplex","自動交渉","Bridge","方式"], rows))
        add('<p class="sub">物理番号はチップ側の番号です。基板のコネクタ番号は回路図で確認してください。Bridge・方式の「—」は未設定または未取得です。</p></section>')
        add('<section><div class="bar"><h2>VLAN マトリクス</h2><small>採取済み '+str(available)+' / '+str(len(ports))+' ポート</small></div>')
        add('<div class="row">'+pill("U","good")+' タグなし '+pill("T")+' タグ付き '+pill("P")+' PVID <small>— 未所属</small></div>')
        if vids:
            add(grid(["VID"]+list(ports), ([text(v)]+[membership(p.get("vlans"),v)
                     for p in ports.values()] for v in vids),True))
        else:
            add('<p>表示可能な VLAN 行がありません。</p>')
        add('<p class="sub">同じ VID でも別の Bridge・別のチップで通信できるとは限りません。内部 CPU ポートの所属は推定しません。</p></section>')
        add('<section><h2>統計とリンクの詳細</h2><p class="sub">統計値は採取時点の累計です。過去のエラーと発生中の障害を区別するため再採取してください。</p>')
        for n,p in ports.items():
            stats = p.get("stats")
            add('<h3>'+text(n)+'</h3>')
            if p.get('mib'):
                add(grid(['正規化 MIB','累積値'],[(text(k),text(v)) for k,v in p['mib'].items()]))
            if stats:
                add(raw_panel('ポート統計　'+str(len(stats))+' 項目', stats))
            else:
                add('<p class="sub">ポート統計　未取得または対象項目なし</p>')
            if not shared:
                for key,topic in (("ptp","PTP 対応能力"),("merge","MAC Merge"),("qdisc","キュー構成")):
                    add(raw_panel(topic,p.get(key)))
        add('</section>')
    add('<section><h2>管理バスと転送テーブル</h2>')
    if r.get("spi"):
        for dev,stats in r["spi"].items():
            add('<h3>'+text(dev)+'</h3>')
            if stats:
                add(grid(list(stats),[[text(x) for x in stats.values()]]))
            else:
                add('<p class="sub">SPI 統計　未取得</p>')
    else:
        add('<p class="sub">SPI 統計　対象外または未取得</p>')
    add('<p>FDB 件数　'+text(count(r,'fdb'))+'　 /　MDB 件数　'+text(count(r,'mdb'))+'</p>')
    if shared and r.get("learning"):
        add('<h3>FDB の対応関係（仮名・最大 100 件）</h3>')
        add(grid(["仮名","ポート","VID"], [[text(x) for x in row] for row in r["learning"]]))
    if not shared:
        for key in ("fdb","mdb"):
            data = r.get(key)
            if data:
                add(raw_panel(key.upper()+' 抜粋（先頭最大 100 件）',data[:100]))
        if r.get("tools") or any(p.get("driver") for p in ports.values()):
            add('</section><section><h2>採取環境</h2>')
            if r.get("tools"):
                add(raw_panel("ツール情報", r["tools"]))
            drivers = {n: p["driver"] for n,p in ports.items() if p.get("driver")}
            if drivers:
                add(raw_panel("ドライバ", drivers))
    add('</section></main><footer>SwitchLoupe Community Edition　・　採取バージョン '+text(r.get("version"))+
        '　・　'+text(r.get("time"))+'</footer></body></html>')
    return ''.join(parts)
