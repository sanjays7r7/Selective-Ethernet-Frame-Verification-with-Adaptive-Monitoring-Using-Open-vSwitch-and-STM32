import csv
from statistics import median
import unittest
from pathlib import Path
from unittest.mock import patch

from anomaly_detector import AnomalyDetector
import flow_manager
import reliability


class Detection(unittest.TestCase):
    def setUp(self):
        self.detector = AnomalyDetector()

    def test_threshold_and_interrupted_streak(self):
        states = [self.detector.update(loss, i * 2)
                  for i, loss in enumerate([5, 1, 1.2, 1.2])]
        self.assertEqual(states, ["SUSPECTED ANOMALY", "NORMAL",
                                  "SUSPECTED ANOMALY", "ENABLE MIRROR"])

    def test_minimum_duration(self):
        for t, loss in enumerate([5, 5, 0, 0, 0]):
            self.detector.update(loss, t)
        self.assertTrue(self.detector.mirroring)
        self.assertEqual(self.detector.update(0, 6), "DISABLE MIRROR")

    def test_recovery_boundary_resets_streak(self):
        for t, loss in enumerate([5, 5, 0, 0, 0.2, 0, 0]):
            self.detector.update(loss, t * 2)
        self.assertTrue(self.detector.mirroring)
        self.assertEqual(self.detector.update(0, 14), "DISABLE MIRROR")

    def test_invalid_loss(self):
        for loss in [-1, 101, float("nan")]:
            with self.assertRaises(ValueError):
                self.detector.update(loss, 0)


class Switch(unittest.TestCase):
    @patch("flow_manager.run", return_value="[existing]")
    def test_refuse_existing_mirror(self, run):
        with self.assertRaises(RuntimeError):
            flow_manager.enable_mirror()
        run.assert_called_once()

    @patch("flow_manager.run", return_value="")
    def test_remove_only_project_rule(self, run):
        flow_manager.disable_mirror()
        run.assert_any_call("ovs-ofctl", "--strict", "del-flows", "br0",
                            "cookie=0x9011/0xffffffffffffffff," + flow_manager.MATCH)

    @patch("reliability.wait_for", side_effect=RuntimeError("timeout"))
    @patch("reliability.quiet", return_value=0)
    @patch("reliability.cmd", side_effect=["qdisc noqueue 0: root", "[]", "", ""])
    def test_fault_removed_after_timeout(self, cmd, quiet, wait):
        with self.assertRaisesRegex(RuntimeError, "timeout"):
            reliability.cycle(10, {})
        cmd.assert_called_with("tc qdisc del dev veth2 root handle 913:")

    def test_recorded_cycles(self):
        with (Path(__file__).parents[1] / "results/phase9.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([int(r["loss_pct"]) for r in rows], [5, 10, 20, 30, 40])
        self.assertEqual(median(float(r["on_s"]) for r in rows), 4.59)
        self.assertEqual(median(float(r["off_s"]) for r in rows), 7.75)
        for row in rows:
            self.assertEqual((row["before"], row["after"], row["result"]),
                             ("0", "0", "PASS"))
            self.assertGreater(int(row["during"]), 0)
