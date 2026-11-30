-- Initialize the actual staged provider using a clearly synthetic native asset table.
local nativeRoutes=control=="empty"and{}or{"fixture_native_patrol_after_CQC"}
local assets={plnt0={soldierList={"fixture_dd_1","fixture_dd_2","fixture_dd_3","fixture_dd_4"},soldierRouteList={Sneak={{inPlnt=nativeRoutes}},Night={}}}}
TppEnemy={GetMBEnemyAssetTable=function(cluster)assert(cluster==1);return assets end}
TppLocation={GetMbStageClusterGrade=function(cluster)assert(cluster==1);return 1 end}
mvars={};GameObject.NULL_ID=-1
GameObject.GetGameObjectId=function(kind,name)assert(kind=="TppSoldier2");return assert(tonumber(name:match("fixture_dd_(%d)")))end
TppGameObject.NPC_LIFE_STATE_DEAD=7
local oldLoad=loadfile
loadfile=function(path)if path:match("native%-staff%-names.lua$")then return nil end;return oldLoad(path)end
local realProvider=assert(loadstring(read_provider(),"@Actual-Staged-NpcSoldiers.lua"))()
local opened=io.open;io.open=function()return nil end
realProvider.Update({inGame=true,missionCanStart=true},0)
io.open=opened
info=realProvider.GetNativeInfo()
for id=1,4 do assert(info[id]and info[id].platform==0 and info[id].cluster==1)end
soldiers=realProvider