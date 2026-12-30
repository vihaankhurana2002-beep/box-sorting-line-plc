"""Draws the ladder pictures from the .ld file, the flow diagram, and the I/O + test workbook."""
import json, sys
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch, Polygon, Arc
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
sys.path.insert(0,str(Path(__file__).parent))
from build_ladder import VARS
import run_tests, openplc_web_results
ROOT=Path(__file__).resolve().parent.parent
t=(ROOT/"OpenPLC_project/BoxSortingLine/pous/programs/main.ld").read_text(encoding="utf8")
rungs=json.JSONDecoder().raw_decode(t[t.index("{\n"):])[0]["rungs"]
INK="#1b2733"; BLUE="#1f5fa8"

def draw(ax,r,y0):
    N={n["id"]:n for n in r["nodes"]}
    def pt(i,hd): 
        n=N[i]; q=next(q for q in n["data"]["handles"] if q["id"]==hd); return n["position"]["x"]+q["relPosition"]["x"], y0+n["position"]["y"]+q["relPosition"]["y"]
    for e in r["edges"]:
        (a,b),(c,d)=pt(e["source"],e["sourceHandle"]),pt(e["target"],e["targetHandle"])
        if e["sourceHandle"] in("output-down",) : xs,ys=[a,a,c],[b,d,d]
        elif e["targetHandle"]=="input-down": xs,ys=[a,c,c],[b,b,d]
        else: xs,ys=[a,c],[b,d]
        ax.plot(xs,ys,color=INK,lw=1.1,solid_capstyle="round")
    for n in r["nodes"]:
        x,y=n["position"]["x"],y0+n["position"]["y"]; d=n["data"]; ty=n["type"]; nm=d["variable"]["name"] if "variable" in d else ""
        if ty=="contact":
            ax.plot([x,x+8],[y+12]*2,color=INK,lw=1.1); ax.plot([x+16,x+24],[y+12]*2,color=INK,lw=1.1)
            for q in(8,16): ax.plot([x+q]*2,[y+2,y+22],color=INK,lw=1.6)
            if d["variant"]=="negated": ax.plot([x+5,x+19],[y+23,y+1],color=INK,lw=1.2)
            ax.text(x+12,y-4,nm,ha="center",va="bottom",fontsize=6.6,color=BLUE)
        elif ty=="coil":
            ax.add_patch(plt.Circle((x+14,y+12),12,fc="white",ec=INK,lw=1.4,zorder=3)); ax.text(x+14,y+12,{"set":"S","reset":"R"}.get(d["variant"],""),ha="center",va="center",fontsize=7,zorder=4)
            ax.text(x+14,y-4,nm,ha="center",va="bottom",fontsize=6.6,color=BLUE)
        elif ty=="block":
            ax.add_patch(plt.Rectangle((x,y),n["width"],n["height"],fc="white",ec=INK,lw=1.4,zorder=3)); ax.text(x+33,y+11,d["variant"]["name"],ha="center",va="center",fontsize=7,weight="bold",zorder=4); ax.text(x+33,y-4,nm,ha="center",va="bottom",fontsize=6.6,color=BLUE)
            for q in d["handles"]:
                L=q["position"]=="left"; ax.text(x+(4 if L else 62),y+q["relPosition"]["y"],q["id"],ha="left" if L else "right",va="center",fontsize=6,zorder=4)
        elif ty=="variable":
            i=d["variant"]=="input"; ax.text(x+(76 if i else 4),y+16,nm,ha="right" if i else "left",va="center",fontsize=6.6,color=BLUE,bbox=dict(fc="white",ec="none",pad=.6),zorder=4)
        elif ty=="powerRail": ax.plot([x+1.5]*2,[y,y+40],color=INK,lw=3)
def ladder():
    pages=[];cur=[];H=0
    for r in rungs:
        h=r["reactFlowViewport"][1]+34
        if H+h>1210 and cur: pages.append(cur);cur=[];H=0
        cur.append((r,H));H+=h
    pages.append(cur); out=ROOT/"Ladder_pictures"; out.mkdir(exist_ok=True)
    [f.unlink() for f in out.glob("ladder_page_*.png")]
    with PdfPages(ROOT/"Ladder_diagram.pdf") as pdf:
        for k,pg in enumerate(pages,1):
            f,ax=plt.subplots(figsize=(8.27,11.69)); ax.set_xlim(-20,930); ax.set_ylim(1270,-45); ax.axis("off"); ax.set_aspect("equal")
            ax.text(0,-28,"Box-sorting line: ladder program 'main'",fontsize=11,weight="bold",color=INK); ax.text(910,-28,f"Page {k} of {len(pages)}",fontsize=8,ha="right",color=INK)
            for r,y in pg: ax.text(0,y+8,r["comment"],fontsize=7.6,weight="bold",color=INK); draw(ax,r,y+18)
            f.savefig(out/f"ladder_page_{k}.png",dpi=170,bbox_inches="tight"); pdf.savefig(f,bbox_inches="tight"); plt.close(f)
    return len(pages)
