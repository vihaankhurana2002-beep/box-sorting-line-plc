"""Writes the OpenPLC Editor v4 project (ladder program 'main') from the rung list below.
Run:  python build_ladder.py      Only needed if you want to regenerate the project."""
import json, random, uuid
from pathlib import Path
rnd = random.Random(7)
PROJ = Path(__file__).resolve().parent.parent / "OpenPLC_project" / "BoxSortingLine"
uid = lambda: str(uuid.UUID(int=rnd.getrandbits(128), version=4))
num = lambda: str(rnd.randint(1_000_000, 9_999_999))

# name, type, address, initial value, description
VARS = [
 ("Start_PB","BOOL","%IX0.0","","Start button, normally open"),
 ("Stop_OK","BOOL","%IX0.1","","Stop button, normally closed: TRUE = not pressed"),
 ("EStop_OK","BOOL","%IX0.2","","Emergency stop, normally closed: TRUE = healthy"),
 ("Reset_PB","BOOL","%IX0.3","","Reset button, normally open"),
 ("PE_Entry","BOOL","%IX0.4","","Low beam at the entry: sees every box"),
 ("PE_Tall","BOOL","%IX0.5","","High beam at the entry: sees tall boxes only"),
 ("PE_Pusher","BOOL","%IX0.6","","Beam at the pusher"),
 ("Motor","BOOL","%QX0.0","","Conveyor motor"),
 ("Pusher","BOOL","%QX0.1","","Pusher solenoid"),
 ("Lamp_Green","BOOL","%QX0.2","","Running"),
 ("Lamp_Red","BOOL","%QX0.3","","Fault: emergency stop or jam"),
 ("Run","BOOL","","","Line is running"),
 ("Fault_EStop","BOOL","","","Emergency stop latched"),
 ("Fault_Jam","BOOL","","","Jam latched"),
 ("Start_Last","BOOL","","TRUE","Start on the previous scan"),
 ("Start_Pulse","BOOL","","","One scan when Start is pressed"),
 ("Reset_Last","BOOL","","TRUE","Reset on the previous scan"),
 ("Reset_Pulse","BOOL","","","One scan when Reset is pressed"),
 ("Clear_Line","BOOL","","","One scan: forget all tracked boxes"),
 ("Entry_Last","BOOL","","","Entry beam on the previous scan"),
 ("Box_Pulse","BOOL","","","One scan when a box has left the entry"),
 ("Tall_Pulse","BOOL","","","Box_Pulse for a tall box"),
 ("Short_Pulse","BOOL","","","Box_Pulse for a short box"),
 ("Tall_Seen","BOOL","","","High beam was blocked by the current box"),
 ("Pusher_Last","BOOL","","","Pusher beam on the previous scan"),
 ("Arrive_Pulse","BOOL","","","One scan when a box reaches the pusher"),
 ("Box1","BOOL","","","Memory slot 1 (newest) holds a box"),
 ("Tall1","BOOL","","","Slot 1 box is tall"),
 ("Box2","BOOL","","","Memory slot 2 holds a box"),
 ("Tall2","BOOL","","","Slot 2 box is tall"),
 ("Box3","BOOL","","","Memory slot 3 (next at the pusher) holds a box"),
 ("Tall3","BOOL","","","Slot 3 box is tall"),
 ("Move12","BOOL","","","Move slot 1 to slot 2 this scan"),
 ("Move23","BOOL","","","Move slot 2 to slot 3 this scan"),
 ("Pushing","BOOL","","","Push in progress"),
 ("Push_Done","BOOL","","","Push has lasted 1 second"),
 ("Jam_Travel","BOOL","","","Box took over 5 s to reach the pusher"),
 ("Jam_Entry","BOOL","","","Entry beam blocked over 5 s"),
 ("Jam_Pusher","BOOL","","","Pusher beam blocked over 5 s"),
 ("Count_Clear","BOOL","","","Force TRUE to zero the counters"),
 ("Tall_Full","BOOL","","","Tall counter at its limit"),
 ("Short_Full","BOOL","","","Short counter at its limit"),
 ("Total_Full","BOOL","","","Total counter at its limit"),
 ("Count_Tall","INT","","","Tall boxes"),
 ("Count_Short","INT","","","Short boxes"),
 ("Count_Total","INT","","","All boxes"),
 ("Push_ET","TIME","","","Push time so far"),
 ("Travel_ET","TIME","","","Travel time so far"),
 ("Entry_ET","TIME","","","Entry beam blocked time"),
 ("PusherBeam_ET","TIME","","","Pusher beam blocked time"),
 ("Push_Timer","TON","","",""),("Travel_Timer","TON","","",""),("Entry_Timer","TON","","",""),("Pusher_Timer","TON","","",""),
 ("Tall_Counter","CTU","","",""),("Short_Counter","CTU","","",""),("Total_Counter","CTU","","",""),
]
T = {v[0]: v[1] for v in VARS}

