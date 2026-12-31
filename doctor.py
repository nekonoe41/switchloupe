"""Device declarations, counter vocabulary and offline bring-up checks."""
import re

KSZ = ('KSZ9477', 'KSZ9567', 'KSZ9897')
LAN = ('LAN9645x', 'LAN96455', 'LAN96457', 'LAN96459')
MODELS = KSZ + LAN
COMPAT = {'microchip,' + m.lower(): m for m in MODELS}
COMPAT.update({'microchip,' + m.lower() + '-switch': m for m in LAN})
BUS = ('SPI', 'I2C')
EVIDENCE = ('DT', 'driver', 'DEMO')


def identify(path, driver, compatible):
    """Return the Linux declaration only. Never infer a SKU from ksz-switch."""
    tokens = compatible.rstrip(',;').split(';')
    first = COMPAT.get(tokens[0])
    matches = {COMPAT[t] for t in tokens if t in COMPAT}
    source = 'DT'
    if not tokens[0] and driver in ('lan9645x-switch', 'lan9645x'):
        first, source = 'LAN9645x', 'driver'
    if not first or (matches - {first} and not
                     (first in LAN and matches <= {first, 'LAN9645x'})):
        return None
    if first in KSZ and driver not in ('ksz-switch','ksz9477-switch','ksz9477','ksz_spi','ksz_i2c'):
        return None
    if first in LAN and driver.startswith('ksz'):
        return None
    parts = path.split('/')
    spi = [s for s in parts if re.fullmatch(r'spi\d+\.\d+', s)]
    i2c = [s for s in parts if re.fullmatch(r'\d+-[0-9a-f]{4}', s)]
    if first in KSZ:
        # The switch itself, not an upstream controller, must own the netdev.
        if parts[-1] in i2c:
            return first, 'I2C', parts[-1], source
        if parts[-1] not in spi:
            return None
    if len(spi) == 1 and not i2c:
        return first, 'SPI', spi[0], source
    return None


# Do not add totals to sub-counters, or Linux drops to hardware discards.
ALIASES = {
    'rx_crc_errors': ('rx_crc_err', 'rx_crc', 'rx_fcs_errors', 'rx_fcs'),
    'rx_symbol_errors': ('rx_symbol_err',),
    'rx_align_errors': ('rx_align_err',),
    'tx_late_collisions': ('tx_late_col',),
}
for key in ('rx_discards','tx_discards','rx_undersize','rx_oversize','rx_fragments',
            'rx_jabbers','rx_errors','tx_errors','rx_dropped','tx_dropped',
            'rx_missed_errors','rx_packets','tx_packets','rx_bcast','rx_mcast',
            'rx_ucast','tx_bcast','tx_mcast','tx_ucast','rx_total','tx_total','rx_hi','tx_hi','rx_mac_ctrl',
            'rx_pause','tx_pause','rx_64_or_less','rx_65_127','rx_128_255',
            'rx_256_511','rx_512_1023','rx_1024_1522','rx_1523_2000','rx_2001',
            'tx_deferred','tx_total_col','tx_exc_col','tx_single_col','tx_mult_col'):
    ALIASES[key] = ()
COUNTERS = tuple(k for label, aliases in ALIASES.items() for k in (label, *aliases))


def normalize(stats):
    normalized, conflicts = {}, []
    for label, aliases in ALIASES.items():
        values = {stats[k] for k in (label, *aliases)
                  if k in stats and type(stats[k]) is int and stats[k] >= 0}
        if len(values) == 1:
            normalized[label] = values.pop()
        elif values:
            conflicts.append(label)
    return normalized, conflicts


def examine(r):
    """Always derive results anew, including after pseudonymization."""
    checks = []
    def add(level, target, item, observation, action):
        checks.append(dict(level=level, target=target, item=item,
                           observation=observation, action=action))

    seen = set()
    if not r['ports']:
        add('未確認','DSA','IC','対象ポートなし','管理バス、DT、ドライバのバインド、sysfs を確認')
    for name, p in sorted(r['ports'].items()):
        model, bus = p.get('model'), p.get('bus')
        key = (p.get('device'), model, bus)
        if key not in seen:
            seen.add(key)
            known = model in MODELS and bus in BUS
            add('観測' if known else '未確認', key[0] or name, 'IC / 管理バス',
                f"{model} · {bus} · {p.get('evidence')}" if known else '識別情報なし',
                '基板の部品表と照合。実チップIDは未読' if known else 'Beta 5 で再採取')
            if bus == 'SPI':
                stats = r.get('spi', {}).get(key[0], {})
                values = [stats.get(k) for k in ('errors','timedout')]
                level = '要確認' if any(values) else '未確認' if None in values else '観測'
                add(level,key[0],'SPI 累計',' / '.join(str(v) if v is not None else '—' for v in values),
                    'errors / timedout。増加時は配線・クロック・CS を確認')
            elif bus == 'I2C':
                add('未確認',key[0],'I²C','バスエラー統計は対象外','アドレス設定と Linux ログを確認')
        if p.get('index') is None:
            add('未確認',name,'物理番号','対応不明','devlink と基板の対応表を照合')
        admin, link = p.get('admin'), p.get('link')
        if admin is False:
            add('確認',name,'管理状態','DOWN','未使用ポートか、起動設定を確認')
        elif admin is not True or link is None:
            add('未確認',name,'リンク','情報不足','ip link と ethtool を再確認')
        elif link is False:
            add('要確認',name,'リンク','管理 UP / リンク DOWN','相手側の電源、配線、PHY と交渉条件を確認')
        else:
            add('観測',name,'リンク','UP','通信可否は別途確認')
        vlans = p.get('vlans')
        if vlans is None:
            add('未確認',name,'VLAN','未取得','bridge vlan show と所属先を確認')
        elif sum(v['pvid'] for v in vlans.values()) > 1:
            add('要確認',name,'VLAN','複数 PVID','設定と採取時の変化を確認')
        mib, conflicts = normalize(p.get('stats') or {})
        p.update(mib=mib, mib_conflicts=conflicts)
        for label in conflicts:
            add('未確認',name,'MIB',label+' の別名間で値が不一致','生統計を確認。合算・差分対象外')
        for k, action in [('rx_crc_errors','ケーブル、対向 PHY と信号品質'),
                          ('rx_symbol_errors','対向 PHY と物理媒体'),
                          ('rx_align_errors','速度、PHY と MAC 間のタイミング'),
                          ('rx_discards','受信負荷とフィルタ条件'),
                          ('tx_discards','送信キューと輻輳'),
                          ('tx_late_collisions','Duplex と相手側設定')]:
            if mib.get(k, 0) > 0:
                add('要確認',name,'MIB 累計',f'{k} = {mib[k]}',action+'を確認。再採取して増分を比較')
        if 'rx_crc_errors' not in mib and 'rx_crc_errors' not in conflicts:
            add('未確認',name,'CRC','未取得','ethtool -S の対応項目を確認。ゼロとは扱わない')
    add('未確認','DSA','実転送','試験送信なし','対向側の受信記録で確認')
    r['doctor'] = checks
    return r