def flow():
    f,ax=plt.subplots(figsize=(12,9.6)); ax.set_xlim(0,120); ax.set_ylim(96,0); ax.axis("off")
    def box(x,y,s,w=24,h=7,c="#eaf1f8"): ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle="round,pad=0,rounding_size=1.2",fc=c,ec=INK,lw=1.2)); ax.text(x,y,s,ha="center",va="center",fontsize=9,color=INK)
    def dia(x,y,s,w=26,h=11): ax.add_patch(Polygon([(x-w/2,y),(x,y-h/2),(x+w/2,y),(x,y+h/2)],fc="#fff6df",ec=INK,lw=1.2)); ax.text(x,y,s,ha="center",va="center",fontsize=8.6,color=INK)
    def arr(p,label=None,lp=None):
        ax.plot([q[0] for q in p[:-1]],[q[1] for q in p[:-1]],color=INK,lw=1.2); ax.annotate("",p[-1],p[-2],arrowprops=dict(arrowstyle="-|>",color=INK,lw=1.2,shrinkA=0,shrinkB=0))
        if label: ax.text(*lp,label,fontsize=8.6,color=BLUE,weight="bold",ha="center",va="center",bbox=dict(fc="white",ec="none",pad=1))
    for x,s in((20,"Running the line"),(60,"Sorting a box"),(100,"Faults (checked every scan)")): ax.text(x,3,s,ha="center",fontsize=12,weight="bold",color=INK)
    box(20,11,"Line stopped"); dia(20,25,"Start pressed,\nno fault?"); box(20,40,"Motor ON\nGreen lamp ON",c="#e3f3e6"); dia(20,55,"Stop pressed?"); box(20,71,"Motor OFF\nGreen lamp OFF")
    arr([(20,14.5),(20,19.5)]); arr([(20,30.5),(20,36.5)],"Yes",(23,33)); arr([(20,43.5),(20,49.5)]); arr([(20,60.5),(20,67.5)],"Yes",(23,64)); arr([(33,55),(36,55),(36,40),(32,40)],"No",(36,48)); arr([(7,25),(3.5,25),(3.5,11),(8,11)],"No",(3.5,18)); arr([(8,71),(1.2,71),(1.2,9),(8,9)])
    box(60,11,"Box leaves the entry beam"); dia(60,24,"Was the high\nbeam blocked?"); box(48,38,"Store SHORT\nCount short + total",20); box(73,38,"Store TALL\nCount tall + total",20); box(60,51,"Box reaches the pusher beam",28); dia(60,64,"Oldest stored\nbox tall?"); box(48,79,"Carries on",16); box(73,79,"Pusher ON for 1 s,\nthen OFF",20,c="#e3f3e6")
    arr([(60,14.5),(60,18.5)]); arr([(47,24),(45,24),(45,34.5)],"No",(45,29)); arr([(73,24),(76,24),(76,34.5)],"Yes",(76,29)); arr([(48,41.5),(48,44.5),(56,44.5),(56,47.5)]); arr([(73,41.5),(73,44.5),(64,44.5),(64,47.5)]); arr([(60,54.5),(60,58.5)]); arr([(47,64),(45,64),(45,75.5)],"No",(45,70)); arr([(73,64),(76,64),(76,75.5)],"Yes",(76,70))
    box(100,12,"Emergency stop pressed,\nOR a box takes over 5 s",30,8); box(100,27,"Motor OFF, pusher OFF\nRed lamp ON, fault latched",30,8,"#fbe4e1"); dia(100,43,"Reset pressed AND\nemergency stop released?",34,13); box(100,60,"Red lamp OFF\nForget tracked boxes",30,8); box(100,76,"Line stays stopped\nuntil Start is pressed",30,8,"#e3f3e6")
    arr([(100,16),(100,23)]); arr([(100,31),(100,36.5)]); arr([(100,49.5),(100,56)],"Yes",(103,53)); arr([(100,64),(100,72)]); arr([(117,43),(118.8,43),(118.8,27),(115,27)],"No",(118,35))
    ax.text(60,91,"Clear boxes off the belt before pressing Reset, because Reset after a fault forgets them.",ha="center",fontsize=9.5,color=INK,style="italic")
    f.savefig(ROOT/"Flow_diagram.png",dpi=170,bbox_inches="tight"); plt.close(f)
