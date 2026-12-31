"""python -B build.py --dest NEW_FOLDER"""
from pathlib import Path
import argparse,sys,shutil,zipfile,hashlib,json
import community as c
src=Path(__file__).resolve().parent
def zip_entry(z,n,b):
    i=zipfile.ZipInfo(n,(2026,12,31,0,0,0))
    i.external_attr=0o100644<<16
    z.writestr(i,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=7)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--dest',required=True,type=Path)
    a=parser.parse_args()
    out=a.dest/'SwitchLoupe-Community'
    out.mkdir(parents=True)
    (out/'assets').mkdir()
    for name in ('switchloupe.ico','switchloupe.png','mark.png'):
        shutil.copyfile(src/'assets'/name,out/'assets'/name)
    for f in ['LICENSE','NOTICE.txt','Find-Python.cmd','Start.cmd','SwitchLoupe.ps1','Check-Windows.cmd','switchloupe.cmd','README.txt','Guide.html','Hardware.html','KSZ9477.html','launch.py','verify.py']:
        data=(src/f).read_bytes()
        if f.endswith(('.cmd','.txt')):data=data.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        (out/f).write_bytes(data)
    with zipfile.ZipFile(out/'switchloupe.pyz','x') as z:
        for f in ['LICENSE','NOTICE.txt','__main__.py','community.py','report.py','assets/mark.png','collector.py','doctor.py','bench.py','captures.py']:
            zip_entry(z,f,(src/f).read_bytes())
    for rel in ('ethernet.json','pcap/probe.json','pcap/probe-leak.json','pcap/tx.pcap',
                'pcap/rx.pcap','pcap/blocked.pcap','pcap/leak.pcap'):
        dst=out/'examples'/rel
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src/'examples'/rel,dst)
    normal=c.prepare(c.demo(False,'KSZ9477'),'DEMO')
    fault=c.prepare(c.demo(True,'KSZ9477'),'DEMO')
    for i,(key,r) in enumerate([('normal',normal),('fault',fault)]):
        r['time']=f'2026-12-31T00:0{i}:00+00:00'
        (out/'examples'/(key+'.json')).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')
    c.publish(fault,a.dest/'demo',normal)
    for k,name in [('FAE','FAE-DEMO'),('report','DEMO')]:
        shutil.copyfile(a.dest/'demo'/(k+'.html'),out/(name+'.html'))
    (out/'SHA256SUMS').write_bytes(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.relative_to(out).as_posix()+'\n' for f in sorted(out.rglob('*')) if f.is_file()).encode())
    with zipfile.ZipFile(a.dest/'SwitchLoupe-CE-1.0-Beta5.1-Portable.zip','x') as z:
        for f in sorted(out.rglob('*')):
            if f.is_file():zip_entry(z,f.relative_to(a.dest).as_posix(),f.read_bytes())
if __name__=='__main__':main()
