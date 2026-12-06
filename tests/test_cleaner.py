import os
import unittest
from unittest.mock import patch
from memreduct.cleaner import CleanTarget, CleanResult, MemoryCleaner, terminate_process
from memreduct.core import parse_meminfo_string

SAMPLE_BEFORE = """
MemTotal:       32000000 kB
MemFree:         4000000 kB
MemAvailable:   10000000 kB
Cached:         10000000 kB
Buffers:         1000000 kB
SReclaimable:    2000000 kB
Dirty:            500000 kB
SwapTotal:      16000000 kB
SwapFree:       12000000 kB
"""

SAMPLE_AFTER = """
MemTotal:       32000000 kB
MemFree:        15000000 kB
MemAvailable:   21000000 kB
Cached:          2000000 kB
Buffers:          100000 kB
SReclaimable:     500000 kB
Dirty:                 0 kB
SwapTotal:      16000000 kB
SwapFree:       12000000 kB
"""

class TestCleaner(unittest.TestCase):
    def test_clean_targets_enum(self):
        self.assertIn(CleanTarget.SYNC, CleanTarget.ALL)
        self.assertIn(CleanTarget.PAGECACHE, CleanTarget.ALL)
        self.assertIn(CleanTarget.SLAB, CleanTarget.ALL)
        self.assertIn(CleanTarget.CGROUP_RECLAIM, CleanTarget.ALL)
        self.assertIn(CleanTarget.COMPACT, CleanTarget.ALL)

    def test_cleaner_delta_calculation(self):
        before_metrics = parse_meminfo_string(SAMPLE_BEFORE)
        after_metrics = parse_meminfo_string(SAMPLE_AFTER)

        cleaner = MemoryCleaner()
        with patch("memreduct.cleaner.get_memory_info", side_effect=[before_metrics, after_metrics]), \
             patch.object(cleaner, "_execute_privileged", return_value=(True, "")):
            
            result = cleaner.clean(targets=[CleanTarget.PAGECACHE, CleanTarget.SLAB])
            self.assertIsInstance(result, CleanResult)
            self.assertTrue(result.success)
            self.assertEqual(result.bytes_freed, 11000000 * 1024)

    def test_adaptive_reclaim_calculation(self):
        before_metrics = parse_meminfo_string(SAMPLE_BEFORE)
        after_metrics = parse_meminfo_string(SAMPLE_AFTER)

        cleaner = MemoryCleaner()
        with patch("memreduct.cleaner.get_memory_info", side_effect=[before_metrics, after_metrics]), \
             patch.object(cleaner, "_execute_privileged", return_value=(True, "")) as mock_exec:
            
            result = cleaner.clean(targets=[CleanTarget.CGROUP_RECLAIM], reclaim_mb=0)
            self.assertTrue(result.success)
            # Reclaimable cache in SAMPLE_BEFORE is (10GB + 1GB + 2GB) = 13GB. Half is 6.5GB, capped at 2048 MB.
            mock_exec.assert_called_once_with([CleanTarget.CGROUP_RECLAIM], 2048)

    def test_clean_result_summary(self):
        before_metrics = parse_meminfo_string(SAMPLE_BEFORE)
        after_metrics = parse_meminfo_string(SAMPLE_AFTER)
        res = CleanResult(
            success=True,
            bytes_freed=11000000 * 1024,
            before=before_metrics,
            after=after_metrics,
            targets_run=[CleanTarget.PAGECACHE]
        )
        summary = res.summary()
        self.assertIn("Cleaned", summary)
        self.assertIn("Free RAM", summary)

    def test_terminate_process_safety(self):
        # Cannot terminate PID 0, 1, or self
        ok, msg = terminate_process(0)
        self.assertFalse(ok)
        ok, msg = terminate_process(1)
        self.assertFalse(ok)
        ok, msg = terminate_process(os.getpid())
        self.assertFalse(ok)

if __name__ == "__main__":
    unittest.main()
