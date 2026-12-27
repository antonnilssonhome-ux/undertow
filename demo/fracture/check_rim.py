"""Compare live performances on both sides of the vertical scroll change.

Use the complete cartridge. A three-button pad on Model 1 and a six-button
pad on Model 3 steer the same 16 bars after a manual jump to Optics.
The digest covers every pixel of each picture including both edges.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from check_dma import require
from check_show import picture
from check_solo import buttons
from host import ROOT, open_core, pad_button, library

PROFILES={"md1va3":3,"md3va2":6}
RUNS=("idle","high","low","hold","sweep","loop")


def trace(folder,system,model,pal):
    config={"blastem_model":model,"blastem_force_region":"on","blastem_region":"E" if pal else "U",
            "blastem_ram_init":"random","blastem_io_1":f"gamepad{PROFILES[model]}.1"}
    e=open_core(folder,"blastem",pal,model=config,system=system)
    keys={mask:[pad_button("blastem",k) for k,v in (("Up",1),("Down",2),("B",32),("Start",128)) if mask&v]
          for mask in (0,1,2,32,33,34,129,130)}
    bar=80 if pal else 96
    def advance(pad):
        e.hold(pad)
        e.step()
        require(not (e.get("missed") or e.get("fault") or e.get("errors")), ("Timing",model,e.frame()))
    def seek(button,index):
        start=e.get("presents")
        for age in range(60):
            advance([pad_button("blastem",button)] if not age else [])
            if (e.get("on_screen") and e.get("presents")!=start and e.get("scene")==index
                    and not e.get("shown")):
                return
        raise RuntimeError(f"Missed jump to chapter {index} on {model}")
    records={}
    try:
        for i in range(80):
            advance([])
            if e.get("presents"):
                break
        require(e.get("on_screen") and e.get("scene")==0,"Use the full cartridge")
        for chapter in range(1,7):
            seek("C",chapter)
        for mode in RUNS:
            if e.get("scene")==8:
                seek("A",7)
                seek("A",6)
            for _ in range(40):
                advance([])
            seek("Start",6)
            video=hashlib.sha256()
            shutter=hashlib.sha256()
            previous=None
            lit=0
            for i in range(bar*16):
                if i:
                    advance(keys[buttons(mode,i,bar)])
                require(e.get("on_screen") and e.get("scene")==6+(i>=12*bar),
                        ("Timing",mode,i,e.get("scene")))
                require(e.get("song")==4608+(i+1)*96//bar,("Score",mode,i,e.get("song")))
                lit+=int(bool(e.get("lead_input")&32))
                frame=picture(e)
                crc=zlib.crc32(frame)
                require(crc!=previous,(mode,i,"Repeated frame"))
                previous=crc
                video.update(frame)
                if i>=12*bar:
                    shutter.update(frame)
            require((mode=="idle")== (lit==0),mode)
            records[mode]=dict(fields=bar*16,lead_fields=lit,pixels_sha256=video.hexdigest(),
                               shutter_sha256=shutter.hexdigest())
            advance([])
            require(e.get("scene")==8 and e.get("on_screen"),"Lost handoff into Siren")
    finally:
        e.quit()
        e.session.cleanup()
    require(len({item["shutter_sha256"] for item in records.values()})==len(RUNS),
            "Each performance should render a distinct shutter")
    return records


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=ROOT/"out/undertow")
    parser.add_argument("--system",type=Path,default=ROOT/"toolchain/blastem")
    parser.add_argument("--one",choices=PROFILES)
    parser.add_argument("--pal",action="store_true")
    args=parser.parse_args()
    folder=args.folder.resolve()
    out=folder/"checks/rim"
    out.mkdir(exist_ok=True,parents=True)
    tag="pal" if args.pal else "ntsc"
    sha=hashlib.sha256((folder/"Undertow.md").read_bytes()).hexdigest()
    if args.one:
        data=trace(folder,args.system.resolve(),args.one,args.pal)
        (out/(args.one+tag+".json")).write_text(json.dumps(data,indent=2)+"\n")
        return
    results=[]
    for model in PROFILES:
        cmd=[sys.executable,"-B",__file__,str(folder),"--system",str(args.system.resolve()),"--one",model]
        if args.pal:
            cmd+=["--pal"]
        subprocess.run(cmd,check=True)
        results.append(json.loads((out/(model+tag+".json")).read_text()))
    require(results[0]==results[1],"Different frames across models")
    count=sum(v["fields"] for v in results[0].values())
    require(hashlib.sha256((folder/"Undertow.md").read_bytes()).hexdigest()==sha,"Cartridge changed")
    result=dict(sha256=sha,core_sha256=hashlib.sha256(library("blastem").read_bytes()).hexdigest(),
                models=PROFILES,pal=args.pal,matched_fields=count,per_mode=results[0])
    (out/(tag+".json")).write_text(json.dumps(result,indent=2)+"\n")
    print(tag,count,"full frames matched between Model 1 and Model 3 across six performances")


if __name__=="__main__":
    main()
