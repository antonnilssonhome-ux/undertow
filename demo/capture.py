"""Capture actual frames, stereo audio and scene timing from a built ROM."""
from pathlib import Path
import argparse
import collections
import csv
import ctypes as C
import hashlib
import json
import numpy as np
import struct
import subprocess
import wave
import zlib

from host import AUDIO, BATCH, ROOT, open_core, pad_button


def pad_script(core,pad):
    """Return a physical joypad state per refresh. Ranges include both ends."""
    states={}
    for action in pad.split(","):
        if not action:
            continue
        span,chord=action.split("=")
        first,_,last=span.partition("-")
        for i in range(int(first),int(last or first)+1):
            keys=states.setdefault(i,[])
            for key in chord.split("+"):
                if key not in ("Up","Down","Left","Right","A","B","C","Start"):
                    raise ValueError(f"Unknown Mega Drive button {key!r}")
                keys.append(pad_button(core,key))
    return states


def bind_audio(emu):
    """Keep the caller's stereo samples in order, even during long interrupts."""
    pcm = bytearray()
    def batch(ptr,n):
        pcm.extend(C.string_at(ptr,4*n))
        return n
    def single(left,right):
        pcm.extend(struct.pack("<hh",left,right))
    emu.sink = BATCH(batch), AUDIO(single)
    emu.core.retro_set_audio_sample_batch(emu.sink[0])
    emu.core.retro_set_audio_sample(emu.sink[1])
    return pcm


def attach_audio(emu, filename):
    m = wave.open(str(filename), "wb")
    m.setparams((2,2,round(emu.rate),0,"NONE",""))
    return m,bind_audio(emu)


def palette(fmt):
    """Expand all 565 or 555 levels exactly as the native PNG capture.
    Converting the packed words directly in ffmpeg darkens midtones."""
    if fmt==1:
        return None
    w=np.arange(65536,dtype=np.uint32)
    if fmt==2:
        r,g,b=w>>11,(w>>5)&63,w&31
        g=(g<<2)|(g>>4)
    else:
        r,g,b=(w>>10)&31,(w>>5)&31,w&31
        g=(g<<3)|(g>>2)
    return np.stack(((r<<3)|(r>>2),g,(b<<3)|(b>>2)),axis=1).astype(np.uint8)


def rgb24(visible,lookup):
    if lookup is not None:
        return lookup[visible]
    return np.ascontiguousarray(visible.view(np.uint8).reshape(*visible.shape,4)[:,:,2::-1])


def start_video(e, dest, factor, program, skip):
    _, w,h,pitch = e.pic
    pixel=4 if e.fmt==1 else 2
    if pitch%pixel or pitch<w*pixel:
        raise SystemExit("invalid video stride")
    cuts=[(p[0]*96*(5/6 if e.get("is_pal") else 1)-skip)/e.fps for p in program]
    seek=[f"{t:.7f}" for t in cuts if t>0]
    forced=["-force_key_frames",",".join(seek)] if seek else []
    return subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt",
        "rgb24","-s",f"{w}x{h}",
        "-framerate",str(e.fps),"-i","pipe:0","-vf",
        f"scale={factor*w}:{factor*h}:flags=neighbor:out_color_matrix=bt709,format=yuv420p",
        "-c:v","libx264","-crf","12","-preset","medium","-threads","6",*forced,
        "-color_primaries","bt709","-colorspace","bt709","-color_trc","bt709",str(dest)],
        stdin=subprocess.PIPE)


