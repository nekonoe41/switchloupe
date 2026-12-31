"""SwitchLoupe Community 1.0 Beta 5.1. Read-only acquisition and offline reports."""
import argparse,datetime as dt,hashlib,json,os,re,sys,tempfile
from pathlib import Path

VERSION='1.0.0-beta.5.1'
SCHEMA='switchloupe.community/1'
from doctor import COUNTERS, MODELS, BUS, EVIDENCE, KSZ, examine
SPI=('errors','timedout','messages','transfers')
FIELDS={'model':'IC','bus':'管理バス','link':'リンク','speed':'速度','duplex':'Duplex','autoneg':'自動交渉','bridge':'Bridge','protocol':'プロトコル','index':'物理ポート','admin':'管理状態','device':'機器'}
def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='microseconds')

def demo(fault=False, model="LAN9645x"):
    ports={}
    for i in range(1,4):
        ids=[100,200] if i==3 else [100 if i==1 or fault else 200]
        ports[f'lan{i}']=dict(device='spi0.0',model=model,bus='SPI',evidence='DEMO',index=i,bridge='br0',admin=True,
            link=not (i==2 and fault),speed='Unknown!' if i==2 and fault else '1000Mb/s',
            duplex='Full',autoneg='on',protocol='802.1Q',
            vlans={str(v):dict(pvid=i!=3,untagged=i!=3) for v in ids},
            stats=dict(rx_crc_errors=128 if i==3 and fault else 0,rx_packets=12500),
            ptp='hardware-receive',merge=None,qdisc=[{'kind':'mq'}])
    if model in KSZ:
        for i,p in enumerate(ports.values(),1):
            p['stats']=dict(rx_crc_err=p['stats']['rx_crc_errors'],
                            rx_align_err=4 if fault and i==3 else 0,
                            rx_discards=2 if fault and i==3 else 0)
    return dict(ports=ports,kernel='6.18.51-demo',boot_id='demo-boot',bsp='DEMO',
        spi={'spi0.0':dict(errors=0,timedout=0,messages=500)},warnings=[],
        fdb=[dict(mac='02:00:00:00:00:01',dev='lan1')],mdb=[])

def assess(r):
    findings=[]
    for name,p in r['ports'].items():
        if p.get('admin') is True and p.get('link') is False:
            findings.append(f'{name} は管理上 UP、リンクは Down。相手側・配線・PHY を確認。')
        if p.get('protocol')=='802.1ad' and str(p.get('model')).startswith('LAN9645'):
            findings.append(f'{name} は 802.1ad。BSP 2026.12 既知問題 DBB-1306 参照。対象版と実際のオフロードを別途確認。')
        if p.get('vlans') is None:
            findings.append(f'{name} の VLAN 情報は未取得。空の所属表とは区別してください。')
        counts=[f'{k}={v}' for k,v in (p.get('stats') or {}).items()
                if re.search('crc|fcs|error|drop|discard|miss|timeout|overrun',k,re.I) and type(v) is int and v>0]
        if counts:
            findings.append(f'{name} 累積値 '+', '.join(counts[:10])+'。現在の障害かは再採取して増分を確認。')
    for n,s in (r.get('spi') or {}).items():
        if any((s or {}).get(k,0) for k in ('errors','timedout')):
            findings.append(n+' で SPI エラーまたはタイムアウトの累積記録あり。')
    if not r['ports']:
        findings.append('対象 DSA ポート未検出。管理モード、SPI / I²C、DT、ドライバと権限を確認。')
    return findings

def prepare(r,mode):
    if not isinstance(r.get('ports'),dict): raise ValueError('ポート一覧を取得できません')
    partial=bool(r.get('warnings')) or any(any(p.get(k) is None for k in ('index','link','admin','stats','vlans')) for p in r['ports'].values())
    status='NO_DEVICE' if not r['ports'] else 'PARTIAL' if partial else 'COLLECTED'
    r.update(version=VERSION,schema=SCHEMA,time=now(),mode=mode,status=status,shared=False)
    r['findings']=assess(r)
    return examine(r)

