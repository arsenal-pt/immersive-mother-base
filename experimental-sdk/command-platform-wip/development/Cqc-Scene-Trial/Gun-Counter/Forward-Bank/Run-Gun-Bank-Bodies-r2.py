"""One admitted encode/FK job. No installer, game, archive or renderer invocation."""
from pathlib import Path
from ctypes import wintypes
import ast
import ctypes
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
ROOT = Path(__file__).resolve().parent
N = ROOT.parent.parent
if len(sys.argv) != 2 or Path(sys.argv[1]).name != sys.argv[1]:
    raise SystemExit("Usage: Run-Gun-Bank-Bodies-r2.py fresh-run-directory-name")
CASE = ROOT / sys.argv[1]
CASE.mkdir(exist_ok=False)
GIB = 1024 ** 3
START_FLOORS = {'RAM': 9 * GIB, 'C:/': 10 * GIB, 'J:/': 11 * GIB, 'E:/': 10 * GIB}
LIVE_FLOORS = {'RAM': 4 * GIB, 'C:/': 10 * GIB, 'J:/': 10 * GIB, 'E:/': 10 * GIB}
INPUT_CAP = 16 * 1024 ** 2
OUTPUT_CAP = 32 * 1024 ** 2
READ_BYTES = 0

def read(path):
    global READ_BYTES
    data = path.read_bytes()
    READ_BYTES += len(data)
    if READ_BYTES > INPUT_CAP:
        raise ValueError('Python logical fixture input cap')
    return data

def info(path):
    data = read(path)
    return {'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

def save(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2)

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

class BasicLimit(ctypes.Structure):
    _fields_ = [('processTime', ctypes.c_longlong), ('jobTime', ctypes.c_longlong), ('flags', wintypes.DWORD), ('minWorkingSet', ctypes.c_size_t), ('maxWorkingSet', ctypes.c_size_t), ('activeProcesses', wintypes.DWORD), ('affinity', ctypes.c_size_t), ('priority', wintypes.DWORD), ('scheduling', wintypes.DWORD)]

class IOCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in ('readOps', 'writeOps', 'otherOps', 'readBytes', 'writeBytes', 'otherBytes')]

class ExtendedLimit(ctypes.Structure):
    _fields_ = [('basic', BasicLimit), ('io', IOCounters), ('processMemory', ctypes.c_size_t), ('jobMemory', ctypes.c_size_t), ('peakProcessMemory', ctypes.c_size_t), ('peakJobMemory', ctypes.c_size_t)]

class OwnedJob:

    def __init__(self):
        self.k = ctypes.WinDLL('kernel32', use_last_error=True)
        self.k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        self.k.CreateJobObjectW.restype = wintypes.HANDLE
        self.k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        self.k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        self.k.CloseHandle.argtypes = [wintypes.HANDLE]
        self.handle = self.k.CreateJobObjectW(None, None)
        if not self.handle:
            raise OSError(ctypes.get_last_error(), 'Create private worker job')
        limit = ExtendedLimit()
        limit.basic.flags = 8192
        if not self.k.SetInformationJobObject(self.handle, 9, ctypes.byref(limit), ctypes.sizeof(limit)):
            self.close()
            raise OSError(ctypes.get_last_error(), 'Set private worker lifetime')

    def attach(self, process):
        if not self.k.AssignProcessToJobObject(self.handle, wintypes.HANDLE(int(process._handle))):
            process.kill()
            process.wait(timeout=5)
            raise OSError(ctypes.get_last_error(), 'Assign own worker and descendants')

    def close(self):
        if self.handle:
            self.k.CloseHandle(self.handle)
            self.handle = None

