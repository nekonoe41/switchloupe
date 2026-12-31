import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import collector
import community as c
import doctor
from test_collect import sample


def acquire(model='ksz9477', path='spi1.0', driver='ksz-switch', suffix='', **overrides):
    fields = {'port.lan1': f'/sys/devices/{path}|{driver}|microchip,{model};{suffix}|p1',
              'stats.lan1': 'rx_crc_err: 128\nrx_align_err: 4\nrx_discards: 2',
              'spi.spi1.0':'errors=0\ntimedout=0', 'merge.lan1':None, 'ptp.lan1':None}
    fields.update(overrides)
    with patch.object(collector, '_query', return_value=sample(**fields).decode()):
        return c.prepare(collector.collect('mock'), 'LIVE')


class Doctor(unittest.TestCase):
    def test_ksz(self):
        for model in doctor.KSZ:
            for bus,path,drv in [('SPI','spi1.0','ksz-switch'),('I2C','i2c-4/4-005f','ksz9477-switch')]:
                r=acquire(model.lower(),path,drv)
                p=r['ports']['lan1']
                self.assertEqual((p['model'],p['bus'],p['evidence']),(model,bus,'DT'))
                self.assertEqual(r['status'],'COLLECTED')
                self.assertEqual(bool(r['spi']),bus=='SPI')
                self.assertEqual(p['mib'],dict(rx_crc_errors=128,rx_align_errors=4,rx_discards=2))
                self.assertEqual(c.share(r)['ports']['Port1']['mib'],p['mib'])

    def test_no_guess(self):
        for r in [acquire('ksz94770'),acquire('lan9372'),acquire('ksz9893'),
                  acquire('ksz9477',driver='other'),acquire(path='platform'),
                  acquire(suffix='microchip,ksz9567;'),acquire('lan9372',suffix='microchip,ksz9477;')]:
            self.assertEqual(r['status'],'NO_DEVICE')
            self.assertEqual(r['doctor'][0]['level'],'未確認')

    def test_lan(self):
        for model in doctor.LAN:
            self.assertEqual(acquire(model.lower()+'-switch',driver='lan9645x-switch')['ports']['lan1']['model'],model)

    def test_bad_index(self):
        r=acquire(devlink=None,**{'port.lan1':'/sys/spi0.0|ksz-switch|microchip,ksz9477;|p7'})
        self.assertIsNone(r['ports']['lan1']['index'])
        self.assertEqual(r['status'],'PARTIAL')

    def test_conflict(self):
        r=acquire(**{'stats.lan1':'rx_crc_err: 2\nrx_crc_errors: 3\nrx_align_err: 0'})
        for p in [r['ports']['lan1'],c.share(r)['ports']['Port1']]:
            self.assertNotIn('rx_crc_errors',p['mib'])
            self.assertEqual(p['mib_conflicts'],['rx_crc_errors'])
            self.assertEqual(p['mib']['rx_align_errors'],0)

    def test_exact_duplicate(self):
        r=acquire(**{'stats.lan1':'rx_crc_err: 1\nrx_crc_err: 2'})
        self.assertEqual(r['ports']['lan1']['mib'],{})
        self.assertEqual(r['status'],'PARTIAL')

    def test_normalize(self):
        m,bad=doctor.normalize(dict(rx_crc_errors=5,rx_crc_err=5,rx_discards=4,
                                    rx_dropped=6,rx_align_err=-1,rx_packets=True))
        self.assertEqual(m,dict(rx_crc_errors=5,rx_discards=4,rx_dropped=6))
        self.assertFalse(bad)

    def test_missing(self):
        r=acquire(**{'stats.lan1':None})
        self.assertTrue(any(x['level']=='未確認' and x['item']=='CRC' for x in r['doctor']))
        self.assertEqual(r['ports']['lan1']['mib'],{})

    def test_different_ic(self):
        a,b=acquire('ksz9567'),acquire('ksz9477')
        a['ports']['lan1']['stats']['rx_crc_err']=0
        doctor.examine(a)
        self.assertNotIn('+128',str(c.diff(a,b,True)))

    def test_recomputed(self):
        r=acquire()
        r['ports']['lan1'].update(model='SECRET',evidence='SECRET',mib={'SECRET':123})
        r['doctor']=[{'target':'SECRET'}]
        self.assertNotIn('SECRET',json.dumps(c.share(r)))

    def test_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=acquire(**{'stats.lan1':'rx_crc_errors: 0'})
            b=acquire()
            a['time']='2020-01-01T00:00:00+00:00'
            folder=Path(tmp)/'demo'
            c.publish(b,folder,a)
            for f in ('report.html','FAE.html'):
                html=(folder/f).read_text('utf8')
                for t in ('KSZ9477','Bring-up Doctor','+128','rx_align_errors','実転送','未確認'):
                    self.assertIn(t,html)
                if f=='FAE.html':
                    for t in ('lan1','spi1.0','br0','ksz-switch'):
                        self.assertNotIn(t,html)
