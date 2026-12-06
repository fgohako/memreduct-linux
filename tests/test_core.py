import unittest
from memreduct.core import parse_meminfo_string, format_bytes, MemoryMetrics, get_memory_pressure, get_top_processes

SAMPLE_MEMINFO = """
MemTotal:       32712960 kB
MemFree:         8123456 kB
MemAvailable:   18456789 kB
Buffers:          524288 kB
Cached:          9876543 kB
SwapCached:            0 kB
Active:         12000000 kB
Inactive:        6000000 kB
Dirty:             12345 kB
Writeback:             0 kB
AnonPages:      10000000 kB
Mapped:          2000000 kB
Shmem:           1000000 kB
KReclaimable:    1500000 kB
Slab:            2000000 kB
SReclaimable:    1500000 kB
SUnreclaim:       500000 kB
SwapTotal:      16777216 kB
SwapFree:       12582912 kB
"""

class TestCore(unittest.TestCase):
    def test_parse_meminfo_fields(self):
        metrics = parse_meminfo_string(SAMPLE_MEMINFO)
        self.assertIsInstance(metrics, MemoryMetrics)
        self.assertEqual(metrics.total_bytes, 32712960 * 1024)
        self.assertEqual(metrics.free_bytes, 8123456 * 1024)
        self.assertEqual(metrics.available_bytes, 18456789 * 1024)
        self.assertEqual(metrics.cached_bytes, 9876543 * 1024)
        self.assertEqual(metrics.buffers_bytes, 524288 * 1024)
        self.assertEqual(metrics.slab_reclaimable_bytes, 1500000 * 1024)
        self.assertEqual(metrics.dirty_bytes, 12345 * 1024)
        self.assertEqual(metrics.swap_total_bytes, 16777216 * 1024)
        self.assertEqual(metrics.swap_free_bytes, 12582912 * 1024)

    def test_memory_calculated_percentages(self):
        metrics = parse_meminfo_string(SAMPLE_MEMINFO)
        expected_used = (32712960 - 18456789) * 1024
        self.assertEqual(metrics.used_bytes, expected_used)
        expected_percent = (expected_used / (32712960 * 1024)) * 100.0
        self.assertAlmostEqual(metrics.used_percent, expected_percent, places=2)

        expected_swap_used = (16777216 - 12582912) * 1024
        self.assertEqual(metrics.swap_used_bytes, expected_swap_used)
        expected_swap_pct = (expected_swap_used / (16777216 * 1024)) * 100.0
        self.assertAlmostEqual(metrics.swap_used_percent, expected_swap_pct, places=2)

    def test_format_bytes(self):
        self.assertEqual(format_bytes(500), "500 B")
        self.assertEqual(format_bytes(1024), "1.00 KiB")
        self.assertEqual(format_bytes(1024 * 1024 * 5), "5.00 MiB")
        self.assertEqual(format_bytes(1024 * 1024 * 1024 * 16), "16.00 GiB")
        self.assertEqual(format_bytes(0), "0 B")

    def test_zero_swap_handling(self):
        meminfo_no_swap = SAMPLE_MEMINFO.replace("SwapTotal:      16777216 kB", "SwapTotal:             0 kB")
        meminfo_no_swap = meminfo_no_swap.replace("SwapFree:       12582912 kB", "SwapFree:              0 kB")
        metrics = parse_meminfo_string(meminfo_no_swap)
        self.assertEqual(metrics.swap_total_bytes, 0)
        self.assertEqual(metrics.swap_used_percent, 0.0)

    def test_top_processes(self):
        from memreduct.core import ProcessInfo
        procs = get_top_processes(limit=3)
        self.assertIsInstance(procs, list)
        if procs:
            self.assertIsInstance(procs[0], ProcessInfo)
            self.assertGreater(procs[0].rss_bytes, 0)
            self.assertTrue(bool(procs[0].name))

if __name__ == "__main__":
    unittest.main()