def main():
    started = time.monotonic()
    deadline = started + 175
    assert not (CASE / 'JOB-RESULT.PRIVATE.json').exists()
    helper = N / 'imb-forward-handoff-live-20261124/tools/scene23_storage.py'
    raw = read(helper)
    if hashlib.sha256(raw).hexdigest() != '5999391735b9218f6031c64ebb738d4280efd587178ac41b4638720142833995':
        raise ValueError('Resource helper identity changed')
    tree = ast.parse(raw.decode('utf-8-sig'))
    node = next((x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == 'MemoryStatus'))
    context = {'ctypes': ctypes, 'wintypes': wintypes}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(helper), 'exec'), context)
    MemoryStatus = context['MemoryStatus']

    def resources(floors):
        values = {}
        errors = []
        try:
            memory = MemoryStatus()
            memory.length = ctypes.sizeof(memory)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
                raise OSError('GlobalMemoryStatusEx failed')
            values['RAM'] = int(memory.availablePhysical)
        except Exception as error:
            values['RAM'] = None
            errors.append(str(error))
        for drive in ('C:/', 'J:/', 'E:/'):
            try:
                values[drive] = shutil.disk_usage(drive).free
            except Exception as error:
                values[drive] = None
                errors.append(str(error))
        good = not errors and all((values[k] is not None and values[k] >= v for k, v in floors.items()))
        return {'atUtc': utc(), 'availableBytes': values, 'minimumBytes': floors, 'admitted': good, 'errors': errors}
    admission = resources(START_FLOORS)
    save(CASE / 'ADMISSION.PRIVATE.json', admission)
    if not admission['admitted']:
        result = {'status': 'RESOURCE_HOLD_UNSTARTED', 'admission': admission, 'compiled': False, 'solverStarted': False, 'slotReturned': True, 'retried': False, 'sourceGameOrArchiveChanged': False}
        save(CASE / 'JOB-RESULT.PRIVATE.json', result)
        print(json.dumps(result, indent=2))
        return
    fixed_path = N / 'imb-forward-handoff-live-20261124/recovery-film/FIXED-FRAME-PHASES.PRIVATE.json'
    fixed_info = info(fixed_path)
    assert fixed_info['sha256'] == '979d5039fa70e6f21ab026e211458c1b468fe32dd4fa7da8b84f800e0234945e'
    fixed = json.loads(read(fixed_path))
    known = {'targetCommon': ('imbrx22/m/t_mtar/t.trk', '8d883f9d76434597b7756d32ecc1428d1a833117249b3e37bbb18e9cf5e63348'), 'soldierCommon': ('imb-stock-gun-counter-motion-20261120/inputs/soldier.trk', '676e7360e5d26ba1dbad822042327b72aadbdfaa51f02510e903d77467a6f439'), 'playerCommon': ('imb-stock-gun-counter-motion-20261120/inputs/player.trk', 'e7208c9fd1774438d04e195ff69933367d96b7c18887aca4f968331683e15788'), 'ddRig': ('imb-stock-gun-counter-motion-20261120/inputs/dds3-rig.json', 'd4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6'), 'frig': ('imb-stock-gun-counter-motion-20261120/inputs/human_finger.frig', '634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183'), 'ddHelpers': ('imb-stock-gun-counter-motion-20261120/inputs/dds3_main0_def.frdv', '2b820db39517550c643c50a12e157abbc2146a99d2f8cca053320df83d45691a')}
    inputs = {}
    original_records = [fixed_info]
    for key, (relative, expected) in known.items():
        record = info(N / relative)
        assert record['sha256'] == expected, key
        inputs[key] = record
        original_records.append(record)
    for path, expected in {r['sourceBody']: r['sourceSha256'] for r in fixed['actions']}.items():
        record = info(Path(path))
        assert record['sha256'] == expected
        original_records.append(record)
    r1 = N / 'imb-gun-counter-forward-recovery-20261120/resume-20261124'
    solver = CASE / 'solver'
    output = CASE / 'output'
    temp = CASE / 'tmp'
    for path in (solver, output, temp):
        path.mkdir()
    sources = []
    for source in (r1 / 'solver-r1').glob('*.cs'):
        data = read(source)
        (solver / source.name).write_bytes(data)
        sources.append({'path': str(source), 'sha256': hashlib.sha256(data).hexdigest()})
    authored = ROOT / 'Encode-Gun-Bank-Bodies.cs'
    (solver / authored.name).write_bytes(read(authored))
    project = read(r1 / 'solver-r1/GunRecovery.csproj').decode('utf-8-sig').replace('GunRecoveryCli', 'GunBankBodiesCli')
    (solver / 'GunBankBodies.csproj').write_text(project, encoding='utf-8')
    (solver / 'NuGet.Config').write_bytes(read(r1 / 'solver-r1/NuGet.Config'))
    config = {'output': str(output), 'inputs': inputs, 'fixedFrameManifest': fixed_info}
    save(CASE / 'INPUTS.PRIVATE.json', config)
    config_info = info(CASE / 'INPUTS.PRIVATE.json')
    save(CASE / 'COPIED-SOURCES.PRIVATE.json', sources)
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), DOTNET_CLI_HOME=str(CASE / 'dotnet-home'), DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_PROCESSOR_COUNT='1', DOTNET_GENERATE_ASPNET_CERTIFICATE='false', DOTNET_ADD_GLOBAL_TOOLS_TO_PATH='false', DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    live = []
    commands = [(['dotnet', 'build', 'GunBankBodies.csproj', '-c', 'Release', '--configfile', 'NuGet.Config', '--disable-build-servers', '--nologo', '-v', 'quiet', '-p:UseSharedCompilation=false', '-m:1'], solver, 120, 'BUILD'), (['dotnet', str(solver / 'bin/Release/net10.0/GunBankBodies.dll'), str(CASE / 'INPUTS.PRIVATE.json'), config_info['sha256']], CASE, 90, 'FK')]
    status = 'COMPLETED_CHECK'
    executed = []
    for argv, cwd, cap, label in commands:
        if time.monotonic() + 2 >= deadline:
            status = 'OVERALL_BOUND_NO_NEXT_CHILD'
            break
        job = OwnedJob()
        phase_start = time.monotonic()
        stop = min(deadline, phase_start + cap)
        reason = None
        with (CASE / (label + '.stdout.txt')).open('xb') as stdout, (CASE / (label + '.stderr.txt')).open('xb') as stderr:
            process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=stdout, stderr=stderr)
            try:
                job.attach(process)
                while process.poll() is None:
                    if time.monotonic() >= stop:
                        reason = 'BOUND_EXPIRED'
                        job.close()
                        break
                    sample = resources(LIVE_FLOORS)
                    live.append(sample)
                    if not sample['admitted']:
                        reason = 'RESOURCE_HOLD_LIVE'
                        job.close()
                        break
                    if sum((p.stat().st_size for p in output.rglob('*') if p.is_file())) > OUTPUT_CAP:
                        reason = 'OUTPUT_CAP'
                        job.close()
                        break
                    time.sleep(min(2, max(0.01, stop - time.monotonic())))
                process.wait(timeout=5)
            finally:
                job.close()
        item = {'phase': label, 'argv': argv, 'exitCode': process.returncode, 'reason': reason, 'seconds': time.monotonic() - phase_start, 'stdout': str(CASE / (label + '.stdout.txt')), 'stderr': str(CASE / (label + '.stderr.txt'))}
        executed.append(item)
        save(CASE / (label + '-COMMAND.PRIVATE.json'), item)
        if reason or process.returncode:
            status = reason or label + '_FAILED'
            break
    after = []
    for record in original_records:
        current = info(Path(record['path']))
        assert current == record
        after.append(current)
    check_path = output / 'GUN-ACTOR-LOCAL-BODIES.PRIVATE.json'
    check = json.loads(read(check_path)) if check_path.exists() else None
    child_bound = check['logicalInputBytes'] if check else 8 * 1024 ** 2
    assert READ_BYTES + child_bound <= INPUT_CAP
    save(CASE / 'LIVE-RESOURCES.PRIVATE.json', live)
    result = {'status': status, 'startedUtc': admission['atUtc'], 'endedUtc': utc(), 'seconds': time.monotonic() - started, 'overallBoundSeconds': 180, 'oneCPU': True, 'commands': executed, 'pythonLogicalInputBytes': READ_BYTES, 'childLogicalInputBytesOrBound': child_bound, 'totalLogicalInputsOrBound': READ_BYTES + child_bound, 'logicalInputCapBytes': INPUT_CAP, 'outputBytes': sum((p.stat().st_size for p in output.rglob('*') if p.is_file())), 'outputCapBytes': OUTPUT_CAP, 'actualReadback': info(check_path) if check_path.exists() else None, 'originalInputBodiesAfter': after, 'noRuntimeArchiveGameOrRenderAction': True, 'slotReturned': True, 'qualification': 'Actual check results require review. Process completion is not physical/native acceptance.'}
    save(CASE / 'JOB-RESULT.PRIVATE.json', result)
    print(json.dumps(result, indent=2))
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        if not (CASE / 'JOB-RESULT.PRIVATE.json').exists():
            save(CASE / 'JOB-RESULT.PRIVATE.json', {'status': 'FAILED_PRESERVED', 'slotReturned': True, 'seeStderr': True, 'noAutomaticRetry': True, 'nativeGame': False})
        raise SystemExit(1)
