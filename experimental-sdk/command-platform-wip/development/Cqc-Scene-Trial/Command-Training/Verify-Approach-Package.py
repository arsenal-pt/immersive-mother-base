"""Bind the reopened route package to the verified coordinate table consumed by the game controller."""
from pathlib import Path
import hashlib
import json
import sys


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def main(report_path, accepted_hash, route_map, output):
    assert digest(report_path)==accepted_hash
    report=json.loads(report_path.read_bytes())
    assert report["status"]=="EIGHT_APPROACH_ROUTES_OFFLINE_VERIFIED_NATIVE_OPEN"
    assert report["all720OldOrdinalsAndEventsExact"] and report["allOldRawSectionPrefixesExact"]
    assert report["controlFPKExactOriginal"] and report["sourceOriginalsPreserved"] and report["tamperedOldNodeRejected"]
    assert report["independentRawV3Reader"] and report["candidateRouteCount"]==728 and report["candidateNodeCount"]==1471
    assert (report["newRouteCount"],report["newNodeCount"])==(8,16)
    assert report["outerArchiveSlot"]=="3f5b15890f88e.fpk"
    assert report["innerMember"]=="/Assets/tpp/level/mission2/nlab/nlab_routes.frt"
    table=json.loads(route_map.read_bytes())
    old=report["sourceFPK"];new=report["candidateFPK"];frt=report["candidateFRT"]
    assert report["oldTypedDerivedParametersExact"] and report["FPKMemberCount"]==1 and report["FPKReferences"]==[]
    assert report["reopenedFRT"]["sha256"]==frt["sha256"]
    for item in (old,new,frt,report["reopenedFRT"]):
        path=Path(item["path"])
        assert path.is_file() and path.stat().st_size==item["bytes"] and digest(path)==item["sha256"]
    assert old["sha256"]=="46dbebbd6606ed9cff2b38927bc78078905b1736ee3c2c3bf88c347ca1111052"
    assert table["decodedRouteSha256"]==frt["sha256"]==digest(Path(table["decodedRouteFile"]))
    assert Path(table["decodedRouteFile"]).read_bytes()==Path(frt["path"]).read_bytes()
    result=dict(scope="REOPENED_NAMED_TRAINING_ROUTES",sourceReport=str(report_path),sourceReportSha256=accepted_hash,
          decodedRouteSha256=frt["sha256"],oldPackageSha256=old["sha256"],packageFile=new["path"],packageSha256=new["sha256"],
          routeMapSha256=digest(route_map))
    with output.open("x",encoding="utf8") as stream:
        json.dump(result,stream,indent=2)
    print(digest(output),result["routeMapSha256"])


if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]),Path(sys.argv[4]))