def cleanstats(src,keys):
    if not isinstance(src,dict):return None
    return {k:src[k] for k in keys if type(src.get(k)) is int and src[k]>=0}

def share(r,names=None):
    # Reconstruct solely from allowed fields. Never copy warning, command or log text.
    names={} if names is None else names
    def alias(kind,x):
        if not x:return None
        table=names.setdefault(kind,{})
        if x not in table:table[x]=kind+str(len(table)+1)
        return table[x]
    out=dict(version=VERSION,shared=True,mode=r['mode'],status=r['status'],time='非公開',kernel='非公開',bsp='非公開',
        ports={},spi={},warnings=[],fdb_count=len(r['fdb']) if isinstance(r.get('fdb'),list) else None,
        mdb_count=len(r['mdb']) if isinstance(r.get('mdb'),list) else None)
    if r.get('warnings'):out['warnings']=[f"採取時の注意 {len(r['warnings'])} 件。原本で確認してください。"]
    for n,p in sorted(r['ports'].items()):
        d=dict(device=alias('SW',p.get('device')),bridge=alias('BR',p.get('bridge')),index=None,
            stats=cleanstats(p.get('stats'),COUNTERS),vlans=None,ptp=None,merge=None,qdisc=None)
        for key, allowed in [('model',MODELS),('bus',BUS),('evidence',EVIDENCE)]:
            if p.get(key) in allowed:
                d[key]=p[key]
        if type(p.get('index')) is int and 0<=p['index']<=8:d['index']=p['index']
        for k in ('admin','link'):d[k]=p[k] if type(p.get(k)) is bool else None
        for k,valid in [('duplex',['Full','Half','full','half']),('autoneg',['on','off']),('protocol',['802.1Q','802.1ad'])]:
            d[k]=p[k] if p.get(k) in valid else None
        d['speed']=p['speed'] if re.fullmatch(r'\d{1,6}(?:Mb/s|Gb/s| Mbps)',str(p.get('speed',''))) else None
        if isinstance(p.get('vlans'),dict):
            d['vlans']={v:{k:z.get(k) is True for k in ('pvid','untagged')} for v,z in p['vlans'].items()}
        out['ports'][alias('Port',n)]=d
    for n,s in (r.get('spi') or {}).items():
        out['spi'][alias('SW',n)]=cleanstats(s,SPI) or {}
    # Limit learning-table disclosure to a pseudonymous MAC-to-port map.
    out["learning"]=[]
    for entry in (r.get("fdb") or [])[:5000]:
        dev=entry.get("dev") or entry.get("ifname")
        mac=entry.get("mac")
        if dev in r["ports"] and isinstance(mac,str) and re.fullmatch(r"(?:[a-fA-F0-9]{2}:){5}[a-fA-F0-9]{2}",mac):
            vid=entry.get("vlan")
            out["learning"].append([alias("MAC",mac.lower()),alias("Port",dev),
                                    vid if type(vid) is int and 0<=vid<=4095 else None])
        if len(out["learning"])>=100:break
    out['findings']=assess(out)
    return examine(out)