def book():
    X=run_tests.main(); W=openplc_web_results.tests(); WX=openplc_web_results.extra(); wb=Workbook(); th=Side(style="thin",color="B8C4CF"); B=Border(th,th,th,th)
    def sheet(ws,title,note,head,rows,widths):
        ws["A1"]=title; ws["A1"].font=Font(bold=True,size=14); ws["A2"]=note; ws["A2"].alignment=Alignment(wrap_text=True,vertical="top"); ws.merge_cells(start_row=2,start_column=1,end_row=2,end_column=len(head)); ws.row_dimensions[2].height=62
        for j,x in enumerate(head,1): c=ws.cell(4,j,x); c.font=Font(bold=True,color="FFFFFF"); c.fill=PatternFill("solid",fgColor="1F5FA8")
        for i,row in enumerate(rows,5):
            for j,x in enumerate(row,1): c=ws.cell(i,j,x); 
        for row in ws.iter_rows(min_row=4,max_row=4+len(rows),max_col=len(head)):
            for c in row: c.border=B; c.alignment=Alignment(wrap_text=True,vertical="top"); 
            for c in row:
                if c.value=="PASS": c.fill=PatternFill("solid",fgColor="D5EFDA")
                if c.value=="FAIL": c.fill=PatternFill("solid",fgColor="F6C9C4")
        for j,w in enumerate(widths): ws.column_dimensions["ABCDEFGH"[j]].width=w
        ws.freeze_panes="A5"; ws.page_setup.orientation="landscape"; ws.page_setup.fitToWidth=1; ws.page_setup.fitToHeight=0; ws.sheet_properties.pageSetUpPr.fitToPage=True
    io=[(v[0],"Input" if "I" in v[2] else "Output",v[2],"Digital (BOOL)",v[4]) for v in VARS if v[2]]
    ws=wb.active; ws.title="Inputs and outputs"
    sheet(ws,"Input / output table","Stop and the emergency stop are normally closed, so a broken wire stops the line. In the simulator, set Stop_OK and EStop_OK to TRUE before anything else. On a real machine the emergency stop must also cut power through a safety relay, not just through this program.",["Tag","Direction","Address","Type","Meaning"],io,[16,12,12,16,56])
    ws=wb.create_sheet("Tests")
    sheet(ws,"Test table","The OpenPLC columns are real results: the project ran in the simulator of OpenPLC's browser editor on 30 Dec 2026 with its real 1 s and 5 s timers, and a small script switched the inputs with Force True / Force False. Every signal change is in source/openplc_web_log.json. The logic check column is a separate script (source/run_tests.py) that runs the same rungs outside OpenPLC. No real PLC or conveyor was used.",["No.","Test","What to do","Expected","Result in the logic check","Pass / fail (logic check)","Result in OpenPLC","Pass / fail (OpenPLC)"],[r+(W[r[0]][1],W[r[0]][0]) for r in run_tests.R],[6,22,32,34,42,12,42,12])
    ws=wb.create_sheet("Extra checks"); sheet(ws,"Extra checks","Five cases beyond the 8 planned tests, run the same two ways. In OpenPLC the 20 boxes were sent 1.1 s apart; in the logic check, 0.9 s apart.",["No.","Check","Pass / fail (logic check)","Result in OpenPLC","Pass / fail (OpenPLC)"],[(i,n,"PASS" if o else "FAIL",w[1],w[0]) for i,((n,o),w) in enumerate(zip(X,WX),1)],[6,60,14,60,14])
    ws=wb.create_sheet("Internal tags"); sheet(ws,"Internal tags","Memory bits, counters and timers used inside the program.",["Tag","Type","Meaning"],[(v[0],v[1],v[4] or "Timer / counter block") for v in VARS if not v[2]],[18,10,60])
    wb.save(ROOT/"IO_table_and_tests.xlsx")
    # timing chart, tall-short-tall
    nm,log=run_tests.TR[5]; f,ax=plt.subplots(figsize=(10,4)); T=[a/1000 for a,_ in log]
    S=["Start_PB","PE_Entry","PE_Tall","PE_Pusher","Motor","Pusher"]
    for k,s in enumerate(S): b=(len(S)-1-k)*1.5; ax.fill_between(T,b,[b+int(w[s]) for _,w in log],step="pre",color="#1f5fa8" if s not in("Motor","Pusher") else "#2f8f4e",alpha=.8,lw=0); ax.axhline(b,color="#c5ced6",lw=.6,zorder=0)
    ax.set_yticks([(len(S)-1-k)*1.5+.4 for k in range(len(S))],S); ax.set_xlabel("Time (s)"); ax.set_title("Tall-short-tall test: only boxes 1 and 3 are pushed",loc="left",fontsize=11); [ax.spines[q].set_visible(False) for q in("top","right","left")]; ax.tick_params(axis="y",length=0)
    f.savefig(ROOT/"Timing_tall_short_tall.png",dpi=160,bbox_inches="tight"); plt.close(f)
print(ladder(),"ladder pages"); flow(); book()
