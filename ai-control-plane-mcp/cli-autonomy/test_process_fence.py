import unittest
from pathlib import Path


class ProcessFenceTests(unittest.TestCase):
    def test_migrator_and_operator_exclude_only_the_current_pid(self):
        root = Path(__file__).resolve().parent
        migrator = (root / 'Migrate-ACP-Coordinator.ps1').read_text(encoding='utf-8')
        operator = (root / 'Deploy-ACP-Operator.ps1').read_text(encoding='utf-8')
        self.assertIn('$self=$PID;$p=@(Get-CimInstance Win32_Process|Where-Object{$_.ProcessId -ne $self', migrator)
        self.assertIn('$self=$PID;$p=@(Get-CimInstance Win32_Process|Where-Object{$_.ProcessId-ne $self', operator)
        self.assertIn("$_.CommandLine.IndexOf($Root,[StringComparison]::OrdinalIgnoreCase)", migrator)
        self.assertIn("$_.CommandLine.IndexOf($id.Root,[StringComparison]::OrdinalIgnoreCase)", operator)


if __name__ == '__main__':
    unittest.main()
