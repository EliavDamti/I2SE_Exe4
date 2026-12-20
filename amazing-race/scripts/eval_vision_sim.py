"""Accuracy check of the vision on simulator video: detected center line vs. the true one (pixels, 640 px wide image).
Run from amazing-race/:  PYTHONPATH=. python3 scripts/eval_vision_sim.py"""
import numpy as np, time
from sim import FpvSim
from sim.__main__ import oracle
from race.vision import LaneDetector
from race.control import SimpleController
for track in ("oval","hairpin","chicane"):
    sim=FpvSim(track); sim.reset(); det=LaneDetector(); ctl=SimpleController()
    errs=[];lost=0;ms=[];ow=[];vw=[]
    for i in range(900):
        w,s=oracle(sim); fr,info=sim.step(w,s)
        t=time.perf_counter(); lane=det.detect(fr); vwh,_=ctl.update(lane); ms.append(time.perf_counter()-t)
        ow.append(w);vw.append(vwh)
        if not lane.found: lost+=1; continue
        gt=sim.center_in_image()
        gt=gt[np.argsort(gt[:,1])]
        if len(gt)<5: continue
        c=lane.center
        for x,y in c[::4]:
            if gt[0,1]<=y<=gt[-1,1] and y>0.5*fr.shape[0]:
                errs.append(abs(x-np.interp(y,gt[:,1],gt[:,0])))
    e=np.array(errs)
    print(track,"lost",lost,"center err px median",round(np.median(e),1),"p75",round(np.percentile(e,75),1),"corr wheel",round(np.corrcoef(ow,vw)[0,1],2),"ms",round(np.mean(ms)*1e3,1))
