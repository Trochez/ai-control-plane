import tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
import adaptive_gpu as g
class Inventory(unittest.TestCase):
    def test_smi_physical_identity(self):
        rows=g.parse_smi("GPU-12345678-1234-1234-1234-123456789abc, 8192, 6000\nGPU-12345678-1234-1234-1234-123456789abd, 16384, 12000")
        self.assertEqual(len(rows),2);self.assertEqual(rows[0]["free_bytes"],6000*g.MIB)
        self.assertEqual(rows[1]["total_bytes"],16384*g.MIB)
        for text in ("invalid,8192,4096","GPU-12345678-1234-1234-1234-123456789abc,8192,8193","GPU-12345678-1234-1234-1234-123456789abc,8192,-1"):
            with self.assertRaises(ValueError):g.parse_smi(text)
        with self.assertRaises(ValueError):g.parse_smi("GPU-12345678-1234-1234-1234-123456789abc,8192,1\nGPU-12345678-1234-1234-1234-123456789abc,8192,1")
    def test_amd_pci_identity(self):
        p=Mock();p.parent.resolve.return_value.name='0000:03:00.0'
        p.read_text.return_value='8192'
        p.with_name.side_effect=lambda name:Mock(read_text=Mock(return_value={'vendor':'0x1002','mem_info_vram_used':'2048'}[name]))
        root=Mock();root.glob.return_value=[p,p]
        self.assertEqual(g.amd_devices(root),[{"id":"amd:0000:03:00.0","vendor":"amd","total_bytes":8192,"free_bytes":6144,"source":"sysfs"}])
    def test_conservative_aggregate_unknown(self):
        with patch.object(g,"inventory",return_value={"devices":[{"free_bytes":100},{"free_bytes":200}],"errors":[]}):
            self.assertEqual(g.available_vram(),100)
        with patch.object(g,"inventory",return_value={"devices":[{"free_bytes":100}],"errors":["missing"]}):
            self.assertIsNone(g.available_vram())
        with patch.object(g,"inventory",return_value={"devices":[],"errors":[]}):
            self.assertIsNone(g.available_vram())
    def test_invalid_bytes(self):
        for total,free in ((True,0),(100,101),(0,0),(100,-1)):
            with self.assertRaises(ValueError):g.device("amd","0000:03:00.0",total,free,"test")
if __name__=="__main__":unittest.main()