# "X" contact, "/X" normally closed; ("or", [..],[..]) parallel branches; coils: "X", "S X", "R X"
def ton(inst, pt, et): return ("block","TON",inst,{"PT":pt},{"ET":et})
def ctu(inst, cv): return ("block","CTU",inst,{"R":"Count_Clear","PV":"32000"},{"CV":cv})
RUNGS = [
 ("1 Start one-shot: a held button counts once", ["Start_PB","/Start_Last"], ["Start_Pulse"]),
 ("2 Remember Start for the next scan", ["Start_PB"], ["Start_Last"]),
 ("3 Reset one-shot", ["Reset_PB","/Reset_Last"], ["Reset_Pulse"]),
 ("4 Remember Reset for the next scan", ["Reset_PB"], ["Reset_Last"]),
 ("5 Reset after a fault also forgets tracked boxes", ["Reset_Pulse","EStop_OK",("or",["Fault_EStop"],["Fault_Jam"])], ["Clear_Line"]),
 ("6 Reset clears the fault latches, only if the emergency stop is released", ["Reset_Pulse","EStop_OK"], ["R Fault_EStop","R Fault_Jam"]),
 ("7 Emergency stop latches a fault", ["/EStop_OK"], ["S Fault_EStop"]),
 ("8 Start / Stop seal-in: Reset is not in this rung, so it can never start the line",
   [("or",["Start_Pulse"],["Run"]),"Stop_OK","EStop_OK","/Fault_EStop","/Fault_Jam"], ["Run"]),
 ("9 A tall box blocks the high beam", ["PE_Entry","PE_Tall"], ["S Tall_Seen"]),
 ("10 One-shot when a box has left the entry", ["/PE_Entry","Entry_Last"], ["Box_Pulse"]),
 ("11 Remember the entry beam", ["PE_Entry"], ["Entry_Last"]),
 ("12 It was a tall box", ["Box_Pulse","Tall_Seen"], ["Tall_Pulse"]),
 ("13 It was a short box", ["Box_Pulse","/Tall_Seen"], ["Short_Pulse"]),
 ("14 Ready for the next box", ["Box_Pulse"], ["R Tall_Seen"]),
 ("15 One-shot when a box reaches the pusher", ["PE_Pusher","/Pusher_Last"], ["Arrive_Pulse"]),
 ("16 Remember the pusher beam", ["PE_Pusher"], ["Pusher_Last"]),
 ("17 Tall box at the pusher: start a push", ["Arrive_Pulse","Box3","Tall3","EStop_OK","/Fault_EStop","/Fault_Jam"], ["S Pushing"]),
 ("18 That box is dealt with: empty slot 3", ["Arrive_Pulse"], ["R Box3","R Tall3"]),
 ("19 Time the push: 1 second", ["Pushing", ton("Push_Timer","T#1s","Push_ET")], ["Push_Done"]),
 ("20 End the push when timed out, or at once on a fault", [("or",["Push_Done"],["/EStop_OK"],["Fault_EStop"],["Fault_Jam"])], ["R Pushing"]),
 ("21 Jam: next box takes over 5 s to reach the pusher", ["Run","Box3","/Arrive_Pulse", ton("Travel_Timer","T#5s","Travel_ET")], ["Jam_Travel"]),
 ("22 Jam: box stuck at the entry over 5 s", ["Run","PE_Entry", ton("Entry_Timer","T#5s","Entry_ET")], ["Jam_Entry"]),
 ("23 Jam: box stuck at the pusher over 5 s", ["Run","PE_Pusher", ton("Pusher_Timer","T#5s","PusherBeam_ET")], ["Jam_Pusher"]),
 ("24 Any jam latches the alarm", [("or",["Jam_Travel"],["Jam_Entry"],["Jam_Pusher"])], ["S Fault_Jam"]),
 ("25 Slot 2 to slot 3 when slot 3 is empty", ["Box2","/Box3"], ["Move23"]),
 ("26 Carry the tall mark to slot 3", ["Move23","Tall2"], ["S Tall3"]),
 ("27 Finish the move to slot 3", ["Move23"], ["S Box3","R Box2","R Tall2"]),
 ("28 Slot 1 to slot 2 when slot 2 is empty", ["Box1","/Box2"], ["Move12"]),
 ("29 Carry the tall mark to slot 2", ["Move12","Tall1"], ["S Tall2"]),
 ("30 Finish the move to slot 2", ["Move12"], ["S Box2","R Box1","R Tall1"]),
 ("31 Store a new box in slot 1", ["Box_Pulse"], ["S Box1"]),
 ("32 Mark it if it is tall", ["Tall_Pulse"], ["S Tall1"]),
 ("33 Forget every tracked box", ["Clear_Line"], ["R Box1","R Tall1","R Box2","R Tall2","R Box3","R Tall3","R Tall_Seen"]),
 ("34 Count tall boxes", ["Tall_Pulse", ctu("Tall_Counter","Count_Tall")], ["Tall_Full"]),
 ("35 Count short boxes", ["Short_Pulse", ctu("Short_Counter","Count_Short")], ["Short_Full"]),
 ("36 Count all boxes", ["Box_Pulse", ctu("Total_Counter","Count_Total")], ["Total_Full"]),
 ("37 Motor", ["Run","EStop_OK"], ["Motor"]),
 ("38 Pusher", ["Pushing","EStop_OK"], ["Pusher"]),
 ("39 Green lamp: running", ["Run"], ["Lamp_Green"]),
 ("40 Red lamp: emergency stop or jam", [("or",["Fault_EStop"],["Fault_Jam"])], ["Lamp_Red"]),
]

