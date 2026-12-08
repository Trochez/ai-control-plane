"""Isolated native host qualification: actual child processes, actual psutil metrics."""
from test_adaptive_integration import AdaptiveIntegration
from unittest.mock import patch
import adaptive_resources
t=AdaptiveIntegration("test_real_subprocesses_over_four")
t.setUp()
try:
    print("HOST_METRICS",adaptive_resources.snapshot(str(t.root)),flush=True)
    with patch.object(t,"snapshot",side_effect=lambda:adaptive_resources.snapshot(str(t.root))):
        t.test_real_subprocesses_over_four()
    print("NATIVE_ADAPTIVE_QUALIFICATION=PASS")
finally:t.doCleanups()
