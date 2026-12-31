"""Offline PCAP/PCAPNG comparison from RC3."""
import collections
import hashlib
import json
import os
import struct
from pathlib import Path
PROBE = 34997
MARK = b'SWCTL4\x00\x01'
PTP = {'Sync': 0, 'Delay_Req': 1, 'Pdelay_Req': 2, 'Pdelay_Resp': 3, 'Follow_Up': 8, 'Delay_Resp': 9, 'Pdelay_Resp_Follow_Up': 10, 'Announce': 11}
PTP_MIN = {0: 44, 1: 44, 2: 54, 3: 54, 8: 44, 9: 54, 10: 54, 11: 64}
MAX_BLOCK = 4 * 1024 * 1024
MAX_PACKETS = 2000000
TAG = (33024, 34984)

def _need(test, msg):
    if not test:
        raise ValueError(msg)

def _keys(d, allowed, where):
    _need(type(d) is dict, where + ' はオブジェクトを指定')
    extra = set(d) - set(allowed.split())
    _need(not extra, where + ' 未対応項目 ' + ', '.join(sorted(extra)))

def _int(n, upper, name, lower=0):
    _need(type(n) is int and lower <= n <= upper, f'{name} は {lower}〜{upper} の整数を指定')
    return n

def _octets(v, n, name):
    _need(isinstance(v, str), name + ' は16進文字列を指定')
    raw = bytes.fromhex(v.replace(':', ''))
    _need(len(raw) == n, f'{name} は {n} バイトを指定')
    return raw

def _pairs(pairs):
    d = {}
    for k, v in pairs:
        _need(k not in d, '重複キー ' + k)
        d[k] = v
    return d

def _validate(plan):
    _keys(plan, 'version flow tx receivers complete preserve_tags controls_verified common_hw_clock clock_error_ns simulated binding', 'plan')
    _int(plan.get('version'), 1, 'version', 1)
    if 'binding' in plan:
        _keys(plan['binding'], 'dut_id fixture_id test_id profile_sha256 port_map captured_from captured_to', 'binding')
    for key in ('complete', 'preserve_tags', 'controls_verified', 'common_hw_clock', 'simulated'):
        _need(type(plan.get(key, False)) is bool, key + ' は true/false を指定')
    if 'clock_error_ns' in plan:
        _int(plan['clock_error_ns'], 10 ** 12, 'clock_error_ns')
    flow = plan.get('flow')
    _need(type(flow) is dict, 'flow が必要')
    kind = flow.get('kind')
    if kind == 'probe':
        _keys(flow, 'kind count run_id', 'flow')
        _octets(flow.get('run_id'), 8, 'run_id')
    elif kind == 'ptp':
        _keys(flow, 'kind count message domain source_port_identity', 'flow')
        _int(flow.get('domain'), 255, 'domain')
        _need(flow.get('message') in tuple(PTP), '未対応のPTPメッセージ')
        if 'source_port_identity' in flow:
            _octets(flow['source_port_identity'], 10, 'source_port_identity')
    elif kind == 'ethernet':
        _keys(flow, 'kind count src dst ethertype', 'flow')
        for k in ('src', 'dst'):
            _octets(flow.get(k), 6, k)
        _int(flow.get('ethertype'), 65535, 'ethertype', 1536)
    else:
        raise ValueError('flow.kind は probe / ptp / ethernet を指定')
    _int(flow.get('count'), 65535, 'count', 1)
    receivers = plan.get('receivers')
    _need(type(receivers) is list and 1 <= len(receivers) <= 16, 'receivers は1〜16件')
    names = {'tx'}
    ports = set()
    source = 'capture'
    for tx, port in [(True, plan.get('tx'))] + [(False, p) for p in receivers]:
        fields = source + ' vlan pcp tpid'
        if not tx:
            fields += ' name block' + ' gate max_latency_ns'
            if kind == 'probe':
                fields += ' expected_src expected_dst'
        _keys(port, fields, 'port')
        for field in ('expected_src', 'expected_dst'):
            if field in port:
                _octets(port[field], 6, field)
        p = port.get(source)
        _need(type(p) is str and p and ('\x00' not in p) and (p not in ports), 'ポートの重複または未指定 ' + source)
        ports.add(p)
        if not tx:
            name = port.get('name')
            _need(type(name) is str and name.strip() and (name not in names), '受信点名の不足・重複')
            names.add(name)
            _need(type(port.get('block', False)) is bool, 'block は true/false を指定')
            if port.get('block'):
                _need(len(port) == 3, 'block 受信点には name、入力元、block のみ指定')
                continue
        if 'vlan' in port and port['vlan'] != 'untagged':
            _int(port['vlan'], 4094, 'vlan')
        else:
            _need('pcp' not in port and 'tpid' not in port, 'PCP/TPID には VLAN が必要')
        _int(port.get('pcp', 0), 7, 'pcp')
        _need(type(port.get('tpid', 33024)) is int and port.get('tpid', 33024) in TAG, 'TPID は33024または34984')
        if 'max_latency_ns' in port:
            _int(port['max_latency_ns'], 10 ** 12, 'max_latency_ns', 1)
        if 'gate' in port:
            g = port['gate']
            _keys(g, 'base_ns cycle_ns open_ns close_ns', 'gate')
            _int(g.get('base_ns'), 2 ** 64 - 1, 'base_ns')
            cycle = _int(g.get('cycle_ns'), 10 ** 12, 'cycle_ns', 1)
            lo = _int(g.get('open_ns'), cycle - 1, 'open_ns')
            _int(g.get('close_ns'), cycle, 'close_ns', lo + 1)