def h(i, pos, typ, x, y, rx, ry, style):
    d = {"glbPosition":{"x":x+rx,"y":y+ry},"relPosition":{"x":rx,"y":ry},"id":i,"position":pos,"type":typ,"isConnectable":False}
    if style: d["style"] = style
    return d
def tdef(t): return {"definition":"derived" if t in("TON","CTU") else "base-type","value":t}
IDS = {v[0]: uid() for v in VARS}
def var(n):
    if n not in T: return {"name": n}
    a = next(v for v in VARS if v[0]==n)
    return {"id":IDS[n],"name":n,"type":tdef(a[1]),"class":"local","location":a[2],"documentation":a[4],"debug":False}
def node(i, typ, x, y, w, hh, ins, outs, data, drag=True):
    d = {"handles":ins+outs,"inputHandles":ins,"outputHandles":outs}
    if ins: d["inputConnector"] = ins[0]
    if outs: d["outputConnector"] = outs[0]
    d.update({"numericId":num(),"executionOrder":0,"draggable":drag,"selectable":drag,"deletable":drag}); d.update(data)
    return {"id":i,"type":typ,"position":{"x":x,"y":y},"width":w,"height":hh,"measured":{"width":w,"height":hh},
            "draggable":drag,"selectable":drag,"selected":False,"data":d}
BL = {"TON":([("IN","BOOL"),("PT","TIME")],[("Q","BOOL"),("ET","TIME")],
       "The on-delay timer can be used to delay setting an output true, for fixed period after an input becomes true."),
      "CTU":([("CU","BOOL"),("R","BOOL"),("PV","INT")],[("Q","BOOL"),("CV","INT")],
       "The up-counter can be used to signal when a count has reached a maximum value.")}

