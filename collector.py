"""Community Edition. Read-only LAN9645x and KSZ Linux DSA observations.

Only a fixed query script goes to the target. No remote Python or extra driver
is required. The script does not upload files, change settings or send probes.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
from doctor import identify, KSZ

# The target's native shell handles the entire batch in one session. No user
# input is substituted into this script. Preserve command status per section.
_QUERY = r"""
export LC_ALL=C PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin:/usr/local/sbin
start() { printf '\n@@CE %s\n' "$1"; }
end() { printf '\n@@RC %s\n' "$1"; }
start boot
cat /proc/sys/kernel/random/boot_id
end $?
start kernel
uname -r
end $?
start os
grep -E '^(ID|VERSION_ID|BUILD_ID|PRETTY_NAME)=' /etc/os-release
end $?
start versions
for t in ip bridge devlink tc ethtool; do
 if command -v "$t" >/dev/null; then
   case "$t" in
     ethtool) v=$(ethtool --version | head -n 1);;
     *) v=$("$t" -V | head -n 1);;
   esac
   printf '%s=%s\n' "$t" "$v"
 else
   printf '%s=missing\n' "$t"
 fi
done
end $?
start links
ip -j -d link show
end $?
start devlink
devlink -j port show
end $?
start vlans
bridge -j vlan show
end $?
start fdb
bridge -j fdb show
end $?
start mdb
bridge -j mdb show
end $?
for n in /sys/class/net/*; do
 test -L "$n/device" || continue
 d=$(readlink -f "$n/device") || continue
 drv=$(readlink -f "$d/driver")
 c=$(tr '\000' ';' < "$d/of_node/compatible")
 case "$c ${drv##*/}" in
   *lan9645[x579]*|microchip,ksz9477*|microchip,ksz9567*|microchip,ksz9897*) ;;
   *) continue ;;
 esac
 name=${n##*/}
 case "$name" in
   -*|.*|*[!A-Za-z0-9_.-]*) continue ;;
 esac
 start "port.$name"
 idx=$(cat "$n/phys_port_name")
 printf '%s|%s|%s|%s\n' "$d" "${drv##*/}" "$c" "$idx"
 end $?
 start "status.$name"
 ethtool "$name"
 end $?
 start "stats.$name"
 ethtool -S "$name"
 end $?
 start "ptp.$name"
 ethtool -T "$name"
 end $?
 start "merge.$name"
 ethtool --show-mm "$name"
 end $?
 start "qdisc.$name"
 tc -j -s qdisc show dev "$name"
 end $?
done
for spi in /sys/bus/spi/devices/spi*.*; do
 test -d "$spi/statistics" || continue
 start "spi.${spi##*/}"
 for k in errors timedout messages transfers bytes_rx bytes_tx; do
   val=$(cat "$spi/statistics/$k") && printf '%s=%s\n' "$k" "$val"
 done
 end 0
