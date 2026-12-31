"""Host regression over the extracted release package. No external connections."""
import sys,zipfile,tempfile,subprocess,hashlib,json,re,os,ast
from html.parser import HTMLParser
from pathlib import Path
source=Path(__file__).resolve().parent
if not __debug__: raise RuntimeError('Run checks without -O')
pkg=Path(sys.argv[1]).resolve()
class Inspect(HTMLParser):
    def handle_starttag(self,tag,attrs):
        assert tag not in ('script','iframe','object','form','link'),tag
        if tag=='img':
            src=dict(attrs)['src']
            assert src==expected_mark, 'Unexpected image source'
            self.marks+=1
        link=dict(attrs).get('href')
        if link and not link.startswith('https://'):assert (folder/link).is_file(),link
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
print('Host',sys.platform,sys.version.split()[0])
print(pkg.name,pkg.stat().st_size,sha(pkg))
with tempfile.TemporaryDirectory(prefix='SwitchLoupe 評価 & ') as t:
    dest=Path(t)
    with zipfile.ZipFile(pkg) as z:
        assert not z.testzip()
        assert len(z.namelist())==len(set(n.lower() for n in z.namelist()))
        z.extractall(dest)
    folder=dest/'SwitchLoupe-Community'
    sums={line[66:]:line[:64] for line in (folder/'SHA256SUMS').read_text().splitlines()}
    def check():
        assert sums=={p.relative_to(folder).as_posix():sha(p) for p in folder.rglob('*') if p.is_file() and p!=folder/'SHA256SUMS'}
    assert (folder/'LICENSE').read_bytes()==(source/'LICENSE').read_bytes()
    assert not any(n.lower().startswith('runtime/') or n.lower().endswith(('.exe','.dll','.pyd','.so','.whl','.zip','.pyc')) for n in sums)
    assert 'Copyright (c) 2026, nekonoe41' in (folder/'LICENSE').read_text()
    for entry in ('Check-Windows.cmd','Start.cmd','switchloupe.cmd'):
        assert 'Find-Python.cmd' in (folder/entry).read_text()
    print('PASS BSD identity, external Python launchers and runtime exclusion')
    check()
    print('PASS manifest',len(sums),'entries')
    assert (folder/'SwitchLoupe.ps1').read_bytes().startswith(b'\xef\xbb\xbf')
    for name in ('SwitchLoupe.ps1','switchloupe.cmd'):
        assert 'launch.py' in (folder/name).read_text(encoding='utf-8-sig')
    with zipfile.ZipFile(folder/'switchloupe.pyz') as z:
        assert set(z.namelist())=={'LICENSE','NOTICE.txt','__main__.py','community.py','report.py','assets/mark.png','collector.py','doctor.py','bench.py','captures.py'}
        for name in z.namelist():
            raw=z.read(name)
            assert raw==(source/name).read_bytes()
            if name.endswith('.py'): ast.parse(raw)
            assert not any(x in raw for x in [b'socket.socket',b'/sys/kernel/debug',b'swctl_replay',b'--commit',b'--registers',b'--execute',b'--acceptance',b'--tas'])
    assert not any(x in sums for x in ['SwitchLoupe.exe','Check-SD.cmd'])
    print('PASS code matches CE source, no RC3 binary or configuration entry points')
    def run(*args,entry='launch.py',rc=0):
        p=subprocess.run([sys.executable,'-I','-S','-B','-X','utf8',str(folder/entry),*list(map(str,args))],cwd=dest,capture_output=True,timeout=35)
        assert p.returncode==rc,(args,p.returncode,p.stderr[:400])
        print("PASS",entry,args[0] if args else "default",rc)
        return p.stdout.decode()
    run(entry='verify.py')
    run('selftest',entry='switchloupe.pyz')
    assert run('--version').strip()=='1.0.0-beta.5.1'
    if os.name=='nt':
        def via_cmd(entry, args, runtime, expected):
            env=dict(os.environ,SWITCHLOUPE_PYTHON=runtime)
            result=subprocess.run([os.environ['COMSPEC'],'/d','/c',entry,*args],cwd=folder,
                env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=60)
            assert result.returncode==expected,(entry,result.stdout,result.stderr)
        via_cmd('switchloupe.cmd',['selftest'],str(dest/'missing.exe'),4)
        via_cmd('switchloupe.cmd',['selftest'],sys.executable,0)
        via_cmd('Check-Windows.cmd',[],sys.executable,0)
        print('PASS Windows explicit Python, missing runtime and GUI demo')
    else:
        print('SKIP Windows CMD, PowerShell and GUI tests on this host')
    for key in ('apply','recover','hil','plan','--registers','--tas','--execute','--commit','--acceptance'):
        run(key,rc=2)
    run('diagnose',rc=2)
    run('preflight',rc=2)
    run('preflight','--ssh','-invalid',rc=2)
    run('preflight','--ssh=-invalid',rc=4)
    run('map-port',rc=2)
    run('demo','--out','テスト A')
    run('demo','--out','テスト A',rc=4)
    a=folder/'examples'
    demo=[a/(k+'.json') for k in ['normal','fault','normal']]
    assert json.loads(run('map-port',*demo,rc=3))['status']=='UNKNOWN'
    fixtures=[]
    for i in range(3):
        doc=json.loads(demo[0].read_text(encoding='utf8'))
        doc.update(mode='LIVE',time=f'2026-12-01T00:00:0{i}+00:00')
        for p in doc['ports'].values():
            p['evidence']='DT'
        doc['ports']['lan2']['link']=i!=1
        f=dest/f'mock-{i}.json'
        f.write_text(json.dumps(doc),encoding='utf8')
        fixtures.append(f)
    match=json.loads(run('map-port',*fixtures))
    assert match['status']=='CANDIDATE' and match['interface']=='lan2'
    print('PASS synthetic link cycle and DEMO rejection')
    run('report',a/'normal.json','--out','out')
    x=json.loads(run('diff',a/'normal.json',a/'fault.json','--out','比較','--json'))
    assert any('+128' in s for s in x['diff'])
    for orig,new in [('DEMO','report'),('FAE-DEMO','FAE')]:
        assert sha(folder/(orig+'.html'))==sha(dest/'比較'/(new+'.html'))
    shared=(folder/'FAE-DEMO.html').read_text(encoding='utf8')
    assert all(x not in shared for x in ['lan1','lan2','02:00:00','spi0.0','br0'])
    for expected in ('Bring-up Doctor','KSZ9477','rx_crc_errors','rx_align_errors','rx_discards','+128','+4','+2'):
        assert expected in shared,expected
    for sku in ('KSZ9477','KSZ9567','KSZ9897','LAN9645x'):
        doc=json.loads(run('demo','--model',sku,'--json','--out',sku))
        assert doc['ports']['lan3']['model']==sku and doc['doctor']
        assert doc['ports']['lan3']['mib']['rx_crc_errors']==128
    run('demo','--model','LAN9372',rc=2)
    print('PASS demo selection, normalized FAE counters and doctor checks')
    assert 'MAC1' in shared and 'Port1' in shared
    for case,status in [('probe','PASS'),('probe-leak','FAIL')]:
        h=json.loads(run('pcap',a/'pcap'/(case+'.json')))
        assert h['status']=='DEMO' and any(r['name']=='isolated/block' and status in r['detail'] for r in h['checks'])
    import base64
    for name in ('switchloupe.ico','switchloupe.png','mark.png'):
        assert sha(folder/'assets'/name)==sha(source/'assets'/name)
    embedded = 'data:image/png;base64,'+base64.b64encode((folder/'assets/mark.png').read_bytes()).decode()
    for f in folder.glob('*.html'):
        expected_mark=embedded if 'DEMO' in f.name else 'assets/mark.png'
        p=Inspect()
        p.marks=0
        p.feed(f.read_text(encoding='utf-8'))
        p.close()
        assert p.marks==1 and 'SwitchLoupe' in f.read_text(encoding='utf-8')
    print('PASS logo, offline reports and guide assets')
    check()
    print('PASS guide links, reports, FAE aliases, demo vs regenerated outputs, manifest after tests')
    print('No browser rendering, SSH session, board or live traffic tests.')
