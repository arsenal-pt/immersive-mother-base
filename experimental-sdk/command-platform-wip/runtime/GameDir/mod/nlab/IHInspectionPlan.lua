-- Pure IH-only temporary inspection placement plan; no walking/spawn/controller proof.
local P={version="0.2.6",maxParticipants=18,holdSeconds=180}
local allowed={DOCTOR_0=true,NURSE_3_FEMALE=true,DDS_RESEARCHER=true,DDS_RESEARCHER_FEMALE=true,DDS_GROUNDCREW=true}
local function finite(v)return type(v)=="number"and v==v and math.abs(v)<1e9 end
function P.PadReady(ctx,player)
 return ctx and ctx.mission==30050 and ctx.cluster0==0 and ctx.layout==3 and player and finite(player.x)and finite(player.y)and finite(player.z)and math.abs(player.y)<2 and(player.x-7.7)^2+(player.z+24)^2<=45*45
end
function P.Create(roster,observations,ctx,player,layout)
 assert(P.PadReady(ctx,player),"Return to the main Command Platform inspection pad")
 local formation=layout and layout.muster and layout.muster.formations and layout.muster.formations[2]
 assert(formation and formation.columns==6 and formation.rows==3 and #formation.slots==18,"Reviewed 6x3 inspection pad unavailable")
 local pool={}
 for _,s in ipairs(roster or{})do
  local o=observations[s.id]
  if s.engineType=="TppHostage2"and allowed[s.bodyType]and s.name and s.name:match("^ih_person_")and s.locator and s.locator:match("^ih_hostage_%d%d%d%d$")and s.cluster==1 and s.controlMode=="observe_only"and o and o.real==true and o.alive==true and o.nativeLifeStatus==0 then pool[#pool+1]=s end
 end
 table.sort(pool,function(a,b)return a.name<b.name end)
 assert(#pool>0,"No real ordinary IH adults available; children and named actors excluded")
 local out={}
 for i=1,math.min(#pool,P.maxParticipants)do
  local slot=formation.slots[i];assert(finite(slot.x)and finite(slot.y)and finite(slot.z)and finite(slot.yaw)and math.abs(slot.y)<.1 and slot.x>=0 and slot.x<=14 and slot.z>=-28 and slot.z<=-18,"Inspection pad differs from reviewed ground-level footprint")
  out[i]={spec=pool[i],slot={x=slot.x,y=slot.y,z=slot.z,yaw=slot.yaw},origin={x=observations[pool[i].id].x,y=observations[pool[i].id].y,z=observations[pool[i].id].z}}
 end
 return out,#pool-#out
end
function P.Commands(slot,offsetY)
 offsetY=finite(offsetY)and math.abs(offsetY)<=4 and offsetY or 0
 return {{id="SetEnabled",enabled=true},{id="SetHostage2Flag",flag="unlocked",on=true,updateModel=true},
 {id="SetHostage2Flag",flag="disableFulton",on=true},{id="SetHostage2Flag",flag="commonNpc",on=true},
 {id="SetDisableDamage",life=true,faint=true,sleep=true},
 {id="SpecialAction",action="PlayMotion",path="/Assets/tpp/motion/SI_game/fani/bodies/ptn0/ptn0/ptn0_guilty_c_idl.gani",autoFinish=false,enableMessage=true,enableCollision=false,enableSubCollision=false},
 {id="Warp",degRotationY=slot.yaw,position=Vector3(slot.x,slot.y+.8+offsetY,slot.z)}}
end
return P
