"""Compare the moving light edge with two independent reference runs.

The two temporary copies of the linked ROM use fixed normal and shadow
levels. Only R12 immediate values and the cart checksum change. The
interrupts, clocks, input and rendering code all run as in the main ROM.
Use a full build beginning at Horizon or --pair horizon --sound.
"""
import argparse
from pathlib import Path
import shutil
import struct
import sys
import tempfile

import numpy as np

ROOT=next(p for p in Path(__file__).resolve().parents if (p/"demo"/"capture.py").is_file())
sys.path.insert(0,str(ROOT/"demo"))
from capture import open_core


def oracle(folder,out,shadow):
    rom=bytearray((folder/"Undertow.md").read_bytes())
    syms={w[2]:int(w[0],16) for line in (folder/"symbol.txt").read_text().splitlines()
          if len(w:=line.split())==3}
    if "flight_halo" not in syms:
        raise ValueError("Build with LINK_FLIGHT=1")

    def replace(name,needle,index,value,window):
        begin=syms[name]
        end=begin+window
        count=0
        while begin<end:
            p=rom.find(needle,begin,end)
            if p<0:
                break
            assert p%2==0 and rom[p+index]^value==8
            rom[p+index]=value
            count+=1
            begin=p+len(needle)
        if not count:
            raise RuntimeError(f"Check R12 immediate in {name} with current compiler")
        return count

    if shadow:
        # R12 followed by line reload, in each VBlank callback.
        replace("start_tide",bytes.fromhex("8c81 8a3f"),1,0x89,48)
        if "after_dawn" in syms:
            p=syms["after_dawn"]
            if bytes.fromhex("8c81 8a3f") in rom[p:p+64]:
                replace("after_dawn",bytes.fromhex("8c81 8a3f"),1,0x89,64)
        if "eclipse_reset" in syms:
            replace("eclipse_reset",bytes.fromhex("8c81 8a00"),1,0x89,64)
        # GCC can duplicate the queue call across multiple paths.
        size=min(v for v in syms.values() if v>syms["flight_halo"])-syms["flight_halo"]
        call=bytes.fromhex("4878 0081 4878 000c 4eb9")+struct.pack(">I",syms["reg"])
        replace("flight_halo",call,3,0x89,size)
    else:
        for irq in ("water_irq","halo_irq","eclipse_irq"):
            if irq in syms:
                replace(irq,bytes.fromhex("33fc 8c89 00c0 0004"),3,0x81,160)
    check=int(np.frombuffer(rom,">u2",offset=512).sum())&65535
    struct.pack_into(">H",rom,0x18e,check)
    out.mkdir()
    (out/"Undertow.md").write_bytes(rom)
    shutil.copyfile(folder/"symbol.txt",out/"symbol.txt")


def sample(folder,core,pal):
    emu=open_core(folder,core,pal)
    frames=[]
    try:
        for _ in range(780):
            emu.step()
            if not emu.get("on_screen"):
                if frames:
                    raise RuntimeError("Display interrupted")
                continue
            for key in ("entry_time","missed","errors","fault"):
                if emu.get(key):
                    raise RuntimeError(f"Expected uninterrupted Horizon at field {len(frames)}, "
                                       f"{key}={emu.get(key)}")
            t=emu.get("shown")
            if t>=743:
                break
            edge=136+3*max(0,t-713)
            data,w,h,stride=emu.pic
            n=4 if emu.fmt==1 else 2
            image=np.frombuffer(data,"<u%d"%n).reshape(h,stride//n)
            q=image[edge-4:min(224,edge+4),:320]
            row=np.zeros((8,320),np.uint32)
            row[:len(q)]=q&0xffffff if n==4 else q
            frames.append(row)
    finally:
        emu.quit()
        emu.session.cleanup()
    assert len(frames)==(620 if pal else 743)
    return np.stack(frames)


def main(folder,core,pal):
    with tempfile.TemporaryDirectory(prefix="edge_",dir=folder) as temp:
        day=Path(temp)/"day"
        night=Path(temp)/"night"
        oracle(folder,day,False)
        oracle(folder,night,True)
        a=sample(day,core,pal)
        b=sample(night,core,pal)
        c=sample(folder,core,pal)
    if np.count_nonzero(a!=b)<len(a)*320:
        raise RuntimeError("Insufficient coverage in the two control runs")
    mismatch=np.where(np.arange(8)[None,:,None]<4,c!=a,c!=b)
    bad=np.flatnonzero(mismatch.any(axis=(1,2)))
    print(core,"PAL" if pal else "NTSC",len(a),"fields,",int(mismatch.sum()),"wrong pixels")
    if len(bad):
        raise RuntimeError(f"First bad fields {bad[:12]}, totals by row {mismatch.sum(axis=(0,2))}")


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder",type=Path)
    args.add_argument("--core",choices=("genesis_plus_gx","blastem"),default="genesis_plus_gx")
    args.add_argument("--pal",action="store_true")
    opts=args.parse_args()
    main(opts.folder.resolve(),opts.core,opts.pal)