def diff(a,b,same):
    lines=[]
    for key,label in [('kernel','Linux'),('bsp','OS 情報')]:
        if a.get(key)!=b.get(key):lines.append(label+' が変化')
    if not same:lines.append('同一起動・採取順を確認できないためカウンタ増分は未判定。')
    def counts(n,old,new):
        if not same:return
        for k,v in (new or {}).items():
            x=(old or {}).get(k)
            if type(x) is int and type(v) is int and x!=v:
                lines.append(f'{n} {k}　{x} → {v} '+(f'(+{v-x})' if v>x else 'リセット／周回の可能性、増分不明'))
    for n in sorted(set(a['ports'])|set(b['ports'])):
        x,y=a['ports'].get(n),b['ports'].get(n)
        if x is None or y is None:
            lines.append(n+(' が後の採取で未検出' if y is None else ' を新たに検出'))
            continue
        for k,label in FIELDS.items():
            if x.get(k)!=y.get(k):lines.append(f'{n} {label}　{x.get(k)} → {y.get(k)}')
        l,r=x.get('vlans'),y.get('vlans')
        if l is None or r is None:lines.append(n+' VLAN 比較不能')
        else:
            def tag(v):
                if v is None:return '—'
                return ('U' if v['untagged'] else 'T')+('/P' if v['pvid'] else '')
            for v in sorted(set(l)|set(r),key=int):
                if l.get(v)!=r.get(v):lines.append(f'{n} VID {v}　{tag(l.get(v))} → {tag(r.get(v))}')
        if all(x.get(k)==y.get(k) for k in ('device','index','model','bus')) and y.get('index') is not None:
            counts(n,x.get('mib'),y.get('mib'))
            if not b.get('shared'):
                extra={k:v for k,v in (y.get('stats') or {}).items() if k not in COUNTERS}
                counts(n,x.get('stats'),extra)
            if set(x.get('mib',{})) != set(y.get('mib',{})):
                lines.append(n+' 正規化 MIB 項目に欠測または変化あり')
            if x.get('mib_conflicts') or y.get('mib_conflicts'):
                lines.append(n+' 別名の値が不一致の項目は差分未判定')
        else:lines.append(n+' 対応不確定のため統計差分なし')
    for n,s in (b.get('spi') or {}).items():counts(n+' SPI',(a.get('spi') or {}).get(n),s)
    return lines or ['比較可能な項目に差分なし。']

def validate(r):
    if r.get('schema') not in (SCHEMA, 'switchctl.community/1') or r['mode'] not in ('LIVE','DEMO') or r['shared'] is not False or r['status'] not in ('COLLECTED','PARTIAL','NO_DEVICE'):
        raise ValueError('Community の原本 snapshot.json を指定してください')
    if dt.datetime.fromisoformat(r['time']).tzinfo is None:raise ValueError('採取時刻不明')
    for p in r['ports'].values():
        for v,z in (p.get('vlans') or {}).items():
            if not re.fullmatch('[0-9]{1,4}',v) or str(int(v))!=v or int(v)>4095 or any(type(z[k]) is not bool for k in ('pvid','untagged')):
                raise ValueError('VLAN 情報が不正')
    return r

def load(file):
    p=Path(file)
    if (p.parent/'INCOMPLETE').exists():raise ValueError('保存未完了のフォルダ')
    if p.stat().st_size>64*1024*1024:raise ValueError('64 MiB を超える入力')
    if p.name=='snapshot.json' and (p.parent/'SHA256SUMS').is_file():
        dig=hashlib.sha256(p.read_bytes()).hexdigest()
        if dig+'  snapshot.json' not in (p.parent/'SHA256SUMS').read_text().splitlines():
            raise ValueError('保存時の snapshot.json と一致しません')
    d=validate(json.loads(p.read_text(encoding='utf-8-sig')))
    d['schema']=SCHEMA  # Upgrade in memory, preserving the original acquisition version.
    d.pop('diff',None)
    d['findings']=assess(d)
    return examine(d)

def publish(r,folder,old=None):
    from report import render
    examine(validate(r))
    if old:
        examine(validate(old))
    names={}
    before=share(old,names) if old else None
    public=share(r,names)
    if old:
        if old['mode']!=r['mode']:raise ValueError('DEMO と実採取の混在は比較不可')
        same=bool(r.get('boot_id') and old.get('boot_id')==r['boot_id'] and
                  dt.datetime.fromisoformat(old['time'])<dt.datetime.fromisoformat(r['time']))
        r['diff']=diff(old,r,same)
        public['diff']=diff(before,public,same)
    data={'report.html':render(r),'FAE.html':render(public),'snapshot.json':json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False)}
    if len(data['snapshot.json'].encode())>64*1024*1024:raise ValueError('64 MiB を超える採取結果')
    data['SHA256SUMS']=''.join(hashlib.sha256(v.encode()).hexdigest()+'  '+k+'\n' for k,v in data.items())
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    if any(folder.iterdir()):raise ValueError('新しい空の保存先を指定してください')
    marker=folder/'INCOMPLETE'
    with marker.open('x') as f:f.write('Do not use')
    for k,v in data.items():
        with (folder/k).open('xb') as f:
            f.write(v.encode())
            f.flush()
            os.fsync(f.fileno())
        if (folder/k).read_bytes()!=v.encode():raise OSError('保存内容不一致')
    marker.unlink()

