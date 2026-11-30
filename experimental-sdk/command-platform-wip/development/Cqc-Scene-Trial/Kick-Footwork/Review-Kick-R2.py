"""Both support handovers and protected strike on the actual reopened R2 body."""
from pathlib import Path
import os,json,hashlib,runpy
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
H=Path(__file__).resolve().parent;C=H.parent;B=C/'imb-kick-swept-20261119/readback/positions';R1=H/'candidate-r1/positions';R2=H/'candidate-r2/positions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 helpers=runpy.run_path(str(H/'Review-Kick-Candidate.py'));load=helpers['load'];angle=helpers['angle'];d=runpy.run_path(str(C/'imbfoot9/Review-Packed-Sole-Contacts.py'))
 bp=B/'PACKED-KICK-SHOES.PRIVATE.json';p1=R1/'PACKED-KICK-CANDIDATE.PRIVATE.json';p2=R2/'PACKED-KICK-CANDIDATE.PRIVATE.json';assert sha(p2)=='973725ba829dcfc974e2296c6224cdd445df3090134bd381c02e3280dbef65c3'
 original,old=load(B,json.loads(bp.read_bytes()),'kick_strike');r1,row1=load(R1,json.loads(p1.read_bytes()),'kick_strike');r2,row2=load(R2,json.loads(p2.read_bytes()),'kick_strike')
 assert np.array_equal(r1['soles'][:,0],r2['soles'][:,0])and np.array_equal(r1['world'][:,13:17],r2['world'][:,13:17])
 assert np.array_equal(original['roots'],r2['roots'])and np.array_equal(original['world'][496:,17:21],r2['world'][496:,17:21])
 outside=np.r_[np.arange(321),np.arange(496,1273)];assert np.array_equal(r1['world'][outside],r2['world'][outside])
 fit=json.loads((R2/'kick_strike/STANDING-FOOTWORK-FIT.PRIVATE.json').read_bytes());assert fit['maxControlAdjustmentM'][0]==0 and fit['bodyEndMm']==0 and fit['upperMm']==0
 screens={};handovers={}
 for label,data in [('original',original),('R1',r1),('R2',r2)]:
  feet={}
  for side,foot in zip(('left','right'),data['soles'].transpose(1,0,2,3)):
   eligible,events=d['scan'](foot);feet[side]={'eligibleWindows':eligible,'episodes':d['episodes'](events)}
  screens[label]=feet;items=[]
  for first,last in [(80,96),(96,117),(114,125),(164,172),(117,124),(124,208)]:
   x=data['soles'][4*first:4*last+1];lowest=x[:,:,:,1].min(2);samples=[]
   if(first,last)in[(114,125),(164,172)]:
    for i,v in enumerate(lowest):samples.append({'frame':first+i/4,'leftLowestMm':float(v[0]*1000),'rightLowestMm':float(v[1]*1000)})
   side_results={}
   for side,index in [('left',0),('right',1)]:
    foot=x[:,index];_,events=d['scan'](foot);travel=np.linalg.norm((foot-foot[:1])[:,:,[0,2]],axis=-1).max(0);side_results[side]={'heightRangeMm':[float(lowest[:,index].min()*1000),float(lowest[:,index].max()*1000)],'minimumAnyMaterialMaximumTravelMm':float(travel.min()*1000),'lowPatchEpisodes':d['episodes'](events)}
   items.append({'first':first,'last':last,'largestLowestOfBothMm':float(lowest.min(1).max()*1000),'feet':side_results,'quarterHeights':samples})
  handovers[label]=items
 raw=R2/'kick_strike/kick_strike.gani.body';r1raw=R1/'kick_strike/kick_strike.gani.body';assert sha(raw)==row2['sourceSha256']and sha(r1raw)==row1['sourceSha256']
 # Stronger scoped data proof: right contact bones/boot are exactly original
 # from124, and the entire candidate equals R1 outside its right-only interval.
 leg=[]
 for label,data in [('original',original),('R1',r1),('R2',r2)]:
  for side,ids in [('left',(13,14,15)),('right',(17,18,19))]:
   a=data['world'][:,ids[1],:3]-data['world'][:,ids[0],:3];b=data['world'][:,ids[2],:3]-data['world'][:,ids[1],:3];l1=np.linalg.norm(a,axis=1);l2=np.linalg.norm(b,axis=1);flex=np.degrees(np.arccos(np.clip(np.sum(a*b,axis=1)/(l1*l2),-1,1)))
   i,j=(80*4,124*4+1)if side=='right'else(104*4,184*4+1)
   leg.append({'variant':label,'side':side,'kneeFlexRangeDegrees':[float(flex[i:j].min()),float(flex[i:j].max())],'minimumLengthReserveMm':float((l1+l2-np.linalg.norm(a+b,axis=1))[i:j].min()*1000)})
 result={'status':'REOPENED_R2_MEASURED','originalBodySha256':old['sourceSha256'],'R1bodySha256':row1['sourceSha256'],'R2body':{'path':str(raw),'sha256':sha(raw),'bytes':raw.stat().st_size},'R2parentBytes':r1raw.stat().st_size,'R2changedBytes':fit['changedBytes'],'R2onlyRightAnkleGoalFloats':True,'byteScope':'Copied actual fitter guards every byte outside interior existing vector keys. Right keys81..123 may change; key124+ and all other controls retain R1 bytes. Left adjustment exactly0.','rootSampleBytesIdenticalToOriginal':True,'R1leftShoeAndPrincipalLegSamplesByteIdentical':True,'rightOriginalContactRestoredAtFrame':124,'rightOriginalContactQuarterSamplesByteIdenticalThroughEnd':True,'all96PosesEqualR1Outside80to124':True,'maximumTargetResidualMm':max(fit['physicalResidualM'])*1000,'maximumRightControlAdjustmentMm':fit['maxControlAdjustmentM'][1]*1000,'lowPatchScreens':screens,'supportHandovers':handovers,'legChecks':leg,'phaseAndRoleSeams':'All original0/318 endpoints untouched; watch/rise/return and both holds unchanged. Closed scene.11 all96 phase/reciprocal joins and six-step proof reused.','nativeGameplay':False,'limits':['No force/weight measurement or engine placement/blending proof.','Existing source left entry transient below deck near104 and moving receiver fall remain unchanged and explicitly outside this right-only correction.','Natural foot rotation is retained; material away from a pivot can move without a whole shoe sliding.']}
 with(H/'R2-REVIEW.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(result,f,indent=2,allow_nan=False)
 print('R2_REVIEW',sha(H/'R2-REVIEW.PRIVATE.json'));print(json.dumps({k:v for k,v in result.items()if k not in('supportHandovers',)},indent=2))
 print('HANDOVERS',json.dumps([{k:v for k,v in x.items()if k!='quarterHeights'}for x in handovers['R2']]));print('R1_RENDER_SECONDS',json.loads((H/'visual-r1/VISUAL-R1.PRIVATE.json').read_bytes())['elapsedSeconds'])
if __name__=='__main__':main()