def _read(f, n, eof=False):
    _need(0 <= n <= MAX_BLOCK, 'PCAP レコード長が上限超過')
    v = f.read(n)
    _need(len(v) == n or (not v and eof), 'PCAP の途中で EOF')
    return v

def _pcap(f):
    """Yield (timestamp in ns, resolution in ns, Ethernet frame). One link per file."""
    magic = _read(f, 4)
    if magic == b'\n\r\r\n':
        yield from _pcapng(f)
        return
    kinds = {b'\xd4\xc3\xb2\xa1': ('<', 1000), b'\xa1\xb2\xc3\xd4': ('>', 1000), b'M<\xb2\xa1': ('<', 1), b'\xa1\xb2<M': ('>', 1)}
    _need(magic in kinds, 'PCAP / PCAPNG を指定')
    end, unit = kinds[magic]
    major, minor, _, _, snap, link = struct.unpack(end + 'HHIIII', _read(f, 20))
    _need((major, minor) == (2, 4) and link == 1 and (snap > 0), 'Ethernet PCAP 2.4（追加リンク情報なし）に変換してください')
    while True:
        header = _read(f, 16, True)
        if not header:
            break
        sec, sub, cap, orig = struct.unpack(end + 'IIII', header)
        _need(sub * unit < 10 ** 9 and 14 <= cap == orig <= snap, 'キャプチャ欠落・snaplen不足、または不正な時刻')
        yield (sec * 10 ** 9 + sub * unit, unit, _read(f, cap))

def _options(data, end):
    off = 0
    while off < len(data):
        _need(len(data) - off >= 4, 'PCAPNG option 短読')
        key, n = struct.unpack_from(end + 'HH', data, off)
        off += 4
        if key == 0:
            _need(n == 0, 'PCAPNG option 終端異常')
            return
        _need(off + (n + 3 & ~3) <= len(data), 'PCAPNG option 長異常')
        yield (key, data[off:off + n])
        off += n + 3 & ~3

