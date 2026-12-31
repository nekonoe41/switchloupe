"""Read-only bench checks. No switch configuration, register reads or test traffic."""
import datetime as dt
import json
from collections import Counter

import collector
from doctor import identify, normalize

# Deliberately independent of ip and bridge: even BusyBox-only images must
# return a reason instead of failing before the normal collector can run.
PREFLIGHT = r"""
export LC_ALL=C PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin:/usr/local/sbin
start() { printf '\n@@CE %s\n' "$1"; }
end() { printf '\n@@RC %s\n' "$1"; }
start tools
for k in cat tr readlink grep head uname ip bridge ethtool devlink tc; do
 command -v "$k" >/dev/null || echo "$k"
done
end 0
start sysfs
test -d /sys/class/net
end $?
start boot
cat /proc/sys/kernel/random/boot_id
end $?
start links
ip -j -d link show
end $?
start vlans
bridge -j vlan show
end $?
for n in /sys/class/net/*; do
 test -L "$n/device" || continue
 name=${n##*/}
 case "$name" in -*|.*|*[!A-Za-z0-9_.-]*) continue ;; esac
 d=$(readlink -f "$n/device") || continue
 drv=$(readlink -f "$d/driver")
 c=$(tr '\000' ';' < "$d/of_node/compatible")
 case "$c ${drv##*/}" in *ksz*|*lan9645*) ;; *) continue ;; esac
 start "port.$name"
 printf '%s|%s|%s\n' "$d" "${drv##*/}" "$c"
 end 0
 case "$c" in microchip,ksz9477\;*) ;; *) continue ;; esac
 start "stats.$name"
 ethtool -S "$name"
 end $?
done
printf '\n@@DONE\n'
"""


def preflight(host):
    data = collector._sections(collector._query(host, PREFLIGHT))
    blockers, notes, ports = [], [], []
    if data.get('tools') is None:
        raise ValueError('事前チェックの出力が欠落')
    for tool in data['tools'].split():
        target = notes if tool in ('devlink', 'tc') else blockers
        target.append(tool + ' なし。rootfs と PATH を確認')
    if data.get('sysfs') is None:
        blockers.append('/sys/class/net なし。sysfs を確認')
    if not data.get('boot'):
        notes.append('boot_id 未取得。増分と配線照合は不可')
    netdevs = set()
    for section, cmd in [('links','ip -j -d link show'),('vlans','bridge -j vlan show')]:
        try:
            rows = json.loads(data.get(section) or '')
            if not isinstance(rows, list) or any(not isinstance(x,dict) or not x.get('ifname') for x in rows):
                raise ValueError
            if section == 'links':
                netdevs = {x['ifname'] for x in rows}
            elif not rows:
                notes.append('VLAN 行なし。所属と bridge 設定を別途確認')
        except (ValueError, TypeError):
            blockers.append(cmd+' の JSON 不可。iproute2 と権限を確認')
    for key, val in sorted(data.items()):
        if not key.startswith('port.'):
            continue
        name = key[5:]
        fields = (val or '').split('|')
        identity = identify(*fields) if len(fields)==3 else None
        if not identity or identity[0] != 'KSZ9477':
            notes.append(name + ' は KSZ9477 と特定不可。DT・バス・ドライバを確認')
            continue
        if name not in netdevs:
            blockers.append(name+' が ip link と不一致。再採取')
        stats, duplicates = collector.parse_stats(data.get('stats.'+name))
        mib, conflicts = normalize(stats)
        if duplicates or conflicts or 'rx_crc_errors' not in mib:
            notes.append(name+' の MIB に重複・競合または CRC 欠測。ethtool -S と権限を確認')
        ports.append(dict(interface=name,model=identity[0],bus=identity[1],device=identity[2],
                          crc_present='rx_crc_errors' in mib))
    if not ports:
        blockers.append('KSZ9477 未検出。DSA 用カーネル、DTB、バスとドライバのバインドを確認')
    return dict(status='BLOCKED' if blockers else 'REVIEW' if notes else 'READY',
                ports=ports, blockers=blockers, notes=notes)


def map_port(before, disconnected, restored):
    """One reversible carrier change, with all other interfaces accounted for."""
    records = (before, disconnected, restored)
    def unknown(reason):
        return dict(status='UNKNOWN', reason=reason)
    if any(r['mode'] != 'LIVE' for r in records):
        return unknown('実採取した原本 3 件が必要です')
    if not before.get('boot_id') or any(r.get('boot_id') != before['boot_id'] for r in records):
        return unknown('同一起動を確認できません')
    a,b,c = (dt.datetime.fromisoformat(r['time']) for r in records)
    if not a < b < c:
        return unknown('接続、切断、再接続の順序を確認してください')
    if any(set(r['ports']) != set(before['ports']) for r in records):
        return unknown('ポート一覧が変化しました')
    matches = []
    physical = Counter()
    for name in sorted(before['ports']):
        ps = [r['ports'][name] for r in records]
        first = ps[0]
        if any(p.get(k) != first.get(k) for k in ('model','bus','index','device','admin','bridge','vlans') for p in ps):
            return unknown('機器、番号または設定が変化しました')
        idx = first.get('index')
        if (not first.get('device') or type(idx) is not int or not 0 <= idx <= 6
                or first.get('model')!='KSZ9477' or first.get('bus') not in ('SPI','I2C')
                or any(p.get('evidence')!='DT' for p in ps)):
            return unknown('KSZ9477 の DT・物理番号・管理経路を確認できません')
        physical[first['device'],idx] += 1
        links = [p.get('link') for p in ps]
        if not all(type(v) is bool for v in links):
            return unknown('リンク状態が不明です')
        if links == [True,False,True] and first.get('admin') is True:
            matches.append(dict(interface=name,device=first['device'],index=idx,bus=first['bus']))
        elif len(set(links))>1:
            return unknown('別のリンク変化または復帰失敗があります')
    if len(matches)!=1 or any(n!=1 for n in physical.values()):
        return unknown('対応を一意に絞れません。1 本だけ抜き差しして再試験')
    return dict(status='CANDIDATE',**matches[0],reason='UP → DOWN → UP。回路図・LED と照合してください')
