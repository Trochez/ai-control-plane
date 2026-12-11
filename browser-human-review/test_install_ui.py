import pathlib,tempfile,unittest
from install_ui import integrate
class Test(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
  self.p=pathlib.Path(self.t.name); self.e=self.p/"ext"; self.e.mkdir()
  self.h=self.p/"hold"; self.m=self.p/"marker"; self.host=self.p/"host.py"; self.host.write_text("unchanged")
  self.module=pathlib.Path(__file__).with_name("human-review.js")
  (self.e/"popup.html").write_text('<main></main><script src="popup.js"></script>')
  (self.e/"popup.js").write_text('"use strict";')
  (self.e/"worker.js").write_text('"use strict";')
 def run_install(self):
  return integrate(self.e,self.module,self.h,self.m,self.host,self.p/"backup")
 def test_hold_preserved(self):
  self.h.write_bytes(b"original")
  self.assertEqual(self.run_install(),"UI_ONLY_INSTALLED")
  self.assertEqual(self.h.read_bytes(),b"original")
  self.assertFalse(self.m.exists())
  self.assertEqual(self.host.read_text(),"unchanged")
  self.assertEqual(self.run_install(),"ALREADY_INSTALLED")
 def test_absent_hold_not_changed(self):
  self.assertEqual(self.run_install(),"UI_ONLY_INSTALLED")
  self.assertFalse(self.h.exists())
  self.assertFalse(self.m.exists())
 def test_enabled_rejected(self):
  self.m.touch()
  with self.assertRaises(RuntimeError): self.run_install()
  self.assertFalse((self.e/"human-review.js").exists())
 def test_unexpected_layout(self):
  (self.e/"popup.html").write_text("different")
  with self.assertRaises(RuntimeError): self.run_install()
  self.assertFalse((self.e/"human-review.js").exists())
if __name__=="__main__": unittest.main()
