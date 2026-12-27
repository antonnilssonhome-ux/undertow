"""Build the optical instruments for UNDERTOW.

The ROM contains an environment per material, tables of local optical
functions and code to gather samples into Genesis sprite patterns. The
orbits and both reflected-ray hit tests run on the console.
"""
import argparse
import math
from pathlib import Path
import numpy as np

from reef import scenery, environment, palettes
from arrival import arrange_reef, pack_bloom


def words(values):
    return np.asarray(values, dtype=">i2").tobytes()


def shorts(values):
    return np.asarray(values, dtype=">u2").tobytes()


def file(path, data):
    if isinstance(data, str):
        data = data.encode("ascii")
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)


class Table:
    def __init__(self):
        self.payload = bytearray()
        self.symbols = []
        self.defs = []

    def define(self, name, value):
        self.defs.append(f"#define {name} {value}")

    def emit(self, name, data, ctype="u8"):
        assert not len(self.payload) & 1
        self.symbols.append((name, len(self.payload), len(data), ctype))
        self.payload += data
        if len(data) & 1:
            self.payload += bytes([0])

    def save(self, out):
        file(out / "optics.bin", self.payload)
        inc = ['    .section .rodata', '    .align 2', 'optics_data:',
               '    .incbin "optics.bin"']
        header = [*self.defs, "#if LINK_OPTICS && defined(__ASSEMBLER__)",
                  "    .set OPTIC_ARRIVAL,1","#endif", "#ifndef __ASSEMBLER__"]
        for name, pos, size, ctype in self.symbols:
            inc.extend((f"    .globl {name}", f"    .set {name},optics_data+{pos}"))
            header.append(f"extern const {ctype} {name}[{size // (1 if ctype=='u8' else 2)}];")
        header.append("#endif")
        file(out / "optics.inc", "\n".join(inc) + "\n")
        file(out / "optics_data.h", "\n".join(header) + "\n")


def projection_code(table, pieces, radius, rows, cols, dx, dy):
    """Solve the orthographic primary intersection for a local sprite pair.

    The camera looks along -Z. The leading root of each primary ray is
    z=sqrt(R^2-x^2-y^2). The ray reflected by its normal has polar angle
    2*acos(z/R). Each instruction fetches the corresponding helical sample.
    No time, viewpoint offsets, or positions of other spheres enter here.
    """
    for symbol, blocks in pieces:
        table.extend(("    .align 2", "    .globl " + symbol, symbol + ":",
                      "    movea.l 4(sp),a0", "    movea.l 8(sp),a1"))
        # Entering through a piece label with D1=0 gathers just one
        # 32-pixel block. The ordinary entry runs the entire sequence.
        table.extend(("    .ifdef OPTIC_ARRIVAL","    moveq #31,d1","    .endif"))
        skip = 0
        for i,(bx, by) in enumerate(blocks):
            if i:
                table.extend(("    .ifdef OPTIC_ARRIVAL","    dbra d1,1f",
                              "    rts","1:","    .endif"))
            if skip:
                table.append(f"    lea {skip}(a1),a1")
                skip=0
            number=4*by+bx if radius==64 else 16+2*by+bx
            table.append(f".Loptic_piece{number}:")
            for tx in range(4):
                for ty in range(4):
                    for sy in range(8):
                        y = by*32 + ty*8 + sy + .5 - dy
                        for sx in range(0, 8, 2):
                            x = bx*32 + tx*8 + sx + 1 - dx
                            hit = [(x+u)**2+y*y <= radius**2 for u in (-.5,.5)]
                            if not any(hit):
                                skip += 1
                                continue
                            if skip:
                                table.append(f"    lea {skip}(a1),a1")
                                skip = 0
                            d = math.hypot(x, y)
                            angle = math.asin(min(d / radius, 1)) * 2 / math.pi
                            phi = math.atan2(y, x) / math.tau % 1
                            # The texture winds in a helix, advancing by one
                            # polar row per turn. The seam needs no special case.
                            index = round(angle*rows-phi)*cols + round(phi*cols)
                            assert -cols <= index < rows*cols+cols
                            if all(hit):
                                table.append(f"    move.b {index}(a0),(a1)+")
                            else:
                                table += [f"    move.b {index}(a0),d0",
                                          f"    andi.b #{240 if hit[0] else 15},d0",
                                          "    move.b d0,(a1)+"]
        table.append("    rts")


