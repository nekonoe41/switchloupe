"""Local package consistency and smoke tests."""
from pathlib import Path
import hashlib,sys,zipfile,subprocess
root=Path(__file__).resolve().parent
def need(ok,text):
    if not ok:raise ValueError(text)
for line in (root/'SHA256SUMS').read_text().splitlines():
    digest,name=line.split('  ',1)
    need(hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,name)
with zipfile.ZipFile(root/'switchloupe.pyz') as z:
    need(set(z.namelist())=={'LICENSE','NOTICE.txt','community.py','assets/mark.png','collector.py','doctor.py','bench.py','report.py','captures.py','__main__.py'} and z.testzip() is None,'app')
print('PASS package files',flush=True)
subprocess.run([sys.executable,'-I','-S','-B','-X','utf8',str(root/'launch.py'),'selftest'],check=True)