def main(argv=None):
    p=argparse.ArgumentParser(prog='switchloupe',description='SwitchLoupe Community Edition | Read-only Ethernet switch diagnostics',allow_abbrev=False)
    p.add_argument('--version',action='version',version=VERSION)
    sub=p.add_subparsers(dest='command',required=True)
    pre=sub.add_parser('preflight',help='KSZ9477 の採取環境を確認',allow_abbrev=False)
    group=pre.add_mutually_exclusive_group(required=True)
    group.add_argument('--ssh',metavar='HOST')
    group.add_argument('--local',action='store_true')
    mapping=sub.add_parser('map-port',help='KSZ9477 の接続・切断・復帰を照合',allow_abbrev=False)
    mapping.add_argument('snapshots',nargs=3,metavar='SNAPSHOT')
    pc=sub.add_parser('pcap',allow_abbrev=False,help='保存済み通信記録の比較')
    pc.add_argument('plan')
    for cmd in ('demo','diagnose','report','diff','selftest'):
        q=sub.add_parser(cmd,allow_abbrev=False)
        if cmd=='selftest':continue
        q.add_argument('--out',help='出力先（空フォルダ）')
        q.add_argument('--json',action='store_true',help='原本を標準出力にも表示')
        if cmd=='demo':
            q.add_argument('--model',choices=('LAN9645x',*KSZ),default='LAN9645x')
            q.add_argument('--case',choices=['normal','fault'],default='fault')
        if cmd=='diagnose':
            g=q.add_mutually_exclusive_group(required=True)
            g.add_argument('--ssh',metavar='HOST')
            g.add_argument('--local',action='store_true',help='対象 Linux 上で実行')
        if cmd=='report':q.add_argument('snapshot')
        if cmd=='diff':q.add_argument('previous');q.add_argument('snapshot')
    a=p.parse_args(argv)
    try:
        if a.command in ('preflight','map-port'):
            from bench import preflight, map_port
            if a.command=='preflight':
                result=preflight(a.ssh)
            else:
                result=map_port(*(load(f) for f in a.snapshots))
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return 0 if result['status'] in ('READY','CANDIDATE') else 3
        if a.command=='pcap':
            from captures import check
            h=check(a.plan)
            print(json.dumps(h,ensure_ascii=False,indent=2))
            return {'DEMO':0,'PASS':0,'FAIL':2,'UNKNOWN':3}[h['status']]
        if a.command=='selftest':
            with tempfile.TemporaryDirectory() as tmp:
                x=prepare(demo(),'DEMO')
                y=prepare(demo(True),'DEMO')
                publish(y,Path(tmp)/'test',x)
                if not any('VID 200' in s for s in y['diff']):raise RuntimeError('VLAN diff')
                if b'lan2' in (Path(tmp)/'test/FAE.html').read_bytes():raise RuntimeError('alias')
            print('PASS offline only | SwitchLoupe Community '+VERSION)
            return 0
        out=Path(a.out or ('SwitchLoupe-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')))
        old=None
        if a.command=='diagnose':
            from collector import collect
            r=prepare(collect(a.ssh,lambda msg:print(msg,file=sys.stderr,flush=True)),'LIVE')
        elif a.command=='demo':r=prepare(demo(a.case=='fault',a.model),'DEMO')
        else:
            r=load(a.snapshot)
            if a.command=='diff':old=load(a.previous)
        publish(r,out,old)
        print(json.dumps(r,ensure_ascii=False) if a.json else f"{r['mode']} / {r['status']}  {out.resolve()/'report.html'}")
        if not a.json:
            print("Bring-up Doctor | 実機未検証")
            for row in r['doctor']:
                print(" | ".join(str(v) for v in row.values()))
        return 0 if r['status']=='COLLECTED' else 3
    except Exception as exc:
        print('ERROR: '+str(exc),file=sys.stderr)
        return 4
