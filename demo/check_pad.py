"""Exercise physical three-button inputs on the compiled cartridge."""
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path

from capture import open_core, pad_button

MASK={"Left":4,"Right":8,"C":16,"B":32,"A":64,"Start":128,"Up":1,"Down":2}


def test(folder,core,pal,cuts=False,resets=False):
    program=json.loads((folder/"program.json").read_text())
    times=[p[0]*96 for p in program]
    count=len(times)
    e=open_core(folder,core,pal)
    events=Counter()
    latencies=[]
    fields=0

    def check(ok,msg):
        if not ok:
            state={k:e.get(k) for k in ("song","shown","scene","entry_time","buttons",
                       "on_screen","presents","missed","fault","errors")}
            raise ValueError(f"{msg} at field {fields} {state}")

    def step(key=None):
        nonlocal fields
        e.hold([pad_button(core,key)] if key else [])
        e.step()
        fields+=1
        check(not (e.get("fault") or e.get("errors") or e.get("missed")), "Timing or CPU error")

    def ready():
        for _ in range(90):
            if e.get("on_screen") and e.get("presents"):
                return e.get("scene")
            step()
        check(False,"No first picture")

    def correct(n):
        check(e.get("on_screen") and e.get("scene")==n and e.get("entry_time")==times[n],
              f"Expected {program[n][1]} at tick {times[n]}")

    def press(key,n,hold=1):
        previous=e.get("presents")
        arrived=None
        received=False
        for age in range(1,48):
            step(key if age<=hold else None)
            received|=bool(e.get("buttons")&MASK[key])
            if not arrived and e.get("presents")!=previous and e.get("on_screen") and \
                    e.get("entry_time")==times[n] and e.get("shown")==0:
                arrived=age
                latencies.append(age)
            if arrived:
                correct(n)
                if age>=max(hold,arrived)+8:
                    break
        check(received, f"No physical {key} edge")
        check(arrived, f"{key} did not reach {program[n][1]}")
        events[key]+=1

    try:
        index=ready()
        # At several positions press on one refresh, then release. Keep
        # every fourth press down across the load to check edge detection.
        for key,direction in (("Left",-1),("Right",1),("A",-1),("C",1)):
            for i in range(count):
                index=(index+direction)%count
                press(key,index,1 if i%4 else 23)
                if direction>0:
                    press("Start",index,1 if i%3 else 24)
        for key in ("B","Up","Down"):
            seen=False
            for i in range(24):
                step(key if i<9 else None)
                seen|=bool(e.get("buttons")&MASK[key])
                correct(index)
            check(seen,f"Missing {key} input")
        if count>2:
            # One tap in the old scene, one during the transfer. Releasing
            # between the two must let the second press reach the new scene.
            for key in ("Right",None,"Right"):
                step(key)
            for i in range(40):
                step()
            index=(index+2)%count
            correct(index)
            events["double"]+=1
        while index:
            index=(index+1)%count
            press("Right",index)
        if cuts:
            # Interrupt each active chapter while final asset loads may
            # already be running. Re-enter through the independent loader.
            for n,(_,name,length,lead) in enumerate(program):
                correct(n)
                end=length*96-max(lead+9,13)
                for _ in range(length*96+1):
                    if e.get("shown")>=end:
                        break
                    step()
                correct(n)
                press("Start",n)
                press("Right",(n+1)%count)
        if resets:
            for n in range(count):
                correct(n)
                e.hold([])
                e.core.retro_reset()
                for _ in range(50):
                    step()
                correct(0)
                check(e.get("shown")<56,"Reset did not return to first shot")
                events["reset"]+=1
                if n+1<count:
                    for m in range(1,n+2):
                        press("Right",m)
        print(core, "PAL" if pal else "NTSC", fields, "fields", dict(events),
              "response",min(latencies),"to",max(latencies),"fields")
        return dict(core=core,pal=pal,fields=fields,cuts=cuts,events=dict(events),
                    min_response=min(latencies),max_response=max(latencies),
                    sha256=hashlib.sha256((folder/"Undertow.md").read_bytes()).hexdigest())
    finally:
        e.quit()
        e.session.cleanup()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--core",default="genesis_plus_gx")
    parser.add_argument("--pal",action="store_true")
    parser.add_argument("--cuts",action="store_true",help="also interrupt every chapter near its end")
    parser.add_argument("--reset",action="store_true",help="also soft-reset from each chapter")
    parser.add_argument("--json",type=Path)
    args=parser.parse_args()
    report=test(args.folder.resolve(),args.core,args.pal,args.cuts,args.reset)
    if args.json:
        args.json.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