class Rung:
    def __init__(s, comment): s.c=comment; s.n=[]; s.e=[]; s.id="rung_main_"+uid(); s.bottom=0
    def edge(s,a,ah,b,bh): s.e.append({"id":f"e_{a}_{b}__{ah}_{bh}","source":a,"target":b,"sourceHandle":ah,"targetHandle":bh})
    def simple(s, kind, tok, x, row):
        y=38+92*row; w=24
        if kind=="contact": variant,name=("negated",tok[1:]) if tok[0]=="/" else ("default",tok)
        else:
            w=28; variant,name={"S":"set","R":"reset"}.get(tok.split()[0],"default"),tok.split()[-1]
        assert T[name]=="BOOL", name
        i=f"{kind.upper()}_{uid()}"
        s.n.append(node(i,kind,x,y,w,24,[h("input","left","target",x,y,0,12,{"left":-3})],[h("output","right","source",x,y,w,12,{"right":-3})],
                        {"variant":variant,"variable":var(name)})); s.bottom=max(s.bottom,row); return i,x+(69 if kind=="contact" else 73)
    def par(s, typ, i, ref, x, row):
        y=49+92*row
        hid=lambda k:{"visibility":"hidden",k:3}
        if typ=="open":
            ins=[h("input","left","target",x,y,0,1,hid("left")),h("input-top","top","target",x,y,2,0,{"top":1})]
            outs=[h("output-right","right","source",x,y,4,1,hid("right")),h("output-down","bottom","source",x,y,2,2,{"bottom":1})]; r={"parallelCloseReference":ref}
        else:
            ins=[h("input","left","target",x,y,0,1,hid("left")),h("input-down","bottom","target",x,y,2,2,{"bottom":1})]
            outs=[h("output-right","right","source",x,y,4,1,hid("right")),h("output-top","top","source",x,y,2,0,{"top":1})]; r={"parallelOpenReference":ref}
        s.n.append(node(i,"parallel",x,y,4,2,ins,outs,{"parallelInputConnector":ins[1],"parallelOutputConnector":outs[1],**r,"type":typ,"variable":{"name":""}},False))
    def parallel(s, branches, kind, prev, x):
        """x = position of the open bar. Returns (node, handle), x of next bar"""
        n=len(branches); O=[f"PARALLEL_OPEN_{uid()}" for _ in range(n-1)]; C=[f"PARALLEL_CLOSE_{uid()}" for _ in range(n-1)]
        ends=[]; mx=0; s.edge(*prev,O[0],"input")
        for r,b in enumerate(branches):
            if r<n-1: s.par("open",O[r],C[r],x,r); p=(O[r],"output-right")
            else: p=(O[-1],"output-down")
            if 0<r<n-1: s.edge(O[r-1],"output-down",O[r],"input-top")
            cx=x+49
            for tok in b:
                i,nx=s.simple(kind,tok,cx,r); s.edge(*p,i,"input"); p=(i,"output"); mx=max(mx,nx); cx=nx+45
            ends.append(p)
        for r in range(n-2,-1,-1): s.par("close",C[r],O[r],mx,r)
        for r in range(n-1): s.edge(*ends[r],C[r],"input")
        s.edge(*ends[-1],C[-1],"input-down")
        for r in range(n-2,0,-1): s.edge(C[r],"output-top",C[r-1],"input-down")
        return (C[0],"output-right"),mx
    def block(s, spec, prev, x):
        _,typ,inst,pins,pouts=spec; I,O,doc=BL[typ]; H=20+40*max(len(I),len(O)); y=14; bx=x+(120 if pins else 0); w=66
        i=f"BLOCK_{uid()}"
        ins=[h(n,"left","target",bx,y,0,36+40*k,{"top":36+40*k,"left":0}) for k,(n,_) in enumerate(I)]
        outs=[h(n,"right","source",bx,y,w,36+40*k,{"top":36+40*k,"right":0}) for k,(n,_) in enumerate(O)]
        vs=[{"name":n,"class":"input","type":tdef(t)} for n,t in I]+[{"name":n,"class":"output","type":tdef(t)} for n,t in O]
        conn=[{"handleId":k,"type":"input","variable":var(v)} for k,v in pins.items()]+[{"handleId":k,"type":"output","variable":var(v)} for k,v in pouts.items()]
        s.n.append(node(i,"block",bx,y,w,H,ins,outs,{"variant":{"name":typ,"type":"function-block","variables":vs,"documentation":doc,"extensible":False},
             "variable":var(inst),"executionControl":False,"lockExecutionControl":False,"connectedVariables":conn}))
        s.edge(*prev,i,I[0][0]); s.bottom=max(s.bottom,(H-60)/92)
        for side,d,L in(("input",pins,I),("output",pouts,O)):
            for k,v in d.items():
                idx=[n for n,_ in L].index(k); vx=bx-110 if side=="input" else bx+w+30; vy=y+36+40*idx-16; vi=f"VARIABLE_{uid()}"
                hd=[h("output","right","source",vx,vy,80,16,None)] if side=="input" else [h("input","left","target",vx,vy,0,16,None)]
                nn=node(vi,"variable",vx,vy,80,32,[] if side=="input" else hd,hd if side=="input" else [],{"variable":var(v),"variant":side,
                    "block":{"id":i,"handleId":k,"variableType":{"name":k,"class":side,"type":tdef(dict(L)[k])}},"draggable":False,"deletable":False},True)
                nn["draggable"]=False; nn["deletable"]=False; s.n.append(nn)
                s.edge(vi,"output",i,k) if side=="input" else s.edge(i,k,vi,"input")
        return (i,O[0][0]),bx+w+110
    def build(s, cond, coils):
        L=f"left-rail-{s.id}"; R=f"right-rail-{s.id}"
        o=[h("left-rail","right","source",0,30,3,20,{"top":20,"right":-3})]
        s.n.append(node(L,"powerRail",0,30,3,40,[],o,{"variant":"left","variable":{"name":""}},False)); p=(L,"left-rail"); x=23
        for c in cond:
            if isinstance(c,str): i,x=s.simple("contact",c,x+45,0); s.edge(*p,i,"input"); p=(i,"output")
            elif c[0]=="or": p,x=s.parallel(c[1:],"contact",p,x); x+=4
            else: p,x=s.block(c,p,x+45)
        if len(coils)==1: i,x=s.simple("coil",coils[0],x+45,0); s.edge(*p,i,"input"); p=(i,"output")
        else: p,x=s.parallel([[c] for c in coils],"coil",p,x)
        x+=61; ins=[h("right-rail","left","target",x,30,0,20,{"top":20,"left":-3})]
        s.n.append(node(R,"powerRail",x,30,3,40,ins,[],{"variant":"right","variable":{"name":""}},False)); s.edge(*p,R,"right-rail")
        return {"id":s.id,"comment":s.c,"defaultBounds":[300,100],"reactFlowViewport":[x+3,int(82+92*s.bottom)],"selectedNodes":[],"nodes":s.n,"edges":s.e}