DISTANCE = 108
FULL = 1280
MIN_ELEVATION = 144  # measured from +Z
MIN_D = round(DISTANCE * math.sin(math.tau * MIN_ELEVATION / FULL))
Q_BINS = 64
MASK = Q_BINS*2-1
ZERO = 256


def return_thresholds(r, target, rho, scale):
    """Thresholds for a third sphere crossing. In ray coordinates, the
    target centre projects to S along the ray. Its first surface lies at
    S-h, where h is the positive half-chord. Reflect at that surface and
    project the original centre into the new ray's coordinate system.

    Once that projection is positive, increasing h always improves the
    hit margin. Each (rho,q) therefore needs just one root."""
    rho=rho[:,None,None]
    q=target*np.linspace(-1,1,Q_BINS)[None,:,None]
    h=np.sqrt(np.arange(0,(target*scale)**2+1,MASK+1))/scale
    side=DISTANCE**2-target**2-rho**2
    s=np.sqrt(side + h*h + 2*q*rho)
    z=s-h
    fwd=(2*h*h/target**2-1)*z-2*h*q*rho/target**2
    hit=(fwd>0)&(z*z+rho*rho-fwd*fwd<r*r)
    assert not np.any(hit[...,:-1] & ~hit[...,1:])
    threshold=np.sum(~hit,axis=-1)*(MASK+1)-1
    assert threshold.min()>0 and threshold.max()<=32767
    return threshold


def return_material(j,size,target,scale):
    """Local coordinates on the small returning disc. A dark rim
    separates the inside mirror, a white highlight catches its centre."""
    i=np.arange(size,0,-1)-1
    depth=(i&~MASK)/(target*scale)**2
    q=((i&MASK)>>1)*2/(Q_BINS-1)-1
    colors=((10,11,12,14,15),(1,3,6,8,15),(10,11,12,14,15))[j]
    light=np.rint(np.clip(depth*(22 if j==0 else 15)-1.3*q,0,3))
    light=np.where(abs(depth-.119+.05*q)<.022,4,light)
    light=np.where(depth<.024,0,light)
    return np.asarray(colors,np.uint8)[light.astype(int)]*17


