import numpy as np
class Reflex:
    """Simulated tactile signals at 200 Hz. Rate-limited change to finger targets."""
    def __init__(self,thumb=.08,fingers=-.10):
        self.bias=np.array([thumb]+[fingers]*4)
        self.events=[];self.trace=[];self.streak=0;self.delta=np.zeros(5)
    def observe(self,k,signals):
        force=sum(p[0] for p in signals)
        speed=sum(p[0]*p[2] for p in signals)/max(.001,force)
        shear=sum(p[1] for p in signals)
        slip=600<=k<2100 and force>4 and speed>.025 and shear>.08*force
        self.streak=self.streak+1 if slip else 0
        if self.streak==3:self.events.append(k)
        if k%40==0:self.trace.append([round(float(speed*1000),2),round(float(self.delta[0]),4),round(float(self.delta[1]),4)])
    def command(self,k):
        goal=self.bias if self.events and k<2250 else 0
        self.delta+=np.clip(goal-self.delta,-.009,.009)
        return self.delta
