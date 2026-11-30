"""Read/write planning sidecar on loopback. Never imports the game dashboard."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse, json, math, os, time
from floor_planner import PlannerStore, PlannerError, MAX_BYTES, redacted_geometry

STATIC={'/':('floor-planner.html','text/html; charset=utf-8'),
        '/floor-planner.js':('floor-planner.js','application/javascript; charset=utf-8'),
        '/map-geometry.js':('map-geometry.js','application/javascript; charset=utf-8'),
        '/polygon-clipping.js':('polygon-clipping.js','application/javascript; charset=utf-8'),
        '/floor-planner.css':('floor-planner.css','text/css; charset=utf-8')}
def player_snapshot(path):
    """Read the same atomic native map sample as the roster, without accessing its command service."""
    if path is None:
        return {"player": None}
    try:
        with path.open('rb') as stream:
            stat = os.fstat(stream.fileno())
            if not 0 < stat.st_size <= 1024 * 1024:
                return {"player": None}
            state = json.loads(stream.read(stat.st_size))
        player = state.get("player")
        if state.get("schema") != 1 or not isinstance(player, dict):
            return {"player": None}
        if not all(type(player.get(key)) in (int, float) and math.isfinite(player[key]) for key in ("x","y","z","yaw")):
            return {"player": None}
        result = {key:state.get(key) for key in ("inMotherBase","complete","loading","activating","cluster0","layoutCode","playerYawUnit")}
        result["player"] = {key:player[key] for key in ("x","y","z","yaw")}
        result["feedAgeSeconds"] = max(0, time.time() - stat.st_mtime)
        return result
    except (OSError, ValueError, TypeError, AttributeError):
        return {"player": None}


class PlannerAPI:
    def __init__(self,root,store,port=8786,player_feed=None):
        self.player_feed=player_feed
        self.root=Path(root)
        self.store=store
        self.port=port
        context_path = self.root/'workspace-references.json'
        if context_path.stat().st_size > MAX_BYTES:
            raise PlannerError('Reference inventory is too large',503)
        self.references = context_path.read_bytes()
        context = json.loads(self.references)
        _, revision = self.store.geometry()
        if context['schema'] != 1 or context['geometryRevision'] != revision:
            raise PlannerError('References belong to another geometry revision',503)
        for name in ('training-stations.json', 'standing-punch-stations.json', 'gun-counter-stations.json'):
            station_file = self.root / name
            if not station_file.is_file():
                continue
            if station_file.stat().st_size > MAX_BYTES:
                raise PlannerError('Training stations exceed the local reference limit', 503)
            stations = json.loads(station_file.read_bytes())
            if stations['schema'] != 1 or stations['geometryRevision'] != revision:
                raise PlannerError('Training stations belong to another geometry revision', 503)
            features = context['features'] + stations['features']
            if len({row['id'] for row in features}) != len(features):
                raise PlannerError('Duplicate map reference', 503)
            endpoints = {row['id']: row for row in stations['features']}
            for walk in stations['walkIns']:
                start = endpoints.get(walk['approach'])
                end = endpoints.get(walk['stand'])
                if not start or not end or start['stationNode'] != 'approach' or end['stationNode'] != 'stand':
                    raise PlannerError('Training approach has a missing endpoint', 503)
                if any(start.get(key) != end.get(key) for key in ('layoutId','platformId','floorId','trainingSlot','trainingDrill')):
                    raise PlannerError('Training approach spans different stations or decks', 503)
            context['features'] = features
            context.setdefault('walkIns', []).extend(stations['walkIns'])
        self.references = json.dumps(context,ensure_ascii=False,separators=(',',':')).encode('utf-8')
        self.photos = {}
        for row in context['photos']:
            url = row['url']
            name = url.removeprefix('/references/')
            if url != '/references/' + name or Path(name).name != name or not name.endswith('.jpg'):
                raise PlannerError('Invalid local screenshot reference',503)
            self.photos[url] = self.root/'references'/name
    def request(self,method,path,headers,raw=b''):
        hosts={f'127.0.0.1:{self.port}',f'localhost:{self.port}'}
        if headers.get('Host') not in hosts: raise PlannerError('Loopback Host required',403)
        route=path.split('?',1)[0]
        if method=='GET':
            if route in STATIC:
                name,mime=STATIC[route]; return 200,mime,(self.root/name).read_bytes()
            if route=='/planner-references':
                return 200,'application/json; charset=utf-8',self.references
            if route in self.photos:
                file = self.photos[route]
                if file.is_symlink() or file.stat().st_size > 4*1024*1024:
                    raise PlannerError('Screenshot is unavailable',503)
                return 200,'image/jpeg',file.read_bytes()
            if route=='/planner-geometry':
                g,r=self.store.geometry(); value={'geometry':redacted_geometry(g),'geometryRevision':r}
            elif route=='/planner-draft': value=self.store.read()
            elif route=='/planner-player': value=player_snapshot(self.player_feed)
            else: raise PlannerError('Unknown planning route',404)
        elif method=='POST':
            if route!='/planner-draft': raise PlannerError('Unknown planning route',404)
            if headers.get('Origin') not in {f'http://{h}' for h in hosts}: raise PlannerError('Same-origin planning request required',403)
            if headers.get('Content-Type','').split(';')[0]!='application/json': raise PlannerError('JSON required',415)
            value=self.store.save(raw)
        else: raise PlannerError('Method unavailable',405)
        return 200,'application/json; charset=utf-8',json.dumps(value,ensure_ascii=False,allow_nan=False).encode('utf-8')

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup(); self.connection.settimeout(10)
    def respond(self,method):
        try:
            raw=b''
            if method=='POST':
                try: count=int(self.headers.get('Content-Length','0'))
                except ValueError: raise PlannerError('Invalid Content-Length')
                if not 0<count<=MAX_BYTES: raise PlannerError('Plan exceeds 2 MiB or body is empty',413)
                if self.headers.get('Transfer-Encoding'): raise PlannerError('Chunked requests unavailable')
                raw=self.rfile.read(count)
                if len(raw)!=count: raise PlannerError('Incomplete request body')
            code,mime,data=self.server.api.request(method,self.path,self.headers,raw)
        except PlannerError as e:
            code,mime,data=e.status,'application/json; charset=utf-8',json.dumps({'error':str(e)}).encode()
        except OSError:
            code,mime,data=503,'application/json; charset=utf-8',b'{"error":"Private planning file unavailable"}'
        self.send_response(code); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' blob: data:; frame-src http://127.0.0.1:8785; object-src 'none'; base-uri 'none'; frame-ancestors http://127.0.0.1:8785 http://localhost:8785")
        self.end_headers(); self.wfile.write(data)
    def do_GET(self): self.respond('GET')
    def do_POST(self): self.respond('POST')

def main():
    a=argparse.ArgumentParser(description='Planning-only Mother Base sidecar; no game commands')
    a.add_argument('--geometry',required=True,type=Path)
    a.add_argument('--state-root',required=True,type=Path)
    a.add_argument('--port',type=int,default=8786)
    args=a.parse_args()
    if not 1024<=args.port<=65535: a.error('Use an unprivileged port')
    root=Path(__file__).resolve().parent; store=PlannerStore(args.state_root,args.geometry)
    store.geometry()  # Fail before opening listener if the private geometry is absent/invalid.
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler); server.daemon_threads=True
    server.api=PlannerAPI(root,store,args.port)
    print(f'Planning-only sidecar ready at http://127.0.0.1:{args.port}/',flush=True)
    server.serve_forever()
if __name__=='__main__': main()