def tracers(blob, asm, name, r, target, rows, cols, scale):
    """Factor secondary rays into trig, tangent and signed-distance tables."""
    pre = name.upper() + "_"
    step = FULL // (2*rows)
    assert 2*step*rows == FULL
    blob.define(pre + "ROWS", rows)
    blob.define(pre + "COLS", cols)
    blob.define(pre + "STEP", step)
    # Even offsets point directly into the table of squared distances.
    phase = np.arange(-ZERO,ZERO+1)
    axis = np.rint(DISTANCE*scale*np.sin(phase*math.tau/FULL)).astype(int)
    blob.emit(name + "_axis", words(2*axis), "s16")
    aperture = []
    # A signed distance band in the lower bits carries the orientation
    # through the discriminant subtraction, ready for the next ray.
    mask = MASK
    max_delta = 0
    max_k = math.ceil(math.asin(target/MIN_D)*cols/math.tau)
    assert max_k < 15
    for d in range(MIN_D, DISTANCE+1):
        for half in (0,.5):
            for k in range(max_k+1):
                phi = (k+half)*math.tau/cols
                tangent2 = round((d*scale*math.sin(phi))**2)
                rem = max(0, (target*scale)**2 - tangent2)
                if rem:
                    rem |= mask
                h = round(scale*d*(1-math.cos(phi))) if rem else 0
                if k==0:assert h==0
                max_delta = max(max_delta, h)
                aperture.extend((h*2, rem))
            assert aperture[-1] == 0
    blob.define(pre + "APERTURE", (max_k+1)*2)
    blob.define(pre + "STRIDE", (1+Q_BINS+max_delta+1)*2)
    blob.emit(name + "_aperture", words(aperture), "s16")
    angles = np.concatenate([np.arange(rows)+.25, np.arange(rows)+.75]) * math.pi/rows
    rho=r*np.sin(angles/2)
    base = np.rint(rho*scale).astype(int)
    offsets = -np.rint(np.cos(angles[:,None])*np.arange(max_delta+1)).astype(int)
    thresholds=return_thresholds(r,target,rho,scale)
    delta=np.c_[base*2,thresholds,offsets*2]
    blob.emit(name + "_delta", words(delta), "s16")

    # The nearest ray in each ring lies on the centre meridian. Limit
    # work to the contiguous rings inside the target's forward cone.
    # Match the helix's meridian at sub-ring resolution. Radius and
    # threshold data still use the nearest quarter or three-quarter row.
    # The radial slope cancels part of the angular correction.
    roll=16 if name=="moon" else 0
    phi=np.arange(-roll,cols+roll)[None,:]+np.array([[0],[cols]])
    precise=phi*step/(2*cols)
    predicted=np.array([[step*.25],[step*.75]])
    aim=np.rint(predicted+(precise-predicted)*(1-r/(2*DISTANCE))).astype(int)
    min_shift=int((aim-predicted).min())
    max_shift=int((aim-predicted).max())
    blob.emit(name+"_aim",aim.astype(np.uint8).tobytes())
    spans=[]
    slop=math.ceil(DISTANCE*scale*math.tau/FULL*max(max_shift,-min_shift))
    assert target*scale+slop+max_delta+1<=255
    for phase in (0,1):
        theta=np.arange(rows)*step+(step//4)*(1+2*phase)
        for alpha in range(MIN_ELEVATION,FULL//2-MIN_ELEVATION+1):
            axial=np.rint(DISTANCE*scale*np.sin((alpha-theta)*math.tau/FULL))
            q0=axial+base[phase*rows:(phase+1)*rows]
            valid=np.flatnonzero((np.abs(q0)<target*scale+slop)&(np.abs(alpha-theta)<FULL//4))
            assert len(valid) and valid[-1]-valid[0]+1==len(valid)
            assert np.max(np.abs(alpha-theta[valid]))+max(max_shift,-min_shift)<=ZERO
            spans.append(int(valid[0])*256+len(valid)-1)
            if alpha==FULL//4:
                assert len(valid)<=20
    blob.emit(name+"_extent", shorts(spans), "u16")

    q = np.arange(-255,256)
    orient = np.clip(np.rint((q/(target*scale)+1)*(Q_BINS-1)/2),0,Q_BINS-1).astype(int)*2
    sq = (q*q & ~mask) + (mask-orient)
    blob.emit(name + "_square", shorts(sq), "u16")
    # p squared is nonnegative. At any q the longest half-chord, and
    # therefore the most negative possible index, is at p=0.
    peak=((target*scale)**2 | mask)-sq
    return_size=(int((peak-thresholds.min(axis=0)[orient//2]).max())+1)&~1

    # Off-axis closest approaches against each of the two satellite
    # materials and the primary's silver coating. Index is chord depth^2.
    for j in ([1, 2] if name == "moon" else [0]):
        i = np.arange((target*scale)**2+mask+1)
        rr = (i&~mask)/(target*scale)**2
        z = np.sqrt(rr)
        q = ((i&mask)>>1)*2/(Q_BINS-1)-1
        p2 = np.maximum(0,1.0-rr-q*q)
        colors = ((1, 2, 3, 4, 6, 7, 8, 9, 15),
                  (10, 11, 11, 12, 13, 13, 14, 14, 15),
                  (1, 3, 4, 5, 6, 7, 8, 9, 15))[j]
        # A Fresnel rim and a hot reflection of the real lamp. The narrow
        # equator copies the visible equator of the other glass surfaces.
        l = np.clip(.92*z-.42*q-.1,0,1)
        light = np.rint(6*l)
        light = np.where(q>.08, np.maximum(0,light-2), light)
        light = np.where(abs(q+.03)<.13, 6, light)
        light = np.where((q+.48)**2+.4*p2<.057,8,light)
        light = np.where(z<.42, 0,light)
        light = np.where(z<.25, 4,light)
        lut = np.asarray(colors, np.uint8)[light.astype(int)]
        nested=return_material(j,return_size,target,scale)
        blob.emit(f"optic_nested{j}",nested.tobytes())
        blob.emit(f"optic_metal{j}", (lut*17).tobytes())
    for material in ([0] if name == "moon" else [1, 2]):
        texture = environment(material, rows, cols)
        assert texture.shape == (rows+4, cols)
        blob.emit(f"optic_sky{material}", texture.tobytes())

    if name == "moon":
        blocks = [(x,y) for y in range(4) for x in range(4)]
        projection_code(asm, [("optic_north", blocks[:7]), ("optic_south",blocks[7:])],
                        r, rows, cols, 64, 64)
    else:
        blocks = [(x,y) for y in range(2) for x in range(2)]
        projection_code(asm, [("optic_small", blocks)], r, rows, cols, 32, 32)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    out = p.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    blob = Table()
    asm = ["    .text"]
    blob.define("OPT_FULL", FULL)
    blob.define("OPT_ELEV", MIN_ELEVATION)
    blob.define("OPT_MIN_D", MIN_D)
    blob.define("OPT_EXTENTS",FULL//2-2*MIN_ELEVATION+1)
    blob.define("OPT_Q_BINS",Q_BINS)
    blob.define("OPT_ZERO",ZERO)
    d = np.rint(DISTANCE*np.sin(np.arange(FULL//2+1)*math.tau/FULL))
    blob.emit("optic_radius", d.astype(np.uint8).tobytes())
    angle = np.arange(1024)*math.tau/1024
    blob.emit("optic_sine", words(np.rint(np.sin(angle)*256)), "s16")
    arc = np.arange(512)*math.tau/256
    blob.emit("optic_ripple", words(np.rint(3.35*np.sin(arc*2)+
              1.2*np.sin(arc*5)+.6*np.cos(arc*11))), "s16")
    # One bar of highlights per phrase. These are attacks from mirrors()
    # in the score and their short envelope, played back in screen space.
    lamps = []
    for phase in range(3):
        lead = (0,18,36,60)
        if phase == 0:
            left,right = lead, tuple(t+18 for t in lead)
        elif phase == 1:
            right,left = lead, tuple(t+9 for t in lead)
        else:
            left,right = range(6,96,12),range(0,96,12)
        for t in range(96):
            for attacks in (left,right):
                dt = min((t-u)%96 for u in attacks)
                lamps.append(max(0,7-dt))
    blob.emit("optic_lamps",bytes(lamps))
    tracers(blob, asm, "moon", 64, 28, 80, 192, 4)
    tracers(blob, asm, "orb", 28, 64, 32, 76, 2)
    asm.extend(("    .ifdef OPTIC_ARRIVAL","    .globl optic_piece","optic_piece:",
                "    movea.l 4(sp),a0","    movea.l 8(sp),a1","    move.w 14(sp),d0",
                "    lsl.w #2,d0","    moveq #0,d1",
                "    move.l .Lpieces(pc,d0.w),-(sp)","    rts",".Lpieces:"))
    asm.extend(f"    .long .Loptic_piece{i}" for i in range(20))
    asm.extend(("    .globl optic_copy512","optic_copy512:",
                "    movea.l 4(sp),a0","    movea.l 8(sp),a1",
                "    movem.l d2-d7,-(sp)","    .set ico,0","    .rept 16",
                "    movem.l (a1)+,d0-d7","    movem.l d0-d7,ico(a0)",
                "    .set ico,ico+32","    .endr",
                "    movem.l (sp)+,d2-d7","    rts"))
    asm.append("    .endif")
    palettes(blob)
    scenery(blob)
    pack_bloom(out,blob)
    arrange_reef(blob)
    file(out / "optic_project.inc", "\n".join(asm)+"\n")
    blob.save(out)


if __name__ == "__main__":
    main()
