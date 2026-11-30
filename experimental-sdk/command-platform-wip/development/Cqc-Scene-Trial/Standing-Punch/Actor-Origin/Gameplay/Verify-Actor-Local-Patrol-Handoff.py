from pathlib import Path
import ast, hashlib, json, sys
case, package = map(Path,sys.argv[1:])
first = case/'native-handoff'
final = case/'native-handoff-r3'
def load(path):
    return json.loads(path.read_bytes())
def hash_of(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def function(path, name):
    return ast.dump(next(n for n in ast.parse(path.read_bytes()).body if isinstance(n,ast.FunctionDef) and n.name == name),include_attributes=False)
old = load(first/'HANDOFF-SOURCES.json')
new = load(final/'HANDOFF-SOURCES.json')
assert new.keys() == old.keys() | {'Review-Actor-Local-Punch.py'}
for key, val in new.items():
    assert hash_of(final/key) == val
    if key not in ('Review-Actor-Local-Punch.py', 'Observe-Training.py'):
        assert hash_of(first/key) == val == old[key]
assert function(first/'Observe-Training.py','check_payload') == function(final/'Observe-Training.py','check_payload')
preflight = load(case/'PRIVATE-GAMEPLAY-HANDOFF-VERIFIED.json')
assert preflight['version'] == '1.0.0-scene.22' and preflight['physicalPrivateArchive'] == 'ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87'
assert preflight['proof'] == hash_of(package/'SCENE-TRIAL-VERIFIED.json')
flow_path = case/'flow-r3/OBSERVER-FLOW.PRIVATE.json'
geom_path = case/'ACTOR-LOCAL-TERMINAL-GEOMETRY.PRIVATE.json'
flow, geom = load(flow_path), load(geom_path)
assert len(flow['cases'])==4 and all(row['secondsAfterTerminal']==6 and row['staff']==4 for row in flow['cases'].values())
assert len(geom['stations'])==4 and sum(len(x['rejected']) for x in geom['stations'])>=30
result = {'package':'1.0.0-scene.22', 'launcher':new['Trial-Actor-Local-Training.py'],
          'observer':new['Observe-Training.py'],'actorLocalPunchReviewer':new['Review-Actor-Local-Punch.py'],
          'physicalArchiveQualification':{'receipt':hash_of(case/'PRIVATE-GAMEPLAY-HANDOFF-VERIFIED.json'),
              'sameCheckPayloadCode':True,'sameActorLocalArchiveValidator':True,
              'actualPrivateArchiveSHA256':preflight['physicalPrivateArchive'],'rereadForGeometryOnlyChange':False},
          'previousReviewerFailure':hash_of(case/'FLOW-R1-FAILED.PRIVATE.log'),
          'oldRequestCountingFailure':load(next((case/'flow-r2/common_origin-completed').glob('scene-observation-*/RESULT.json')))['error'],
          'recorderCases':hash_of(case/'PATROL-RETURN-CASES.PRIVATE.json'),'normalObserverFixture':hash_of(flow_path),
          'geometricChecks':hash_of(geom_path),'negativeCases':sum(len(v['rejected']) for v in geom['stations']),'oldStationReviewerPreserved':True,'fallbackToOldOrigin':False,
          'nativeGameplay':False,'installed':False,'ordinaryCameraFootageStillRequired':True}
with (case/'ACTOR-LOCAL-PATROL-HANDOFF-VERIFIED.PRIVATE.json').open('x',encoding='utf-8') as stream:
    json.dump(result,stream,indent=2)
print(json.dumps(result))
