"""Run the complete cartridge at stock speed and check its display and clock.

Each test starts from power-on. Play through two wraps to catch stale RAM,
late joins and clock drift. The video CRC covers only the 320 by 224 picture.
PicoDrive returns the previous picture alongside the new RAM contents.
"""
from pathlib import Path
import argparse
import collections
import hashlib
import json
import struct
import zlib

import numpy as np

from capture import open_core
from check_dma import check_image, require

PERIOD = {"geometry":3, "medusa":2, "optics":3, "trench":2, "ascent":3}


def picture(e):
    data,w,h,stride=e.pic
    require((w,h)==(320,224), (w,h))
    width=4 if e.fmt==1 else 2
    line=np.frombuffer(data,"<u%d"%width).reshape(h,stride//width)[:,:w]
    return np.ascontiguousarray(line&0xffffff if width==4 else line)


def visible_gamut(image,fmt,t):
    """Compare the glass alone with the union of the three MD DAC cubes.

    Rank the channel steps in the core's own output encoding. This keeps
    the test independent of its gamma and RGB565 quantization. No left or
    right rail, CRAM access at x=12, or non-visible stride pixel can count.
    """
    inside=image[:,32:288]
    codes=(np.unique(inside) if fmt==1 else np.flatnonzero(np.bincount(inside.ravel())))
    require(len(codes)==1407,f"Only {len(codes)} values inside Current at t={t}")
    shifts={0:(10,5,0),1:(16,8,0),2:(11,5,0)}[fmt]
    masks={0:(31,31,31),1:(255,255,255),2:(31,63,31)}[fmt]
    channels=(codes[:,None]>>np.array(shifts))&np.array(masks)
    ranks=[]
    for channel in channels.T:
        steps,rank=np.unique(channel,return_inverse=True)
        require(len(steps)==15,f"Unexpected DAC steps at t={t}")
        ranks.append(rank)
    points=np.stack(ranks,axis=1)
    # All three channels must belong to the same light level.
    valid=((points<=7).all(axis=1)|((points&1)==0).all(axis=1)|(points>=7).all(axis=1))
    require(valid.all(),f"Unexpected voltage combination at t={t}")


def inspect(folder,core,pal,passes,all_colors):
    rom=(folder/"Undertow.md").read_bytes()
    syms={w[2]:int(w[0],16) for line in (folder/"symbol.txt").read_text().splitlines()
          if len(w:=line.split())==3}
    used=check_image(rom,syms)
    program=json.loads((folder/"program.json").read_text())
    require(len(program)==16 and sum(p[2] for p in program)==128 and not any(p[3] for p in program),
            "Use the full, continuous build with its normal starting chapter")
    require("score_bytes" in syms,"The production test needs the soundtrack")
    per_bar=80 if pal else 96
    rate=6 if pal else 5
    total=per_bar*128
    lag=int(core=="picodrive")
    records={name:dict(first=bar*96,fields=length*per_bar,updates=0,max_dma=0,
                       max_active_submit=0,irq_spills=0,max_colors=0)
             for bar,name,length,_ in program}
    peak=0
    peak_frames=[]
    schedule=[i for i,(_,name,_,_) in enumerate(program) for _ in range(records[name]["fields"])]
    missed_pixels=0
    rail_rows=0
    glass_fields=0
    different=collections.Counter()
    first_pass=[]
    previous=None
    last_present=0
    wraps=0
    e=open_core(folder,core,pal)
    try:
        for _ in range(90):
            e.step()
            if e.get("presents"):
                break
        require(e.get("presents")==1, "No opening field")
        origin=e.frame()
        for f in range(total*passes+1):
            if f:
                e.step()
            i=f%total
            index=schedule[i]
            name=program[index][1]
            rec=records[name]
            tick=i*rate//5
            note=(i+1)*rate//5%12288
            where=f"{name} field {f}"
            require(e.frame()==origin+f, f"Vertical timer jumped at {where}")
            require(not (e.get("missed") or e.get("fault") or e.get("errors")),f"Fault or missed deadline at {where}")
            # PicoDrive can return while the 68000 is still writing the
            # longest music packet. The sequencer has already advanced
            # its due tick upon accepting the field, before any bus wait.
            if lag and e.get("song")==tick:
                require(e.get("music_due")==tick+1, f"Unaccepted sound packet at {where}")
            else:
                require(e.get("song")==note, f"Lost a score tick at {where}")
            require(e.get("scene")==index and e.get("entry_time")==rec["first"] and e.get("on_screen"),
                    f"Discontinuous cut at {where}")
            local=tick-rec["first"]
            interval=PERIOD.get(name,1)
            age=local-e.get("shown")
            require(0<=age<interval+(pal and interval>1),f"Presentation age {age} at {where}")
            if not local:
                require(e.get("shown")==0 and e.get("primed_tick")==0,f"Missed downbeat at {where}")
            count=e.get("presents")
            require((count-last_present)&65535 in (0,1),f"Unexpected presentation at {where}")
            if count<last_present:
                wraps+=1
            if f<total:
                rec["updates"]+=int(count!=last_present)
                rec["max_dma"]=max(rec["max_dma"],e.get("last_bytes"))
                line=e.get("submit_line")
                if line<224:
                    rec["max_active_submit"]=max(rec["max_active_submit"],line)
                if not pal and e.get("end_line")<224:
                    rec["irq_spills"]+=1
            if e.get("last_bytes"):
                # The eight-bit PAL V counter visits 00..02, then CA..FF
                # during vertical blank in the 224-line mode.
                v=e.get("last_line")
                require((v>=202 or v<=2) if pal else v>=224,
                        f"Unexpected transfer end at {where}, V={v}")
            last_present=count
            if not lag<=f<total*passes+lag:
                continue
            image=picture(e)
            video=(f-lag)%total
            view=program[schedule[video]][1]
            t=video*rate//5-records[view]["first"]
            crc=zlib.crc32(image)
            require(crc!=previous, f"Unchanged picture at {view} tick {t}")
            require(int(image.max())!=int(image.min()),f"Uniform field at {view} tick {t}")
            previous=crc
            if f-lag<total:
                first_pass.append(crc)
                if view=="current" and 61<=t<=618 and core!="picodrive":
                    visible_gamut(image,e.fmt,t)
                    glass_fields+=1
                if all_colors or view=="current":
                    colors=(len(np.unique(image)) if image.dtype.itemsize==4 else
                            int(np.count_nonzero(np.bincount(image.ravel()))))
                    records[view]["max_colors"]=max(colors,records[view]["max_colors"])
                    if colors>peak:
                        peak=colors
                        peak_frames=[]
                    if colors==peak:
                        peak_frames.append(video)
            elif first_pass[video]!=crc:
                different[view]+=1
            if core=="blastem" and view=="current" and t<738:
                missed_pixels+=int(np.count_nonzero(image[:,12]!=image[:,307]))
                rail_rows+=224
        require(not missed_pixels,f"Current's two rails differ on {missed_pixels} lines")
        require(not different, f"Playback changed after a loop {dict(different)}")
        require(peak>=1407,f"Only {peak} output values in the richest image")
        if core!="picodrive":
            require(glass_fields==(465 if pal else 558),"Incomplete Current gamut test")
    finally:
        e.quit()
        e.session.cleanup()
    stamp=hashlib.sha256(struct.pack(">%dI"%len(first_pass),*first_pass)).hexdigest()
    result=dict(core=core,pal=pal,fps=e.fps,passes=passes,fields_per_pass=total,
                timer_crossings=(origin+total*passes)//65536-origin//65536,
                present_crossings=wraps,
                bytes_used=used,rom_size=len(rom),sha256=hashlib.sha256(rom).hexdigest(),
                picture_crc_sha256=stamp,peak=peak,peak_fields=peak_frames,
                comparisons_with_different_crc=dict(different),checked_rail_rows=rail_rows,
                full_gamut_fields_inside_glass=glass_fields,
                errors=0,missed=0,repeated=0,uniform=0,scenes=records)
    print(core,"PAL" if pal else "NTSC",passes,"passes,",total*passes,
          "changing pictures, all cuts on time. Peak",peak,"in",len(peak_frames),"fields.")
    print("Different CRCs on later passes",dict(different),"Rail rows checked",rail_rows)
    return result


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder",type=Path)
    args.add_argument("--core",choices=("genesis_plus_gx","picodrive","blastem"),default="genesis_plus_gx")
    args.add_argument("--pal",action="store_true")
    args.add_argument("--passes",type=int,default=2)
    args.add_argument("--colors",action="store_true",help="also count rendered colors outside Current")
    args.add_argument("--json",type=Path)
    opts=args.parse_args()
    require(opts.passes>0,"Choose at least one full pass")
    data=inspect(opts.folder.resolve(),opts.core,opts.pal,opts.passes,opts.colors)
    if opts.json:
        opts.json.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
