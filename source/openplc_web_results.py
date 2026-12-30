"""Judges the 8 tests and 5 extra checks from openplc_web_log.json.

That log was recorded in OpenPLC's own simulator (browser editor, real timers, 30 Dec 2026). It lists every change of the
14 watched signals. Nothing here simulates the ladder: it only reads what OpenPLC did."""
import json
from pathlib import Path
LOG=json.loads((Path(__file__).parent/"openplc_web_log.json").read_text(encoding="utf8"))
TOL=60  # ms: the debugger list was read about every 15 ms and OpenPLC refreshes it in steps

class Run:
    def __init__(s,run,win):
        r=LOG["runs"][run]; s.ev=r["events"]; s.a,s.b=r["windows"][win]
    def at(s,tag,t):
        v=None
        for x,n,q in s.ev:
            if x>t: break
            if n==tag: v=q
        return v
    def end(s,tag): return s.at(tag,s.b)
    def edges(s,tag,val):
        """Real changes only: the first reading of a recording is a starting value, not a change."""
        r=[];prev=None
        for t,n,q in s.ev:
            if n!=tag: continue
            if prev is not None and q is val and q!=prev and s.a<=t<=s.b: r.append(t)
            prev=q
        return r
    def rise(s,tag): return s.edges(tag,True)
    def fall(s,tag): return s.edges(tag,False)
    def pushes(s): return [(t,min([q for q in s.fall("Pusher") if q>t],default=None)) for t in s.rise("Pusher")]
    def lengths(s): return [None if b is None else b-a for a,b in s.pushes()]
    def boxes(s):
        """Which arrivals at the pusher beam started a push (1 = first box of the test)."""
        ar=s.rise("PE_Pusher"); return [next((i for i,x in enumerate(ar,1) if abs(x-t)<=TOL),None) for t,_ in s.pushes()]
    def counted(s): return tuple(s.end(c)-s.at(c,s.a) for c in("Count_Tall","Count_Short","Count_Total"))

