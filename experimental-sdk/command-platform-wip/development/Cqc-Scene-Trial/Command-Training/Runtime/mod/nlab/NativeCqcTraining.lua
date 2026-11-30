-- Ambient native CQC rehearsal. No player/camera/pad calls, attacks, spawns or forced realization.
local counterChildKey={}
local M={version="0.3.0-counter-no-overrides"}
function M.Create(core,world,layout,soldiers,proof,counterOptions)
 local root=InfCore.paths.mod.."nlab/"
 local policy=assert(loadfile(root.."CqcRosterPolicy.lua"))()
 local pairs=assert(loadfile(root.."CqcPairPlan.lua"))()
 local formation=assert(loadfile(root.."CqcTrainingPlan.lua"))()
 local drill=assert(loadfile(root.."CqcDrillSession.lua"))()
 local observer=assert(loadfile(root.."NativeMotionObserver.lua"))()
 local counterProfile=(function()
-- Generated only from exact reopened private motion/route evidence. No native acceptance.
return {
 ["version"]="0.3.0-counter-diagnostic",
 ["basis"]="section-local-rigid",
 ["optionalTransformOverrides"]="omitted",
 ["nativeAccepted"]=false,
 ["privateBankSha256"]="5adde079ffd3bbeb164005612e0db2d2f396936ef53fbe1518f33579fda7d46f",
 ["bankReceiptSHA256"]="22f98ddd51dec7e7c5a18e1fa2986ddf985f3100b9e610916f77aee96c2e4067",
 ["coordinatesSHA256"]="71b5d1146fba5d4d82c542b94a470b520b0e3d8f6a686ff174eb1397a937f52f",
 ["approachesSHA256"]="cf7fb71cacc733db20183f623cb2d8b53971b180f30037f1ef85b69d48b0cc5d",
 ["frameIntervals"]={185,203,230,96},
 ["selectedIntervalsPerSecond"]=30,
 ["nativeEffectiveRateVerified"]=false,
 ["rounds"]=4,
 ["cycles"]=2,
 ["readyDelta"]={
  ["x"]=-0.13808567449450493,
  ["y"]=0.0,
  ["z"]=1.5363250374794006
 },
 ["actions"]={{
   ["name"]="contact",
   ["frames"]=185,
   ["initiator"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_counter.gani",
    ["bodySHA256"]="2983f0e5529b231054693afafaff1182e795c23c1bea68c150e7a7b9074862ef",
    ["frames"]=185,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.3430963158607483,
     ["y"]=0.0,
     ["z"]=0.2865593135356903
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,-0.3827720582485199,0.0,0.9238427877426147},
    ["exitYawRadians"]=-0.7855900070407642,
    ["sourceEntry"]={
     ["x"]=0.09731582552194595,
     ["y"]=0.0,
     ["z"]=-0.7851952314376831
    },
    ["sourceEntryYawRadians"]=0.0,
    ["roleOpening"]={
     ["x"]=0.09731582552194595,
     ["y"]=0.0,
     ["z"]=-0.7851952314376831
    },
    ["roleOpeningYawRadians"]=0.0
   },
   ["receiver"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_fall.gani",
    ["bodySHA256"]="5924e7b57cacc122f62a74b679dc1f43cbef96d1ae47a832303064cdb988e670",
    ["frames"]=185,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.06963016092777252,
     ["y"]=0.0,
     ["z"]=0.09132979810237885
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,-0.9238428473472595,0.0,0.38277196884155273},
    ["exitYawRadians"]=-2.3560028091165695,
    ["sourceEntry"]={
     ["x"]=-0.040769848972558975,
     ["y"]=0.0,
     ["z"]=0.7511298060417175
    },
    ["sourceEntryYawRadians"]=3.141592502593994,
    ["roleOpening"]={
     ["x"]=-0.040769848972558975,
     ["y"]=0.0,
     ["z"]=0.7511298060417175
    },
    ["roleOpeningYawRadians"]=3.141592502593994
   }
  },{
   ["name"]="watch",
   ["frames"]=203,
   ["initiator"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_watch_a.gani",
    ["bodySHA256"]="4cb4540b9958b3e0e4477805b67a62a1052ced2799dba38a03376b2aacbbbad8",
    ["frames"]=203,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.0,0.0,1.0},
    ["exitYawRadians"]=0.0,
    ["sourceEntry"]={
     ["x"]=0.44041213393211365,
     ["y"]=0.0,
     ["z"]=-0.4986359179019928
    },
    ["sourceEntryYawRadians"]=-0.7855900526046753,
    ["roleOpening"]={
     ["x"]=0.09731582552194595,
     ["y"]=0.0,
     ["z"]=-0.7851952314376831
    },
    ["roleOpeningYawRadians"]=0.0
   },
   ["receiver"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_recover_a.gani",
    ["bodySHA256"]="50ef01cd678dd9a1fbbaad83a58b47d47462875ed7c769ded92cecde827c92d8",
    ["frames"]=203,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.031571242958307266,
     ["y"]=0.0,
     ["z"]=-0.06553764641284943
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.0,0.0,1.0},
    ["exitYawRadians"]=0.0,
    ["sourceEntry"]={
     ["x"]=-0.11040886491537094,
     ["y"]=0.0,
     ["z"]=0.6598313450813293
    },
    ["sourceEntryYawRadians"]=0.7855900526046753,
    ["roleOpening"]={
     ["x"]=-0.040769848972558975,
     ["y"]=0.0,
     ["z"]=0.7511298060417175
    },
    ["roleOpeningYawRadians"]=3.141592502593994
   }
  },{
   ["name"]="recover",
   ["frames"]=230,
   ["initiator"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_watch_b.gani",
    ["bodySHA256"]="0d1afdd93cc6c9b73a313487c5d0e1e3ed1125e05bdcc8a5cfa4098adadaa78a",
    ["frames"]=230,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.0,0.0,1.0},
    ["exitYawRadians"]=0.0,
    ["sourceEntry"]={
     ["x"]=0.44041213393211365,
     ["y"]=0.0,
     ["z"]=-0.4986359179019928
    },
    ["sourceEntryYawRadians"]=-0.7855900526046753,
    ["roleOpening"]={
     ["x"]=0.09731582552194595,
     ["y"]=0.0,
     ["z"]=-0.7851952314376831
    },
    ["roleOpeningYawRadians"]=0.0
   },
   ["receiver"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_recover_b.gani",
    ["bodySHA256"]="cd6511710c6c6bbf4c8959fedcf96303551fdfeea7922ddb4dcceeac6a8d4375",
    ["frames"]=230,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=-0.2511746883392334,
     ["y"]=0.0,
     ["z"]=-0.2529805302619934
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.0,0.0,1.0},
    ["exitYawRadians"]=0.0,
    ["sourceEntry"]={
     ["x"]=-0.13443991541862488,
     ["y"]=0.0,
     ["z"]=0.5911695957183838
    },
    ["sourceEntryYawRadians"]=0.7855900526046753,
    ["roleOpening"]={
     ["x"]=-0.040769848972558975,
     ["y"]=0.0,
     ["z"]=0.7511298060417175
    },
    ["roleOpeningYawRadians"]=3.141592502593994
   }
  },{
   ["name"]="return",
   ["frames"]=96,
   ["initiator"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_step_lead.gani",
    ["bodySHA256"]="790a5d549e04ed5eec3dc06792389f153de760bf033d705c8be3d8428170fb2c",
    ["frames"]=96,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=-0.4452260732650757,
     ["y"]=0.0,
     ["z"]=0.04006314277648926
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.3827720582485199,0.0,0.9238427877426147},
    ["exitYawRadians"]=0.7855900070407642,
    ["sourceEntry"]={
     ["x"]=0.44041213393211365,
     ["y"]=0.0,
     ["z"]=-0.4986359179019928
    },
    ["sourceEntryYawRadians"]=-0.7855900526046753,
    ["roleOpening"]={
     ["x"]=0.09731582552194595,
     ["y"]=0.0,
     ["z"]=-0.7851952314376831
    },
    ["roleOpeningYawRadians"]=0.0
   },
   ["receiver"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_step_partner.gani",
    ["bodySHA256"]="77297a3ba7d4f7a8c0a214a4f0fa367f9ce62841d7e0b913aa9d886df5e155cf",
    ["frames"]=96,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.2042660415172577,
     ["y"]=0.0,
     ["z"]=0.43231523036956787
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.9238428473472595,0.0,0.38277196884155273},
    ["exitYawRadians"]=2.3560028091165695,
    ["sourceEntry"]={
     ["x"]=-0.4909317195415497,
     ["y"]=0.0,
     ["z"]=0.589961051940918
    },
    ["sourceEntryYawRadians"]=0.7855900526046753,
    ["roleOpening"]={
     ["x"]=-0.040769848972558975,
     ["y"]=0.0,
     ["z"]=0.7511298060417175
    },
    ["roleOpeningYawRadians"]=3.141592502593994
   }
  }},
 ["holds"]={
  ["initiator"]={
   ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_ready_lead.gani",
   ["bodySHA256"]="84a23765dbfe671b8bf16e3ca3a53ab4ca88b5401b06458033f65fb835499d12",
   ["frames"]=6,
   ["entry"]={
    ["x"]=0.0,
    ["y"]=0.0,
    ["z"]=0.0
   },
   ["finish"]={
    ["x"]=0.0,
    ["y"]=0.0,
    ["z"]=0.0
   },
   ["entryRotation"]={0.0,0.0,0.0,1.0},
   ["exitRotation"]={0.0,0.0,0.0,1.0},
   ["exitYawRadians"]=0.0,
   ["sourceEntry"]={
    ["x"]=0.09731582552194595,
    ["y"]=0.0,
    ["z"]=-0.7851952314376831
   },
   ["sourceEntryYawRadians"]=0.0,
   ["roleOpening"]={
    ["x"]=0.09731582552194595,
    ["y"]=0.0,
    ["z"]=-0.7851952314376831
   },
   ["roleOpeningYawRadians"]=0.0
  },
  ["receiver"]={
   ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_ready_partner.gani",
   ["bodySHA256"]="8ba3722b57300d8d2e175e4eb4d73251ff701100d4adf21526e8c8cdaf5ab8c7",
   ["frames"]=6,
   ["entry"]={
    ["x"]=0.0,
    ["y"]=0.0,
    ["z"]=0.0
   },
   ["finish"]={
    ["x"]=0.0,
    ["y"]=0.0,
    ["z"]=0.0
   },
   ["entryRotation"]={0.0,0.0,0.0,1.0},
   ["exitRotation"]={0.0,0.0,0.0,1.0},
   ["exitYawRadians"]=0.0,
   ["sourceEntry"]={
    ["x"]=-0.040769848972558975,
    ["y"]=0.0,
    ["z"]=0.7511298060417175
   },
   ["sourceEntryYawRadians"]=3.141592502593994,
   ["roleOpening"]={
    ["x"]=-0.040769848972558975,
    ["y"]=0.0,
    ["z"]=0.7511298060417175
   },
   ["roleOpeningYawRadians"]=3.141592502593994
  }
 },
 ["stations"]={{
   ["station"]=1,
   ["center"]={9.913187039386344,0.0,-19.60682616002523},
   ["openingWorldOrigin"]={9.883809330349065,0.0,-19.59177872029482},
   ["openingYawRadians"]=-0.0688453454536054,
   ["oppositeWorldOrigin"]={9.942564748423623,0.0,-19.621873599755638},
   ["oppositeYawRadians"]=3.072747308136188,
   ["widthMetres"]=1.542518152801087,
   ["oppositeRoleMarkErrorMm"]=0.0009151423130567257,
   ["marks"]={{
     ["role"]="lead",
     ["name"]="nlab_c1_counter_s1_lead_01602",
     ["hash"]=4294908224,
     ["xyz"]={10.03490924835205,0.0,-20.368419647216797},
     ["routeYawDegrees"]=356.0558480201419,
     ["sourceHeadingDegrees"]=356.0554522663882,
     ["headingQuantizationDegrees"]=0.0003957537536956489,
     ["distanceInsideWiderEndMetres"]=0.39903902131155655,
     ["firstPoseRootErrorMm"]=0.00034354477220832993
    },{
     ["role"]="partner",
     ["name"]="nlab_c1_counter_s1_partner_20508",
     ["hash"]=4294957805,
     ["xyz"]={9.791464805603027,0.0,-18.845232009887695},
     ["routeYawDegrees"]=176.0531013962005,
     ["sourceHeadingDegrees"]=176.05545727534457,
     ["headingQuantizationDegrees"]=0.002355879144078882,
     ["distanceInsideWiderEndMetres"]=0.39903836275717586,
     ["firstPoseRootErrorMm"]=0.0009151423164077275
    }}
  },{
   ["station"]=2,
   ["center"]={14.720560039386344,0.0,-19.66434816002523},
   ["openingWorldOrigin"]={14.691182330349065,0.0,-19.64930072029482},
   ["openingYawRadians"]=-0.0688453454536054,
   ["oppositeWorldOrigin"]={14.749937748423623,0.0,-19.67939559975564},
   ["oppositeYawRadians"]=3.072747308136188,
   ["widthMetres"]=1.542518152801087,
   ["oppositeRoleMarkErrorMm"]=0.0009016647276789635,
   ["marks"]={{
     ["role"]="lead",
     ["name"]="nlab_c1_counter_s2_lead_25136",
     ["hash"]=4294884831,
     ["xyz"]={14.84228229522705,0.0,-20.425941467285156},
     ["routeYawDegrees"]=356.0558480201419,
     ["sourceHeadingDegrees"]=356.0554522663882,
     ["headingQuantizationDegrees"]=0.0003957537536956489,
     ["distanceInsideWiderEndMetres"]=0.39903919159028645,
     ["firstPoseRootErrorMm"]=0.0003266625550329885
    },{
     ["role"]="partner",
     ["name"]="nlab_c1_counter_s2_partner_51387",
     ["hash"]=4294869462,
     ["xyz"]={14.598837852478027,0.0,-18.902755737304688},
     ["routeYawDegrees"]=176.0531013962005,
     ["sourceHeadingDegrees"]=176.05545727534457,
     ["headingQuantizationDegrees"]=0.002355879144078882,
     ["distanceInsideWiderEndMetres"]=0.39904007592326907,
     ["firstPoseRootErrorMm"]=0.0009016647242737349
    }}
  }}
}

 end)()
 local counterChild=counterOptions and counterOptions.key==counterChildKey
 -- The unchanged four-person policy admits the whole cohort before either child.
 -- The private key prevents a public two-person admission path.
 if counterChild then
  -- Only the cohort owns the real registry lease. Each pair closes its own handle.
  observer.Attach=function(registry,subscriptions)
   return assert(counterOptions.prepared).Listen(counterOptions.station,registry,subscriptions)
  end
  local captured=assert(counterOptions.cohort)
  policy.Select=function(roster,actors,observations,site,limit,defer,prepare,service)
   assert(limit==2 and #roster==2 and #captured==2,"counter private pair changed")
   local out={}
   for i,a in ipairs(captured)do
    local actor,o=actors[a.id],observations[a.id]
    assert(roster[i].id==a.id and roster[i].name==a.identity and actor and actor.name==a.identity
     and not actor.activityOwner and o and o.real==true and o.available==true and o.alive~=false
     and not policy.UrgentNeed(actor,defer) and not(service and service(actor)),"captured counter pair unavailable")
    out[i]={id=a.id,identity=a.identity,native=true,role="soldier",available=true,label=a.label}
   end
   return out
  end
  pairs.Build=function(actors)
   assert(#actors==2 and actors[1].id~=actors[2].id and actors[1].identity~=actors[2].identity,"counter pair identity changed")
   local a,b=actors[1],actors[2]
   return {participants=2,pairs=1,fixedPartners=true,rounds={
    {{slot=1,initiator=a.id,receiver=b.id,initiatorIdentity=a.identity,receiverIdentity=b.identity,reverse=false}},
    {{slot=1,initiator=b.id,receiver=a.id,initiatorIdentity=b.identity,receiverIdentity=a.identity,reverse=true}}}}
  end
 end
 local paired=proof.pairedPlaybackVerified==true
 local mode=paired and "paired"or "technique"
 local aliasTrial=proof.neutralAliasTrial==true
 local roleCalibration=proof.neutralRolePlacementCalibration==true
 -- ROOT-SELECTED EXPERIMENT: Fox-local translation is hypothesized native at heading zero.
 -- These stored components are not source-verified native world transforms or floor proof.
 assert(not roleCalibration or(aliasTrial and paired and proof.calibrationContactHeading==0),"role calibration requires paired aliases and exactly zero contact heading")
 local armPaths={
  initiator="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_dd_check.gani",
  receiver="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_dd_feed.gani"}
 local scenePaths={arm_check=armPaths,punch={
  initiator="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_punch.gani",
  receiver="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_recoil.gani"}}
 -- Decoded Soldier2 roots, relative to the puncher's frame-2096 position and yaw.
 local punchStart={x=0.4806535840034485,y=0.0004494786262512207,z=0.8024905920028687}
 local punchEnd={initiator={x=-0.20328252017498016,y=-0.0012041329173371196,z=0.11174553632736206},
  receiver={x=1.0854811668395996,y=0.005964398384094238,z=1.3630176782608032}}
 -- The two body-only aliases contain 304 forward frame intervals at the authored 30 fps.
 local continuousFrames=304
 scenePaths.punch_counter={
  initiator="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_drill_lead.gani",
  receiver="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_drill_partner.gani"}
 local returnEnd={initiator={x=0,y=0.000449478626251221,z=0},
  receiver={x=0.480653584003448,y=0,z=0.802490592002869}}
 local holdPaths={
  initiator="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_hold_punch.gani",
  receiver="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_hold_recoil.gani"}
 -- Soldier2 roots are relative to that participant's own walked mark for every action.
 local kickReadyDelta={x=-1.1150248461840442,y=0,z=2.0579388732688373}
 local kickPrefix="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"
 local kickHolds={initiator=kickPrefix.."kick_hold.gani",receiver=kickPrefix.."fall_hold.gani"}
 local kickActions={
  {name="strike",frames=318,initiator={path=kickPrefix.."kick_strike.gani",entry={x=0,y=0,z=0},finish={x=0,y=0,z=0}},receiver={path=kickPrefix.."fall_strike.gani",entry={x=0,y=0,z=0},finish={x=0.10199815395498568,y=-0.0035456663463264704,z=0.6663548483098598}}},
  {name="watch",frames=256,initiator={path=kickPrefix.."kick_watch.gani",entry={x=0,y=0,z=0},finish={x=0,y=0,z=0}},receiver={path=kickPrefix.."fall_watch.gani",entry={x=0.10199815395498568,y=-0.0035456663463264704,z=0.6663548483098598},finish={x=0.099001530438902918,y=0.0010879874462261796,z=0.65878815786491352}}},
  {name="rise",frames=145,initiator={path=kickPrefix.."kick_rise.gani",entry={x=0,y=0,z=0},finish={x=0,y=0,z=0}},receiver={path=kickPrefix.."fall_rise.gani",entry={x=0.099001530438902918,y=0.0010879874462261796,z=0.65878815786491352},finish={x=-0.0012754761872262321,y=0.0080984737724065781,z=0.74252457754264789}}},
  {name="return",frames=247,initiator={path=kickPrefix.."kick_return.gani",entry={x=0,y=0,z=0},finish={x=0,y=0,z=0}},receiver={path=kickPrefix.."fall_return.gani",entry={x=-0.0012754761872262321,y=0.0080984737724065781,z=0.74252457754264789},finish={x=0,y=0,z=0}}},
 }
 scenePaths.kick_cycle=kickActions[1]
 scenePaths.grounded_counter=counterProfile.actions[1]
 local function scoreActions(scene)return scene=="grounded_counter" and counterProfile.actions or kickActions end
 local function usesMatchedHold(scene)return scene=="punch_counter" or scene=="kick_cycle" or scene=="grounded_counter" end
 local function sceneOffset(scene)return scene=="grounded_counter" and counterProfile.readyDelta or scene=="kick_cycle" and kickReadyDelta or punchStart end
 local function heldPath(scene,role)
  if scene=="grounded_counter"then return counterProfile.holds[role].path end
  return (scene=="kick_cycle" and kickHolds or holdPaths)[role]
 end
 local function actionPath(scene,role,index)
  if scene=="kick_cycle" or scene=="grounded_counter" then return scoreActions(scene)[index][role].path end
  return scenePaths[scene][role]
 end
 local trainingApproaches={
  punch_counter={{"nlab_c1_punch_s1_lead_00794","nlab_c1_punch_s1_partner_00039"},{"nlab_c1_punch_s2_lead_00761","nlab_c1_punch_s2_partner_00225"}},
  kick_cycle={{"nlab_c1_kick_s1_lead_00274","nlab_c1_kick_s1_partner_00387"},{"nlab_c1_kick_s2_lead_00001","nlab_c1_kick_s2_partner_00076"}},
 }
 if counterChild then
  local marks=counterProfile.stations[counterOptions.station].marks
  trainingApproaches.grounded_counter={{marks[1].name,marks[2].name}}
 end
 local function nearMark(p,mark,horizontal,vertical)
  return (p.x-mark.x)^2+(p.z-mark.z)^2<=horizontal^2 and math.abs(p.y-mark.y)<=vertical
 end
 local function usesSceneMarks(scene)return scene=="punch" or usesMatchedHold(scene) end
 local receiverGetupDelta={x=-0.17362797260284424,y=0.0,z=1.0863455440849066}
 local receiverNeutralDelta={x=-0.17362592122731257,y=0.0,z=1.0863476799495402}
 local function copyPoint(p)return{x=p.x,y=p.y,z=p.z}end
 local function finite(v)return type(v)=="number"and v==v and math.abs(v)<math.huge end
 local function copyDispatch(d)
  if not d then return nil end
  local copied={};for key,value in next,d do copied[key]=value end;return copied
 end
 local function offsetPoint(p,d)return{x=p.x+d.x,y=p.y+d.y,z=p.z+d.z}end
 assert(not aliasTrial or(paired and type(proof.neutralPathA)=="string"and type(proof.neutralPathB)=="string"and proof.neutralPathA~=proof.neutralPathB),"alias trial requires paired roles and two distinct resource paths")
 local scheduleReady=not aliasTrial and(paired and proof.fixedStationSessionVerified==true or not paired and proof.sessionVerified==true)and proof.rumbleVerifiedAbsent==true
 local api={scheduleReady=scheduleReady,automatic=proof.automatic==true and scheduleReady,ready=(paired or proof.techniquePlaybackVerified==true)and proof.reversibleOwnershipVerified==true,
  contactThrowsReady=paired,nextAutomatic=Time.GetRawElapsedTimeSinceStartUp()+1200,history={},serial=0}
 local run,last;local ending=false
 local function raw()return Time.GetRawElapsedTimeSinceStartUp()end
 local function safe()
  return vars.missionCode==30050 and gvars.usingNormalMissionSlot==true and MotherBaseStage.GetCurrentCluster()==0
   and MotherBaseStage.GetCurrentLayout()==3 and not MotherBaseStage.IsLoading()and not MotherBaseStage.IsActivating()
 end
 local function position(id)local v=GameObject.SendCommand(id,{id="GetPosition"});return{x=v:GetX(),y=v:GetY(),z=v:GetZ()}end
 local function same(a)
  return safe()and soldiers.GetNativeInfo()[a.id]==a.info and GameObject.SendCommand(a.id,{id="GetStaffId"})==a.staff
 end
-- Private opt-in movement observations; no native behavior command is issued here.
 local function newMovementTrace(r,control)
  local tr={rows={},round=nil,failed=false};local token=control.token
  local function n(v)return finite(v)and v or nil end
  local function s(v)return type(v)=="string"and v:sub(1,192)or nil end
  local function p(v)return type(v)=="table"and finite(v.x)and finite(v.y)and finite(v.z)and{x=v.x,y=v.y,z=v.z}or nil end
  local function scalar(v)local k=type(v);if k=="number"then return n(v)elseif k=="string"then return s(v)elseif k=="boolean"then return v end end
  local function copy(v,depth,seen)
   if type(v)~="table"then return scalar(v)end
   if depth>8 or getmetatable(v)~=nil or seen[v]then return nil end
   seen[v]=true;local out,count={},0
   for k,x in next,v do
    count=count+1;if count>128 then break end
    if type(k)=="string"or(type(k)=="number"and finite(k)and k>0 and k%1==0)then out[k]=copy(x,depth+1,seen)end
   end
   seen[v]=nil;return out
  end
  local function owned(a)
   local actor=world.actors[a.id]
   return run==r and NpcLife._CqcArrivalReview==control and control.token==token and control.EnableMovementTrace==r.arrivalReview.enableMovementTrace
    and r.byId[a.id]==a and actor==a.logicalActor and actor.name==a.identity and a.info==soldiers.GetNativeInfo()[a.id]
    and actor.activityOwner==r.epoch and a.info.activityOwner==r.epoch and a.info.lifeControlled==true
  end
  local function row(a)
   assert(owned(a),"movement observation lease changed")
   local t=tr.rows[a.id]
   if not t then t={schema="cqc-movement-trace-v1",epoch=r.epoch,id=a.id,identity=a.identity,positions={},routes={},ends={},sequence=0,targetGeneration=0,actualYaw="UNKNOWN_NOT_QUERIED",nativeRoutePoint="UNKNOWN_NOT_QUERIED"};tr.rows[a.id]=t end
   return t
  end
  local function query(a,id)
   local ok,v=pcall(GameObject.SendCommand,a.id,{id=id})
   local result={pcallOk=ok,resultType=type(v),finite=ok and(type(v)~="number"or finite(v)),error=not ok and s(v)or nil}
   if ok then result.value=scalar(v)end
   return result
  end
  local function pointQuery(a)
   local started=raw();local ok,v=pcall(function()local q=GameObject.SendCommand(a.id,{id="GetPosition"});return{x=q:GetX(),y=q:GetY(),z=q:GetZ()}end)
   return ok and p(v)or nil,ok,n(started),n(raw())
  end
  function tr.BeginRound(serial)if not tr.firstExchangeRound then tr.firstExchangeRound=serial elseif not tr.round and serial>tr.firstExchangeRound then tr.round=serial end end
  function tr.Route(a,dispatch)
   if r.session.roundSerial~=tr.round then return end
   local t=row(a);t.targetGeneration=t.targetGeneration+1
   if #t.routes>=8 then t.routesTruncated=true;return end
   local d={generation=t.targetGeneration,round=tr.round,scope="later-role-exchange",nativeAcceptanceVerified=false}
   for _,k in ipairs({"commandId","commandRoute","commandPoint","commandIsRelaxed","commandAt","nativePcallObserved","nativePcallOk","nativeResultType","nativeResult","nativeResultFinite","nativeResultLength","providerEntered","providerExit","providerAt","returnedNormally","startedRaw","returnedRaw","worldRealNow","cachedRouteAfter","cachedRoutePointAfter","cachedAssignedAtAfter","cachedTargetSameAfter"})do d[k]=scalar(dispatch[k])end
   t.routes[#t.routes+1]=d
  end
  local function sample(a,where,position,readOk,forced,readStarted,readEnded)
   if not tr.round or a.roleExchangeRound~=tr.round or r.session.roundSerial~=tr.round then return end
   local t=row(a);local now=raw()
   if not t.startedAt then return end
   if not finite(now)or now<t.startedAt or now>t.startedAt+8 then t.windowClosed=true;return end
   if not forced and(t.lastUpdate==r.neutralUpdateSerial or(t.nextPositionAt and now<t.nextPositionAt))then return end
   if #t.positions>=64 then t.positionsTruncated=true;return end
   t.sequence=t.sequence+1;t.lastUpdate=r.neutralUpdateSerial;t.nextPositionAt=now+.25
   local cached=a.info
   local x={sampleId=t.sequence,where=where,rawAt=now,worldAt=n(world.realNow),updateSerial=n(r.neutralUpdateSerial),round=tr.round,position=p(position),positionReadOk=readOk==true,positionFinite=p(position)~=nil,
    positionReadStartedRaw=n(readStarted),positionReadEndedRaw=n(readEnded),positionTiming=forced and"bounded-before-after-query"or"existing-Observe-position; rawAt after read",
    targetGeneration=t.targetGeneration,cachedRoute=s(cached.route),cachedPoint=n(cached.routePoint),cachedAssignedAt=n(cached.assignedAt),cachedLastMoved=n(cached.lastMoved),cachedTargetPresent=cached.target~=nil,cachedDetourUntil=n(cached.detourUntil),
    motionStage=s(a.motionStage),motionCommandId=a.lastMotion and n(a.lastMotion.commandId),currentEndCommandId=a.lastEnd and n(a.lastEnd.commandId),currentEndAt=a.lastEnd and n(a.lastEnd.receivedAt)}
   -- Reuse only already-used read-only soldier queries, at most once per .25 seconds.
   if not t.nextActionAt or now>=t.nextActionAt then
    t.nextActionAt=now+.25;x.action=query(a,"GetActionStatus");x.flags=query(a,"GetStateFlag")
   end
   t.positions[#t.positions+1]=x;t.lastPositionSampleId=x.sampleId
   return x.sampleId
  end
  function tr.Before(a,command)
   if not tr.round or a.roleExchangeRound~=tr.round or r.session.roundSerial~=tr.round or command.commandId~=a.alignCommand then return end
   local t=row(a);if t.prepare then return end
   t.startedAt=raw();assert(finite(t.startedAt),"movement observation clock unavailable")
   t.prepare={commandId=n(command.commandId),path=s(command.path),startFrame=n(command.startFrame),interpFrame=n(command.interpFrame),requestedHeading=n(command.startRot),autoFinish=command.autoFinish==true,enableGravity=command.enableGravity==true,enableCollision=command.enableCollision==true}
   local ok,v=pcall(function()local q=command.startPos;return q and{x=q:GetX(),y=q:GetY(),z=q:GetZ()}end)
   t.prepare.requestedPosition=ok and p(v)or nil
   local at,readOk,started,ended=pointQuery(a);t.prepare.beforeSampleId=sample(a,"prepare-before",at,readOk,true,started,ended);t.prepare.dispatchBoundaryRaw=n(raw())
  end
  function tr.After(a,command,...)
   local t=tr.rows[a.id];if not t or not t.prepare or t.prepare.commandId~=command.commandId or t.prepare.returnCount then return end
   t.prepare.returnedRaw=n(raw());t.prepare.returnCount=select("#",...);local v=select(1,...)
   t.prepare.returnType=type(v);t.prepare.returnValue=scalar(v);t.prepare.returnFinite=type(v)~="number"or finite(v)
   local at,readOk,started,ended=pointQuery(a);t.prepare.afterSampleId=sample(a,"prepare-after",at,readOk,true,started,ended)
  end
  function tr.Observe(a,at)sample(a,"update",at,true,false)end
  function tr.End(a,command)
   local t=tr.rows[a.id];if not t or not t.prepare or command~=t.prepare.commandId then return end
   row(a);if #t.ends>=8 then t.endsTruncated=true;return end
   t.ends[#t.ends+1]={commandId=n(command),receivedAt=n(raw()),latestPositionSampleId=n(t.lastPositionSampleId),updateSerial=n(r.neutralUpdateSerial),note="No callback position query; next Update supplies post-End sample"}
  end
  function tr.Try(method,...)
   local ok=pcall(tr[method],...);if not ok then tr.failed=true end
  end
  function tr.Snapshot(a)
   local t=tr.rows[a.id];if not t then return nil end
   local out=copy(t,0,{});out.observationFailure=tr.failed;return out
  end
  return tr
 end
 local function request(a,command,continuous)
  assert(same(a),"native identity changed")
  if counterChild and command.id=="SpecialAction" and not command.isDisable then
   assert(command.startPos==nil and command.startRot==nil,"counter diagnostic must not override native transform");assert(command.path and command.path:match("^/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_[a-z_]+%.gani$"),"raw counter alias excluded")
  end
  if command.id=="SpecialAction"then
   a.motionRequests=(a.motionRequests or 0)+1
   a.lastMotion={commandId=command.commandId,path=command.path,startFrame=command.startFrame,interpFrame=command.interpFrame,autoFinish=command.autoFinish,disabled=command.isDisable==true,sentAt=raw(),startPos=command.startPos and{x=command.startPos:GetX(),y=command.startPos:GetY(),z=command.startPos:GetZ()},startRot=command.startRot}
   if continuous then
    continuous.sentAt=a.lastMotion.sentAt;continuous.motionRequests=a.motionRequests
    continuous.anchor=a.lastMotion.startPos and copyPoint(a.lastMotion.startPos)or nil;continuous.heading=a.lastMotion.startRot
    if counterChild then continuous.transformOverridesOmitted=true;continuous.actualYaw="UNKNOWN_NOT_QUERIED" end
    continuous.startFrame=a.lastMotion.startFrame;continuous.interpFrame=a.lastMotion.interpFrame
   end
  end
  local tr=run and run.movementTrace
  if tr and command.id=="SpecialAction"and command.commandId==a.alignCommand and a.motionStage=="prepare"then
   tr.Try("Before",a,command)
   local function forward(...)tr.Try("After",a,command,...);return ... end
   return forward(GameObject.SendCommand(a.id,command))
  end
  return GameObject.SendCommand(a.id,command)
 end
 local function rememberFailure(r,a,kind,extra)
  r.motionFailure={kind=kind,time=raw(),epoch=r.epoch,round=r.session and r.session.roundSerial,id=a.id,identity=a.identity,label=a.label,
   role=a.pair and(a.pair.initiator==a.id and"initiator"or"receiver"),stage=a.motionStage,neutralSeq=a.neutralSeq,neutralAlias=a.neutralAlias,
   position=a.observedPosition,origin=a.neutralOrigin,anchor=a.neutralStationAnchor,expectedNeutralAnchor=a.expectedNeutralAnchor,requestedExpectedAnchor=a.requestedExpectedAnchor,positionDelta=a.neutralPositionDelta,lastMotion=a.lastMotion,lastEnd=a.lastEnd,
   roleEndProof=a.roleEndProof,neutralEndProof=a.neutralEndProof,activityOwner=a.info.activityOwner,details=extra}
 end
 -- Diagnostic data only. No extra GameObject/port readiness calls; never gates gameplay.
 local function diagnosticCopy(v,depth)
  local kind=type(v)
  if kind=="boolean"or(kind=="number"and finite(v))then return v end
  if kind=="string"then return #v<=1024 and v or "UNKNOWN_OVERSIZE_STRING"end
  if kind~="table"or depth>=6 then return "UNKNOWN"end
  local out,count={},0
  for key,value in next,v do
   count=count+1;if count>64 then return "UNKNOWN_OVERSIZE_TABLE"end
   if type(key)=="string"or(type(key)=="number"and finite(key))then out[key]=diagnosticCopy(value,depth+1)end
  end
  return out
 end
 local function diagnosticTry(r,fn,...)
  local ok=pcall(fn,...);if not ok then r.terminalDiagnosticError=true end
 end
 local function readinessTag(r,id,identity,phase)
  return {epoch=r.epoch,round=r.session and r.session.roundSerial or "UNKNOWN",tick=r.neutralUpdateSerial or "UNKNOWN",
   actorId=id,identity=identity,phase=phase,worldAt=world.realNow,observedAt=raw()}
 end
 local function attemptReadinessObservation(r,id,identity,phase)
  r.readinessObservations=r.readinessObservations or{}
  local slot=r.readinessObservations[id]or{};r.readinessObservations[id]=slot
  slot.attempt=readinessTag(r,id,identity,phase)
 end
 -- Current preparation proof is independent of the broad lastEnd telemetry.
 local function matchingPrepareEnd(r,a)
  local ended=a.prepareEndProof
  return ended~=nil and ended.epoch==r.epoch and ended.round==r.session.roundSerial
   and ended.commandId==a.alignCommand and ended.stage=="prepare"
 end
 local function completeReadinessObservation(r,a,phase,p,target,result,supported)
  local slot=assert(r.readinessObservations[a.id]);local observation=readinessTag(r,a.id,a.identity,phase)
  observation.position=copyPoint(p);observation.target=target and copyPoint(target)or "UNKNOWN"
  observation.prepared=a.prepared==true;observation.motionStage=a.motionStage or "UNKNOWN"
  observation.alignCommandId=a.alignCommand or "UNKNOWN";observation.lastEnd=a.lastEnd and diagnosticCopy(a.lastEnd,0)or "UNKNOWN"
  observation.prepareEndProof=a.prepareEndProof and diagnosticCopy(a.prepareEndProof,0)or "UNKNOWN"
  observation.matchingPrepareEnd=matchingPrepareEnd(r,a)
  observation.arrivalWithinBounds=target~=nil and(p.x-target.x)^2+(p.z-target.z)^2<.25 and math.abs(p.y-target.y)<.25
  observation.coarseSupported=supported==true;observation.result=diagnosticCopy(result,0)
  observation.logicalActorMatches=world.actors[a.id]==a.logicalActor
  observation.logicalOwner=world.actors[a.id]and world.actors[a.id].activityOwner or "UNKNOWN"
  observation.nativeOwner=a.info.activityOwner or "UNKNOWN";observation.lifeControlled=a.info.lifeControlled==true
  observation.contextSeparatelyObserved="UNKNOWN_NOT_SEPARATELY_QUERIED"
  slot.completed=observation
 end
 local function captureTerminalReadiness(r,reason)
  local session=r.session;local phase=session.state=="ALIGNING"and "align"or session.state=="PLAYING"and "recover"or "capture"
  local out={contract="CQC_TERMINAL_READINESS_DIAGNOSTIC_V1",capturedBeforeOriginalStop=true,capturedAt=raw(),
   stateBeforeStop=session.state,reason=reason or "UNKNOWN",epoch=r.epoch,round=session.roundSerial,tick=r.neutralUpdateSerial or "UNKNOWN",
   phaseDeadline=session.phaseDeadline,reviewToken=r.arrivalReview and r.arrivalReview.token or "UNKNOWN",participants={},
   observationDiagnosticError=r.terminalDiagnosticError==true,noAdditionalNativeReads=true,
   qualification="Cached ORIGINAL Observe result only; same-tick does not mean simultaneous. Older/missing/incomplete values are UNKNOWN, never a new ready/failure verdict or posture proof."}
  local function current(v,a)
   return v and type(out.tick)=="number"and v.tick==out.tick and v.epoch==out.epoch and v.round==out.round and v.actorId==a.id and v.identity==a.identity and v.phase==phase
  end
  for index,a in ipairs(r.actors)do
   if index>6 then out.participantOverflow=true;break end
   local slot=r.readinessObservations and r.readinessObservations[a.id];local observed=slot and slot.completed;local attempt=slot and slot.attempt
   local sameTick=current(observed,a);local currentAttempt=current(attempt,a)
   local row={id=a.id,identity=a.identity,role=a.pair and(a.pair.initiator==a.id and "initiator"or "receiver")or "UNKNOWN",
    epoch=r.epoch,round=session.roundSerial,motionStage=a.motionStage or "UNKNOWN",prepared=a.prepared==true,
    currentAlignCommandId=a.alignCommand or "UNKNOWN",currentRoleCommandId=a.command or "UNKNOWN",currentPrepareEndProof=a.prepareEndProof and diagnosticCopy(a.prepareEndProof,0)or "UNKNOWN",
    lastCorrelatedEnd=a.lastEnd and diagnosticCopy(a.lastEnd,0)or "UNKNOWN",
    currentTarget=a.target and copyPoint(a.target)or "UNKNOWN",cachedPosition=a.observedPosition and copyPoint(a.observedPosition)or "UNKNOWN",
    observationStatus=sameTick and "SAME_TICK_PHASE_RESULT"or observed and "OLDER_OR_OTHER_PHASE_RESULT"or "MISSING",
    attemptStatus=currentAttempt and(not sameTick and "CURRENT_ATTEMPT_WITHOUT_COMPLETED_RESULT"or "CURRENT_COMPLETED_RESULT")or "NO_CURRENT_ATTEMPT",
    observation=observed and diagnosticCopy(observed,0)or "UNKNOWN",attempt=attempt and diagnosticCopy(attempt,0)or "UNKNOWN"}
   out.participants[#out.participants+1]=row
  end
  return out
 end
 local function setPhase(r,phase)
  for _,a in ipairs(r.actors)do core.SetActivityPhase(world,a.id,r.epoch,phase)end
 end
 function api.Stop(reason)
  if not run or ending then return false end;ending=true;local r=run
  r.session.Stop(reason or"manual cancellation")
  if r.listener then local ok=r.listener.Detach();if not ok then r.session.cleanupErrors[#r.session.cleanupErrors+1]={error="message registry changed"}end end
  run=nil
  last={state=r.session.state,reason=r.session.reason,participants={},completedRounds=r.session.completedRounds,
   completedCycles=r.session.completedCycles,trainingStarted=r.session.trainingStarted,trainingEnded=r.session.trainingEnded,
   ended=raw(),cleanupComplete=#r.session.cleanupErrors==0,cleanupErrors=r.session.cleanupErrors,mode=mode,assemblyMoves=r.assemblyMoves,roleExchangeRequests=r.roleExchangeRequests,fixedPartners=true,
   validationOnly=r.validation,contactThrows=paired and r.scene==nil,nativeAttacks=false,motionFailure=r.motionFailure,terminalReadiness=r.terminalReadiness}
  if r.scene then
   last.rehearsal={technique=r.scene,ends=r.sceneEnds,continuousStarts=r.continuousStarts,actionStarts=r.actionStarts,returns=r.sceneReturns,finished=last.state=="FINISHED" and last.cleanupComplete}
  end
  for _,a in ipairs(r.actors)do
   last.participants[#last.participants+1]={id=a.id,identity=a.identity,label=a.label,assemblyDispatch=copyDispatch(a.assemblyDispatch)}
   if r.movementTrace then last.participants[#last.participants].movementTrace=r.movementTrace.Snapshot(a)end
   a.neutralEntry=nil;a.neutralEntryMotion=nil
  end
  r.movementTrace=nil
  if not last.cleanupComplete then last.state="INTERRUPTED"end
  api.history[#api.history+1]={state=last.state,reason=last.reason,ended=last.ended,cleanupComplete=last.cleanupComplete}
  if #api.history>12 then table.remove(api.history,1)end
  api.nextAutomatic=raw()+1200;ending=false;return last.cleanupComplete
 end
 function api.CancelForAction(action)
  if not run or ending then return end
  for _,a in ipairs(run.actors)do if action.actor==a.id then api.Stop("priority routine: "..tostring(action.kind));return end end
 end
 local trainingSite={cluster=1,platform=0,x=14.5,y=0,z=-21}
 local function serviceDue(actor)
  return core.DueService(world,actor)~=nil
 end
 local function selectCohort(roster,observations,limit,prepare,validation)
  return policy.Select(roster,world.actors,observations,trainingSite,limit or 6,
   world.config.deferUnboundNeeds,prepare,validation~=true and serviceDue or nil)
 end
 local readiness
 local nextReadiness=0
 function api.Start(roster,observations,limit,validation,manual,scene)
  assert(scene==nil or (scenePaths[scene]~=nil and limit==(counterChild and 2 or 4) and manual==true and validation~=true
   and roleCalibration and aliasTrial and paired),"scene rehearsal requires the manual calibrated four")
  assert(not world.assemblyReservation,"IH inspection reserves the assembly pad")
  local prepare=manual==true and validation~=true
  local reviewControl=manual==true and type(NpcLife)=="table"and NpcLife._CqcArrivalReview or nil
  if reviewControl then
   assert(roleCalibration and validation~=true and limit==4 and api.automatic==false,"arrival review requires manual calibrated four, automaticOFF")
   assert(type(reviewControl)=="table"and reviewControl.requested==true and type(reviewControl.token)=="string"and #reviewControl.token==32 and reviewControl.token:match("^[a-f0-9]+$"),"fresh external review token required")
   for key in next,reviewControl do assert(key=="token"or key=="requested","arrival review request already consumed or foreign")end
  end
  assert(not run,"training session already active")
  assert(safe()and(not world.group or(prepare and world.group.kind=="GATHERING")),"training requires normal Command; finish muster or the active assembly first")
  assert(api.ready or validation==true,"training still requires native verification")
  local selected,reason=selectCohort(roster,observations,limit,prepare,validation)
  local site=trainingSite
  assert(selected,reason)
  local calibrationSites={}
  if roleCalibration then
   -- Only the original coarse finite/support predicate can be checked here.
   -- EXTERNAL PRECONDITION: root must first verify ordinary arrival at each new target.
   -- A circle/height check is not an independently surveyed native floor polygon.
   local function supportedPoint(p)
    return type(p.x)=="number"and type(p.y)=="number"and type(p.z)=="number"and p.x==p.x and p.y==p.y and p.z==p.z
     and math.abs(p.x)<math.huge and math.abs(p.y)<math.huge and math.abs(p.z)<math.huge
     and math.abs(p.y-site.y)<.4 and(p.x-site.x)^2+(p.z-site.z)^2<1600
   end
   for slot=1,#selected/2 do
    local origin=assert(assert(layout.gather.sites[slot]).formations["2"][1])
    local planned={common=copyPoint(origin),getup=offsetPoint(origin,receiverGetupDelta),neutral=offsetPoint(origin,receiverNeutralDelta)}
    if counterChild then
     local marks=counterProfile.stations[counterOptions.station].marks
     planned.common={x=marks[1].xyz[1],y=marks[1].xyz[2],z=marks[1].xyz[3]}
     planned.neutral={x=marks[2].xyz[1],y=marks[2].xyz[2],z=marks[2].xyz[3]}
    end
    if usesMatchedHold(scene) then
     local wide=formation.SceneMarks(planned.common,planned.neutral,sceneOffset(scene))
     planned.common,planned.neutral=wide.common,wide.neutral
    end
    assert(supportedPoint(planned.common)and supportedPoint(planned.getup)and supportedPoint(planned.neutral),"calibration target outside original coarse support predicate; native floor remains unverified")
    planned.initiatorHeading = formation.StanceHeading(planned.common, planned.neutral)
    planned.receiverHeading = formation.StanceHeading(planned.neutral, planned.common)
    calibrationSites[slot]=planned
   end
  end
  api.serial=api.serial+1
  local epoch="cqc_"..tostring(math.floor(raw()*1000)).."_"..api.serial..(counterChild and "_s"..counterOptions.station.."_c"..counterOptions.campaign or "")
  local r={actors=selected,byId={},epoch=epoch,events=0,validation=validation==true,pairs={},scene=scene,sceneEnds=scene and {} or nil,sceneReturns=usesSceneMarks(scene) and {} or nil,continuousStarts=scene=="punch_counter" and {} or nil,actionStarts=(scene=="kick_cycle" or counterChild) and {} or nil}
  for _,a in ipairs(selected)do
   a.logicalActor=world.actors[a.id];a.staff=a.logicalActor.nativeStaffId;a.info=soldiers.GetNativeInfo()[a.id]
   assert(a.info and not a.info.activityOwner,"native actor already reserved");r.byId[a.id]=a
  end
  local port={}
  port.ContextSafe=function()return safe()and not world.group and not(r.listener and r.listener.handlerErrors>0)end
  port.Observe=function(id,identity,phase)
   local a=r.byId[id];local actor=world.actors[id]
   diagnosticTry(r,attemptReadinessObservation,r,id,identity,phase)
   if not a or not actor or actor.name~=identity or not same(a)then return nil end
   local p=position(id);a.observedPosition=p
   if r.movementTrace then r.movementTrace.Try("Observe",a,p)end
   local entry,submissionOnly
   if aliasTrial and(a.motionStage=="neutral"or a.motionStage=="neutral_pending")then
    assert(finite(p.x)and finite(p.y)and finite(p.z),"neutral direct position unavailable")
    assert(port.ContextSafe()and actor==a.logicalActor and actor.name==a.identity and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"neutral observation identity/lease/context changed")
    entry=a.neutralEntry
    if entry then
     local stamp=r.neutralUpdateWorldNow
     assert(finite(stamp)and stamp==world.realNow and stamp<=raw(),"neutral live observation clock unavailable or incoherent")
     assert(entry.epoch==r.epoch and entry.round==r.session.roundSerial and entry.id==a.id and entry.identity==a.identity and entry.staff==a.staff
      and entry.seq==a.neutralSeq and entry.commandId==a.neutralCommand and entry.alias==a.neutralAlias and entry.path==a.neutralPath
      and a.lastMotion==a.neutralEntryMotion and a.lastMotion.commandId==entry.commandId and a.lastMotion.path==entry.path and not a.lastMotion.disabled,"neutral observation request changed")
     local previousUpdate=entry.observedUpdate or entry.submittedUpdate
     local previousStamp=entry.observedWorldNow or entry.submittedWorldNow
     assert(finite(previousStamp)and((r.neutralUpdateSerial==previousUpdate and stamp==previousStamp)
      or(r.neutralUpdateSerial>previousUpdate and stamp>previousStamp)),"neutral later observation clock did not advance")
     submissionOnly=r.neutralUpdateSerial==entry.submittedUpdate
    else assert(not a.neutralOrigin,"neutral observation request missing")end
   end
   -- Submission is not position confirmation. The first later live Update still uses the fixed bounds.
   if aliasTrial and(a.motionStage=="neutral"or a.motionStage=="neutral_pending")and a.neutralOrigin and not submissionOnly then
    local origin=a.neutralOrigin;local dx,dy,dz=p.x-origin.x,p.y-origin.y,p.z-origin.z
    a.neutralDisplacement=math.sqrt(dx*dx+dz*dz);a.neutralVertical=dy;a.neutralPositionDelta={x=dx,y=dy,z=dz}
    if a.neutralDisplacement>.35 or math.abs(dy)>.25 then
     rememberFailure(r,a,"neutral_drift",{horizontal=a.neutralDisplacement,vertical=dy,horizontalLimit=.35,verticalLimit=.25})
     error("neutral drift actor "..a.id.." horizontal "..a.neutralDisplacement.." vertical "..dy)
    end
   end
   local life=GameObject.SendCommand(id,{id="GetLifeStatus"})
   local status=GameObject.SendCommand(id,{id="GetStatus"})
   local supported=math.abs(p.y-site.y)<.4 and(p.x-site.x)^2+(p.z-site.z)^2<1600
   -- Capture may begin upstairs; alignment still requires the surveyed ground deck.
   if phase=="capture"and not a.info.activityOwner then supported=true end
   if r.scene and phase~="capture" and (actor~=a.logicalActor or a.info.activityOwner~=epoch
    or actor.activityOwner~=epoch or not a.info.lifeControlled) then return nil end
   if a.info.activityOwner and actor.activityOwner~=epoch then return nil end
   -- Read Fox's reported object position independently of the animated root.
   -- Different actions may report the common anchor, the entry, or the animated endpoint.
   if usesSceneMarks(r.scene) and phase=="recover" and a.ended and (not a.sceneExit or r.actionStarts) then
    local ended=assert(a.roleEndProof)
    local entry=assert(a.expectedNeutralAnchor)
    local action=r.actionStarts and scoreActions(r.scene)[ended.actionIndex][ended.role]
    local terminal=action and formation.ScenePoint(entry,a.pair.heading,action.finish)
     or formation.ScenePoint(a.roundPlaybackAnchor or a.pair.anchor,a.pair.heading,(r.scene=="punch_counter" and returnEnd or punchEnd)[ended.role])
    if counterChild then
     local opening=counterProfile.actions[1][ended.role].sourceEntry
     local inSource=formation.ScenePoint(action.sourceEntry,action.sourceEntryYawRadians,action.finish)
     local relative={x=inSource.x-opening.x,y=inSource.y-opening.y,z=inSource.z-opening.z}
     terminal=formation.ScenePoint(entry,a.pair.heading,relative)
     ended.transformOverridesOmitted=true;ended.actualYaw="UNKNOWN_NOT_QUERIED"
     ended.nativeContinuityVerified=false
    end
    local nearest,best
    local function compare(label,point)
     local d=(p.x-point.x)^2+(p.z-point.z)^2
     if math.abs(p.y-point.y)<(action and .025 or .2) and (not best or d<best) then nearest,best=label,d end
    end
    compare("source_terminal",terminal);compare("role_entry",entry)
    if action then
     local sectionEntry=action.entry
     if counterChild then
      local opening=counterProfile.actions[1][ended.role].sourceEntry
      sectionEntry={x=action.sourceEntry.x-opening.x,y=action.sourceEntry.y-opening.y,z=action.sourceEntry.z-opening.z}
     end
     compare("section_entry",formation.ScenePoint(entry,a.pair.heading,sectionEntry))
    else compare("common_origin",a.roundPlaybackAnchor or a.pair.anchor) end
    ended.reportedPosition=copyPoint(p);ended.sourceTerminal=terminal
    ended.positionBasis=nearest;ended.horizontalError=best and math.sqrt(best) or nil
    assert(supported and best and best<=(action and .02^2 or .04),"action ended outside its registered station positions")
    a.sceneExit=copyPoint(p)
   end
   local target=a.target
   local aligned=paired and a.prepared==true or not paired and target and(p.x-target.x)^2+(p.z-target.z)^2<.25 and math.abs(p.y-target.y)<.25
   if r.scene and phase=="align" then
    aligned=aligned and supported and matchingPrepareEnd(r,a) and target~=nil
     and (p.x-target.x)^2+(p.z-target.z)^2<.25 and math.abs(p.y-target.y)<.25
   end
   if usesMatchedHold(r.scene) and phase=="align" and aligned then aligned=nearMark(p,target,.02,.025) end
   if paired and a.roleExchangeRound==r.session.roundSerial then
    -- An earlier prepare/end cannot substitute for the current owned role arrival.
    local matchingEnd=matchingPrepareEnd(r,a)
    aligned=aligned and port.ContextSafe()and actor==a.logicalActor and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true
     and a.motionStage=="prepare"and matchingEnd
     and target and(p.x-target.x)^2+(p.z-target.z)^2<.25 and math.abs(p.y-target.y)<.25
   end
   local allowed=status~=TppGameObject.NPC_STATE_DISABLE and life==TppGameObject.NPC_LIFE_STATE_NORMAL
   if entry and not submissionOnly then
    assert(allowed and supported,"neutral participant unavailable or unsupported")
    entry.confirmed=true;entry.observedUpdate=r.neutralUpdateSerial;entry.observedWorldNow=r.neutralUpdateWorldNow
    entry.observedPosition=copyPoint(p)
   end
   if a.sceneReturn and phase=="align" and aligned and allowed and supported and not a.sceneReturn.arrivedAt then
    a.sceneReturn.arrivedAt=raw();a.sceneReturn.arrived=copyPoint(p)
   end
   local result={identity=identity,available=allowed,supported=supported or(phase=="align"and not a.played),
    aligned=aligned==true,recovered=a.ended==true and supported and(r.scene~=nil or not aliasTrial or(entry and entry.confirmed==true))}
   diagnosticTry(r,completeReadinessObservation,r,a,phase,p,target,result,supported)
   return result
  end
  r.observe=port.Observe
  if reviewControl then
   local review={token=reviewControl.token,control=reviewControl,deadline=raw()+180,phase="ROUTING",released=false}
   r.arrivalReview=review
   local function inspectArrival()
    assert(run==r and safe()and port.ContextSafe()and r.session.state=="ALIGNING"and raw()<review.deadline,"arrival review context/epoch expired")
    assert(NpcLife._CqcArrivalReview==review.control and review.control.token==review.token and review.control.Release==review.release,"arrival review owner changed")
    local rows,ready={},true
    for _,a in ipairs(r.actors)do
     local actor=world.actors[a.id]
     assert(actor and actor.name==a.identity and same(a)and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"arrival review actor identity/lease changed")
     assert(not policy.UrgentNeed(actor,world.config.deferUnboundNeeds),"arrival review urgent need")
     local p=position(a.id);local t=assert(a.target)
     for _,key in ipairs({"x","y","z"})do assert(type(p[key])=="number"and p[key]==p[key]and math.abs(p[key])<math.huge,"fresh arrival position unavailable")end
     local arrived=(p.x-t.x)^2+(p.z-t.z)^2<.25 and math.abs(p.y-t.y)<.25
     ready=ready and arrived
     rows[#rows+1]={id=a.id,identity=a.identity,observedPosition=p,target={x=t.x,y=t.y,z=t.z,route=t.route,point=t.point},arrived=arrived}
    end
    review.rows=rows;review.observedAt=raw();review.phase=ready and"ARRIVED_HELD"or"ROUTING"
    return ready
   end
   review.inspect=inspectArrival
   review.release=function(token,epoch,selected)
    assert(run==r and not review.released and token==review.token and epoch==r.epoch,"stale/foreign arrival review release")
    assert(review.phase=="ARRIVED_HELD"and type(selected)=="table"and #selected==#r.actors,"fresh held cohort required")
    local seen,count={},0
    for _,person in ipairs(selected)do
     local a=r.byId[person.id];assert(a and a.identity==person.identity and not seen[person.id],"arrival release cohort differs");seen[person.id]=true;count=count+1
    end
    assert(count==#r.actors,"dense exact arrival release cohort required")
    assert(inspectArrival(),"actors departed before root visual release")
    review.released=true;review.phase="RELEASED";review.releasedAt=raw();r.session.phaseDeadline=review.releasedAt+12;return true
   end
   review.control.Release=review.release
   review.enableMovementTrace=function(token,wantedEpoch,selected)
    assert(run==r and not r.movementTrace and safe()and port.ContextSafe()and not review.released and review.phase=="ARRIVED_HELD","movement telemetry requires current held review")
    assert(NpcLife._CqcArrivalReview==review.control and review.control.token==token and token==review.token and wantedEpoch==r.epoch and review.control.EnableMovementTrace==review.enableMovementTrace,"movement telemetry owner/token changed")
    assert(type(selected)=="table"and getmetatable(selected)==nil and #selected==#r.actors,"movement telemetry exact cohort required")
    local seen,count={},0
    for _,person in ipairs(selected)do
     local a=r.byId[person.id];local actor=a and world.actors[a.id]
     assert(a and a.identity==person.identity and not seen[a.id]and actor==a.logicalActor and actor.name==a.identity and same(a)and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"movement telemetry actor lease changed")
     seen[a.id]=true;count=count+1
    end
    assert(count==#r.actors,"movement telemetry dense cohort required")
    r.movementTrace=newMovementTrace(r,review.control)
    return{enabled=true,epoch=r.epoch,windowPerActorSeconds=8,maximumPositions=64,maximumRoutes=8,positionHz=4,actionHz=4,nativeCauseVerified=false}
   end
   review.control.EnableMovementTrace=review.enableMovementTrace
  end
  port.Capture=function(id,identity)
   local a=r.byId[id];assert(same(a),"stale native actor")
   assert(GameObject.SendCommand(id,{id="GetStateFlag"})==0,"non-default native flags")
   if counterChild then
     local group=assert(counterOptions.prepared);assert(group.key==counterChildKey and group.logical[id]==world.actors[id],"counter capture group changed")
     return assert(group.saved[id])
    end
    return{controlled=a.info.lifeControlled,target=a.info.target,detour=a.info.detourUntil,
    route=a.info.route,point=a.info.routePoint,identity=identity,equip=GameObject.SendCommand(id,{id="GetCurrentEquipId"})}
  end
  port.Acquire=function(id,identity,saved)
   local a=r.byId[id];assert(same(a),"identity changed before acquisition")
   core.BeginActivity(world,id,identity,epoch,world.realNow);if counterChild then counterOptions.prepared.ownedEpochs[id]=epoch end
   a.info.activityOwner=epoch;a.info.lifeControlled=true;a.info.target=nil;a.info.detourUntil=nil
    -- Vanilla Mother Base soldiers salute the player until explicitly released.
    -- Suppress that response only for this lease; restore it on every exit.
    a.saluteTouched=true;request(a,{id="SetSaluteDisable",enabled=true})
     a.moraleTouched=true;request(a,{id="SetSaluteMoraleDisable",enabled=true})
     a.cqcSaluteTouched=true;request(a,{id="SetSaluteToCqc",enabled=false})
     a.chatTouched=true;request(a,{id="SetDisableOccasionalChat",disable=true})
    if paired and type(saved.equip)=="number"and saved.equip>0 then a.unarmedTouched=true;request(a,{id="SetUnarmed",enabled=true})end
    return true
  end
  port.Arrange=function(round,leases,places,mode)
   assert(mode=="parallel","circle layout is not yet surveyed")
   local firstAssembly=not r.stations;r.stations=r.stations or{}
   local exchange=roleCalibration and not firstAssembly
   if exchange then
    -- Every captured lease/current idle is checked before any actor is changed.
    assert(port.ContextSafe(),"role exchange context changed")
    for _,a in ipairs(r.actors)do
     local actor=world.actors[a.id];local ended=a.roleEndProof;local motion=a.lastMotion
     assert(actor and actor.name==a.identity and same(a)and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"role exchange identity/lease changed")
     assert(not policy.UrgentNeed(actor,world.config.deferUnboundNeeds),"role exchange urgent need")
     assert(a.ended==true and ended and ended.epoch==r.epoch and ended.round==r.session.roundSerial-1,"role exchange missing previous role end")
     if usesSceneMarks(r.scene) then
      assert(a.motionOwned and a.motionStage=="scene_ended" and same(a) and ended.id==a.id and ended.staff==a.staff
       and ended.identity==a.identity and motion and not motion.disabled and motion.commandId==ended.commandId
       and motion.path==ended.path and ended.path==actionPath(r.scene,ended.role,ended.actionIndex) and a.sceneExit,"previous punch role changed")
      local live=position(a.id)
      assert((live.x-a.sceneExit.x)^2+(live.z-a.sceneExit.z)^2<=.04 and math.abs(live.y-a.sceneExit.y)<.2,
       "participant left the punch station before the role swap")
      if usesMatchedHold(r.scene) then
       assert(not r.actionStarts or ended.actionIndex==4,"incomplete kick cycle at role exchange")
       a.previousReturnMark=copyPoint(assert(ended.sourceTerminal))
      end
      a.exchangeOrigin=copyPoint(live)
      a.exchangePreparePath=r.session.roundSerial%2==0 and proof.neutralPathB or proof.neutralPathA
     else
      assert(a.motionOwned==true and(a.motionStage=="neutral"or a.motionStage=="neutral_pending")and a.neutralCommand and motion and not motion.disabled and motion.commandId==a.neutralCommand and motion.path==a.neutralPath,"role exchange does not own current idle")
      a.exchangeOrigin=copyPoint(assert(a.expectedNeutralAnchor))
      a.exchangePreparePath=a.neutralPath==proof.neutralPathA and proof.neutralPathB or proof.neutralPathA
     end
    end
   end
   setPhase(r,firstAssembly and "assembling"or "practising");r.pairs={}
   if exchange and r.movementTrace then r.movementTrace.BeginRound(r.session.roundSerial)end
   for slot,pair in ipairs(round)do
    local siteConfig=assert(layout.gather.sites[slot])
    local origin=assert(siteConfig.formations["2"][1])
    local first=pair.reverse and pair.receiver or pair.initiator
    local second=pair.reverse and pair.initiator or pair.receiver
    local station=r.stations[slot]
    if not station then
     station={first=first,second=second,anchor=origin};r.stations[slot]=station;if counterChild then station.anchor=copyPoint(calibrationSites[slot].common);station.sourceSlot=counterOptions.station end
    end
    assert(station.first==first and station.second==second,"training partners or station changed")
    local active={initiator=pair.initiator,receiver=pair.receiver,anchor=station.anchor,
     heading=roleCalibration and proof.calibrationContactHeading or origin.yaw*math.pi/180+(pair.reverse and math.pi or 0),slot=slot,reverse=pair.reverse}
    local planned=calibrationSites[slot]
    if r.scene then
     local firstMark,secondMark=planned.common,planned.neutral
     if station.walkedMarks then firstMark,secondMark=station.walkedMarks[1],station.walkedMarks[2] end
     if pair.reverse then firstMark,secondMark=secondMark,firstMark end
     planned=usesSceneMarks(r.scene) and formation.SceneMarks(firstMark,secondMark,sceneOffset(r.scene))
      or formation.ArmCheckMarks(firstMark,secondMark)
     if usesMatchedHold(r.scene) and station.walkedMarks then
      planned.common,planned.neutral=copyPoint(firstMark),copyPoint(secondMark)
     end
     active.anchor,active.heading=planned.common,planned.heading
    else
     assert(not roleCalibration or active.heading==0,"nonzero heading is outside this calibration")
    end
    r.pairs[slot]=active
    for index,id in ipairs({station.first,station.second})do
     local a=r.byId[id]
     local targetIndex=exchange and not r.scene and(id==pair.initiator and 1 or 2)or index
     a.target=assert(siteConfig.formations["2"][targetIndex])
     if roleCalibration then
      local target={};for key,value in next,a.target do target[key]=value end
      local point
      if r.scene then point=id==pair.initiator and planned.common or planned.neutral
      else point=targetIndex==1 and planned.common or planned.getup end
      target.x,target.y,target.z=point.x,point.y,point.z
      if usesMatchedHold(r.scene) then
       target.route=trainingApproaches[r.scene][slot][index]
       target.routePoint=0
      end
      a.target=target
     end
     a.sceneReturn=nil;a.sceneExit=nil;a.continuousStart=nil;a.actionStart=nil;a.roundPlaybackAnchor=nil;a.counterReadySent=nil;a.counterArrivalSample=nil
     a.ended=false;a.played=false;a.prepared=not firstAssembly and not exchange;a.prepareEndProof=nil;a.roleExchangeRound=exchange and r.session.roundSerial or nil;a.motionStage=nil;a.pair=active;a.roleEndProof=nil;a.neutralSeq=0;a.neutralCommand=nil;a.neutralPath=nil;a.neutralEndProof=nil;a.neutralOrigin=nil;a.neutralStationAnchor=nil;a.neutralDisplacement=nil;a.neutralVertical=nil;a.neutralPositionDelta=nil;a.calibrationGetupStart=nil;a.expectedNeutralAnchor=nil;a.requestedExpectedAnchor=nil;a.neutralEntry=nil;a.neutralEntryMotion=nil
     if roleCalibration then
      local receiver=a.id==pair.receiver
      -- Facing belongs to this role's mark. Paired contact and get-up keep their authored frame.
      a.stanceHeading = receiver and planned.receiverHeading or planned.initiatorHeading
      if not r.scene then a.calibrationGetupStart=copyPoint(receiver and planned.getup or planned.common) end
      a.expectedNeutralAnchor=copyPoint(receiver and planned.neutral or planned.common)
     end
     a.alignCommand=InfCore.StrCode32(epoch..":align:"..r.session.roundSerial..":"..a.id)
     if firstAssembly then
      request(a,{id="SpecialAction",action="PlayMotion",isDisable=true})
      local dispatch
      if r.arrivalReview then
       -- Callback/cache telemetry only: source-effective point is not an engine readback/ack.
       dispatch={schema="cqc-assembly-dispatch-v1",token=r.arrivalReview.token,epoch=r.epoch,round=r.session.roundSerial,id=a.id,identity=a.identity,kind="move",
        intendedRoute=a.target.route,intendedPoint=a.target.point,intendedPointSpecified=a.target.point~=nil,
        intendedRoutePoint=a.target.routePoint,intendedRoutePointSpecified=a.target.routePoint~=nil,
        effectiveRoute=a.target.route,effectivePoint=a.target.routePoint or 0,effectivePointBasis="pinned-provider-routePoint-default",
        startedRaw=raw(),worldRealNow=world.realNow,returnedNormally=false,nativePcallObserved=false,nativeAcceptanceVerified=false}
       local needs=world.actors[a.id].needs
       for _,key in ipairs({"hunger","thirst","fatigue","hygiene","social","bladder"})do
        local value=needs and needs[key]
        if type(value)=="number"and value==value and math.abs(value)<math.huge then dispatch["cachedNeed_"..key]=value end
       end
       a.assemblyDispatch=dispatch
      end
      local diagnostics=dispatch and{record=dispatch,ownerInfo=a.info,control=r.arrivalReview.control}or nil
      local result=soldiers.ApplyLifeAction({actor=a.id,kind="move",target=a.target},world.realNow,diagnostics)
      if dispatch then
       dispatch.returnedRaw=raw();dispatch.returnedNormally=true;dispatch.firstResultType=type(result)
       dispatch.cachedRouteAfter=a.info.route;dispatch.cachedRoutePointAfter=a.info.routePoint
       dispatch.cachedAssignedAtAfter=a.info.assignedAt;dispatch.cachedTargetSameAfter=a.info.target==a.target
       if type(result)=="boolean"then dispatch.firstResult=result
       elseif type(result)=="number"then
        dispatch.firstResultFinite=result==result and math.abs(result)<math.huge
        if dispatch.firstResultFinite then dispatch.firstResult=result end
       elseif type(result)=="string"then dispatch.firstResult=result:sub(1,160);dispatch.firstResultLength=#result end
      end
      r.assemblyMoves=(r.assemblyMoves or 0)+1
     end
    end
    active.preparing=not firstAssembly and not exchange
   end
   return true
  end
  port.CommandId=function(epoch,round,id,actionIndex)
    local key=epoch..":"..round..":"..id
    if actionIndex then key=key..":kick:"..actionIndex end
    return InfCore.StrCode32(key)
   end
  port.Play=function(id,identity,role,partner,command,saved,actionIndex)
    local a=r.byId[id]
    local actionStart
    if r.actionStarts then
     local action=assert(scoreActions(r.scene)[actionIndex])
     local prev=assert(a.lastMotion)
     assert(a.identity==identity and same(a) and a.logicalActor==world.actors[id] and a.logicalActor.activityOwner==r.epoch
      and a.info.activityOwner==r.epoch and a.info.lifeControlled and a.motionOwned and not prev.disabled
      and (counterChild or prev.startRot==a.pair.heading) and command~=prev.commandId,"kick action lost participant, heading or motion")
     if actionIndex==1 then
      assert(matchingPrepareEnd(r,a) and prev.commandId==a.alignCommand and prev.path==heldPath(r.scene,role),
       "kick entry does not own the ready pose")
     else
      local ended=assert(a.roleEndProof)
      assert(a.ended and a.sceneExit and ended.epoch==r.epoch and ended.round==r.session.roundSerial
       and ended.id==id and ended.role==role and ended.actionIndex==actionIndex-1 and ended.slot==a.pair.slot
       and prev.commandId==ended.commandId and prev.path==scoreActions(r.scene)[actionIndex-1][role].path
       and a.motionRequests==ended.motionRequests and ended.positionBasis,"kick handoff lost previous action")
     end
     actionStart={id=id,identity=identity,staff=a.staff,slot=a.pair.slot,role=role,round=r.session.roundSerial,
      epoch=r.epoch,actionIndex=actionIndex,action=action.name,path=action[role].path,frames=action.frames,
      fromCommand=prev.commandId,commandId=command,phaseDeadline=r.session.phaseDeadline}
     r.actionStarts[#r.actionStarts+1]=actionStart
     a.sceneExit=nil;a.roleEndProof=nil;a.actionStart=actionStart
    end
    a.command=command;a.ended=false;a.played=true;a.motionOwned=true;a.info.target=nil
    a.motionStage=role=="receiver"and paired and "receive"or "throw"
    a.recoveryCommand=InfCore.StrCode32(epoch..":recover:"..r.session.roundSerial..":"..a.id)
     a.settleCommand=InfCore.StrCode32(epoch..":settle:"..r.session.roundSerial..":"..a.id)
   local continuous
   if r.continuousStarts then
    local held=a.lastMotion
    assert(matchingPrepareEnd(r,a) and held and not held.disabled and held.commandId==a.alignCommand
     and held.path==holdPaths[role] and held.startRot==a.pair.heading and command~=held.commandId,
     "continuous rehearsal does not own its matched role hold")
    a.motionStage="punch_continuous"
    continuous={id=id,staff=a.staff,identity=identity,epoch=r.epoch,round=r.session.roundSerial,
     slot=a.pair.slot,role=role,path=scenePaths[r.scene][role],commandId=command,
     holdCommandId=held.commandId,holdPath=held.path,frames=continuousFrames,phaseDeadline=r.session.phaseDeadline}
    a.continuousStart=continuous;r.continuousStarts[#r.continuousStarts+1]=continuous
   end
    if actionStart then a.motionStage="kick_action" end
    local startPoint=actionStart and a.expectedNeutralAnchor or a.pair.anchor
    if r.scene=="punch_counter" then
     startPoint=copyPoint(a.expectedNeutralAnchor)
     if role=="receiver" then
      -- The receiver's punch clip already carries this horizontal opening offset.
      local offset=formation.ScenePoint({x=0,y=0,z=0},a.pair.heading,punchStart)
      startPoint.x=startPoint.x-offset.x;startPoint.z=startPoint.z-offset.z
     end
     a.roundPlaybackAnchor=copyPoint(startPoint)
    end
    setPhase(r,"practising")
    -- Paired body playback has no damage, native attacks, player camera or pad commands.
   request(a,{id="SpecialAction",action="PlayMotion",path=r.scene and actionPath(r.scene,role,actionIndex) or paired and role=="receiver"and proof.receiverPath or proof.techniquePath,
     startPos=not counterChild and paired and Vector3(startPoint.x,startPoint.y,startPoint.z)or nil,
     startRot=not counterChild and paired and a.pair.heading or nil,autoFinish=not paired,override=true,enableMessage=true,enableFinishInterrupted=false,
    enableGravity=false,enableCollision=false,interpFrame=0,startFrame=0,commandId=command},continuous or actionStart)
   return true
  end
  port.Release=function(id,identity,saved,reason)
   local a=r.byId[id];local actor=world.actors[id];local identityOk,current=pcall(same,a);local errors={};local leaseOwned=a.info.activityOwner==epoch
   -- Refuse recycled rows and split ownership before restoring fields or commanding the physical actor.
   assert(identityOk and current and actor==a.logicalActor and actor.name==identity and saved.identity==identity,"cleanup identity/table changed; no restoration attempted")
   assert(actor.activityOwner==epoch,"cleanup logical lease changed; no restoration attempted")
   if not leaseOwned then
    -- This exact logical lease is ours; the physical actor belongs to somebody else.
    -- EndActivity's emitted orders are deliberately not dispatched against that physical ownership.
    core.EndActivity(world,id,identity,epoch,reason,world.realNow)
    error("cleanup physical lease changed; logical lease released without physical restoration")
   end
   local function attempt(fn)local ok,e=pcall(fn);if not ok then errors[#errors+1]=tostring(e)end end
   if a.info.activityOwner==epoch then
    a.info.activityOwner=nil;a.info.lifeControlled=saved.controlled;a.info.target=saved.target;a.info.detourUntil=saved.detour
   end
   if identityOk and current and(not aliasTrial or leaseOwned)then
    if a.motionOwned or a.played then attempt(function()request(a,{id="SpecialAction",action="PlayMotion",isDisable=true})end)end
     if a.unarmedTouched then attempt(function()request(a,{id="SetUnarmed",enabled=false})end)end
     if a.saluteTouched then attempt(function()request(a,{id="SetSaluteDisable",enabled=false})end)end
      if a.moraleTouched then attempt(function()request(a,{id="SetSaluteMoraleDisable",enabled=false})end)end
      if a.cqcSaluteTouched then attempt(function()request(a,{id="SetSaluteToCqc",enabled=true})end)end
      if a.chatTouched then attempt(function()request(a,{id="SetDisableOccasionalChat",disable=false})end)end
    local orders=core.EndActivity(world,id,identity,epoch,reason,world.realNow)
    -- EndActivity emits nothing when a newer priority order has already taken ownership.
    if #orders==0 then
     local actor=world.actors[id]
     if actor and actor.name==identity and actor.activityOwner==nil then
      if actor.target then orders={{actor=id,kind="move",target=actor.target}}
      elseif actor.state=="ROAMING"then orders={{actor=id,kind="roam"}}
      elseif actor.duty=="patrol"then orders={{actor=id,kind="nativeDuty",target={duty="patrol"}}}end
     end
    end
    for _,order in ipairs(orders)do attempt(function()soldiers.ApplyLifeAction(order,world.realNow)end)end
   else
    -- Do not command a recycled, unloaded or newly owned physical slot. Clear only the captured logical lease.
    attempt(function()core.EndActivity(world,id,identity,epoch,"native actor departed",world.realNow)end)
   end
   if #errors>0 then error(table.concat(errors,"; "))end
   return true
  end
  if prepare then
   -- Read-only native checks for every participant precede all logical/engine mutations.
   for _,a in ipairs(selected)do
    assert(same(a),"native identity changed before preparation")
    assert(GameObject.SendCommand(a.id,{id="GetStateFlag"})==0,"non-default native flags")
    assert(GameObject.SendCommand(a.id,{id="GetLifeStatus"})==TppGameObject.NPC_LIFE_STATE_NORMAL and
     GameObject.SendCommand(a.id,{id="GetStatus"})~=TppGameObject.NPC_STATE_DISABLE,"native actor unavailable before preparation")
   end
   if counterChild then
     local group=assert(counterOptions.prepared)
     assert(group.key==counterChildKey and group.prepared==true,"four-person preparation missing")
     local owned=0
     for _,member in ipairs(group.cohort)do
      local actor=world.actors[member.id]
      assert(actor==group.logical[member.id] and actor.name==member.identity,"prepared cohort identity changed")
      if actor.activityOwner then
       assert(actor.activityOwner==group.ownedEpochs[member.id],"foreign activity owns the shared area");owned=owned+1
      end
     end
     assert((world.externalActivities or 0)==owned,"foreign activity owns the shared area")
    else
     local orders=core.PrepareActivity(world,selected,world.realNow)
     for _,order in ipairs(orders)do soldiers.ApplyLifeAction(order,world.realNow)end
    end
  end
  if validation==true then
   local saved,touched,failures={},{},{}
   local ok,e=pcall(function()
    for _,a in ipairs(selected)do saved[a.id]=port.Capture(a.id,a.identity)end
    for _,a in ipairs(selected)do touched[a.id]=true;assert(port.Acquire(a.id,a.identity,saved[a.id]))end
   end)
   if not ok then failures[#failures+1]=tostring(e)end
   for _,a in ipairs(selected)do if touched[a.id]then
    local released,err=pcall(port.Release,a.id,a.identity,saved[a.id],"ownership validation")
    if not released then failures[#failures+1]=tostring(err)end
   end end
   api.lastOwnershipTest={passed=#failures==0,participants=#selected,errors=failures,time=raw(),
    forcedRealizationUsed=false,playerCommandsUsed=false}
   assert(api.lastOwnershipTest.passed,"ownership validation failed")
   return api.lastOwnershipTest
  end
  local planner={Build=function(actors,mode)return formation.Build(pairs,actors,mode)end}
  r.session=drill.New(planner,selected,port,{drillId=epoch,motionMode=mode,pairedPlaybackVerified=paired,
   techniquePlaybackVerified=proof.techniquePlaybackVerified==true,reversibleOwnershipVerified=proof.reversibleOwnershipVerified==true,
   actionScore=r.actionStarts and "kick_cycle" or nil,singleRehearsal=r.scene=="arm_check",rehearsalRounds=usesSceneMarks(r.scene) and 4 or nil,clockKind="monotonic-real-seconds",layoutMode="parallel",initialAlignSeconds=r.arrivalReview and 12 or 180,alignSeconds=12,playSeconds=12,restSeconds=0,
   trainingSeconds=300,totalSeconds=1200})
  local originalStop=r.session.Stop
  r.session.Stop=function(reason)
   if not r.terminalReadiness then
    local ok,captured=pcall(captureTerminalReadiness,r,reason)
    r.terminalReadiness=ok and captured or{status="UNKNOWN_DIAGNOSTIC_CAPTURE_FAILED",noAdditionalNativeReads=true}
   end
   return originalStop(reason)
  end
  run=r
  local subscriptions={}
  for _,actor in ipairs(selected)do local a=actor
   subscriptions[#subscriptions+1]={class=InfCore.StrCode32("GameObject"),message=InfCore.StrCode32("SpecialActionEnd"),sender=a.id,
    handler=function(id,action,command)
     if run~=r or id~=a.id then return end
     if command==a.command or command==a.alignCommand or command==a.recoveryCommand or command==a.settleCommand or command==a.neutralCommand then a.lastEnd={commandId=command,receivedAt=raw(),stage=a.motionStage}end
     if r.movementTrace then r.movementTrace.Try("End",a,command)end
     if command==a.alignCommand and a.motionStage=="prepare"and (not r.scene or (not a.prepared and raw()<r.session.phaseDeadline))then
      a.prepareEndProof={epoch=r.epoch,round=r.session.roundSerial,commandId=command,stage="prepare",receivedAt=a.lastEnd.receivedAt}
      a.prepared=true;r.events=r.events+1
     elseif r.scene and a.played and command==a.command then
      local role=a.pair.initiator==id and "initiator" or "receiver"
      local motion=a.lastMotion
      local continuous=a.continuousStart
      local current=not r.continuousStarts or a.motionStage=="punch_continuous" and continuous
       and continuous.commandId==command and continuous.motionRequests==a.motionRequests
      local actionStart=a.actionStart
      if r.actionStarts then
       current=r.session.state=="PLAYING" and a.motionStage=="kick_action" and actionStart
        and actionStart.actionIndex==r.session.actionIndex and actionStart.commandId==command
        and actionStart.motionRequests==a.motionRequests
      end
      if not a.ended and current and same(a) and world.actors[id]==a.logicalActor and a.logicalActor.activityOwner==r.epoch
        and a.info.activityOwner==r.epoch and a.info.lifeControlled and motion and not motion.disabled and motion.commandId==command
       and motion.path==actionPath(r.scene,role,r.session.actionIndex) and a.lastEnd.receivedAt>=motion.sentAt
       and a.lastEnd.receivedAt<r.session.phaseDeadline and r.session.OnEnd(id,command) then
       a.ended=true;a.motionStage="scene_ended";r.events=r.events+1
       local ended={id=id,staff=a.staff,identity=a.identity,slot=a.pair.slot,role=role,
        epoch=r.epoch,round=r.session.roundSerial,path=motion.path,commandId=command,
        sentAt=motion.sentAt,receivedAt=a.lastEnd.receivedAt}
       if continuous or actionStart then ended.motionRequests=a.motionRequests end
       if actionStart then ended.actionIndex=actionStart.actionIndex;ended.action=actionStart.action end
       a.roleEndProof=ended
       r.sceneEnds[#r.sceneEnds+1]=ended
       if r.actionStarts and r.session.pendingActionHandoff then api.kickHandoffPending=true;if counterChild and counterOptions.Pending then counterOptions.Pending()end end
      end
     elseif command==a.command and a.motionStage=="receive"then
      a.motionStage="recovery_pending";a.recoveryAfter=raw()+.15;r.events=r.events+1
     elseif aliasTrial and command==a.neutralCommand and a.motionStage=="neutral"then
      local entry=a.neutralEntry
      if entry and entry.epoch==r.epoch and entry.round==r.session.roundSerial and entry.id==a.id and entry.identity==a.identity
       and entry.commandId==command and entry.seq==a.neutralSeq and entry.alias==a.neutralAlias and entry.path==a.neutralPath and not entry.pendingEnd then
       -- An exact End is retained, but cannot confirm position or complete the role from a callback.
       entry.pendingEnd={commandId=command,epoch=r.epoch,round=r.session.roundSerial,seq=a.neutralSeq,alias=a.neutralAlias,path=a.neutralPath,receivedAt=raw()}
      end
     elseif aliasTrial and((command==a.command and a.motionStage=="throw")or(command==a.recoveryCommand and a.motionStage=="recovery"))then
      a.roleEndProof={commandId=command,kind=a.motionStage,epoch=r.epoch,round=r.session.roundSerial,receivedAt=raw()}
      a.motionStage="neutral_pending";a.neutralAfter=raw()+.1;r.events=r.events+1
     elseif paired and command==a.command and a.motionStage=="throw"then
      a.motionStage="settle_pending";a.settleAfter=raw()+.1;r.events=r.events+1
     elseif(command==a.settleCommand and a.motionStage=="settle")or(command==a.recoveryCommand and a.motionStage=="recovery")or(not paired and command==a.command and a.motionStage=="throw")then
      a.ended=true;a.motionStage="complete";r.events=r.events+1;r.session.OnEnd(id,a.command)
     end
    end}
  end
  for _,a in ipairs(selected)do
    for _,message in ipairs({"Damage","Unconscious"})do
     local actor=a
     subscriptions[#subscriptions+1]={class=InfCore.StrCode32("GameObject"),message=InfCore.StrCode32(message),sender=a.id,
      handler=function(id)if run==r and id==actor.id then r.cancelReason="participant injured or interrupted"end end}
    end
   end
   local ok,e=pcall(function()r.listener=observer.Attach(assert(InfMain.messageExecTable),subscriptions);assert(r.session.Start(raw()))end)
  if not ok then api.Stop("start failed");error(e)end
  return true
 end
 -- A completed coordinated action may hand off on the next engine update between 4 Hz simulation steps.
 function api.AdvanceCompletedKickAction()
  api.kickHandoffPending=false
  if run and run.actionStarts and run.session.state=="PLAYING" and run.session.pendingActionHandoff then
   run.session.pendingActionHandoff=false
   api.Update()
  end
 end
 function api.Update(roster,observations)
  api.kickHandoffPending=false
  if raw()>=nextReadiness then
   nextReadiness=raw()+2
   local reason
   if run then reason="drill active"
   elseif not api.ready or not safe() then reason="normal Command context unavailable"
   elseif world.assemblyReservation or (world.group and world.group.kind~="GATHERING") then reason="assembly reserved"
   else
    local cohort
    cohort,reason=selectCohort(roster,observations,4,true,false)
   end
   readiness={ready=reason==nil,reason=reason,observedAt=raw()}
  end
  if run then
   local r=run;local now=raw()
    if r.cancelReason then api.Stop(r.cancelReason);return end
    -- All engine mutations are deferred to this update, never issued from message callbacks.
    local ok,e=pcall(function()
     if aliasTrial then r.neutralUpdateSerial=(r.neutralUpdateSerial or 0)+1;r.neutralUpdateWorldNow=world.realNow end
     if r.arrivalReview and not r.arrivalReview.released then r.arrivalReview.inspect()end
     for _,a in ipairs(r.actors)do
      local actor=world.actors[a.id]
      assert(actor and same(a),"participant identity changed")
      local urgent=policy.UrgentNeed(actor,world.config.deferUnboundNeeds)
      if urgent then
       rememberFailure(r,a,"urgent_personal_need",{need=urgent,value=actor.needs[urgent]})
       error("urgent personal need: "..urgent)
      end
      if a.roleExchangeRound==r.session.roundSerial or (r.continuousStarts or r.actionStarts) and r.session.state=="PLAYING" then
       assert(a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"role exchange lease changed before preparation/play")
      end
      if aliasTrial and(a.motionStage=="neutral"or a.motionStage=="neutral_pending")then
       if a.info.activityOwner~=r.epoch or actor.activityOwner~=r.epoch or a.info.lifeControlled~=true then
        rememberFailure(r,a,"activity_ownership_changed",{logicalOwner=actor.activityOwner,lifeControlled=a.info.lifeControlled});error("neutral activity ownership changed")
       end
       local observed=r.observe(a.id,a.identity,"play")
       assert(observed and observed.available and observed.supported,"neutral participant unavailable or unsupported")
      end
      local entry=a.neutralEntry
      local ended=entry and entry.pendingEnd
      -- The existing three seconds bounds exact End receipt, not the later processing Update.
      local timelyEnd=ended and ended.epoch==r.epoch and ended.round==r.session.roundSerial and ended.commandId==a.neutralCommand
       and ended.seq==a.neutralSeq and ended.alias==a.neutralAlias and ended.path==a.neutralPath
       and a.lastMotion==a.neutralEntryMotion and finite(a.lastMotion.sentAt)and finite(ended.receivedAt)
       and ended.receivedAt>=a.lastMotion.sentAt and ended.receivedAt<=a.neutralDeadline and ended.receivedAt<=now
      if aliasTrial and a.motionStage=="neutral"and now>=a.neutralDeadline and not timelyEnd then
       rememberFailure(r,a,"neutral_completion_deadline",{deadline=a.neutralDeadline,timeoutSeconds=3});error("neutral completion deadline actor "..a.id.." alias "..a.neutralAlias)
      end
      if aliasTrial and entry and entry.confirmed and entry.pendingEnd and not entry.endPromoted then
       assert(timelyEnd,"invalid or late exact neutral End receipt")
       a.neutralEndProof=ended;entry.endPromoted=true
       a.neutralEndCount=(a.neutralEndCount or 0)+1
       local h=a.neutralHistory and a.neutralHistory[#a.neutralHistory];if h and h.commandId==ended.commandId then h.endedAt=ended.receivedAt end
       a.motionStage="neutral_pending";a.neutralAfter=ended.receivedAt+.1;r.events=r.events+1
      end
      if aliasTrial and a.motionStage=="neutral_pending"and now>=a.neutralAfter then
       local role=a.roleEndProof
       assert(role and role.epoch==r.epoch and role.round==r.session.roundSerial and((role.kind=="throw"and role.commandId==a.command)or(role.kind=="recovery"and role.commandId==a.recoveryCommand)),"missing current role end before neutral")
       if(a.neutralSeq or 0)>0 then
        local ended=a.neutralEndProof
        assert(entry and entry.confirmed==true and entry.endPromoted==true and ended and ended.epoch==r.epoch and ended.round==r.session.roundSerial and ended.commandId==a.neutralCommand and ended.seq==a.neutralSeq and ended.alias==a.neutralAlias,"missing observed exact neutral end before alias switch")
        if not a.ended then a.ended=true;r.session.OnEnd(a.id,a.command)end
       else
        -- Declare the source-hypothesis origin BEFORE the first request. Never learn it
        -- from a possibly wrong post-action position, or reset it on an A/B restart.
        a.neutralOrigin=roleCalibration and copyPoint(assert(a.expectedNeutralAnchor))or position(a.id)
        a.neutralStationAnchor={x=a.pair.anchor.x,y=a.pair.anchor.y,z=a.pair.anchor.z}
       end
       if roleCalibration then a.requestedExpectedAnchor=copyPoint(assert(a.expectedNeutralAnchor))end
       local seq=(a.neutralSeq or 0)+1;local alias=seq%2==1 and"A"or"B"
       local path=alias=="A"and proof.neutralPathA or proof.neutralPathB
       assert(path~=a.neutralPath,"neutral alias path repeated")
       a.neutralSeq=seq;a.neutralAlias=alias;a.neutralPath=path
       a.neutralCommand=InfCore.StrCode32(r.epoch..":neutral:"..r.session.roundSerial..":"..a.id..":"..seq)
       local stamp=r.neutralUpdateWorldNow
       assert(finite(stamp)and stamp==world.realNow and stamp<=now,"neutral submission live clock unavailable or incoherent")
       a.motionStage="neutral";a.motionOwned=true;a.neutralDeadline=now+3
       a.neutralEntry={epoch=r.epoch,round=r.session.roundSerial,id=a.id,identity=a.identity,staff=a.staff,seq=seq,alias=alias,path=path,commandId=a.neutralCommand,
        submittedUpdate=r.neutralUpdateSerial,submittedWorldNow=stamp,submissionPosition=copyPoint(assert(a.observedPosition)),confirmed=false}
       a.neutralEntryMotion=nil
       a.neutralHistory=a.neutralHistory or{};a.neutralHistory[#a.neutralHistory+1]={epoch=r.epoch,round=r.session.roundSerial,seq=seq,alias=alias,commandId=a.neutralCommand,path=path,sentAt=now}
       if #a.neutralHistory>4 then table.remove(a.neutralHistory,1)end
       -- Hold owned animation throughout recovery/rest; only an exact real end switches A/B.
       request(a,{id="SpecialAction",action="PlayMotion",path=path,
        startPos=roleCalibration and Vector3(a.expectedNeutralAnchor.x,a.expectedNeutralAnchor.y,a.expectedNeutralAnchor.z)or nil,
        startRot=roleCalibration and a.stanceHeading or nil,
        autoFinish=false,override=true,enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,interpFrame=(roleCalibration and seq==1)and 0 or 8,startFrame=0,commandId=a.neutralCommand})
       a.neutralEntryMotion=a.lastMotion
      elseif a.motionStage=="recovery_pending"and now>=a.recoveryAfter then
       a.motionStage="recovery";a.motionOwned=true
       request(a,{id="SpecialAction",action="PlayMotion",path=proof.recoveryPath,
        startPos=roleCalibration and Vector3(a.calibrationGetupStart.x,a.calibrationGetupStart.y,a.calibrationGetupStart.z)or nil,
        startRot=roleCalibration and a.pair.heading or nil,autoFinish=false,override=true,
        enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,interpFrame=0,startFrame=0,
        commandId=a.recoveryCommand})
      elseif a.motionStage=="settle_pending"and now>=a.settleAfter then
       -- Leave the throw's final body pose through a standing tail, rather than
       -- resuming native patrol/salute AI between alternating turns.
       a.motionStage="settle";a.motionOwned=true
       request(a,{id="SpecialAction",action="PlayMotion",path=proof.recoveryPath,autoFinish=false,override=true,
        enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,interpFrame=8,startFrame=179,
        commandId=a.settleCommand})
      end
     end
     if paired and r.session.state=="ALIGNING"and not(r.arrivalReview and not r.arrivalReview.released)then
     -- Both participants have already walked into the surveyed station area.
     -- Fit the scene to where they came to rest, then retain those two marks for every swap.
     local function fitWalkedMarks(pair,first,second)
      if not usesMatchedHold(r.scene) then return true end
      local firstPos,secondPos=position(first.id),position(second.id)
      local measured=formation.SceneMarks(firstPos,secondPos,sceneOffset(r.scene))
      if not nearMark(firstPos,measured.common,.005,.01) or not nearMark(secondPos,measured.neutral,.005,.01) then
       pair.lastWalkedSample=nil
       return false
      end
      local last=pair.lastWalkedSample
      pair.lastWalkedSample={firstPos,secondPos}
      if not last or not nearMark(firstPos,last[1],.002,.002) or not nearMark(secondPos,last[2],.002,.002) then return false end
      -- Keep each observed X/Z exactly. The fit checks spacing and supplies only the common heading.
      local walked={copyPoint(firstPos),copyPoint(secondPos)}
      r.stations[pair.slot].walkedMarks=walked
      pair.anchor,pair.heading=copyPoint(firstPos),measured.heading
      for i,a in ipairs({first,second})do
       local mark=walked[i]
       a.expectedNeutralAnchor=copyPoint(mark)
       a.target.x,a.target.y,a.target.z=mark.x,mark.y,mark.z
       a.stanceHeading=i==1 and measured.initiatorHeading or measured.receiverHeading
      end
      return true
     end
     local function holdNextRole(a,pair,target,entering)
      local role=a.id==pair.initiator and "initiator" or "receiver"
      local cmd={id="SpecialAction",action="PlayMotion",path=heldPath(r.scene,role),autoFinish=false,override=true,
       enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,
       interpFrame=entering and 6 or 0,startFrame=0,startPos=not counterChild and Vector3(target.x,target.y,target.z)or nil,
        startRot=not counterChild and pair.heading or nil,commandId=a.alignCommand}
      if a.sceneReturn then
       a.sceneReturn.holdPath=cmd.path;a.sceneReturn.holdHeading=cmd.startRot
        a.sceneReturn.holdAnchor=cmd.startPos and copyPoint(target)or nil
        if counterChild then a.sceneReturn.transformOverridesOmitted=true;a.sceneReturn.predictedRoleMark=copyPoint(target) end
       a.sceneReturn.previousAnimatedEnd=copyPoint(assert(a.previousReturnMark))
      end
      request(a,cmd)
     end
      for _,pair in ipairs(r.pairs)do
       local first,second=r.byId[pair.initiator],r.byId[pair.receiver]
       local function arrived(a,target)
        local p=position(a.id);local t=target or a.target
        return t and(p.x-t.x)^2+(p.z-t.z)^2<.25 and math.abs(p.y-t.y)<.25
       end
       if roleCalibration and first.roleExchangeRound==r.session.roundSerial then
        assert(second.roleExchangeRound==r.session.roundSerial,"role exchange pair round changed")
        if not pair.preparing then
         -- Keep the previous neutral action owned through the exchange. Disabling
         -- it here hands the soldier back to route AI between two drill actions.
         for _,a in ipairs({first,second})do
          local actor=world.actors[a.id]
          assert(safe()and not world.group and not(r.listener and r.listener.handlerErrors>0)and actor==a.logicalActor and actor.name==a.identity and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"role exchange identity/lease/context changed")
          local origin=assert(a.exchangeOrigin)
          local target=assert(a.expectedNeutralAnchor)
          assert(a.motionOwned and arrived(a,origin),"role exchange lost the previous station mark")
          if usesMatchedHold(r.scene) then
           assert(nearMark(assert(a.previousReturnMark),target,.002,.002),"authored return ends away from next role mark")
          end
          assert((origin.x-target.x)^2+(origin.z-target.z)^2<1.5625 and math.abs(origin.y-target.y)<.25,"role exchange outside calibrated station")
         end
         for _,a in ipairs({first,second})do
          a.motionStage="prepare";a.info.target=nil
          local target=a.expectedNeutralAnchor
          if usesSceneMarks(r.scene) then
           a.sceneReturn={id=a.id,staff=a.staff,identity=a.identity,round=r.session.roundSerial,slot=pair.slot,
            requested=copyPoint(target),reportedStart=copyPoint(a.exchangeOrigin),commandId=a.alignCommand}
           r.sceneReturns[#r.sceneReturns+1]=a.sceneReturn
          end
          if usesMatchedHold(r.scene) then holdNextRole(a,pair,target,false)
          else
          request(a,{id="SpecialAction",action="PlayMotion",path=assert(a.exchangePreparePath),autoFinish=false,override=true,
           enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,interpFrame=8,startFrame=0,
           startPos=Vector3(target.x,target.y,target.z),startRot=a.stanceHeading,commandId=a.alignCommand})
          end
          r.roleExchangePreparations=(r.roleExchangePreparations or 0)+1
         end
         pair.preparing=true
        end
       elseif counterChild and not pair.preparing then
         for _,a in ipairs({first,second})do
          if not a.counterReadySent then
           local p=position(a.id)
           if nearMark(p,a.target,.02,.025) then
            local previous=a.counterArrivalSample;a.counterArrivalSample=copyPoint(p)
            if previous and nearMark(p,previous,.002,.002)then
             a.motionOwned=true;a.motionStage="prepare";a.info.target=nil;a.expectedNeutralAnchor=copyPoint(p)
             holdNextRole(a,pair,p,true);a.counterReadySent=true
            end
           else a.counterArrivalSample=nil end
          end
         end
         if first.counterReadySent and second.counterReadySent then
          local a,b=first.expectedNeutralAnchor,second.expectedNeutralAnchor
          local measured=formation.SceneMarks(a,b,sceneOffset(r.scene))
          assert(nearMark(a,measured.common,.005,.01) and nearMark(b,measured.neutral,.005,.01),"counter walked spacing changed")
          r.stations[pair.slot].walkedMarks={copyPoint(a),copyPoint(b)}
          pair.anchor,pair.heading=copyPoint(a),measured.heading;pair.preparing=true
         end
        elseif not pair.preparing and arrived(first)and arrived(second)and fitWalkedMarks(pair,first,second)then
        pair.preparing=true
        for _,a in ipairs({first,second})do
         a.motionOwned=true;a.motionStage="prepare";a.info.target=nil
         local prepareAnchor=roleCalibration and assert(a.expectedNeutralAnchor)or pair.anchor
         if usesMatchedHold(r.scene) then holdNextRole(a,pair,prepareAnchor,true)
         else
         request(a,{id="SpecialAction",action="PlayMotion",path=aliasTrial and proof.neutralPathA or proof.recoveryPath,autoFinish=false,override=true,
          enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,interpFrame=0,startFrame=aliasTrial and 0 or 179,
          startPos=Vector3(prepareAnchor.x,prepareAnchor.y,prepareAnchor.z),startRot=a.stanceHeading or pair.heading,commandId=a.alignCommand})
         end
        end
       end
      end
     end
    end)
    if not ok then api.Stop("training update failed: "..tostring(e));return end
    if r.arrivalReview and not r.arrivalReview.released then return end
    r.session.Tick(now)
   if r.session.state=="FINISHED"or r.session.state=="INTERRUPTED"then api.Stop(r.session.reason)
   elseif r.session.state=="RESTING"then setPhase(r,"training_rest")end
  elseif api.automatic and api.ready and world.config.autonomousDuties and not world.group and not world.assemblyReservation and raw()>=api.nextAutomatic then
   api.nextAutomatic=raw()+60
   local ok,e=pcall(api.Start,roster,observations,6,false)
   if not ok then api.lastAutomaticReason=tostring(e)end
  end
 end
 function api.ToggleAutomatic()assert(api.scheduleReady,"scheduled training requires session and rumble verification");api.automatic=not api.automatic;api.nextAutomatic=raw()+1200;return api.automatic end
 function api.Snapshot()
  local s={version=M.version,motionProfile=roleCalibration and"partner-facing-stance-calibrated-contact"or aliasTrial and"unarmed-neutral-alias-trial"or"legacy-fixed-pair",
   rolePlacementCalibration=roleCalibration,calibrationContactHeading=roleCalibration and proof.calibrationContactHeading or nil,
   nativeTransformConventionVerified=false,receiverTargetNativeSupportVerified=false,calibrationRequiresExternalNativeSupport=roleCalibration,
   calibrationTranslationHypothesis=roleCalibration and{getup=receiverGetupDelta,neutral=receiverNeutralDelta,sourceEndpointReportSha256="692b83da71f7eac2db72011e16dabb5b721ffbf950dac0b85af1f1b729cde35d"}or nil,neutralProfileNativeAccepted=false,neutralMountVerified=proof.neutralAliasMountVerified==true,ready=api.ready,scheduleReady=api.scheduleReady,rumbleVerifiedAbsent=proof.rumbleVerifiedAbsent==true,automatic=api.automatic,contactThrowsReady=paired,mode=mode,
   label=roleCalibration and "Paired CQC with partner-facing stance"or aliasTrial and "CQC unarmed idle alias trial (native acceptance pending)"or paired and "Paired CQC practice (animation only)"or "CQC technique practice (no contact throws)",minimumSeconds=300,debugProfile="cqc-fast-feedback-r2-20261103",debugAlignSeconds=12,debugRestSeconds=0,debugRequiresExternalFiniteStop=true,clock="real seconds",fixedPartners=true,fixedStations=true,manualPreparesRoutine=true,lastOwnershipTest=api.lastOwnershipTest,nextAutomatic=api.nextAutomatic,
   scope="Current streamed Command platform soldiers; new eligible staff join the next cohort",last=last,history=api.history,manualFourReadiness=readiness}
  if run then local r=run;local d=r.session
   s.active={state=d.state,rehearsal=r.scene,sceneEnds=r.sceneEnds,continuousStarts=r.continuousStarts,actionStarts=r.actionStarts,actionIndex=d.actionIndex,sceneReturns=r.sceneReturns,participants={},round=d.round,completedRounds=d.completedRounds,completedCycles=d.completedCycles,
    trainingStarted=d.trainingStarted,deadline=d.trainingDeadline,remaining=d.trainingDeadline and math.max(0,d.trainingDeadline-raw())or nil,
    phaseDeadline=d.phaseDeadline,assemblyMoves=r.assemblyMoves,roleExchangePreparations=r.roleExchangePreparations,stations={},events=r.events,validationOnly=r.validation,epoch=r.epoch}
   for slot,station in ipairs(r.stations or{})do s.active.stations[#s.active.stations+1]={slot=slot,first=station.first,second=station.second,anchor=station.anchor}end
   if r.arrivalReview then local h=r.arrivalReview
    s.active.arrivalReview={token=h.token,epoch=r.epoch,phase=h.phase,deadline=h.deadline,observedAt=h.observedAt,releasedAt=h.releasedAt,selectedIdentities={},arrivals={}}
    for _,a in ipairs(r.actors)do s.active.arrivalReview.selectedIdentities[#s.active.arrivalReview.selectedIdentities+1]={id=a.id,identity=a.identity}end
    for _,row in ipairs(h.rows or{})do s.active.arrivalReview.arrivals[#s.active.arrivalReview.arrivals+1]={id=row.id,identity=row.identity,arrived=row.arrived,observedPosition=copyPoint(row.observedPosition),target={x=row.target.x,y=row.target.y,z=row.target.z,route=row.target.route,point=row.target.point},assemblyDispatch=copyDispatch(r.byId[row.id].assemblyDispatch)}end
   end
   for _,a in ipairs(r.actors)do s.active.participants[#s.active.participants+1]={id=a.id,identity=a.identity,label=a.label,requestedStanceHeading=not counterChild and a.stanceHeading or nil,requestedContactHeading=not counterChild and a.pair and a.pair.heading or nil,predictedCounterStanceHeading=counterChild and a.stanceHeading or nil,predictedCounterSourceHeading=counterChild and a.pair and a.pair.heading or nil,actualCounterYaw=counterChild and "UNKNOWN_NOT_QUERIED"or nil,motionStage=a.motionStage,motionRequests=a.motionRequests,lastMotion=a.lastMotion,lastEnd=a.lastEnd,roleEndProof=a.roleEndProof,neutralEndProof=a.neutralEndProof,neutralEntry=a.neutralEntry,neutralSeq=a.neutralSeq,neutralAlias=a.neutralAlias,neutralDeadline=a.neutralDeadline,neutralEndCount=a.neutralEndCount,neutralHistory=a.neutralHistory,observedPosition=a.observedPosition,neutralOrigin=a.neutralOrigin,neutralStationAnchor=a.neutralStationAnchor,neutralDisplacement=a.neutralDisplacement,neutralVertical=a.neutralVertical,neutralPositionDelta=a.neutralPositionDelta,expectedNeutralAnchor=a.expectedNeutralAnchor,requestedExpectedAnchor=a.requestedExpectedAnchor,calibrationGetupStart=a.calibrationGetupStart,movementTrace=r.movementTrace and r.movementTrace.Snapshot(a)or nil,role=a.pair and(a.pair.initiator==a.id and "initiator"or "receiver")or nil}end
  end
  return s
 end
 if not counterChild then
   local normalStart,normalStop,normalUpdate,normalAdvance,normalSnapshot=api.Start,api.Stop,api.Update,api.AdvanceCompletedKickAction,api.Snapshot
   local group,counterLast
   local function combine(g,terminal)
    local result={version=M.version,motionProfile="counter-phase-local-no-overrides",automatic=false,ready=api.ready,
     counterDiagnostic=true,transformOverridesOmitted=true,nativeContinuityVerified=false,actualYaw="UNKNOWN_NOT_QUERIED",
     privateBankSHA256=counterProfile.privateBankSha256,pairSessions={},participants={},actionStarts={},sceneEnds={},sceneReturns={},
     rehearsal="grounded_counter",state="ALIGNING",completedRounds=4,completedCycles=2,epoch=g.epoch}
    local allDone,allCleanup,anyPlaying,interrupted=true,true,false,false
    for slot,child in ipairs(g.children)do
     local snap=child.Snapshot();result.pairSessions[slot]=snap
     local x=snap.active or snap.last
     if x then
      result.completedRounds=math.min(result.completedRounds,x.completedRounds or 0)
      result.completedCycles=math.min(result.completedCycles,x.completedCycles or 0)
      if x.state=="PLAYING"then anyPlaying=true end
      if x.state=="INTERRUPTED"then interrupted=true;result.reason=x.reason end
      for _,a in ipairs(x.participants or{})do result.participants[#result.participants+1]=a end
      local score=x.rehearsal
      local starts=x.actionStarts or type(score)=="table"and score.actionStarts or{}
      local ends=x.sceneEnds or type(score)=="table"and score.ends or{}
      local returns=x.sceneReturns or type(score)=="table"and score.returns or{}
      for _,e in ipairs(starts)do result.actionStarts[#result.actionStarts+1]=e end
      for _,e in ipairs(ends)do result.sceneEnds[#result.sceneEnds+1]=e end
      for _,e in ipairs(returns)do result.sceneReturns[#result.sceneReturns+1]=e end
     end
     if snap.active then allDone=false;allCleanup=false
     elseif not snap.last or snap.last.cleanupComplete~=true then allCleanup=false end
    end
    result.state=interrupted and "INTERRUPTED"or allDone and "FINISHED"or anyPlaying and "PLAYING"or"ALIGNING"
    result.cleanupComplete=allDone and allCleanup and g.sharedDetached==true and not(g.stopErrors and #g.stopErrors>0)
    result.cleanupErrors=g.stopErrors
    if terminal then result.reason=terminal end
    return result
   end
   api.Start=function(roster,observations,limit,validation,manual,scene)
    if scene~="grounded_counter"then assert(not group,"counter diagnostic active");counterLast=nil;return normalStart(roster,observations,limit,validation,manual,scene)end
    assert(not run and not group and limit==4 and manual==true and validation~=true and api.automatic==false,"manual four-person counter diagnostic only")
    assert(counterProfile.basis=="section-local-rigid"and counterProfile.optionalTransformOverrides=="omitted","counter basis not qualified")
    for index,action in ipairs(counterProfile.actions)do
     assert(action.frames==({185,203,230,96})[index],"counter phase duration changed")
     for _,role in ipairs({"initiator","receiver"})do
      local item=action[role]
      assert(item.entry.x==0 and item.entry.y==0 and item.entry.z==0
       and item.entryRotation[1]==0 and item.entryRotation[2]==0 and item.entryRotation[3]==0 and item.entryRotation[4]==1
       and item.path:match("^/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_[a-z_]+%.gani$"),"counter raw origin/alias not admitted")
     end
    end
    assert(safe()and not world.assemblyReservation and not world.group,"normal unreserved Command required")
    local cohort,reason=selectCohort(roster,observations,4,true,false);assert(cohort,reason)
    table.sort(cohort,function(a,b)return a.identity<b.identity end)
    local byId={};for _,a in ipairs(roster)do byId[a.id]=a end
    api.serial=api.serial+1
    local g={key=counterChildKey,children={},cohort=cohort,saved={},logical={},ownedEpochs={},campaign=api.serial,
     epoch="counter_"..math.floor(raw()*1000).."_"..api.serial};group=g;counterLast=nil
    g.subscriptions={};g.handles={};g.closed={};g.sharedDetached=false
    function g.Listen(slot,registry,subscriptions)
     assert(not g.listener and not g.handles[slot] and registry==InfMain.messageExecTable,"counter registry/handle changed")
     if g.registry then assert(g.registry==registry,"counter registry changed")else g.registry=registry end
     for _,subscription in ipairs(subscriptions)do g.subscriptions[#g.subscriptions+1]=subscription end
     local handle={}
     setmetatable(handle,{__index=function(_,key)
      if key=="handlerErrors"then return g.listener and g.listener.handlerErrors or 0 end
     end})
     function handle.Detach()
      if g.closed[slot]then return true end
      if g.listener then
       if InfMain.messageExecTable~=g.registry then return false,"message registry changed"end
       for _,entry in ipairs(g.listener.entries)do
        if entry.class[entry.message]~=entry.installed then return false,"message registry changed"end
       end
      end
      g.closed[slot]=true
      local allClosed=true
      for childSlot=1,#g.children do if not g.closed[childSlot]then allClosed=false end end
      if allClosed then
       if g.listener then
        local ok,conflicts=g.listener.Detach();g.sharedDetached=ok
        return ok,conflicts
       else g.sharedDetached=true end
      end
      return true
     end
     g.handles[slot]=handle;return handle
    end
    local ok,e=pcall(function()
     -- Validate all four native identities before the single manual preparation.
     for _,a in ipairs(cohort)do
      local actor=assert(world.actors[a.id]);local info=assert(soldiers.GetNativeInfo()[a.id])
      assert(actor.name==a.identity and not actor.activityOwner and not info.activityOwner
       and GameObject.SendCommand(a.id,{id="GetStaffId"})==actor.nativeStaffId
       and GameObject.SendCommand(a.id,{id="GetStateFlag"})==0
       and GameObject.SendCommand(a.id,{id="GetLifeStatus"})==TppGameObject.NPC_LIFE_STATE_NORMAL
       and GameObject.SendCommand(a.id,{id="GetStatus"})~=TppGameObject.NPC_STATE_DISABLE,"counter cohort changed before preparation")
      g.logical[a.id]=actor
     end
     local orders=core.PrepareActivity(world,cohort,world.realNow)
     for _,order in ipairs(orders)do soldiers.ApplyLifeAction(order,world.realNow)end
     g.prepared=true
     -- Capture every native duty/route before either pair acquires a lease.
     for _,a in ipairs(cohort)do
      local info=assert(soldiers.GetNativeInfo()[a.id])
      g.saved[a.id]={controlled=info.lifeControlled,target=info.target,detour=info.detourUntil,
       route=info.route,point=info.routePoint,identity=a.identity,equip=GameObject.SendCommand(a.id,{id="GetCurrentEquipId"})}
     end
     for slot=1,2 do
      local pair={cohort[2*slot-1],cohort[2*slot]}
      local opts={key=counterChildKey,station=slot,cohort=pair,prepared=g,campaign=g.campaign,Pending=function()api.kickHandoffPending=true end}
      local child=M.Create(core,world,layout,soldiers,proof,opts);g.children[slot]=child
      child.Start({assert(byId[pair[1].id]),assert(byId[pair[2].id])},observations,2,false,true,"grounded_counter")
     end
     assert(#g.children==2 and #g.subscriptions>0,"counter cohort listener incomplete")
     g.listener=observer.Attach(assert(g.registry),g.subscriptions)
    end)
    if not ok then api.Stop("counter start failed: "..tostring(e));error(e)end
    return true
   end
   api.Stop=function(reason)
    if not group then return normalStop(reason)end
    local g=group;g.stopErrors={}
    for slot,child in ipairs(g.children)do
     local ok,e=pcall(child.Stop,reason)
     if not ok then g.stopErrors[#g.stopErrors+1]={slot=slot,error=tostring(e)}end
    end
    counterLast=combine(g,reason);counterLast.state="INTERRUPTED";group=nil;api.kickHandoffPending=false
    return counterLast.cleanupComplete
   end
   api.Update=function(roster,observations)
    if not group then return normalUpdate(roster,observations)end
    for _,child in ipairs(group.children)do
     if child.Snapshot().active then child.Update(roster,observations)end
     local current=combine(group)
     if current.state=="INTERRUPTED"then api.Stop(current.reason);return end
    end
    local state=combine(group)
    if state.state=="INTERRUPTED"then api.Stop(state.reason)
    elseif state.state=="FINISHED"then counterLast=state;group=nil end
   end
   api.AdvanceCompletedKickAction=function()
    if not group then return normalAdvance()end
    api.kickHandoffPending=false
    for _,child in ipairs(group.children)do
     if child.kickHandoffPending then child.AdvanceCompletedKickAction()end
     local current=combine(group)
     if current.state=="INTERRUPTED"then api.Stop(current.reason);return end
    end
    if group then
     local state=combine(group)
     if state.state=="INTERRUPTED"then api.Stop(state.reason)
     elseif state.state=="FINISHED"then counterLast=state;group=nil end
    end
   end
   api.Snapshot=function()
    local snapshot=normalSnapshot()
    if group or counterLast then
     snapshot.counterDiagnostic=true;snapshot.transformOverridesOmitted=true;snapshot.actualYaw="UNKNOWN_NOT_QUERIED"
     snapshot.nativeContinuityVerified=false;snapshot.motionProfile="counter-phase-local-no-overrides"
     snapshot.active=group and combine(group)or nil;snapshot.last=counterLast
    end
    return snapshot
   end
  end
  return api
end
return M