done
start vlans_final
bridge -j vlan show
end $?
start final
ip -j -d link show
end $?
start reboot
cat /proc/sys/kernel/random/boot_id
end $?
printf '\n@@DONE\n'
"""


def _query(host, script=_QUERY):
    if host is None:
        if not sys.platform.startswith("linux"):
            raise ValueError("Windows では SSH 接続先を指定してください")
        cmd = ["/bin/sh", "-s"]
    else:
        if not isinstance(host, str) or not re.fullmatch(
            r"(?:[A-Za-z0-9_][A-Za-z0-9_.-]*@)?[A-Za-z0-9][A-Za-z0-9_.-]*", host
        ):
            raise ValueError("SSH 先は user@host または登録済みの別名を指定")
        ssh = ("ssh" if os.name != "nt" else
               os.path.join(os.environ["SystemRoot"], "System32", "OpenSSH", "ssh.exe"))
        cmd = [ssh, "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
               "-o", "ClearAllForwardings=yes", "-o", "ConnectTimeout=8",
               host, "sh -s"]
    try:
        p = subprocess.run(cmd, input=script.encode("ascii"), capture_output=True,
                           timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as exc:
        raise ValueError("90 秒以内に応答なし。接続先と機器の負荷を確認") from exc
    except OSError as exc:
        raise ValueError("OpenSSH または Linux sh を起動できません") from exc
    if p.returncode:
        raise ValueError("採取失敗。接続先・SSH の既知ホストと鍵認証・sh の利用権限を確認")
    if re.search(rb"interrupted|truncated|dump inconsistent", p.stderr, re.I):
        raise ValueError("Linux の状態取得が中断しました。再採取してください")
    return p.stdout.decode("utf-8", "replace")


def _sections(text):
    result = {}
    if not text.rstrip().endswith("@@DONE"):
        raise ValueError("採取が中断しました")
    for chunk in text.split("\n@@CE ")[1:]:
        key, _, value = chunk.partition("\n")
        data, ending, code = value.rpartition("\n@@RC ")
        if not ending or key in result or not re.match(r"^\d+\n", code):
            raise ValueError("採取結果の形式が不正です")
        result[key] = data.strip() if code.splitlines()[0] == "0" else None
    return result


def _vlans(rows, name):
    matches = [row for row in rows if row.get("ifname") == name]
    if not matches:
        return None
    table = {}
    for row in matches:
        if not isinstance(row.get("vlans"), list):
            return None
        for item in row["vlans"]:
            lo = int(item["vlan"])
            hi = int(item.get("vlanEnd", item.get("vlan_end", lo)))
            flags = item.get("flags", [])
            if not 0 <= lo <= hi <= 4095 or not isinstance(flags, list):
                return None
            for vid in range(lo, hi + 1):
                if str(vid) in table:
                    return None
                table[str(vid)] = dict(pvid="PVID" in flags, untagged="Egress Untagged" in flags)
    return table


def _index(devlink, name, phys):
    candidates = []
    for path, entry in devlink.items():
        if not isinstance(entry, dict) or entry.get("netdev") != name:
            continue
        if entry.get("flavour") not in (None, "physical"):
            return None
        candidates.append(str(entry.get("port", path.split("/")[-1])))
    if len(candidates) > 1:
        return None
    if re.fullmatch(r"p?[0-9]+", phys):
        candidates.append(phys.lstrip("p"))
    if len(set(candidates)) == 1 and re.fullmatch("[0-8]", candidates[0]):
        return int(candidates[0])
    return None


def parse_stats(raw):
    stats = {}
    duplicates = set()
    for label, value in re.findall(
            r"(?m)^[ \t]*([^:\n]+):[ \t]*([0-9]+)[ \t]*$", raw or ""):
        label = label.strip()
        if label in stats:
            duplicates.add(label)
        stats[label] = int(value)
    for label in duplicates:
        del stats[label]
    return stats, duplicates


def collect(host, progress=None):
    """host=None runs on a Linux target. A hostname selects OpenSSH."""
    say = progress or (lambda detail: None)
    say("Linux DSA 診断情報を収集中（最大 90 秒）")
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    data = _sections(_query(host))
    say("ポート・VLAN・統計を整理中")
    warnings = []
    if data.get("boot") != data.get("reboot"):
        raise ValueError("採取中に再起動または個体変更の可能性。再採取してください")
    for key in ("boot", "kernel", "os", "versions"):
        if not data.get(key):
            warnings.append(key + " 未取得")

    def parsed(key, kind=list):
        try:
            value = json.loads(data.get(key) or "")
            if isinstance(value, kind) and (kind is not list or all(isinstance(v, dict) for v in value)):
                return value
        except (ValueError, RecursionError):
            pass
        warnings.append(key + " 未取得・形式不明")
        return None

    def links(key):
        items = parsed(key)
        if items is None or any("ifname" not in p for p in items):
            raise ValueError("ip -j -d link show 失敗。iproute2 と権限を確認")
        return {p["ifname"]: p for p in items}

    initial, final = links("links"), links("final")
    devlink = (parsed("devlink", dict) or {}).get("port")
    if not isinstance(devlink, dict):
        devlink = {}
        warnings.append("devlink の対応表なし。物理ポート名だけを参照")
    vlan_rows = parsed("vlans")
    final_vlans = parsed("vlans_final")
    ports = {}
    spi = {}
    for key, line in data.items():
        if not key.startswith("port.") or not line:
            continue
        name = key[5:]
        fields = line.split("|")
        if len(fields) != 4 or name not in initial or name not in final:
            raise ValueError("ポート一覧が不整合。再採取してください")
        path, driver, compat, phys = fields
        identity = identify(path, driver, compat)
        if identity is None:
            warnings.append(name + " 型番・ドライバ・バスの対応未確認のため除外")
            continue
        model, bus, device, evidence = identity
        if any(q['device'] == device and q['model'] != model for q in ports.values()):
            raise ValueError("同一デバイスで型番不一致。DT とバス経路を確認")
        if bus == "SPI" and device not in spi:
            spi[device] = {k: int(v) for k,v in re.findall(
                r"(?m)^([a-z_]+)=(\d+)$", data.get("spi." + device) or "")}
            if "errors" not in spi[device]:
                warnings.append(device + " SPI エラー統計未取得")
        first, last = initial[name], final[name]
        bridge = last.get("master")
        info = final.get(bridge, {}).get("linkinfo", {})
        if info.get("info_kind") != "bridge":
            if bridge:
                warnings.append(name + " master は bridge と確認できません")
            bridge = None
        proto = (info.get("info_data") or {}).get("vlan_protocol") if bridge else None
        proto = {"802.1q":"802.1Q", "802.1ad":"802.1ad"}.get(str(proto).lower())
        if bridge and not proto:
            warnings.append(name + " bridge の VLAN protocol 未報告")
        flags = last.get("flags")
        admin = "UP" in flags if isinstance(flags, list) else None
        status = data.get("status." + name) or ""
        attr = dict(re.findall(r"(?m)^\s*(Speed|Duplex|Auto-negotiation|Link detected):[ \t]*([^\n]+)",status))
        carrier = {"yes":True, "no":False}.get(attr.get("Link detected"))
        if isinstance(flags,list) and admin:
            lower = "LOWER_UP" in flags
            if carrier is not None and carrier != lower:
                warnings.append(name + " carrier 情報不一致")
                carrier = None
            else:
                carrier = lower
        if any(first.get(k) != last.get(k) for k in ("ifindex","master","flags","address")):
            raise ValueError(name + " の状態が採取中に変化。再採取してください")
        try:
            vlans = _vlans(vlan_rows or [], name)
            last_vlans = _vlans(final_vlans or [], name)
        except (ValueError, TypeError, KeyError, AttributeError):
            vlans = last_vlans = None
        if vlans is not None and last_vlans is not None and vlans!=last_vlans:
            raise ValueError(name+" の VLAN が採取中に変化。再採取してください")
        if last_vlans is None:
            vlans = None
        if vlans is None:
            warnings.append(name + " VLAN 行なし・形式不明")
        stats, duplicates = parse_stats(data.get("stats."+name))
        if duplicates:
            warnings.append(name + " 重複 MIB 項目を除外")
        index = _index(devlink, name, phys)
        if model in KSZ and index is not None and index > 6:
            index = None
        if index is None:
            warnings.append(name + " 物理番号が不明または不整合")
        required = ("status","stats") if model in KSZ else ("status","stats","ptp","merge")
        missing = [k for k in required if not data.get(k+"."+name)]
        if missing:
            warnings.append(name + " 未取得 " + ", ".join(missing))
        ports[name] = dict(device=device, model=model, bus=bus, evidence=evidence, index=index, bridge=bridge, driver=driver,
                           admin=admin, link=carrier, speed=attr.get("Speed",""),
                           duplex=attr.get("Duplex",""), autoneg=attr.get("Auto-negotiation",""),
                           protocol=proto, vlans=vlans, stats=stats or None,
                           ptp=data.get("ptp."+name), merge=data.get("merge."+name),
                           qdisc=parsed("qdisc."+name))
    if not ports:
        warnings.append("対象の DSA ポートを検出できません。SPI / I²C・DT・ドライバ・sysfs を確認")
    for p in ports.values():
        if p["index"] is not None and sum(q["device"] == p["device"] and q["index"] == p["index"]
                                           for q in ports.values()) > 1:
            raise ValueError("物理ポート番号が重複。対応表を確認してください")
    bridges = {p["bridge"] for p in ports.values() if p["bridge"]}

    def relevant(key):
        rows = parsed(key)
        if rows is None:
            return None
        # iproute2 releases produce both flat rows and bridge MDB containers.
        selected = []
        for group in rows:
            entries = group.get("mdb", [group]) if key == "mdb" else [group]
            if not isinstance(entries, list) or not all(isinstance(x, dict) for x in entries):
                warnings.append(key + " 形式不明")
                return None
            for x in entries:
                if (x.get("ifname") in ports or x.get("dev") in ports or x.get("port") in ports
                        or x.get("dev", group.get("dev")) in bridges or x.get("master") in bridges):
                    selected.append(x)
        return selected

    return dict(kernel=data.get("kernel") or "", boot_id=data.get("boot") or "",
                bsp=data.get("os") or "", tools=data.get("versions") or "", started=started,
                ports=ports, spi=spi, fdb=relevant("fdb"), mdb=relevant("mdb"), warnings=warnings)
