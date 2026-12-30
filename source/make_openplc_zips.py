"""Makes the two zips for OpenPLC's browser editor and checks both.
BoxSortingLine.zip            the real program
BoxSortingLine_SlowTest.zip   the same ladder with longer timers (push 20 s, jam 120 s), for doing tests 5 and 7 by hand"""
import json,zipfile,re,sys; from pathlib import Path
import openplc_order_check as OC, run_tests as RT
OUT=RT.ROOT/"OpenPLC_project"; REAL=OUT/"BoxSortingLine"; SLOW={"T#1s":"T#20s","T#5s":"T#120s"}; STEP=8000   # one hand action every 8 s
FILES=["project.json","devices/configuration.json","devices/pin-mapping.json","pous/programs/main.ld"]
def make(name,edit):
    with zipfile.ZipFile(OUT/f"{name}.zip","w",zipfile.ZIP_DEFLATED) as z:
        for f in FILES:
            t=(REAL/f).read_text(encoding="utf8")
            if f=="project.json": j=json.loads(t); j["meta"]["name"]=name; t=json.dumps(j,indent=2)
            z.writestr(f"{name}/{f}",edit(t) if f.endswith(".ld") else t)
def slow(t):
    for a,b in SLOW.items(): t=t.replace(f'"name": "{a}"',f'"name": "{b}"')
    return t
def load(name):
    z=zipfile.ZipFile(OUT/f"{name}.zip"); assert z.testzip() is None and sorted(z.namelist())==sorted(f"{name}/{f}" for f in FILES)
    t=z.read(f"{name}/pous/programs/main.ld").decode("utf8"); json.loads(z.read(f"{name}/project.json")); return t,json.loads(t[t.index("{\n"):t.rindex("END_PROGRAM")])["rungs"]
make("BoxSortingLine",lambda t:t); make("BoxSortingLine_SlowTest",slow)
a,ra=load("BoxSortingLine"); b,rb=load("BoxSortingLine_SlowTest"); assert a==OC.TXT
diff=[(x,y) for x,y in zip(a.splitlines(),b.splitlines()) if x!=y]; assert len(a.splitlines())==len(b.splitlines()) and len(diff)==8,len(diff)   # 4 timers, each value stored on the block and on its pin
print("slow copy: only these lines differ:",sorted({(x.strip(),y.strip()) for x,y in diff}))
OC.RUNGS[:]=rb; OC.PROG[:]=OC.convert(); hand=[]
def do(p,*acts):
    for n,v in acts: p.v[n]=v; p.run(STEP)
def box(tall): return [("PE_Entry",True)]+([("PE_Tall",True),("PE_Tall",False)] if tall else [])+[("PE_Entry",False)]
arrive=[("PE_Pusher",True),("PE_Pusher",False)]; START=[("Start_PB",True),("Start_PB",False)]
def ready(): p=OC.PLC(); p.v.update(Stop_OK=False,EStop_OK=False); do(p,("Stop_OK",True),("EStop_OK",True),("Reset_PB",True),("Reset_PB",False),*START); assert p.v["Motor"] and not p.v["Lamp_Red"]; return p
def say(n,ok,p): hand.append(ok); print("PASS" if ok else "FAIL",n,"|",RT.counts(p),"| pushes",RT.pushes(p),"ms")
p=ready(); do(p,*box(0),*arrive); say("3 short box by hand",not RT.pushes(p) and p.v["Count_Short"]==1 and p.v["Motor"],p)
p=ready(); do(p,*box(1),*arrive); p.run(20000); say("4 tall box by hand",RT.pushes(p)==[20000] and p.v["Count_Tall"]==1,p)
p=ready(); do(p,*box(1),*box(0),*box(1),*arrive); p.run(20000); do(p,*arrive,*arrive); p.run(20000)
say("5 tall-short-tall by hand",RT.pushes(p)==[20000,20000] and (p.v["Count_Tall"],p.v["Count_Short"],p.v["Count_Total"])==(2,1,3) and p.v["Motor"],p)
p=ready(); do(p,*box(1),("PE_Pusher",True)); on=p.v["Pusher"]; p.v["EStop_OK"]=False; p.scan(); off=not p.v["Pusher"] and not p.v["Motor"]; p.run(STEP); do(p,("EStop_OK",True)); say("7 emergency stop during a push by hand",on and off and not p.v["Motor"] and not p.v["Pusher"] and p.v["Lamp_Red"],p)
print("ALL PASS" if all(hand) else "SOMETHING FAILED"); sys.exit(not all(hand))
