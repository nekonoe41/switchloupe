from pathlib import Path
import json,tempfile,copy,unittest,io,contextlib
from unittest.mock import patch
import community as c, collector, captures
from test_collect import sample

class CE(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work=Path(temp.name)
        self.d=self.work/'顧客 & board'
        self.a=c.prepare(c.demo(),'DEMO')
        self.b=c.prepare(c.demo(True),'DEMO')
        self.a['time']='2025-01-01T00:00:00+00:00'

    def call(self,expected,*argv):
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf),contextlib.redirect_stderr(buf):
            code=c.main([*argv,'--out',str(self.d)])
        self.assertEqual(code,expected,buf.getvalue()[:500])
        return buf.getvalue()

    def test_previous_snapshot(self):
        f=self.work/'previous.json'
        previous=dict(self.b,schema='switchctl.community/1',version='1.0.0-beta.3')
        f.write_text(json.dumps(previous),encoding='utf-8')
        saved=f.read_bytes()
        self.call(0,'report',str(f))
        self.assertEqual(f.read_bytes(),saved)
        migrated=c.load(self.d/'snapshot.json')
        self.assertEqual(migrated['schema'],'switchloupe.community/1')
        self.assertEqual(migrated['version'],previous['version'])
        self.assertEqual(migrated['time'],previous['time'])

    def test_unknown_schema(self):
        for schema in ('switchloupe.community/2','unknown',None):
            with self.assertRaises(ValueError):
                c.validate(dict(self.a,schema=schema))

    def test_live_mock(self):
        with patch.object(collector,'_query',return_value=sample().decode()):
            self.call(0,'diagnose','--ssh','tester')
        r=c.load(self.d/'snapshot.json')
        self.assertEqual(r['mode'],'LIVE')
        self.assertTrue(r['ports']['lan1']['vlans']['100']['pvid'])
        self.assertIn('U/P',(self.d/'report.html').read_text(encoding='utf-8'))
        self.assertNotIn('02:00:',(self.d/'FAE.html').read_text(encoding='utf-8'))

    def test_empty(self):
        with patch.object(collector,'_query',return_value=sample(**{'port.lan1':None}).decode()):
            self.call(3,'diagnose','--ssh','tester')
        self.assertEqual(c.load(self.d/'snapshot.json')['status'],'NO_DEVICE')

    def test_partial(self):
        with patch.object(collector,'_query',return_value=sample(vlans=None).decode()):
            self.call(3,'diagnose','--ssh','tester')
        self.assertIsNone(c.load(self.d/'snapshot.json')['ports']['lan1']['vlans'])

    def test_privacy_and_comparison(self):
        for r in (self.a,self.b):
            x='CustomerPrivate'
            r.update(tools=x,boot_id=x,kernel=x,bsp=x,warnings=[x],findings=[x],mdb=[dict(address=x)])
            p=r['ports'].pop('lan1')
            r['ports'][x]=p
            p.update(driver=x,bridge=x,device=x,ptp=x,merge=x,duplex=x,speed=x,autoneg=x,qdisc=[x])
            p['stats']['rx_errors_'+x]=321
            r['spi'][x]={x:123}
        c.publish(self.b,self.d,self.a)
        full=(self.d/'report.html').read_text(encoding='utf8')
        s=(self.d/'FAE.html').read_text(encoding='utf8')
        self.assertIn('CustomerPrivate',full)
        for value in ['CustomerPrivate','02:00:00:00:00:01','lan1','lan2','spi0.0','br0','2025-01-01']:
            self.assertNotIn(value,s)
        for value in ['Port1','VID 200','+128','DEMO']:self.assertIn(value,s)

    def test_fdb_alias(self):
        self.a["fdb"]*=2
        self.a["fdb"][1]=dict(self.a["fdb"][0],dev="lan2")
        self.assertEqual(c.share(self.a)["learning"],[["MAC1","Port1",None],["MAC1","Port2",None]])

    def test_reboot(self):
        self.b['boot_id']='different'
        c.publish(self.b,self.d,self.a)
        self.assertFalse(any('+128' in z for z in self.b['diff']))

    def test_reset(self):
        self.a['ports']['lan3']['stats']['rx_crc_errors']=1024
        c.publish(self.b,self.d,self.a)
        self.assertTrue(any('増分不明' in z for z in self.b['diff']))

    def test_no_mix(self):
        self.b['mode']='LIVE'
        with self.assertRaises(ValueError):c.publish(self.b,self.d,self.a)

    def test_malformed_vlan(self):
        self.a['ports']['lan2']['vlans']['Secret']=dict(pvid=False,untagged=True)
        with self.assertRaises(ValueError):c.publish(self.a,self.d)

    def test_html(self):
        self.b['ports']['lan1']['ptp']='<script>bad()</script>'
        c.publish(self.b,self.d)
        txt=(self.d/'report.html').read_text(encoding='utf8')
        self.assertIn('&lt;script&gt;',txt)
        self.assertNotIn('<script',txt)

    def test_interruption(self):
        with patch.object(c.os,'fsync',side_effect=OSError('disk')):
            self.call(4,'demo')
        self.assertTrue((self.d/'INCOMPLETE').is_file())
        with self.assertRaises(ValueError):c.load(self.d/'snapshot.json')

    def test_changed(self):
        self.call(0,'demo')
        f=self.d/'snapshot.json'
        f.write_bytes(f.read_bytes()+b' ')
        with self.assertRaises(ValueError):c.load(f)

    def test_no_overwrite(self):
        self.call(0,'demo')
        before=(self.d/'snapshot.json').read_bytes()
        self.call(4,'demo')
        self.assertEqual((self.d/'snapshot.json').read_bytes(),before)

    def test_unsupported(self):
        for arg in ['apply','recover','plan','hil','--tas','--registers','--commit','--acceptance']:
            with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as e:
                c.main([arg])
            self.assertEqual(e.exception.code,2)

    def test_ad(self):
        self.b['ports']['lan1']['protocol']='802.1ad'
        self.assertTrue(any('DBB-1306' in z for z in c.assess(self.b)))

    def test_pcap_observation(self):
        root=Path(__file__).resolve().parent/'examples'/'pcap'
        for f,answer in [('probe','UNKNOWN'),('probe-leak','FAIL')]:
            plan=json.loads((root/(f+'.json')).read_text())
            plan.pop('simulated')
            # The blocked demo is header-only and cannot substantiate real isolation.
            self.assertEqual(captures._offline(plan,root)['status'],answer)