one_second=lambda L: all(x is not None and abs(x-1000)<=TOL for x in L)
def tests():
    R={}
    r=Run("tests","1"); up=r.rise("Motor"); off=r.fall("Start_PB")
    R[1]=(not r.at("Motor",r.a) and len(up)==1 and not r.fall("Motor") and off[0]>up[0] and r.end("Motor") and r.end("Lamp_Green") and not r.end("Lamp_Red"),
          "Motor and green lamp came on and stayed on after Start was released")
    r=Run("tests","2"); p=r.fall("Stop_OK"); d=r.fall("Motor"); back=r.rise("Stop_OK")
    R[2]=(r.at("Motor",r.a) and len(p)==len(d)==len(back)==1 and 0<=d[0]-p[0]<=TOL and not r.rise("Motor") and not r.rise("Lamp_Red") and not r.end("Motor") and r.b-back[0]>1000,
          "Motor stopped with Stop and stayed off after release; red lamp stayed off")
    r=Run("tests","3"); c=r.counted()
    R[3]=(c==(0,1,1) and not r.pushes() and len(r.rise("PE_Pusher"))==1 and r.end("Motor"),f"{len(r.pushes())} pushes; short count +{c[1]}")
    r=Run("tests","4"); c=r.counted(); L=r.lengths()
    R[4]=(c==(1,0,1) and len(L)==1 and one_second(L) and r.boxes()==[1],f"One push, {L[0]/1000:.2f} s; tall count +{c[0]}")
    r=Run("test5_from_zero","5"); c=tuple(r.end(k) for k in("Count_Tall","Count_Short","Count_Total")); L=r.lengths()
    q=Run("tests","5")  # the same test, run once more in the first session
    R[5]=(c==(2,1,3) and r.boxes()==[1,3] and one_second(L) and q.counted()==(2,1,3) and q.boxes()==[1,3] and one_second(q.lengths()),
          f"Pushed boxes: {', '.join(map(str,r.boxes()))} (of 3); counts {c[0]}, {c[1]}, {c[2]}")
    r=Run("tests","6"); left=r.fall("PE_Entry")[0]; red=r.rise("Lamp_Red"); d=r.fall("Motor")
    R[6]=(len(red)==len(d)==1 and 5000-TOL<=red[0]-left<=5200 and 5000-TOL<=d[0]-left<=5200 and r.end("Lamp_Red") and not r.end("Motor"),
          f"Motor off and red lamp on {(red[0]-left)/1000:.2f} s after the box left the entry")
    r=Run("tests","7"); e=r.fall("EStop_OK")[0]; rel=r.rise("EStop_OK")[0]; on=r.rise("Pusher")[0]; po=r.fall("Pusher")[0]; mo=r.fall("Motor")[0]
    R[7]=(on<e and e-on<1000-TOL and 0<=po-e<=TOL and 0<=mo-e<=TOL and rel>e and not [t for t in r.rise("Motor")+r.rise("Pusher") if t>e] and r.end("Lamp_Red") and not r.end("Motor") and not r.end("Pusher") and r.b-rel>1000,
          f"Pressed {(e-on)/1000:.2f} s into the push: motor and pusher went off together, stayed off after release; red lamp on")
    r=Run("tests","8"); e=r.fall("EStop_OK")[0]; rs=r.rise("Reset_PB")[0]; red=r.fall("Lamp_Red")[0]; st=r.rise("Start_PB")[0]; mo=r.rise("Motor")
    R[8]=(r.at("Motor",r.a) and e<rs<st and 0<=red-rs<=TOL and len(mo)==1 and 0<=mo[0]-st<=TOL and st-rs>2000 and r.end("Motor"),
          f"Reset put the red lamp out; motor stayed off for {(st-rs)/1000:.1f} s until Start")
    return {k:("PASS" if ok else "FAIL",s) for k,(ok,s) in R.items()}
def extra():
    X=[]
    r=Run("extra","x1"); rs=r.rise("Reset_PB")[0]; X.append((not r.at("EStop_OK",rs) and r.at("Lamp_Red",rs) and not r.fall("Lamp_Red") and r.end("Lamp_Red"),"Red lamp stayed on"))
    r=Run("extra","x2"); rs=r.rise("Reset_PB")[0]; X.append((r.at("Start_PB",rs) and r.at("Lamp_Red",rs+TOL) is False and not [t for t in r.rise("Motor") if t>rs] and not r.end("Motor"),"Fault cleared, motor stayed off with Start still held"))
    r=Run("extra","x3"); ar=r.rise("PE_Pusher")[0]; X.append((r.counted()[0]==1 and r.at("Motor",ar) and not r.pushes(),"No push when the old box reached the pusher"))
    r=Run("extra","x4"); en=r.rise("PE_Entry")[0]; red=r.rise("Lamp_Red"); X.append((len(red)==1 and 5000-TOL<=red[0]-en<=5200 and not r.end("Motor"),f"Alarm {(red[0]-en)/1000:.2f} s after the beam was blocked"))
    r=Run("extra","x5"); c=r.counted(); L=r.lengths(); X.append((c==(10,10,20) and r.boxes()==list(range(2,21,2)) and one_second(L) and not r.rise("Lamp_Red"),f"{len(L)} pushes, all on tall boxes, {min(L)/1000:.2f} to {max(L)/1000:.2f} s each; counts +{c[0]}, +{c[1]}, +{c[2]}; no alarm (boxes sent 1.1 s apart)"))
    return [("PASS" if ok else "FAIL",s) for ok,s in X]
if __name__=="__main__":
    print("Recorded in",LOG["where"],LOG["date"])
    for k,(v,s) in tests().items(): print(k,v,"-",s)
    for i,(v,s) in enumerate(extra(),1): print("extra",i,v,"-",s)
