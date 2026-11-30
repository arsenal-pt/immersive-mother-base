"""Author a station return from the decoded stagger and counter to the opposite opening roles."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import numpy as np

OPEN_SHA="2f08e4ec666522073013752c793446bc7d71055d8388261cb7ab6a7bf47a9cf5"
REPLY_SHA="7773b7be4278dc8b1a4e68fb3858682c67567847444a1f67ca15a29cea267a3f"
RIG_SHA="d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"
STANCE_SHA="0aa9380bb8826bfe08af5812447546e9cd60806c7e54cd69ee4064629d791c68"
FRAMES=96
FEET={"left":(16,18,22,13,14,15,16),"right":(19,21,23,17,18,19,20)}
WORLD_VECTORS=(1,9,13,16,19)
TURN=np.array([0.,1.,0.,0.])

def read(path,pin):
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=pin:raise ValueError("Unexpected stock input "+str(path))
    return json.loads(data)

def unit(a):return a/np.linalg.norm(a)
def conj(q):return np.array([-q[0],-q[1],-q[2],q[3]])
def mul(a,b):
    return np.r_[a[3]*b[:3]+b[3]*a[:3]+np.cross(a[:3],b[:3]),a[3]*b[3]-np.dot(a[:3],b[:3])]
def rotate(q,v):return v+2*np.cross(q[:3],np.cross(q[:3],v)+q[3]*v)
def lerp(a,b,t):return (1-t)*a+t*b
def slerp(a,b,t):
    a=unit(a);b=unit(b);d=float(np.dot(a,b))
    if d<0:b=-b;d=-d
    if d>.9995:return unit(lerp(a,b,t))
    angle=math.acos(min(1,d))
    return (math.sin((1-t)*angle)*a+math.sin(t*angle)*b)/math.sin(angle)
def ease(t):
    t=max(0.,min(1.,t));return t*t*t*(10+t*(-15+6*t))
def arrays(row):return [np.array(v,dtype=float) for v in row["controls"]]
def swapped(row,receiver):
    out=arrays(row);origin=receiver.copy();origin[1]=0
    out[0]=unit(mul(TURN,out[0]))
    for i in WORLD_VECTORS:out[i]=origin+rotate(TURN,out[i])
    return out

def make_role(start_row,end_row,receiver,bones,steps,first_foot,boots,stance_row):
    start,end=arrays(start_row),swapped(end_row,receiver)
    ready=arrays(stance_row)
    start_foot={};end_foot={}
    for side,(ep,rot,toe,hip,knee,ankle,tip) in FEET.items():
        start_foot[side]=(start[ep],mul(start[0],start[rot]),start[toe])
        end_foot[side]=(end[ep],mul(end[0],end[rot]),end[toe])
    initial_mean=(start[16]+start[19])/2;final_mean=(end[16]+end[19])/2
    start_bias=rotate(conj(start[0]),start[1]-initial_mean)
    end_bias=rotate(conj(end[0]),end[1]-final_mean)
    def foot_target(side,time,final):
        if final:return end_foot[side]
        ep,rot,toe,*_=FEET[side]
        t=ease(time);q=slerp(start[0],end[0],t);root=lerp(start[1],end[1],t)
        relative=lerp(rotate(conj(start[0]),start[ep]-start[1]),rotate(conj(end[0]),end[ep]-end[1]),t)
        middle=math.sin(math.pi*time)**2
        natural=np.array([.16 if side=="left" else -.16,relative[1],.035])
        foot=root+rotate(q,lerp(relative,natural,middle))
        # At a new landing, align the stock sole with the deck while preserving the foot's horizontal heading.
        shape=boots[side]
        direction=np.array(shape["footprintReferenceDirection"])
        desired=rotate(mul(q,slerp(start[rot],end[rot],t)),direction)
        yaw=math.atan2(desired[0],desired[2])-math.atan2(direction[0],direction[2])
        planted=np.array([0.,math.sin(yaw/2),0.,math.cos(yaw/2)])
        foot[1]=shape["standingAnkleAboveSole"]
        return foot,planted,np.array([0.,0.,0.,1.])
    names=[first_foot if i%2==0 else ("right" if first_foot=="left" else "left") for i in range(steps)]
    tracks={s:[] for s in FEET};current=dict(start_foot)
    for i,side in enumerate(names):
        time=min(1.,(i+1.4)/steps)
        goal=foot_target(side,time,side not in names[i+1:])
        tracks[side].append((i, current[side],goal));current[side]=goal
    def sample_foot(side,index,u):
        prev=start_foot[side]
        for step,source,goal in tracks[side]:
            if index<step:break
            if index==step:
                t=ease(u);p=lerp(source[0],goal[0],t)
                travel=np.linalg.norm((source[0]-goal[0])[[0,2]])
                p[1]+=min(.105,.035+.14*travel)*math.sin(math.pi*u)**2
                return p,slerp(source[1],goal[1],t),slerp(source[2],goal[2],t)
            prev=goal
        return prev
    # Bone lengths and hip sockets come from the same 96-bone Soldier2 body used by the decoder.
    model=np.array([b["modelPosition4f"][:3] for b in bones])
    legs={s:np.linalg.norm(model[k]-model[h])+np.linalg.norm(model[a]-model[k]) for s,(_,_,_,h,k,a,_) in FEET.items()}
    poses=[]
    for frame in range(FRAMES+1):
        clock=frame/FRAMES;t=ease(clock);step=min(steps-1,frame*steps//FRAMES);u=clock*steps-step
        rq=slerp(start[0],end[0],t);base=lerp(start[1],end[1],t)
        result=[slerp(a,b,t) if len(a)==4 else lerp(a,b,t) for a,b in zip(start,end)]
        feet={s:sample_foot(s,step,u) for s in FEET};support="left" if names[step]=="right" else "right"
        # Leave the recorded stagger, spend the turning steps in a genuine upright DD training
        # pose, then approach the next strike. Actor-root and foot placement belong to the steps.
        standing=ease(clock/.32)*ease((1.-clock)/.32)
        torso_and_arms=(2,4,5,6,7,8,10,11,12,14,15,*range(24,56))
        for slot in torso_and_arms:
            result[slot]=slerp(result[slot],ready[slot],standing)
        result[3][1]=lerp(result[3][1],ready[3][1],standing)
        mid=(feet["left"][0]+feet["right"][0])/2;bias=rotate(rq,lerp(start_bias,end_bias,t))
        root=mid+bias;root[1]=base[1]
        sway=feet[support][0]-mid;sway[1]=0
        root+=sway*.14*math.sin(math.pi*u)**2
        result[0],result[1]=rq,root
        for arm in (9,13):
            local=lerp(rotate(conj(start[0]),start[arm]-start[1]),rotate(conj(end[0]),end[arm]-end[1]),t)
            ready_local=rotate(conj(ready[0]),ready[arm]-ready[1])-ready[3]
            local=lerp(local,ready_local+result[3],standing)
            result[arm]=root+rotate(rq,local)
        for side,(ep,rot,toe,h,k,a,tip) in FEET.items():
            pt,fq,tq=feet[side];result[ep]=pt;result[rot]=unit(mul(conj(rq),fq));result[toe]=tq
        # Keep a measurable knee bend through double support, with the original endpoint poses fixed.
        pelvis=result[3].copy()
        pelvis[1]-=.028*math.sin(math.pi*clock)**2
        for side,(ep,_,_,h,k,a,_) in FEET.items():
            hip=root+rotate(rq,pelvis+rotate(result[2],model[h]-model[0]))
            max_len=legs[side]*(1-.025*math.sin(math.pi*clock)**2)
            span=np.linalg.norm((hip-result[ep])[[0,2]])
            if span>=max_len:raise ValueError("Foot exceeds reachable horizontal span")
            allowed_height=result[ep][1]+math.sqrt(max_len**2-span**2)
            pelvis[1]-=max(0.,hip[1]-allowed_height)
        delta=rotate(rq,pelvis-result[3])*standing
        for hand in (9,13):result[hand]+=delta
        result[3]=pelvis
        if frame==0:result=start
        if frame==FRAMES:result=end
        poses.append({"frame":frame,"controls":[a.tolist() for a in result],"support":support,
                      "swing":names[step],"step":step,"phase":u})
    return dict(frames=poses,steps=steps,firstSwing=first_foot,supportIntervals=[
        {"swing":side,"support":("right" if side=="left" else "left"),"first":i*FRAMES//steps,"last":(i+1)*FRAMES//steps}
        for i,side in enumerate(names)])

def build(opening,reply,rig,boot_geometry,stance,destination):
    source=read(opening,OPEN_SHA);follow=read(reply,REPLY_SHA);skeleton=read(rig,RIG_SHA)
    assert source["referenceFrame"]==follow["referenceFrame"] and follow["terminalSourceFrame"]==2304
    boot_data=json.loads(boot_geometry.read_bytes())
    assert boot_data["bodySha256"]=="284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0"
    boots=boot_data["feet"]
    for side in FEET:
        assert (boots[side]["ankle"],boots[side]["toe"])==FEET[side][-2:] and 0.<boots[side]["standingAnkleAboveSole"]<.3
        assert boots[side]["weightedVertexCount"]>100
    ready=read(stance,STANCE_SHA)
    assert ready["scene"].startswith("p51_010060") and ready["controlSlotTypes"]==source["controlSlotTypes"]
    receiver=arrays(source["actors"]["recoil"]["frames"][0])[1]
    actors={}
    for name,prev,nxt,steps,side in (("return_stagger","stagger","recoil",6,"right"),("return_counter","counter","punch",4,"left")):
        stance_role="feed" if name=="return_stagger" else "check"
        stance_row=ready["actors"][stance_role]["frames"][0]
        assert stance_row["source"]==402
        a=make_role(follow["actors"][prev]["frames"][-1],source["actors"][nxt]["frames"][0],receiver,skeleton["fmdlBoneHierarchy"],steps,side,boots,stance_row)
        actors[name]=dict(**a,previous=prev,next=nxt,standingReference=dict(scene=ready["scene"],role=stance_role,frame=402))
    result=dict(frameCount=FRAMES,controlSlotTypes=source["controlSlotTypes"],geometryBoneIndices=source["geometryBoneIndices"],
                actors=actors,sceneBasis=source["referenceFrame"],nextAnchorOffset=[receiver[0],0.,receiver[2]],
                stockInputs=[OPEN_SHA,REPLY_SHA,RIG_SHA,STANCE_SHA],bootGeometrySHA256=hashlib.sha256(boot_geometry.read_bytes()).hexdigest(),nativeGameplayVerified=False,
                type="Authored alternating-foot recovery connecting original source poses with a rotated role swap")
    with destination.open("x",encoding="utf8") as f:json.dump(result,f,separators=(",",":"))
    print(destination.name,len(actors),FRAMES,"frames per return plus both boundary poses")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("opening","reply","rig","boot_geometry","stance","destination"):p.add_argument(key,type=Path)
    build(**vars(p.parse_args()))
