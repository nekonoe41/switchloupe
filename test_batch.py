"""POSIX shell roundtrip using a wholly synthetic filesystem and commands."""
import os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import collector,bench

@unittest.skipUnless(os.name=='posix','POSIX fixture')
class Fixture(unittest.TestCase):
    def test_shell(self):
        self.fixture('microchip,lan9645x-switch','lan9645x-switch','spi1.0/switch','LAN9645x')

    def test_ksz_shell(self):
        for model in ('KSZ9477','KSZ9567','KSZ9897'):
            for bus,driver in [('spi1.0','ksz-switch'),('i2c-2/2-005f','ksz9477-switch')]:
                with self.subTest(model=model,bus=bus):
                    self.fixture('microchip,'+model.lower(),driver,bus,model)

    def fixture(self,compatible,driver,bus,model):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            def put(path,txt):
                p=root/path
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_text(txt)
                return p
            put('etc/os-release','ID=demo\n')
            put('proc/sys/kernel/random/boot_id','one\n')
            chip='sys/devices/'+bus
            put(chip+'/of_node/compatible',compatible+'\x00')
            (root/chip/'driver').symlink_to(root/driver)
            put('sys/bus/spi/devices/spi1.0/statistics/errors','0\n')
            put('sys/class/net/lan3/phys_port_name','p2\n')
            (root/'sys/class/net/lan3/device').symlink_to(root/chip)
            for name,response in {
                'uname':'echo kernel',
                'ip':'''echo '[{"ifname":"lan3","flags":["UP","LOWER_UP"],"master":"br0"},{"ifname":"br0","linkinfo":{"info_kind":"bridge","info_data":{"vlan_protocol":"802.1Q"}}}]' ''',
                'bridge':'''case "$2" in vlan) echo '[{"ifname":"lan3","vlans":[{"vlan":77,"flags":["PVID","Egress Untagged"]}]}]' ;; *) echo '[]' ;; esac''',
                'devlink':'''echo '{"port":{"platform/test/2":{"netdev":"lan3","port":2}}}' ''',
                'ethtool':'''case "$1" in -S) echo ' rx_errors: 7'; echo ' rx_crc_err: 0';; *) echo 'Speed: 1000Mb/s';echo 'Link detected: yes';; esac''',
                'tc':"echo '[]'"}.items():
                put('bin/'+name,'#!/bin/sh\n'+response+'\n').chmod(0o755)
            for cmd in ('grep','tr','cat','readlink','head'):
                import shutil
                (root/'bin'/cmd).symlink_to(shutil.which(cmd))
            def shell(script):
                s=script.replace('/sys/class/', '$MOCK/sys/class/').replace('/sys/bus/', '$MOCK/sys/bus/').replace('/etc/','$MOCK/etc/').replace('/proc/','$MOCK/proc/')
                s=s.replace('PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin:/usr/local/sbin','PATH="$MOCK/bin"')
                # The two unquoted globs are the only expansions with a split risk.
                s=s.replace('$MOCK/sys/class','"$MOCK"/sys/class').replace('$MOCK/sys/bus','"$MOCK"/sys/bus')
                s=s.replace(' $MOCK/proc',' "$MOCK"/proc').replace(' $MOCK/etc',' "$MOCK"/etc')
                res=subprocess.run(['/bin/sh','-s'],input=s,text=True,capture_output=True,env={'MOCK':str(root)},check=True)
                return res.stdout
            pre=shell(bench.PREFLIGHT)
            with patch.object(collector,'_query',return_value=pre):
                result=bench.preflight('mock')
            self.assertEqual(result['status'],'READY' if model=='KSZ9477' else 'BLOCKED')
            if model=='KSZ9477':
                self.assertEqual(result['ports'][0]['bus'],'I2C' if 'i2c' in bus else 'SPI')
            output=shell(collector._QUERY)
            with patch.object(collector,'_query',return_value=output):
                r=collector.collect('test')
            self.assertEqual(r['warnings'],[])
            self.assertEqual(r['ports']['lan3']['stats']['rx_errors'],7)
            self.assertEqual(r['ports']['lan3']['vlans']['77'],dict(pvid=True,untagged=True))
            self.assertEqual(r['ports']['lan3']['model'],model)
            self.assertEqual(r['ports']['lan3']['device'], '2-005f' if 'i2c' in bus else 'spi1.0')
