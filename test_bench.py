import copy
import json
import unittest
from unittest.mock import patch
import bench
from test_doctor import acquire


class Bench(unittest.TestCase):
    def setUp(self):
        self.a=acquire()
        self.b=copy.deepcopy(self.a)
        self.c=copy.deepcopy(self.a)
        for i,r in enumerate((self.a,self.b,self.c)):
            r['time']=f'2026-12-31T10:00:0{i}+00:00'
        self.b['ports']['lan1']['link']=False

    def check(self,expected='UNKNOWN'):
        r=bench.map_port(self.a,self.b,self.c)
        self.assertEqual(r['status'],expected)
        return r

    def test_candidate(self):
        r=self.check('CANDIDATE')
        self.assertEqual((r['interface'],r['index']),('lan1',1))

    def test_fails_to_return(self):
        self.c['ports']['lan1']['link']=False
        self.check()

    def test_same_time(self):
        self.b['time']=self.a['time']
        self.check()

    def test_reboot(self):
        self.b['boot_id']='different'
        self.check()

    def test_disabled_port(self):
        for r in (self.a,self.b,self.c):
            r['ports']['lan1']['admin']=False
        self.check()

    def test_demo(self):
        self.c['mode']='DEMO'
        self.check()

    def test_moved(self):
        self.b['ports']['lan1']['device']='spi2.0'
        self.check()

    def test_duplicate(self):
        for r in (self.a,self.b,self.c):
            r['ports']['lan2']=dict(self.a['ports']['lan1'])
        self.check()

    def test_two_changes(self):
        for r in (self.a,self.b,self.c):
            r['ports']['lan2']=dict(r['ports']['lan1'],index=2)
        self.check()

    def test_missing(self):
        self.b['ports']['lan1']['link']=None
        self.check()
        self.b['ports'].clear()
        self.check()

    def test_shifted_vlan(self):
        self.c['ports']['lan1']['vlans']={}
        self.check()

    def test_busybox(self):
        fake={'tools':'bridge','links':'BusyBox','vlans':None,'boot':'x','sysfs':'',
              'port.lan1':'/sys/spi1.0|ksz-switch|microchip,ksz9477;'}
        with patch('collector._sections',return_value=fake),patch('collector._query'):
            result=bench.preflight('evb')
        self.assertEqual(result['status'],'BLOCKED')
        self.assertTrue(any('ip -j' in b for b in result['blockers']))

    def test_missing_crc(self):
        fake={'tools':'','links':'[{"ifname":"lan1"}]','vlans':'[{"ifname":"lan1"}]',
              'boot':'x','sysfs':'','port.lan1':'/sys/spi1.0|ksz-switch|microchip,ksz9477;'}
        with patch('collector._sections',return_value=fake),patch('collector._query'):
            result=bench.preflight('evb')
        self.assertEqual(result['status'],'REVIEW')
        self.assertFalse(result['ports'][0]['crc_present'])
        self.assertNotIn('boot',json.dumps(result))