def main():
    rungs=[Rung(c).build(a,b) for c,a,b in RUNGS]
    decl="\n".join(f"    {n} {'AT '+a+' ' if a else ''}: {t}{' := '+i if i else ''};" for n,t,a,i,_ in VARS)
    PROJ.joinpath("pous/programs/main.ld").write_text("PROGRAM main\n  VAR\n"+decl+"\n  END_VAR\n\n"+json.dumps({"name":"main","rungs":rungs},indent=2)+"\nEND_PROGRAM",encoding="utf8",newline="\n")
    proj={"meta":{"name":"BoxSortingLine","type":"plc-project"},"data":{"dataTypes":[],"globalVariableLists":[],"pous":[],"configuration":{"resource":{
        "tasks":[{"name":"task0","triggering":"Cyclic","interval":"T#20ms","priority":1}],"instances":[{"name":"instance0","task":"task0","program":"main"}],"globalVariables":[]}},"libraries":[]}}
    proj["data"]["debugVariables"]={"pous":{"main":[v[0] for v in VARS if v[2]]+["Count_Tall","Count_Short","Count_Total"]}}  # shown in the debugger
    PROJ.joinpath("project.json").write_text(json.dumps(proj,indent=2),encoding="utf8")
    PROJ.joinpath("devices/configuration.json").write_text(json.dumps({"deviceBoard":"OpenPLC Simulator","communicationPort":"","runtimeIpAddress":"","selectedPlatformOptions":{}},indent=2))
    PROJ.joinpath("devices/pin-mapping.json").write_text("{}")
    print(len(rungs),"rungs written")
if __name__=="__main__": main()
