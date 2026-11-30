"""Exercise the native trial's split-volume limits and recovery using synthetic disk readings."""
import hashlib
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import scene23_storage as storage


GIB = 1024**3
MIB = 1024**2


def require(condition, message):
    if not condition:
        raise ValueError(message)


class TestOps:
    def __init__(self, case, auth, unused_hash):
        self.case = case
        self.auth = auth


class StagingTests(unittest.TestCase):
    def setUp(self):
        self.case = storage.CASE
        self.payload = storage.payload_directory(self.case)
        self.base = SimpleNamespace(RESERVE=10 * GIB, CASE_CAP=6 * GIB, RealOps=TestOps, need=require)
        self.auth = {
            "storageAdapterSHA256": hashlib.sha256(Path(storage.__file__).read_bytes()).hexdigest(),
            "stagingDirectory": str(self.payload),
            "actions": ["stage"],
        }

    def limits(self, stage="stage", payload=0, journal=0):
        return storage.volume_requirements(stage, self.base.RESERVE, self.base.CASE_CAP, payload, journal)

    def exercise(self, action, free, sizes=None):
        self.auth["actions"] = [action]
        ops = storage.make_ops(self.base, self.case, self.auth, "test")
        sizes = sizes or {}
        def measured(path):
            if action == "restore" and path == self.payload:
                self.fail("Rollback touched its offline staging volume")
            return sizes.get(path, 0)
        with patch.object(storage, "allocation", side_effect=measured), \
             patch.object(storage.shutil, "disk_usage", side_effect=lambda drive: SimpleNamespace(free=free[drive])):
            ops.resources(action)
        return ops

    def test_stage_capacity_follows_archives(self):
        lim = self.limits()
        self.assertEqual(lim["J:/"], 16 * GIB)
        self.assertEqual(lim["C:/"], 10 * GIB)
        self.assertEqual(lim["E:/"], 10 * GIB + storage.CANDIDATE_BYTES + 64 * MIB)
        self.exercise("stage", lim)
        for drive in lim:
            with self.subTest(drive=drive), self.assertRaises(ValueError):
                self.exercise("stage", {**lim, drive: lim[drive] - 1})

    def test_payload_counts_only_once(self):
        size = storage.CANDIDATE_BYTES
        self.assertEqual(self.limits(payload=size, journal=4096)["J:/"], 16 * GIB - size)
        with self.assertRaises(ValueError):
            self.limits(payload=6 * GIB, journal=1)

    def test_install_requires_live_scratch(self):
        lim = self.limits("install")
        self.assertIn("J:/", lim)
        self.exercise("install", lim)
        with self.assertRaises(ValueError):
            self.exercise("install", {**lim, "E:/": lim["E:/"] - 1})

    def test_restore_is_independent_of_offline_payload(self):
        ops = self.exercise("restore", {"C:/": 10 * GIB, "E:/": 10 * GIB})
        self.assertTrue(ops.owns(self.payload / "pack" / "00.dat"))
        self.assertFalse(ops.owns(self.payload / "parent" / "00.dat"))
        self.assertFalse(ops.owns(self.case / "pack" / "00.dat"))
        with self.assertRaises(ValueError):
            self.exercise("restore", {"C:/": 10 * GIB, "E:/": 10 * GIB - 1})

    def test_authority_cannot_redirect_archives(self):
        for field in ("storageAdapterSHA256", "stagingDirectory"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                storage.make_ops(self.base, self.case, {**self.auth, field: "different"}, "test")
        with self.assertRaises(ValueError):
            storage.payload_directory(self.case.with_name("another-trial"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

