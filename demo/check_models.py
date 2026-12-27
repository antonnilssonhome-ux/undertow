"""Run seven BlastEm hardware profiles in all three regions on the original cartridge.

A separate local TMSS file is needed by the later profiles. It is not packed
with the demo. This test never changes the cartridge's JUE header or its code.
Run verify.py --matrix --blastem beforehand for two reference CRC streams.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import argparse
import hashlib
import json
import struct
import subprocess
import sys
import zlib

import numpy as np

from capture import bind_audio
from check_dma import require
from check_show import picture, visible_gamut
from host import ROOT, library, open_core, pad_button

MODELS=("md1va0","md1va3","md1va6","md2va1","md2va2","md3va1","md3va2")
REGIONS=("U","E","J")


def run(folder, system, model, region):
    pal=region=="E"
    buttons=3 if (MODELS.index(model)+REGIONS.index(region))%2==0 else 6
    name=f"{model}_{region}"
    options={"blastem_model":model,"blastem_force_region":"on","blastem_region":region,
             "blastem_ram_init":"random","blastem_io_1":f"gamepad{buttons}.1"}
    profile="blastpal" if pal else "blastem"
    source=folder/"checks/matrix"/f"show_{profile}.json"
    reference=json.loads(source.read_text())
    sha=hashlib.sha256((folder/"Undertow.md").read_bytes()).hexdigest()
    require(reference["sha256"]==sha and reference["core"]=="blastem" and reference["pal"]==pal
            and reference["passes"]==3 and not reference["comparisons_with_different_crc"],
            "The matrix record must match this cartridge")
    e=open_core(folder,"blastem",pal,model=options,system=system)
    seen=set()
    crcs=hashlib.sha256()
    strip=0
    full=0
    peak=0
    clipped=0
    samples=0
    pcm=bind_audio(e)
    try:
        boot=e.boot_fields
        require((boot>100)==(model not in MODELS[:2]),("Boot length",model,boot))
        for _ in range(60):
            pcm.clear()
            e.step()
            boot+=1
            if e.get("presents"):
                break
        require(e.get("presents")==1, "Missing first frame")
        first=e.frame()
        for field in range(10240 if pal else 12288):
            if field:
                pcm.clear()
                e.step()
            tick=field*6//5 if pal else field
            next_tick=((field+1)*6//5 if pal else field+1)%12288
            require(e.get("on_screen") and e.frame()==first+field and e.get("song")==next_tick,
                    (name,field,"Score or presentation"))
            require(not (e.get("missed") or e.get("errors") or e.get("fault")),(name,field,"Fault"))
            scene=e.get("scene")
            seen.add(scene)
            rgb=picture(e)
            crcs.update(struct.pack(">I",zlib.crc32(rgb)))
            if scene==11 and tick-8448<738:
                require(np.array_equal(rgb[:,12],rgb[:,307]),(name,field,"Unequal rails"))
                strip+=224
                if 61<=tick-8448<=618:
                    visible_gamut(rgb,e.fmt,tick-8448)
                    full+=1
            if pcm:
                # The two FM DAC models need not produce identical samples.
                levels=np.abs(np.frombuffer(pcm,"<i2").astype(np.int32))
                peak=max(peak,int(levels.max()))
                clipped+=int(np.count_nonzero(levels>=32767))
                samples+=len(levels)//2
        require(seen==set(range(16)) and full==(465 if pal else 558),"Incomplete show")
        require(abs(samples/e.rate-(field+1)/e.fps)<.05 and peak>2000,"Missing stereo output")
        digest=crcs.hexdigest()
        # Check the three-button interface on the first beat of the next loop.
        for keys,expected in [((),0),(("B",),32),(("B","Up"),33),(("B","Down"),34),
                              ((),0),(("Up","Start"),129),((),0),(("Down","Start"),130)]:
            e.hold([pad_button("blastem",key) for key in keys])
            e.step()
            require(e.get("buttons")==expected,(name,keys,e.get("buttons")))
            if "Start" in keys:
                require(e.get("riff_on")==int("Up" in keys),"Loop switch")
            if "B" in keys:
                require(e.get("lead_input")==expected,"Lead")
        result=dict(model=model,region=region,controller_buttons=buttons,fields_to_first_picture=boot,
                    fields=field+1,matched=digest==reference["picture_crc_sha256"],
                    picture_crc_sha256=digest,rail_rows=strip,full_gamut_fields=full,
                    pcm_peak=peak,pcm_samples_per_channel=samples,pcm_at_limit=clipped,missed=0,errors=0)
        return result
    finally:
        e.quit()
        e.session.cleanup()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",nargs="?",type=Path,default=ROOT/"out/undertow")
    p.add_argument("--system",type=Path,default=ROOT/"toolchain/blastem",help="folder containing tmss.md")
    p.add_argument("--jobs",type=int,default=2,choices=range(1,7))
    p.add_argument("--one",nargs=2,metavar=("MODEL","REGION"))
    args=p.parse_args()
    folder=args.folder.resolve()
    system=args.system.resolve()
    require((system/"tmss.md").is_file() or (system/"bios_MD.bin").is_file(),"Select a system folder with boot firmware")
    dest=folder/"checks/models"
    dest.mkdir(parents=True,exist_ok=True)
    if args.one:
        model,region=args.one
        require(model in MODELS and region in REGIONS,"Check profile name")
        result=run(folder,system,model,region)
        (dest/f"{model}_{region}.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
        print(result)
        return
    identity=hashlib.sha256((folder/"Undertow.md").read_bytes()).hexdigest()
    firmware={name:hashlib.sha256((system/name).read_bytes()).hexdigest()
              for name in ("tmss.md","bios_MD.bin") if (system/name).is_file()}
    manifest=dict(sha256=identity,core_sha256=hashlib.sha256(library("blastem").read_bytes()).hexdigest(),
                  boot_files_sha256=firmware,randomized_ram=True,passed=False)
    report=dest/"results.json"
    report.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")

    def launch(model,region):
        name=f"{model}_{region}"
        cmd=[sys.executable,"-B",__file__,str(folder),"--system",str(system),"--one",model,region]
        with (dest/(name+".txt")).open("wb") as stream:
            subprocess.run(cmd,stdout=stream,stderr=subprocess.STDOUT,check=True)
        return json.loads((dest/(name+".json")).read_text())

    records={}
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        tasks={pool.submit(launch,m,r):f"{m}_{r}" for m in MODELS for r in REGIONS}
        for task in as_completed(tasks):
            name=tasks[task]
            try:
                r=task.result()
                records[name]=r
                print(name,r["fields_to_first_picture"],"fields to first frame, picture match",r["matched"],
                      "PCM peak",r["pcm_peak"],"limit",r["pcm_at_limit"],flush=True)
            except subprocess.CalledProcessError:
                print("Check",dest/(name+".txt"),flush=True)
    require(hashlib.sha256((folder/"Undertow.md").read_bytes()).hexdigest()==identity,"Cartridge changed")
    manifest["profiles"]=dict(sorted(records.items()))
    manifest["passed"]=len(records)==21 and all(r["matched"] for r in records.values())
    report.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    require(manifest["passed"],"Inspect profile differences")
    print(sum(r["fields"] for r in records.values()),"fields matched across 21 profiles")


if __name__=="__main__":
    main()
