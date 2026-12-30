"""Second check of the ladder, written from OpenPLC Editor v4.4.1's published source code (it does not run OpenPLC).
1. Checks the project files against the fields OpenPLC requires.
2. Turns the rungs into statements in the order OpenPLC's converter uses (st-transpiler/walker/ld.ts and
   ladder-layout/sink-order.ts), then runs the same 8 tests and 5 extra checks on those statements."""
import json,re,sys; from functools import cmp_to_key; from pathlib import Path; import run_tests as RT
P=RT.ROOT/"OpenPLC_project/BoxSortingLine"; SCAN=RT.SCAN
TXT=(P/"pous/programs/main.ld").read_text(encoding="utf8"); K=TXT.index("{\n"); BODY,END=json.JSONDecoder().raw_decode(TXT[K:]); RUNGS=BODY["rungs"]
DECL=re.findall(r"^\s+(\w+) (?:AT (\S+) )?: (\w+)(?: := (\w+))?;",TXT[:K],re.M)

def format_check():
    bad=[]; need=lambda c,m: None if c else bad.append(m); num=lambda x:isinstance(x,(int,float)) and not isinstance(x,bool); s=lambda x:isinstance(x,str); b=lambda x:isinstance(x,bool)
    j=json.loads((P/"project.json").read_text()); need(s(j["meta"]["name"]) and j["meta"]["type"]=="plc-project","project meta")
    r=j["data"]["configuration"]["resource"]; tasks={t["name"] for t in r["tasks"]}
    for t in r["tasks"]: need(t["triggering"] in("Cyclic","Interrupt") and s(t["interval"]) and num(t["priority"]),"task")
    for i in r["instances"]: need(i["task"] in tasks and i["program"]==BODY["name"]=="main","instance points at a missing task or program")
    c=json.loads((P/"devices/configuration.json").read_text()); need(s(c["deviceBoard"]) and s(c["communicationPort"]) and isinstance(c["selectedPlatformOptions"],dict),"device configuration")
    need(isinstance(json.loads((P/"devices/pin-mapping.json").read_text()),(dict,list)),"pin mapping")
    need(TXT.startswith("PROGRAM main") and TXT[K+END:].strip()=="END_PROGRAM","program header or footer")
    ids=[n["id"] for g in RUNGS for n in g["nodes"]]; need(len(ids)==len(set(ids)),"duplicate element ids"); names={d[0] for d in DECL}
    V={"contact":{"default","negated","risingEdge","fallingEdge"},"coil":{"default","negated","risingEdge","fallingEdge","set","reset"},"powerRail":{"left","right"},"variable":{"input","output","inout"}}
    for k,g in enumerate(RUNGS,1):
        need(s(g["id"]) and s(g["comment"]) and all(map(num,g["defaultBounds"])) and all(map(num,g["reactFlowViewport"])),f"rung {k}: fields"); H={}
        for n in g["nodes"]:
            d=n["data"]; H[n["id"]]={h["id"] for h in d["handles"]}
            need(s(n["id"]) and num(n["position"]["x"]) and num(n["position"]["y"]) and b(n["draggable"]) and b(n["selectable"]) and num(n["measured"]["width"]) and num(n["measured"]["height"]),f"rung {k}: element fields")
            if n["type"] in V: need(d["variant"] in V[n["type"]],f"rung {k}: {n['type']} variant")
            elif n["type"]=="parallel": need(d["type"] in("open","close"),f"rung {k}: parallel type")
            else: need(n["type"]=="block" and d["variant"]["type"]=="function-block" and all(v["class"] in("input","output") for v in d["variant"]["variables"]),f"rung {k}: block")
            v=d["variable"].get("name","") if isinstance(d.get("variable"),dict) else ""
            if n["type"] in("contact","coil","block"): need(v in names,f"rung {k}: {v} is not declared")
            if n["type"]=="variable": need(v in names or re.fullmatch(r"T#\d+s|\d+",v),f"rung {k}: pin value {v}")
        for e in g["edges"]: need(e["sourceHandle"] in H.get(e["source"],()) and e["targetHandle"] in H.get(e["target"],()),f"rung {k}: loose wire")
    return bad

