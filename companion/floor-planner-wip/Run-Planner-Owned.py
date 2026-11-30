"""Own one planning-only HTTP service; an exact-run stop file closes it normally."""
from pathlib import Path
import argparse
import hashlib
import http.client
import subprocess
import json
import sys
import threading
import time


def load_companion(packet):
    config = packet / "workspace-local.json"
    if not config.is_file():
        return None
    settings = json.loads(config.read_text(encoding="utf-8-sig"))
    feed = Path(settings["playerFeed"])
    if not feed.is_absolute() or feed.name != "nlab_base_map.json":
        raise ValueError("Invalid registered player feed")
    return settings


def ensure_roster(settings):
    # A non-roster listener owns its port. Only a refused connection permits startup.
    connection = http.client.HTTPConnection("127.0.0.1", 8785, timeout=2)
    try:
        connection.request("GET", "/")
        response = connection.getresponse()
        body = response.read(65536)
        if response.status != 200 or b'id="daily-life-tab"' not in body or b'class="people"' not in body:
            return "Port 8785 belongs to another service"
        return "Running"
    except ConnectionRefusedError:
        pass
    finally:
        connection.close()
    script = Path(settings["dashboardServer"])
    if not script.is_absolute() or script.name != "server.py" or hashlib.sha256(script.read_bytes()).hexdigest() != settings["dashboardSha256"]:
        return "The registered live dashboard has changed"
    subprocess.Popen([sys.executable, "-B", str(script)], cwd=script.parent, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    return "Started"


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--run-root', required=True, type=Path)
    p.add_argument('--state-root', required=True, type=Path)
    p.add_argument('--geometry', required=True, type=Path)
    p.add_argument('--port', type=int, default=8786)
    a = p.parse_args()
    packet = Path(__file__).resolve().parent
    run = a.run_root.resolve(strict=True)
    if run.parent != packet / 'runtime' or len(run.name) != 32 or any(c not in '0123456789abcdef' for c in run.name):
        raise ValueError('Only an exact private owned run is permitted')
    if (run / 'STOP').exists() or (run / 'READY.json').exists():
        raise ValueError('Run already used')
    if not 1024 <= a.port <= 65535:
        raise ValueError('Invalid unprivileged port')
    sys.path.insert(0, str(packet / 'source'))
    from planner_server import ThreadingHTTPServer, Handler, PlannerAPI, PlannerStore
    store = PlannerStore(a.state_root, a.geometry)
    store.geometry()
    server = ThreadingHTTPServer(('127.0.0.1', a.port), Handler)
    server.daemon_threads = False
    settings = load_companion(packet) if a.port == 8786 else None
    feed = Path(settings["playerFeed"]) if settings else None
    server.api = PlannerAPI(packet / 'source', store, a.port, player_feed=feed)
    roster = "Unregistered"
    if settings:
        try:
            roster = ensure_roster(settings)
        except (OSError, ValueError, http.client.HTTPException) as exc:
            roster = "Unavailable (" + type(exc).__name__ + ")"
    errors = []
    def serve():
        try:
            server.serve_forever(poll_interval=0.25)
        except BaseException as exc:
            errors.append(type(exc).__name__)
    thread = threading.Thread(target=serve, name='owned-planner-service')
    thread.start()
    try:
        (run / 'READY.json').write_text(json.dumps({'port': a.port, 'planningOnly': True, 'liveRoster': roster}), encoding='utf-8')
        while thread.is_alive() and not (run / 'STOP').exists():
            time.sleep(0.5)
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
        (run / 'CLOSED.json').write_text(json.dumps({'serviceThreadEnded': True, 'requestWritersClosed': True, 'errors': errors}), encoding='utf-8')
    if errors:
        raise RuntimeError('Planning service ended unexpectedly')


if __name__ == '__main__':
    main()
