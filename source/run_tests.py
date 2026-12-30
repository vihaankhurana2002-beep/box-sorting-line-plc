"""Loads the .ld file OpenPLC opens, executes its rungs scan by scan (20 ms), and runs the 8 tests.
This is an independent check of the logic. It is NOT the OpenPLC simulator."""
import json, re, csv
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; SCAN=20

class PLC:
    def __init__(s):
        t=(ROOT/"OpenPLC_project/BoxSortingLine/pous/programs/main.ld").read_text(encoding="utf8"); k=t.index("{\n")
        s.rungs=json.JSONDecoder().raw_decode(t[k:])[0]["rungs"]; s.v={}; s.fb={}; s.now=0; s.log=[]
        for n,ty,i in re.findall(r"^\s+(\w+) (?:AT \S+ )?: (\w+)(?: := (\w+))?;",t[:k],re.M):
            if ty in("TON","CTU"): s.fb[n]={"t":0,"cv":0,"cu":False}
            else: s.v[n]=(i=="TRUE") if ty=="BOOL" else 0
        s.v.update(Stop_OK=True,EStop_OK=True)
    def scan(s):
        for r in s.rungs:
            N={n["id"]:n for n in r["nodes"]}; inc={}
            for e in r["edges"]: inc.setdefault((e["target"],e["targetHandle"]),[]).append((e["source"],e["sourceHandle"]))
            memo={}
            def into(i,hd): return any([out(*q) for q in inc.get((i,hd),[])])
            def out(i,hd):
                if (i,hd) in memo: return memo[i,hd]
                n=N[i]; d=n["data"]; ty=n["type"]
                if ty=="powerRail": x=True
                elif ty=="contact": x=into(i,"input") and (s.v[d["variable"]["name"]] != (d["variant"]=="negated"))
                elif ty=="coil": x=into(i,"input")
                elif ty=="parallel": x=any([into(i,q["id"]) for q in d["inputHandles"]])
                elif ty=="block": x=block(n)
                memo[i,hd]=x; return x
            def block(n):
                d=n["data"]; f=s.fb[d["variable"]["name"]]; pin={c["handleId"]:c["variable"]["name"] for c in d["connectedVariables"]}
                if d["variant"]["name"]=="TON":
                    a=into(n["id"],"IN"); pt=int(re.match(r"T#(\d+)s",pin["PT"])[1])*1000
                    f["t"]=min(pt,f["t"]+SCAN) if a and f["cu"] else 0; f["cu"]=a; s.v[pin["ET"]]=f["t"]; return a and f["t"]>=pt
                a=into(n["id"],"CU")
                if s.v[pin["R"]]: f["cv"]=0
                elif a and not f["cu"]: f["cv"]+=1
                f["cu"]=a; s.v[pin["CV"]]=f["cv"]; return f["cv"]>=int(pin["PV"])
            # power flow first, then coils top to bottom, as in the transpiled program
            coils=sorted((n for n in r["nodes"] if n["type"]=="coil"),key=lambda n:n["position"]["y"])
            for n in coils:
                p=out(n["id"],"output"); q=n["data"]["variant"]; nm=n["data"]["variable"]["name"]
                if q=="default": s.v[nm]=p
                elif p: s.v[nm]=(q=="set")
        s.now+=SCAN; s.log.append((s.now,{k:s.v[k] for k in WATCH}))
    def run(s,ms):
        for _ in range(ms//SCAN): s.scan()
    def press(s,n,ms=200): s.v[n]=True; s.run(ms); s.v[n]=False; s.run(100)
WATCH=["Start_PB","Stop_OK","EStop_OK","Reset_PB","PE_Entry","PE_Tall","PE_Pusher","Motor","Pusher","Lamp_Green","Lamp_Red","Count_Tall","Count_Short","Count_Total"]

def flow(p, boxes, until):
    """boxes: (entry time ms, tall?). Entry beam blocked 400 ms, pusher beam 2000 ms after entry, only while the motor runs."""
    pos=[[-t,tall] for t,tall in boxes]
    for _ in range(until//SCAN):
        p.v["PE_Entry"]=any(0<=x<400 for x,_ in pos); p.v["PE_Tall"]=any(60<=x<340 and t for x,t in pos); p.v["PE_Pusher"]=any(2000<=x<2400 for x,_ in pos)
        p.scan()
        if p.v["Motor"]:
            for b in pos: b[0]+=SCAN
def pushes(p):
    r=[];on=None;prev=False
    for t,w in p.log:
        if w["Pusher"] and not prev: on=t
        if prev and not w["Pusher"]: r.append(t-on)
        prev=w["Pusher"]
    return r
def st(p,*n): return ", ".join(f"{k}={int(p.v[k])}" for k in n)
def counts(p): return f"tall {p.v['Count_Tall']}, short {p.v['Count_Short']}, total {p.v['Count_Total']}"
def new(): p=PLC(); p.run(100); return p
R=[]; TR={}
def rec(no,name,do,exp,act,ok,p): R.append((no,name,do,exp,act,"PASS" if ok else "FAIL")); TR[no]=(name,p.log)
def main():
    O=("Motor","Pusher","Lamp_Green","Lamp_Red")
    p=new(); a=p.v["Motor"]; p.press("Start_PB")
    rec(1,"Start","Press and release Start","Motor and green lamp come on and stay on",st(p,*O),not a and p.v["Motor"] and p.v["Lamp_Green"] and not p.v["Lamp_Red"],p)
    p=new(); p.press("Start_PB"); p.v["Stop_OK"]=False; p.run(200); m=p.v["Motor"]; p.v["Stop_OK"]=True; p.run(1000)
    rec(2,"Stop","Start, press Stop, release Stop","Motor stops and stays stopped; no fault",st(p,*O),not m and not p.v["Motor"] and not p.v["Lamp_Red"],p)
    p=new(); p.press("Start_PB"); flow(p,[(200,0)],4000)
    rec(3,"Short box","Send one short box","No push; short count 1",f"{len(pushes(p))} pushes; {counts(p)}",not pushes(p) and (p.v["Count_Tall"],p.v["Count_Short"],p.v["Count_Total"])==(0,1,1) and p.v["Motor"],p)
    p=new(); p.press("Start_PB"); flow(p,[(200,1)],4000); q=pushes(p)
    rec(4,"Tall box","Send one tall box","One 1 s push at the pusher; tall count 1",f"push {q} ms; {counts(p)}",len(q)==1 and abs(q[0]-1000)<=2*SCAN and (p.v["Count_Tall"],p.v["Count_Short"],p.v["Count_Total"])==(1,0,1),p)
    p=new(); p.press("Start_PB"); flow(p,[(200,1),(900,0),(1600,1)],5500); q=pushes(p)
    ar=[t for (t,w),(_,z) in zip(p.log[1:],p.log) if w["PE_Pusher"] and not z["PE_Pusher"]]; on=[t for (t,w),(_,z) in zip(p.log[1:],p.log) if w["Pusher"] and not z["Pusher"]]
    rec(5,"Tall-short-tall","Send three boxes 0.7 s apart, all on the belt at once","Boxes 1 and 3 pushed, box 2 not; counts 2, 1, 3",f"pushes {q} ms, at box arrivals {[ar.index(t)+1 if t in ar else '?' for t in on]}; {counts(p)}",
        len(q)==2 and len(ar)==3 and on==[ar[0],ar[2]] and (p.v["Count_Tall"],p.v["Count_Short"],p.v["Count_Total"])==(2,1,3),p)
    p=new(); p.press("Start_PB"); p.v["PE_Entry"]=True; p.run(400); p.v["PE_Entry"]=False; t0=p.now; p.run(4800); early=p.v["Lamp_Red"]; p.run(600)
    tj=next((t for t,w in p.log if w["Lamp_Red"]),0)
    rec(6,"Jam","Box leaves the entry and never reaches the pusher","Just after 5 s: motor stops, red lamp on",f"alarm {(tj-t0)/1000:.2f} s after the box left the entry; {st(p,*O)}",not early and p.v["Lamp_Red"] and not p.v["Motor"] and 5000<=tj-t0<=5200,p)
    p=new(); p.press("Start_PB"); flow(p,[(200,1)],2600); was=p.v["Pusher"]; p.v["EStop_OK"]=False; p.scan(); one=(p.v["Motor"],p.v["Pusher"],p.v["Lamp_Red"]); p.run(500); p.v["EStop_OK"]=True; p.run(1500)
    rec(7,"Emergency stop during a push","Hit the emergency stop while the pusher is out, then release it","Motor and pusher off in the same scan; both stay off after release",f"pusher was {'on' if was else 'off'}; after 1 scan motor={int(one[0])}, pusher={int(one[1])}, red={int(one[2])}; after release {st(p,*O)}",was and one==(False,False,True) and not p.v["Motor"] and not p.v["Pusher"] and p.v["Lamp_Red"],p)
    p=new(); p.press("Start_PB"); p.v["EStop_OK"]=False; p.run(200); p.v["EStop_OK"]=True; p.run(200); p.press("Reset_PB",1000); p.run(1000); x=(p.v["Motor"],p.v["Lamp_Red"]); act=st(p,*O); p.press("Start_PB"); again=p.v["Motor"]
    rec(8,"Reset alone","Clear an emergency stop, press Reset only; then press Start","Red lamp off, motor stays off until Start",f"after Reset {act}; after Start Motor={int(again)}",x==(False,False) and again,p)
    # extra checks beyond the 8
    X=[]
    p=new(); p.press("Start_PB"); p.v["EStop_OK"]=False; p.run(100); p.press("Reset_PB"); X.append(("Reset is refused while the emergency stop is pressed",p.v["Lamp_Red"]))
    p=new(); p.v["Start_PB"]=True; p.run(100); p.v["EStop_OK"]=False; p.run(100); p.v["EStop_OK"]=True; p.press("Reset_PB"); p.run(200); X.append(("Start held down during Reset does not restart the line",not p.v["Motor"]))
    p=new(); p.press("Start_PB"); flow(p,[(200,1)],1500); p.v["EStop_OK"]=False; p.run(100); p.v["EStop_OK"]=True; p.press("Reset_PB"); p.press("Start_PB"); p.v["PE_Pusher"]=True; p.run(200); X.append(("After an emergency stop and Reset, an old tall mark does not cause a push",not p.v["Pusher"]))
    p=new(); p.press("Start_PB"); p.v["PE_Entry"]=True; p.run(5200); X.append(("Box stuck at the entry raises the jam alarm",p.v["Lamp_Red"] and not p.v["Motor"]))
    p=new(); p.press("Start_PB"); flow(p,[(200+900*k,k%2) for k in range(20)],21000); X.append((f"20 alternating boxes: {len(pushes(p))} pushes, {counts(p)}, no alarm",len(pushes(p))==10 and p.v["Count_Total"]==20 and not p.v["Lamp_Red"]))
    return X
if __name__=="__main__":
    X=main()
    for r in R: print(r)
    print(); [print("PASS" if o else "FAIL",n) for n,o in X]
    with open(ROOT/"source/test_results.json","w") as f: json.dump({"tests":R,"extra":X},f,indent=1)
