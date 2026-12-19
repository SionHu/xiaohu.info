import numpy as np

class Reflex:
    """200 Hz tactile control. No object pose, friction setting or outcome input."""
    def __init__(self,thumb=.018,fingers=.012,threshold=.040):
        self.bias=np.array([thumb]+[fingers]*4)
        self.events=[]; self.trace=[]; self.streak=0; self.delta=np.zeros(5)
        self.threshold=threshold
        self.load=self.slip=self.level=0.
    def observe(self,k,signals):
        force=sum(p[0] for p in signals)
        speed=sum(p[0]*p[2] for p in signals)/max(.001,force)
        shear=sum(p[1] for p in signals)
        self.slip+=.35*(speed-self.slip)
        if 725<=k<800:self.load+=.22*(force-self.load)
        # Require a confirmed grasp, then respond to fast sliding or loss of preload.
        risk=self.slip>self.threshold or (self.slip>.015 and force<.73*self.load)
        active=800<=k<1900 and self.load>4 and 2<force<min(55,1.3*self.load) and len(signals)>=2
        self.streak=self.streak+1 if active and risk and shear>.08*force else 0
        if self.streak==3:self.events.append(k)
        if self.streak>=3:self.level=min(1.,self.level+.15)
        elif not active or self.slip<.012:self.level=max(0.,self.level-.04)
        if k%40==0:self.trace.append([round(float(speed*1000),2),round(float(self.delta[0]),4),round(float(self.delta[1]),4)])
    def command(self,k):
        goal=self.bias*self.level if k<1900 else 0.
        self.delta+=np.clip(goal-self.delta,-.003,.003)
        return self.delta