def convert():
    """-> list of statements: ('coil',name,variant,expr) ('group',[(name,value)],expr) ('call',instance,type,{pin:expr}) ('move',name,expr)"""
    N={n["id"]:n for g in RUNGS for n in g["nodes"]}; inc={i:[] for i in N}; off={}; h=0
    for g in RUNGS:
        for e in g["edges"]: inc[e["target"]].append(e)
        for n in g["nodes"]: off[n["id"]]=h
        h+=g["reactFlowViewport"][1]
    var=lambda n:n["data"]["variable"]["name"]; T=lambda n:n["type"]; vt=lambda n:n["data"].get("variant")
    sinks=[n for g in RUNGS for n in g["nodes"] if T(n) in("coil","block") or (T(n)=="variable" and vt(n) in("output","inout") and var(n))]
    assert all(n["data"]["executionOrder"]==0 for n in sinks)
    def cmp(a,c):
        ay,cy=int(a["position"]["y"]+off[a["id"]]),int(c["position"]["y"]+off[c["id"]]); return ay-cy if abs(ay-cy)>=10 else int(a["position"]["x"])-int(c["position"]["x"])
    sinks.sort(key=cmp_to_key(cmp)); out=[]; called=set(); done=set(); fed={}
    for n in sinks:
        e=inc[n["id"]]
        if T(n)!="block" and len(e)==1 and T(N[e[0]["source"]])=="block": fed.setdefault(e[0]["source"],[]).append(n)
    def into(i,hd=None): return ("or",[x for x in (up(e) for e in inc[i] if hd is None or e["targetHandle"]==hd) if x is not None])
    def up(e):
        n=N[e["source"]]; t=T(n)
        if t=="powerRail": return ("true",) if vt(n)=="left" else None
        if t=="contact": return ("and",[("not",("var",var(n))) if vt(n)=="negated" else ("var",var(n)),into(n["id"])])
        if t in("coil","parallel"): return into(n["id"])
        if t=="variable": return ("var",var(n))
        call(n); return ("pin",var(n),e["sourceHandle"])
    def call(n):
        if n["id"] in called: return
        called.add(n["id"]); pins={v["name"]:into(n["id"],v["name"]) for v in n["data"]["variant"]["variables"] if v["class"]=="input"}
        assert all(x[1] for x in pins.values()),"unwired pin"; out.append(("call",var(n),n["data"]["variant"]["name"],pins)); sweep(fed.get(n["id"],[]))
    def key(n): return "|".join(sorted(e["source"] for e in inc[n["id"]])) if T(n)=="coil" and vt(n) in("set","reset") else None
    def sweep(S):
        for a,n in enumerate(S):
            if n["id"] in done: continue
            g=[n]+[m for m in S[a+1:] if key(n) and key(m)==key(n) and m["id"] not in done]; done.update(m["id"] for m in g)
            if T(n)=="block": call(n)
            elif T(n)=="variable": x=into(n["id"]); out.append(("move",var(n),x))
            elif key(n): x=into(n["id"]); out.append(("group",[(var(m),vt(m)=="set") for m in g],x))
            else: x=into(n["id"]); out.append(("coil",var(n),vt(n),x))
    sweep(sinks); assert len(done)==len(sinks); return out
PROG=convert()

class PLC(RT.PLC):
    def scan(s):
        def ev(x):
            k=x[0]
            if k=="true": return True
            if k=="or": r=[ev(q) for q in x[1]]; return r[0] if len(r)==1 else any(r)
            if k=="and": return all([ev(q) for q in x[1]])
            if k=="not": return not ev(x[1])
            if k=="pin": return s.fb[x[1]][x[2]]
            m=re.fullmatch(r"T#(\d+)s",x[1]); return int(m[1])*1000 if m else int(x[1]) if x[1].isdigit() else s.v[x[1]]
        for q in PROG:
            if q[0]=="coil": s.v[q[1]]=ev(q[3]) != (q[2]=="negated"); assert q[2] in("default","negated")
            elif q[0]=="group":
                if ev(q[2]): s.v.update(q[1])
            elif q[0]=="move": s.v[q[1]]=ev(q[2])
            else:
                f=s.fb[q[1]]; a={p:ev(x) for p,x in q[3].items()}
                if q[2]=="TON": f["t"]=min(a["PT"],f["t"]+SCAN) if a["IN"] and f["cu"] else 0; f["cu"]=a["IN"]; f["ET"]=f["t"]; f["Q"]=a["IN"] and f["t"]>=a["PT"]
                else:
                    if a["R"]: f["cv"]=0
                    elif a["CU"] and not f["cu"]: f["cv"]+=1
                    f["cu"]=a["CU"]; f["CV"]=f["cv"]; f["Q"]=f["cv"]>=a["PV"]
        s.now+=SCAN; s.log.append((s.now,{k:s.v[k] for k in RT.WATCH}))
if __name__=="__main__":
    bad=format_check(); print("format:",("PASS, "+str(len(RUNGS))+" rungs") if not bad else bad)
    RT.main(); first={k:v[1] for k,v in RT.TR.items()}; RT.R.clear(); RT.TR.clear()
    RT.PLC=PLC; X=RT.main(); ok=not bad
    for r in RT.R: same=RT.TR[r[0]][1]==first[r[0]]; ok&=r[5]=="PASS"; print(r[5],r[0],r[1],"|",r[4],"| same as first checker in every scan:",same)
    for n,o in X: ok&=bool(o); print("PASS" if o else "FAIL",n)
    print(len(PROG),"statements;","ALL PASS" if ok else "SOMETHING FAILED"); sys.exit(not ok)
