"""Exercise the controller as a musical and visual instrument.

Use a full cartridge with its normal opening. The first lap is a control.
Each following lap checks a different performance against those same frames.
No inputs are sent during the comparison lap or during the power-on wait.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

from capture import open_core, pad_button
from check_dma import require
from check_show import picture, PERIOD


def buttons(mode, i, bar=96):
    if mode=="idle":
        return 0
    if mode in ("high","low","hold"):
        return dict(high=33,low=34,hold=32)[mode]
    if mode=="loop":
        # A two-bar performance. Capture at a fractional beat, overdub
        # the small answer and wipe just before the next scene interval.
        n=i%(8*bar)
        if n<bar*2:
            return (32,0,33,0,34,32,0,0,33,34,0,32,0,0,34,0)[8*n//bar]
        if n==2*bar+7:
            return 129
        if 4*bar+3<=n<4*bar+22:
            return 34
        if 5*bar+5<=n<5*bar+16:
            return 32
        if n==8*bar-15:
            return 130
        return 0
    # Walk relative to the 96-tick bar, including quick retriggers,
    # held bends in both directions, release, and direction alone.
    if mode=="sweep":
        n=i%151
        for stop,pad in [(6,1),(14,0),(35,32),(52,33),(81,34),(92,0),
                         (96,33),(98,0),(103,32),(109,2),(110,34),(117,0)]:
            if n<stop:
                return pad
        return 0
    raise ValueError(mode)


def response(level, bend, pad):
    level=min(32,level+8) if pad&32 else max(0,level-2)
    target=32 if pad==33 else -32 if pad==34 else 0
    return level,bend+max(-4,min(4,target-bend))


def verify(folder, core, pal, play, strict=True):
    program=json.loads((folder/"program.json").read_text())
    require(len(program)==16 and sum(p[2] for p in program)==128,"Build the full demo first")
    per_bar=80 if pal else 96
    total=per_bar*128
    schedule=[j for j,(_,_,bars,_) in enumerate(program) for i in range(bars*per_bar)]
    lag=int(core=="picodrive")
    button_map={n:[pad_button(core,k) for k,m in (("Up",1),("Down",2),("B",32),("Start",128)) if m&n]
                for n in (0,1,2,32,33,34,129,130)}
    take=[0]*(2*per_bar)
    repeat=False
    replayed=0
    laps=["idle"]+play
    ref=[]
    level=bend=0
    previous=None
    changes=collections.defaultdict(collections.Counter)
    repeats=collections.defaultdict(list)
    peaks=collections.defaultdict(collections.Counter)
    active=collections.Counter()
    rail_rows=bad_rows=0
    max_level=min_bend=max_bend=0
    e=open_core(folder,core,pal)
    try:
        for i in range(120):
            e.step()
            if e.get("presents"):
                break
        require(e.get("presents")==1, "No opening field")
        origin=e.frame()
        for f in range(total*len(laps)+lag):
            lap,i=divmod(f,total)
            mode=laps[lap] if lap<len(laps) else "idle"
            pad=buttons(mode,i,per_bar)
            if pad==129:
                repeat=True
            if pad==130:
                take=[0]*(2*per_bar)
                repeat=False
            j=i%len(take)
            if pad&32 or not repeat:
                take[j]=pad if pad&32 else 0
            lead=take[j]
            replayed+=int(lead!=0 and not pad&32)
            level,bend=response(level,bend,lead)
            if f:
                e.hold(button_map[pad])
                e.step()
            j=schedule[i]
            bar,name,_,_=program[j]
            tick=i*96//per_bar
            local=tick-96*bar
            where=f"{core} {mode} {name} field {i} tick {local}"
            require(e.frame()==origin+f, f"Bad refresh clock at {where}")
            require(not (e.get("missed") or e.get("fault") or e.get("errors")),
                    f"Exception or missed deadline at {where}")
            require(e.get("scene")==j and e.get("entry_time")==96*bar and e.get("on_screen"),
                    f"Lost chapter at {where}")
            period=PERIOD.get(name,1)
            require(0<=local-e.get("shown")<period+int(pal and period>1),f"Stale pose at {where}")
            actual=(e.get("buttons"),e.get("solo_level"),e.get("solo_bend"))
            expected=(pad,level,bend&65535)
            require(actual==expected, f"Button response {actual} instead of {expected} at {where}")
            require(e.get("lead_input")==lead and e.get("riff_on")==repeat,
                    f"Gesture mismatch at {where}, wanted {lead} got {e.get('lead_input')}")
            require(abs(bend)<=level<=32,where)
            min_bend=min(min_bend,bend)
            max_bend=max(max_bend,bend)
            max_level=max(max_level,level)
            next_tick=(i+1)*96//per_bar%12288
            if lag and e.get("song")==tick:
                require(e.get("music_due")==tick+1, f"Unaccepted sound packet at {where}")
            else:
                require(e.get("song")==next_tick,f"Clock error at {where}")
            v=e.get("last_line")
            if e.get("last_bytes"):
                require((v>=202 or v<=2) if pal else v>=224,f"DMA overrun at {where}, V={v}")
            line=e.get("submit_line")
            if line<224:
                peaks[mode][name]=max(peaks[mode][name],line)
            active[mode]+=int(bool(pad&32))
            if f<lag:
                continue
            video,k=divmod(f-lag,total)
            tag=laps[video]
            start,view,_,_=program[schedule[k]]
            t=k*96//per_bar-96*start
            image=picture(e)
            require(image.max()!=image.min(),f"Uniform image at {where}")
            crc=zlib.crc32(image)
            if crc==previous:
                repeats[tag].append([view,t])
            previous=crc
            if not video:
                ref.append(crc)
            elif crc!=ref[k]:
                changes[tag][view]+=1
            if core=="blastem" and view=="current" and t<738:
                bad_rows+=int(np.count_nonzero(image[:,12]!=image[:,307]))
                rail_rows+=224
    finally:
        e.quit()
        e.session.cleanup()
    print(core,"PAL" if pal else "NTSC",total*len(laps),"fields. Level",max_level,
          "bend",min_bend,"to",max_bend,"replayed",replayed,"checked rails",rail_rows,"differences",bad_rows)
    for tag in laps:
        print(tag,active[tag],"held,",len(changes[tag]),"chapters changed,",sum(changes[tag].values()),
              "pictures changed, peak",max(peaks[tag].values()),"repeats",len(repeats[tag]),repeats[tag][:4])
    if strict:
        require(not bad_rows,f"{bad_rows} unequal rail rows")
        require("loop" not in play or replayed>0, "Empty performance loop")
        for tag in play:
            require(len(changes[tag])==16,f"Check the chapter responses {dict(changes[tag])}")
        require(not any(repeats.values()), "Repeated pictures during performance")
    return dict(sha256=hashlib.sha256((folder/"Undertow.md").read_bytes()).hexdigest(),
                core=core,pal=pal,laps=laps,total=total*len(laps),held=active,
                visible_changes=changes,repeats=repeats,peak_submit=peaks,
                checked_rows=rail_rows,rail_errors=bad_rows,replayed=replayed,missed=0,errors=0)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--core",choices=("genesis_plus_gx","picodrive","blastem"),default="genesis_plus_gx")
    parser.add_argument("--pal",action="store_true")
    parser.add_argument("--play",choices=("sweep","high","low","hold","loop"),nargs="+",default=["sweep","loop"])
    parser.add_argument("--report-only",action="store_true",help="report image differences without enforcing thresholds")
    parser.add_argument("--json",type=Path)
    opts=parser.parse_args()
    require(len(opts.play)==len(set(opts.play)),"Choose each performance once")
    report=verify(opts.folder.resolve(),opts.core,opts.pal,opts.play,not opts.report_only)
    if opts.json:
        opts.json.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
