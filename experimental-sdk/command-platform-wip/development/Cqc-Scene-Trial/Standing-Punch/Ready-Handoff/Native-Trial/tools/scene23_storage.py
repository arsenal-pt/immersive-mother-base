"""Store the two immutable scene.23 staging copies on J and keep the live rollback on E."""
import ctypes
from ctypes import wintypes
import hashlib
from pathlib import Path
import shutil


CASE = Path("E:/MGSV Modding/Private-Trials/sc23ready-20261120")
PAYLOAD_HOME = Path("J:/MGSV-Animation-Library/_workflow/motherbase-native-repair-20261109/native-trial-payloads")
CANDIDATE_BYTES = 770_767_872
INSTALL_MARGIN = 64 * 1024**2
GIB = 1024**3


def payload_directory(case):
    if Path(case) != CASE:
        raise ValueError("Unexpected scene.23 journal directory")
    return PAYLOAD_HOME / CASE.name


def owned_candidate(path, payload):
    return Path(path) == payload / "pack" / "00.dat"


def volume_requirements(action, reserve, case_cap, payload_bytes, journal_bytes):
    """Return the minimum free space on each physical drive at this stage."""
    if action not in {"stage", "install", "restore"}:
        raise ValueError("Unknown archive action")
    if min(journal_bytes, payload_bytes) < 0 or journal_bytes + payload_bytes > case_cap:
        raise ValueError("Private trial exceeds the original case allocation limit")
    required = {"C:/": reserve, "E:/": reserve}
    if action in {"stage", "install"}:
        required["E:/"] += CANDIDATE_BYTES + INSTALL_MARGIN
        required["J:/"] = reserve
    if action == "stage":
        required["J:/"] += case_cap - payload_bytes
    return required


def allocation(root):
    if not root.exists():
        return 0
    if root.resolve() != root:
        raise ValueError("Trial directory resolves outside the reviewed storage path")
    size = 0
    for path in root.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError("Unexpected link inside the private trial")
        if path.is_file():
            size += path.stat().st_size
    return size


class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.DWORD), ("load", wintypes.DWORD),
        ("totalPhysical", ctypes.c_ulonglong), ("availablePhysical", ctypes.c_ulonglong),
        ("remainingFields", ctypes.c_ulonglong * 5),
    ]


def make_ops(base, case, authority, authority_sha):
    payload = payload_directory(case)
    adapter_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

    class StagedArchiveOps(base.RealOps):
        def owns(self, path):
            # Restore checks the recorded candidate name and the live E: archive.
            # The rollback can complete even if the temporary J: drive is offline.
            if not owned_candidate(path, payload):
                return False
            return self.auth["actions"] == ["restore"] or Path(path).resolve() == Path(path)

        def resources(self, action):
            memory = MemoryStatus()
            memory.length = ctypes.sizeof(memory)
            base.need(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory))
                      and memory.availablePhysical >= 4 * GIB, "4 GiB RAM floor")
            journal_bytes = allocation(self.case)
            payload_bytes = 0
            if action != "restore":
                base.need(payload.resolve() == payload, "Staging volume or directory changed")
                payload_bytes = allocation(payload)
            required = volume_requirements(action, base.RESERVE, base.CASE_CAP, payload_bytes, journal_bytes)
            for drive, minimum in required.items():
                available = shutil.disk_usage(drive).free
                base.need(available >= minimum,
                          f"{drive} has {available} free bytes; {minimum} required for {action}")
            self.storage_check = {
                "action": action, "payload": str(payload), "journal": str(self.case),
                "payloadBytes": payload_bytes, "journalBytes": journal_bytes,
                "minimumFreeBytes": required,
            }

    ops = StagedArchiveOps(case, authority, authority_sha)
    base.need(ops.auth.get("storageAdapterSHA256") == adapter_sha and
              ops.auth.get("stagingDirectory") == str(payload), "Split-volume authority does not match this adapter")
    return ops

