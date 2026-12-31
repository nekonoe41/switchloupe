"""Read-only collector regression tests. No SSH session or Linux device."""
import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import collector


def sample(**changes):
    links = [dict(ifname="lan1", ifindex=10, flags=["UP", "LOWER_UP"], master="br0"),
             dict(ifname="br0", linkinfo={"info_kind":"bridge","info_data":{"vlan_protocol":"802.1Q"}})]
    d = dict(boot="same", reboot="same", kernel="test-kernel", os="ID=test", versions="ip=test",
             links=links, final=links, devlink={"port":{"platform/switch/1":{"netdev":"lan1","port":1}}},
             vlans=[dict(ifname="lan1",vlans=[{"vlan":100,"flags":["PVID","Egress Untagged"]},
                                               {"vlan":200,"vlanEnd":201}])],
             fdb=[dict(ifname="other"),dict(ifname="lan1",mac="02:00:00:00:00:01")], mdb=[])
    d.update({"port.lan1":"/sys/devices/spi0.0/switch|lan9645x-switch|microchip,lan9645x-switch,|p1",
              "status.lan1":"  Speed: 1000Mb/s\n  Duplex: Full\n Auto-negotiation: on\n Link detected: yes",
              "stats.lan1":"NIC statistics:\n   rx_crc_errors: 9", "qdisc.lan1":[{"kind":"mq"}],
              "merge.lan1":"merge", "ptp.lan1":"clock", "spi.spi0.0":"messages=6\nerrors=0"})
    d.update(changes)
    d.setdefault("vlans_final",d["vlans"])
    result = ""
    for k,v in d.items():
        val = json.dumps(v) if isinstance(v,(dict,list)) else v
        result += f"\n@@CE {k}\n{val or ''}\n@@RC {1 if v is None else 0}\n"
    return (result+"\n@@DONE\n").encode()


class Collect(unittest.TestCase):
    def call(self, raw):
        p = SimpleNamespace(returncode=0, stdout=raw, stderr=b"")
        with patch.object(collector.subprocess,"run",return_value=p) as proc:
            r=collector.collect("test@lab")
        proc.assert_called_once()
        args=proc.call_args.args[0]
        self.assertEqual(args[-2:],["test@lab","sh -s"])
        self.assertIn("StrictHostKeyChecking=yes",args)
        self.assertIn("BatchMode=yes",args)
        self.assertEqual(proc.call_args.kwargs["input"],collector._QUERY.encode())
        return r

    def test_normal(self):
        r=self.call(sample())
        p=r["ports"]["lan1"]
        self.assertEqual(r["warnings"],[])
        self.assertEqual(p["index"],1)
        self.assertTrue(p["admin"] and p["link"])
        self.assertEqual(p["protocol"],"802.1Q")
        self.assertEqual(p["stats"]["rx_crc_errors"],9)
        self.assertEqual(p["speed"],"1000Mb/s")
        self.assertEqual(p["vlans"]["100"],dict(pvid=True,untagged=True))
        self.assertEqual(p["vlans"]["201"],dict(pvid=False,untagged=False))
        self.assertEqual(len(r["fdb"]),1)
        self.assertEqual(r["spi"]["spi0.0"]["errors"],0)

    def test_mdb_groups(self):
        r=self.call(sample(mdb=[{"mdb":[{"dev":"br0","port":"lan1"},{"dev":"other"}]}]))
        self.assertEqual(r["mdb"],[{"dev":"br0","port":"lan1"}])

    def test_missing_optional(self):
        r=self.call(sample(devlink=None, vlans=[],**{"stats.lan1":None,"ptp.lan1":None}))
        p=r["ports"]["lan1"]
        self.assertEqual(p["index"],1)
        self.assertIsNone(p["stats"])
        self.assertIsNone(p["vlans"])
        self.assertIsNone(p["ptp"])
        self.assertTrue(r["warnings"])

    def test_unknown_mapping(self):
        r=self.call(sample(devlink={"port":{"platform/switch/3":{"netdev":"lan1","port":3}}}))
        self.assertIsNone(r["ports"]["lan1"]["index"])

    def test_missing_switch(self):
        r=self.call(sample(**{"port.lan1":None}))
        self.assertFalse(r["ports"])
        self.assertTrue(r["warnings"])

    def test_vlan_drift(self):
        with self.assertRaises(ValueError):
            self.call(sample(vlans_final=[{"ifname":"lan1","vlans":[]}]))
        self.assertIsNone(self.call(sample(vlans_final=None))["ports"]["lan1"]["vlans"])

    def test_torn(self):
        for raw in (sample()[:-8], sample(reboot="new"),sample(final=[]),sample(links=None)):
            with self.assertRaises(ValueError):
                self.call(raw)

    def test_invalid_host(self):
        with patch.object(collector.subprocess,"run") as proc:
            for host in ["", "-flag", "x y", "x;z", "x\n"]:
                with self.assertRaises(ValueError):
                    collector.collect(host)
            proc.assert_not_called()

    def test_allowed_command_set(self):
        for line in collector._QUERY.splitlines():
            line=line.strip()
            if line.startswith(("ip ","bridge ","devlink ","tc ","ethtool ")):
                self.assertIn(line, ("ip -j -d link show","devlink -j port show",
                    "bridge -j vlan show","bridge -j fdb show","bridge -j mdb show",
                    'ethtool "$name"','ethtool -S "$name"','ethtool -T "$name"',
                    'ethtool --show-mm "$name"','tc -j -s qdisc show dev "$name"'))


if __name__ == "__main__":
    unittest.main()