def _pcapng(f):
    h = _read(f, 8)
    end = {b'M<+\x1a': '<', b'\x1a+<M': '>'}.get(h[4:])
    _need(end, 'PCAPNG endian 不明')
    u32 = lambda b: struct.unpack(end + 'I', b)[0]
    length = u32(h[:4])
    _need(length >= 28 and length % 4 == 0, 'PCAPNG section 長異常')
    body = _read(f, length - 12)
    _need(u32(body[-4:]) == length and struct.unpack_from(end + 'H', body)[0] == 1, 'PCAPNG section 異常')
    snap = None
    scale, offset = (10 ** 6, 0)
    while True:
        header = _read(f, 8, True)
        if not header:
            break
        typ, length = struct.unpack(end + 'II', header)
        _need(length >= 12 and length % 4 == 0, 'PCAPNG block 長異常')
        body = _read(f, length - 12)
        _need(u32(_read(f, 4)) == length, 'PCAPNG block trailer 異常')
        if typ == 1:
            _need(snap is None and len(body) >= 8 and (struct.unpack_from(end + 'H', body)[0] == 1), 'PCAPNG は観測点別の単一 Ethernet IF で保存してください')
            snap = u32(body[4:8]) or MAX_BLOCK
            for k, v in _options(body[8:], end):
                if k == 9:
                    _need(len(v) == 1, 'if_tsresol 不正')
                    scale = (2 if v[0] & 128 else 10) ** (v[0] & 127)
                if k == 14:
                    _need(len(v) == 8, 'if_tsoffset 不正')
                    offset = struct.unpack(end + 'q', v)[0] * 10 ** 9
        elif typ == 6:
            _need(snap is not None and len(body) >= 20, 'PCAPNG IDB / EPB 不正')
            interface, hi, lo, cap, orig = struct.unpack_from(end + 'IIIII', body)
            opt = 20 + (cap + 3 & ~3)
            _need(interface == 0 and 14 <= cap == orig <= snap and (opt <= len(body)), 'PCAPNG IF 混在または snaplen 不足')
            for k, v in _options(body[opt:], end):
                if k == 4:
                    _need(len(v) == 8 and (not any(v)), 'PCAPNG EPB drops 検出')
            yield (offset + ((hi << 32) + lo) * 10 ** 9 // scale, (10 ** 9 + scale - 1) // scale, body[20:20 + cap])
        elif typ == 5:
            _need(len(body) >= 12, 'PCAPNG ISB 不正')
            for k, v in _options(body[12:], end):
                if k in (5, 7):
                    _need(len(v) == 8 and (not any(v)), 'PCAPNG IF / OS drops 検出')
        else:
            _need(typ not in (2, 3, 168627466), 'PCAPNG 複数セクションまたは未対応パケット')
    _need(snap is not None, 'PCAPNG IDB なし')

def _decode(b):
    _need(len(b) >= 14, 'Ethernet ヘッダ不足')
    pos, tags = (12, [])
    while True:
        _need(len(b) >= pos + 2, 'Ethernet タグ欠落')
        et = int.from_bytes(b[pos:pos + 2], 'big')
        pos += 2
        if et not in TAG:
            return (et, tags, b[pos:])
        _need(len(tags) < 8 and len(b) >= pos + 4, 'VLAN タグ長が不正')
        tci = int.from_bytes(b[pos:pos + 2], 'big')
        tags.append((et, tci & 4095, tci >> 13))
        pos += 2

def _ptp(et, data, spec):
    if et in (2048, 34525):
        if et == 2048:
            if len(data) < 20 or data[0] >> 4 != 4 or data[9] != 17:
                return None
            iplen = (data[0] & 15) * 4
            limit = int.from_bytes(data[2:4], 'big')
            if iplen < 20 or int.from_bytes(data[6:8], 'big') & 16383:
                return None
        else:
            if len(data) < 40 or data[0] >> 4 != 6 or data[6] != 17:
                return None
            iplen, limit = (40, 40 + int.from_bytes(data[4:6], 'big'))
        udp = data[iplen:limit]
        if len(udp) < 8 or int.from_bytes(udp[2:4], 'big') not in (319, 320):
            return None
        size = int.from_bytes(udp[4:6], 'big')
        _need(8 <= size <= len(udp), 'PTP UDP 長が不正')
        data = udp[8:size]
    elif et != 35063:
        return None
    _need(len(data) >= 34, 'PTP ヘッダ不足')
    typ = data[0] & 15
    if data[1] & 15 != 2 or typ != PTP[spec['message']] or data[4] != spec['domain']:
        return None
    _need(PTP_MIN[typ] <= int.from_bytes(data[2:4], 'big') <= len(data), 'PTP messageLength 不正')
    key = data[20:30]
    if 'source_port_identity' in spec and key != _octets(spec['source_port_identity'], 10, 'source'):
        return None
    return (data[0], key, int.from_bytes(data[30:32], 'big'))

def _select(b, flow):
    et, tags, data = _decode(b)
    if flow['kind'] == 'probe':
        prefix = MARK + _octets(flow['run_id'], 8, 'run_id')
        if not data.startswith(prefix):
            return None
        _need(et == PROBE, '試験マーカーとEtherTypeが不一致')
        _need(len(data) >= len(prefix) + 4, 'probe 長が不正')
        key = int.from_bytes(data[len(prefix):len(prefix) + 4], 'big')
    elif flow['kind'] == 'ptp':
        key = _ptp(et, data, flow)
        if key is None:
            return None
    else:
        if et != flow['ethertype'] or b[:6] != _octets(flow['dst'], 6, 'dst') or b[6:12] != _octets(flow['src'], 6, 'src'):
            return None
        key = hashlib.sha256(data).digest()
    return (key, tuple(tags))

def _extract(frames, flow):
    rows = []
    for i, (ts, precision, frame) in enumerate(frames):
        _need(i < MAX_PACKETS, 'ファイルを分割してください')
        selected = _select(frame, flow)
        if selected is not None:
            key, tags = selected
            rows.append((key, tags, ts, precision, frame[:12]))
            _need(len(rows) <= 131070, '対象フレームが多すぎます')
    return rows

def _check(name, status, detail):
    return dict(name=name, level='L4', status=status, detail=detail)

def _result(checks, simulated=False, **extra):
    counts = collections.Counter((x['status'] for x in checks))
    status = 'FAIL' if counts['FAIL'] else 'UNKNOWN' if counts['UNKNOWN'] or not checks else 'PASS'
    if simulated:
        for c in checks:
            c['detail'] = f"[模擬 {c['status']}] " + c['detail']
            c['status'] = 'DEMO'
    title = 'デモ・実機判定なし' if simulated else '外部ポート試験'
    return dict(status='DEMO' if simulated else status, checks=checks, summary=f"{title} 一致 {counts['PASS']} / 不一致 {counts['FAIL']} / 未確認 {counts['UNKNOWN']}", **extra)

def _tagcheck(name, port, rows, trust):
    observed = collections.Counter((r[1] for r in rows))

    def show(tags):
        return '/'.join((f'TPID=0x{t:04x} VID={v} PCP={p}' for t, v, p in tags)) or 'untagged'
    detail = ', '.join((f'{show(t)} ×{c}' for t, c in observed.most_common(4))) or '対象なし'
    if not trust or not rows:
        return _check(name + '/VLAN', 'UNKNOWN', detail + ' タグ保持または観測を確認できず')
    vid = port['vlan']

    def good(tags):
        if vid == 'untagged':
            return not tags
        return len(tags) == 1 and tags[0][:2] == (port.get('tpid', 33024), vid) and ('pcp' not in port or tags[0][2] == port['pcp'])
    expected = f'{vid}' + (f" PCP={port['pcp']}" if 'pcp' in port else '')
    return _check(name + '/VLAN', 'PASS' if all((good(t) for t in observed)) else 'FAIL', '期待 ' + expected + ' 観測 ' + detail)

def _timing(plan, port, tx, rx, paired):
    name = port['name']
    requested = [k for k in ('max_latency_ns', 'gate') if k in port]
    if not (paired and plan.get('common_hw_clock') and ('clock_error_ns' in plan)):
        return [_check(name + '/' + k, 'UNKNOWN', '1対1対応、共通HW時刻、誤差上限が必要') for k in requested]
    t = {r[0]: r[2] for r in tx}
    err = plan['clock_error_ns'] + max((r[3] - 1 for r in tx + rx))
    delta = sorted((r[2] - t[r[0]] for r in rx))
    if delta[0] < -2 * err:
        return [_check(name + '/' + k, 'UNKNOWN', '送信より早い受信時刻。時計・配線を再確認') for k in requested or ['clock']]
    out = []
    if 'max_latency_ns' in port:
        limit = port['max_latency_ns']
        state = 'FAIL' if delta[-1] - 2 * err > limit else 'PASS' if delta[-1] + 2 * err <= limit and delta[0] >= 2 * err else 'UNKNOWN'
        out.append(_check(name + '/latency', state, f'n={len(delta)} p99={delta[(len(delta) * 99 - 1) // 100]} max={delta[-1]} 許容値={limit} 誤差±{2 * err} ns'))
    if 'gate' in port:
        g = port['gate']
        cycle = g['cycle_ns']
        start, end = (g['open_ns'], g['close_ns'])
        bad, ambiguous = (0, 0)
        for r in rx:
            elapsed = r[2] - g['base_ns']
            if elapsed - err < 0:
                ambiguous += 1
                continue
            phase = elapsed % cycle
            if start == 0 and end == cycle:
                continue
            if phase - err >= start and phase + err < end:
                continue
            dist = min((abs(phase - edge - i * cycle) for edge in (start, end - 1) for i in (-1, 0, 1)))
            if start <= phase < end or dist <= err:
                ambiguous += 1
            else:
                bad += 1
        out.append(_check(name + '/gate', 'FAIL' if bad else 'UNKNOWN' if ambiguous else 'PASS', f'実測到着窓 n={len(rx)} 窓外={bad} 境界・開始前={ambiguous} 誤差±{err} ns'))
    return out

def _probe_mac_differences(port, rows, sent_mac):
    dst = _octets(port['expected_dst'], 6, 'expected_dst') if 'expected_dst' in port else None
    src = _octets(port['expected_src'], 6, 'expected_src') if 'expected_src' in port else None
    mismatches = []
    for seq, _, _, _, observed in rows:
        original = sent_mac.get(seq)
        if original is None:
            continue
        expected = (dst or original[:6]) + (src or original[6:])
        if observed != expected:
            mismatches.append(seq)
    return mismatches

def _assess(plan, collected, quality=True):
    flow = plan['flow']
    expected = flow['count']
    tx = collected['tx']
    sent = collections.Counter((r[0] for r in tx))
    tagged = bool(plan.get('preserve_tags'))
    valid = bool(plan.get('complete')) and quality
    tx_ok = len(tx) == expected
    if flow['kind'] == 'probe':
        tx_ok = tx_ok and sent == collections.Counter(range(expected))
    checks = [_check('tx/' + flow['kind'], 'PASS' if tx_ok else 'UNKNOWN', f'送信基準 {len(tx)}/{expected}' + '')]
    if 'vlan' in plan['tx']:
        checks.append(_tagcheck('tx', plan['tx'], tx, tagged))
    if not valid:
        checks.append(_check('capture', 'UNKNOWN', '完全取得・無欠落の確認が必要'))
    mismatches = {}
    if flow['kind'] == 'probe' and tx_ok:
        sent_mac = {r[0]: r[4] for r in tx}
        for p in plan['receivers']:
            if not p.get('block'):
                name = p['name']
                mismatches[name] = _probe_mac_differences(p, collected[name], sent_mac)
    positive = any((not p.get('block') and (not mismatches.get(p['name'])) and tx_ok and (collections.Counter((r[0] for r in collected[p['name']])) == sent) for p in plan['receivers']))
    for p in plan['receivers']:
        name = p['name']
        rx = collected[name]
        got = collections.Counter((r[0] for r in rx))
        unexpected, lost = (sum((got - sent).values()), sum((sent - got).values()))
        if p.get('block'):
            leaked = sum((got & sent).values())
            passed = tx_ok and valid and plan.get('controls_verified') and positive and (not rx)
            status = 'FAIL' if leaked else 'PASS' if passed else 'UNKNOWN'
            checks.append(_check(name + '/block', status, f'対象一致={leaked} 観測={len(rx)}' + (' 正常受信点と遮断ポートの対照試験が必要' if status == 'UNKNOWN' else '')))
            continue
        mismatch = mismatches.get(name)
        ok = tx_ok and valid and (got == sent) and (not mismatch)
        checks.append(_check(name + '/forward', 'PASS' if ok else 'FAIL' if tx_ok and valid else 'UNKNOWN', f'受信={len(rx)} 不足={lost} 余剰={unexpected}' + (f' MAC不一致={len(mismatch)} 先頭連番={mismatch[0]}' if mismatch else '')))
        if 'vlan' in p:
            checks.append(_tagcheck(name, p, rx, tagged))
        checks.extend(_timing(plan, p, tx, rx, ok and len(sent) == expected))
    return _result(checks, bool(plan.get('simulated')), plan=plan, evidence='simulation' if plan.get('simulated') else 'user-captures')

def _observe(frames, stats):
    for frame in frames:
        ns = frame[0]
        if not stats['observed']:
            stats['observed_first_ns'] = stats['observed_last_ns'] = ns
        stats['observed'] += 1
        stats['observed_first_ns'] = min(ns, stats['observed_first_ns'])
        stats['observed_last_ns'] = max(ns, stats['observed_last_ns'])
        yield frame

def _offline(plan, base):
    _validate(plan)
    seen = set()
    fingerprints = set()
    points = {}
    sources = {}
    for port in [plan['tx']] + plan['receivers']:
        name = port.get('name', 'tx')
        path = (base / port['capture']).resolve()
        _need(path.is_file(), 'キャプチャがありません ' + str(path))
        _need(path not in seen and (not any((os.path.samefile(path, p) for p in seen))), '観測点ごとに別ファイルが必要')
        seen.add(path)
        with path.open('rb') as f:
            stat = os.fstat(f.fileno())
            stats = dict(observed=0, observed_first_ns=None, observed_last_ns=None)
            points[name] = _extract(_observe(_pcap(f), stats), plan['flow'])
            after = os.fstat(f.fileno())
            _need(stat.st_size == after.st_size and stat.st_mtime_ns == after.st_mtime_ns, '取得中にファイル変更')
            f.seek(0)
            digest = hashlib.sha256()
            for chunk in iter(lambda: f.read(1024 * 1024), b''):
                digest.update(chunk)
            end = os.fstat(f.fileno())
            _need(stat.st_size == end.st_size and stat.st_mtime_ns == end.st_mtime_ns, 'ハッシュ計算中にファイル変更')
            if points[name]:
                _need(digest.digest() not in fingerprints, '内容が同一のキャプチャです。観測点を再確認してください')
                fingerprints.add(digest.digest())
            sources[name] = {**stats, 'file': path.name, 'bytes': stat.st_size, 'sha256': digest.hexdigest(), 'matched': len(points[name]), 'first_ns': min((r[2] for r in points[name]), default=None), 'last_ns': max((r[2] for r in points[name]), default=None)}
    result = _assess(plan, points)
    if not plan.get('simulated'):
        tx = sources['tx']
        for port in plan['receivers']:
            if not port.get('block'):
                continue
            cap = sources[port['name']]
            covered = cap['observed'] >= 2 and tx['matched'] and (not plan.get('common_hw_clock') or cap['observed_first_ns'] <= tx['first_ns'] <= tx['last_ns'] <= cap['observed_last_ns'])
            if not covered:
                for check in result['checks']:
                    if check['name'] == port['name'] + '/block' and check['status'] == 'PASS':
                        check.update(status='UNKNOWN', detail='遮断側の観測が不足。送信前後の対照フレームを記録してください')
        result = _result(result['checks'], plan=plan, evidence='user-captures')
    result['captures'] = sources
    return result

def check(file):
    plan_path=Path(file).resolve()
    _need(plan_path.stat().st_size<=1000000,'試験計画は1MB以内')
    plan=json.loads(plan_path.read_text(encoding='utf-8-sig'),object_pairs_hook=_pairs)
    _validate(plan)
    for p in [plan['tx'], *plan['receivers']]:
        f=Path(p['capture'])
        _need(f.name==p['capture'] and f.suffix.lower() in ('.pcap','.pcapng') and
              (plan_path.parent/f).resolve().parent==plan_path.parent,'計画と同じフォルダのPCAPを指定')
    return _offline(plan,plan_path.parent)
