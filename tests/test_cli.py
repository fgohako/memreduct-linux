import io
import sys
import unittest
from unittest.mock import patch
from memreduct.cli import build_parser, run_status
from memreduct.core import parse_meminfo_string

SAMPLE_MEMINFO = """
MemTotal:       16000000 kB
MemFree:         4000000 kB
MemAvailable:    8000000 kB
Cached:          6000000 kB
Buffers:          500000 kB
SReclaimable:    1000000 kB
Dirty:             10000 kB
SwapTotal:       8000000 kB
SwapFree:        6000000 kB
"""

class TestCli(unittest.TestCase):
    def test_cli_parser_defaults(self):
        parser = build_parser()
        args = parser.parse_args([])
        self.assertEqual(args.command, "status")

    def test_cli_parser_clean(self):
        parser = build_parser()
        args = parser.parse_args(["clean", "--all", "--reclaim-mb", "1024"])
        self.assertEqual(args.command, "clean")
        self.assertTrue(args.all)
        self.assertEqual(args.reclaim_mb, 1024)

    def test_cli_parser_daemon(self):
        parser = build_parser()
        args = parser.parse_args(["daemon", "--threshold", "85", "--cooldown", "45"])
        self.assertEqual(args.command, "daemon")
        self.assertEqual(args.threshold, 85.0)
        self.assertEqual(args.cooldown, 45)

    def test_cli_parser_stop(self):
        parser = build_parser()
        args = parser.parse_args(["stop"])
        self.assertEqual(args.command, "stop")

    def test_run_status(self):
        metrics = parse_meminfo_string(SAMPLE_MEMINFO)
        with patch("memreduct.cli.get_memory_info", return_value=metrics):
            captured_output = io.StringIO()
            sys.stdout = captured_output
            try:
                run_status()
            finally:
                sys.stdout = sys.__stdout__
            output = captured_output.getvalue()
            self.assertIn("Physical Memory:", output)
            self.assertIn("System Caches", output)
            self.assertIn("Swap Space:", output)

if __name__ == "__main__":
    unittest.main()
