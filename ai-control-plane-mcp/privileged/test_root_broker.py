import pathlib,subprocess,unittest,os
ROOT=pathlib.Path(__file__).parent
BROKER=ROOT/'acp-root-broker-v1.sh'
INSTALL=ROOT/'Install-ACP-Root-Broker-V1.sh'
class Contract(unittest.TestCase):
    def call(self,*args):return subprocess.run(['/bin/sh',str(BROKER),*args],capture_output=True,text=True)
    def test_shell_parse(self):
        for shell,file in [('/bin/sh',BROKER),('/bin/bash',INSTALL)]:
            self.assertEqual(subprocess.run([shell,'-n',str(file)]).returncode,0)
    def test_unknown_and_extra_rejected(self):
        for args in [(),('shell',),('identity','extra'),('identity;id',),('--help',),('gateway-metadata','/etc/shadow')]:
            self.assertEqual(self.call(*args).returncode,64)
    @unittest.skipIf(os.geteuid()==0,"nonroot denial only")
    def test_nonroot_denied(self):
        for op in ('identity','gateway-metadata'):
            self.assertEqual(self.call(op).returncode,77)
    def test_installer_noninteractive_denied(self):
        for op in ('install','revoke'):
            r=subprocess.run(['/bin/bash',str(INSTALL),op],stdin=subprocess.DEVNULL,capture_output=True,text=True)
            self.assertEqual(r.returncode,77)
if __name__=='__main__':unittest.main()