def mux(out,names,rows,fps,lag=0):
    """Derive chapter boundaries from actual cartridge reveals."""
    starts=[]
    for i,r in enumerate(rows):
        if not i or (r["on_screen"] and r["scene"]!=starts[-1][1]):
            frame=i+lag if i else 0
            if frame<len(rows):
                starts.append((frame,r["scene"]))
    data=[";FFMETADATA1","title=Undertow","album=Undertow","date=2026",
          "comment=Mega Drive cartridge capture. Underwater footage courtesy of NOAA Ocean Exploration."]
    for (a,idx),(b,_) in zip(starts,starts[1:]+[(len(rows),0)]):
        data+=["[CHAPTER]","TIMEBASE=1/1000000",f"START={round(1e6*a/fps)}",
               f"END={round(1e6*b/fps)}","title="+names[idx].title()]
    meta=out/"chapters.txt"
    meta.write_text("\n".join(data)+"\n",encoding="utf-8")
    subprocess.run(["ffmpeg","-v","error","-y","-i",str(out/"picture.mp4"),
        "-i",str(out/"audio.wav"),"-f","ffmetadata","-i",str(meta),
        "-map","0:v:0","-map","1:a:0","-map_metadata","2","-map_chapters","2",
        "-c:v","copy","-c:a","aac","-b:a","256k",
        "-movie_timescale","1000000","-movflags","+faststart",str(out/"Undertow.mp4")],check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=ROOT/"out/undertow")
    parser.add_argument("--dest", type=Path)
    parser.add_argument("--core", default="genesis_plus_gx", choices=["genesis_plus_gx","picodrive","blastem"])
    parser.add_argument("--pal",action="store_true")
    parser.add_argument("--frames", type=int, default=1200)
    parser.add_argument("--skip", type=int, default=0)
    parser.add_argument("--every", type=int, help="PNG interval")
    parser.add_argument("--shots", default="", help="additional PNGs, comma-separated frame numbers")
    parser.add_argument("--wav",action="store_true")
    parser.add_argument("--flac",action="store_true",help="also save the raw stereo mix in lossless FLAC")
    parser.add_argument("--colors",action="store_true",help="count distinct native colour codes per frame")
    parser.add_argument("--video",action="store_true")
    parser.add_argument("--scale",type=int,default=3)
    parser.add_argument("--watch",default="", help="additional 16-bit RAM symbols, comma-separated")
    parser.add_argument("--pad",default="", help="e.g. 50=Right,120-180=B+Up,200=Start")
    args = parser.parse_args()
    folder = args.folder.resolve()
    out = args.dest or folder/"captures"
    out.mkdir(parents=True, exist_ok=True)
    program = json.loads((folder/"program.json").read_text())
    names = [p[1] for p in program]
    shots = set(map(int, filter(None, args.shots.split(","))))
    pads = pad_script(args.core,args.pad)
    e = open_core(folder,args.core,args.pal)
    print(f"{args.core}  {e.fps:.6f} Hz  {e.rate:.2f} Hz stereo")
    # Keep samples and picture from the run that first reaches the
    # reveal. Advancing once more here skips the first score tick.
    m,pcm = attach_audio(e,out/"audio.wav") if args.wav or args.video or args.flac else (None,bytearray())
    e.hold(pads.get(0,[]))
    for _ in range(120):
        if e.get("presents"):
            break
        pcm.clear()
        e.step()
    else:
        raise SystemExit(f"Display did not start. fault={e.get('fault')}")
    for i in range(1,args.skip+1):
        pcm.clear()
        e.hold(pads.get(i,[]))
        e.step()
    fields = ("scene song shown presents period missed on_screen last_bytes last_line end_line "
              "submit_line submit_ticks errors fault buttons").split()
    fields.extend(k for k in ("entry_time","primed_tick","primed_line") if k in e.syms)
    fields.extend(k for k in args.watch.split(",") if k and k not in fields)
    rows = []
    vid = start_video(e,out/"picture.mp4",args.scale,program,args.skip) if args.video else None
    lookup = palette(e.fmt) if vid or shots or args.every else None
    previous = None
    try:
        for i in range(args.skip,args.skip+args.frames):
            if i!=args.skip:
                pcm.clear()
                e.hold(pads.get(i,[]))
                e.step()
            f = e.frame()
            if m:
                m.writeframesraw(pcm)
            data,w,h,stride=e.pic
            width=4 if e.fmt==1 else 2
            line=np.frombuffer(data,"<u%d"%width).reshape(h,stride//width)[:,:w]
            visible=np.ascontiguousarray(line&0xffffff if width==4 else line)
            crc = zlib.crc32(visible)
            r = dict(frame=i, vtimer=f, **{k:e.get(k) for k in fields},
                     changed=int(crc != previous), crc32=f"{crc:08x}")
            previous = crc
            if args.colors:
                if width==4:
                    r["colors"]=len(np.unique(visible))
                else:
                    r["colors"]=int(np.count_nonzero(np.bincount(visible.ravel())))
            rows.append(r)
            if r["errors"] or r["fault"]:
                raise RuntimeError(r)
            if i in shots or (args.every and i%args.every == 0):
                from PIL import Image
                Image.fromarray(rgb24(visible,lookup)).save(out/f"{i:05}.png")
            if vid:
                vid.stdin.write(rgb24(visible,lookup).tobytes())
    finally:
        if m:
            m.close()
        if vid:
            vid.stdin.close()
            if vid.wait():
                raise RuntimeError("ffmpeg failed")
        if rows:
            with (out/"frames.csv").open("w",newline="") as log:
                writer = csv.DictWriter(log,fieldnames=rows[0])
                writer.writeheader()
                writer.writerows(rows)
        e.quit()
        e.session.cleanup()
    stats=dict(sha256=hashlib.sha256((folder/"Undertow.md").read_bytes()).hexdigest(),
               core=args.core,version=e.version,region="PAL" if args.pal else "NTSC",fps=e.fps,sample_rate=e.rate,
               start=args.skip,frames=len(rows),size=[w,h],program=program,pad=args.pad)
    (out/"capture.json").write_text(json.dumps(stats,indent=2)+"\n",encoding="utf-8")
    if args.video:
        mux(out,names,rows,e.fps,int(args.core=="picodrive"))
    if args.flac:
        subprocess.run(["ffmpeg","-v","error","-y","-i",str(out/"audio.wav"),
            "-c:a","flac","-compression_level","8","-metadata","title=Undertow",
            "-metadata","album=Undertow","-metadata","date=2026",
            "-metadata","comment=Stereo audio captured directly from the Mega Drive demo ROM.",
            str(out/"Undertow.flac")],check=True)
    print("Scene             visible   changes   late   max DMA   periods")
    for n,name in enumerate(names):
        scene = [r for r in rows if r["scene"] == n and r["on_screen"]]
        if scene:
            late = sum(b["missed"]-a["missed"] for a,b in zip(rows,rows[1:]) if b["scene"] == n)
            count = collections.Counter(r["period"] for r in scene)
            print(f"{name:16s} {len(scene):8} {sum(r['changed'] for r in scene):9} {late:6}"
                  f" {max(r['last_bytes'] for r in scene):9}   {dict(count)}")
    print(f"Last frame {rows[-1]['frame']}, {rows[-1]['missed']} late draws, {out}")
    if args.colors:
        peak=max(rows,key=lambda r:r["colors"])
        print(f"Peak colours {peak['colors']} at frame {peak['frame']}")


if __name__ == "__main__":
    main()
