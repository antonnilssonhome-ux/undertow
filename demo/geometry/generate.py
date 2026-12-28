"""Assemble the ray's skeleton, surface materials and 68000 span primitives.

The cartridge stores one mesh. Wing bends, transforms, lighting and coverage
are calculated by the 68000. The span table below is executable code for
writing short runs in the VDP's non-linear 4bpp tile layout.
"""
import argparse
from pathlib import Path
import struct
import math
import environment
import ascent


def write(path, data):
    if isinstance(data, str):
        data = data.encode("ascii")
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)


def model(out):
    vertices = []
    faces = []
    spare = []
    indices = {}

    def point(label, x, y, z, hinge=0):
        i = len(vertices)
        vertices.append((x, y, z, hinge))
        indices[label] = i
        return i

    def triangle(a, b, c, mat):
        faces.append((4*a, 4*b, 4*c, 4*(mat+mirror)))

    def quad(a, b, c, d, m, n):
        triangle(a, b, c, m)
        triangle(a, c, d, n)

    # x across the wings, y dorsal, z toward the nose.
    nose = point("NOSE", 0, 0, 48)
    brow = point("BROW", 0, 14, 33)
    crown = point("CROWN", 0, 20, 2)
    keel = point("KEEL", 0, 13, -32)
    root = point("ROOT", 0, 1, -64)
    fin = point("FIN", 0, 25, -40)
    for side, sign in (("L", -1), ("R", 1)):
        mirror=0 if sign<0 else 16
        base = 0 if sign < 0 else 4
        def q(name, x, y, z, hinge=0):
            return point(side + "_" + name, sign*x, y, z, base+hinge if hinge else 0)
        beak = q("BEAK", 15, -3, 45)
        ridge = q("RIDGE", 16, 10, 28)
        shoulder = q("SHOULDER", 21, 8, 7)
        hip = q("HIP", 18, 3, -23)
        jaw = q("JAW", 26, -6, 43)
        horn = q("HORN", 23, 0, 63)
        spur = q("SPUR", 17, 5, 61)
        edge = q("EDGE", 54, 2, 28, 1)
        wrist = q("WRIST", 90, 2, 10, 2)
        tip = q("TIP", 135, 0, -13, 4)
        mid = q("MID", 57, 6, 13, 1)
        tip2 = q("TIP2", 92, 0, -7, 2)
        tape = q("TAPE", 56, 1, -10, 1)
        trail = q("TRAIL", 39, -7, -39, 1)
        elbow = q("ELBOW", 72, -7, -23, 2)
        hook = q("HOOK", 106, -3, -22, 3)
        # Rear shell, red inlaid warning stripes and reflective front panels.
        triangle(hip, shoulder, trail, 2)
        triangle(shoulder, tape, trail, 4)
        # The first half of this pair is almost always behind its
        # neighbours. manta.c tests that and leaves it out.
        spare.append(len(faces))
        quad(trail, tape, mid, elbow, 3, 2)
        triangle(mid, elbow, tip2, 5)
        triangle(tip2, elbow, hook, 3)
        quad(shoulder, ridge, mid, tape, 6, 9)
        quad(beak, jaw, edge, mid, 2, 3)
        triangle(beak, mid, ridge, 5)
        quad(edge, mid, tip2, wrist, 4, 7)
        quad(tip2, hook, tip, wrist, 6, 4)
        # Fuselage and cephalic fins.
        triangle(keel, root, hip, 3)
        quad(hip, shoulder, crown, keel, 5, 4)
        quad(shoulder, ridge, brow, crown, 4, 2)
        quad(ridge, beak, nose, brow, 5, 7)
        triangle(beak, jaw, spur, 5)
        triangle(jaw, horn, spur, 7)
    triangle(keel, fin, root, 10)

    lines = [f"#define GEO_POINT_COUNT {len(vertices)}",
             f"#define GEO_FACE_COUNT {len(faces)}",
             f"#define GEO_L_SPARE {spare[0]}",
             f"#define GEO_R_SPARE {spare[1]}"]
    lines += [f"#define GEO_{k} {v}" for k, v in indices.items()]
    lines += ["static const Vertex model[GEO_POINT_COUNT] = {"]
    lines += ["    {%d,%d,%d,%d}," % v for v in vertices]
    lines += ["};", "static const Face shell[GEO_FACE_COUNT] = {"]
    lines += ["    {%d,%d,%d,%d}," % v for v in faces]
    lines += ["};", "static const u16 projection[1024] = {"]
    scales = [min(32767, round(240*512 / max(i, 1))) for i in range(1024)]
    for i in range(0, 1024, 16):
        lines += ["    " + ",".join(map(str, scales[i:i+16])) + ","]
    lines.append("};")
    write(out/"manta.h", "\n".join(lines)+"\n")
    axes(out,vertices,indices)


def axes(out,vertices,indices):
    """Compile the one rest mesh into vector operations. A coefficient
    selects a row of signed products each frame. Mirror pairs share Y and Z
    contributions, while each side retains independent wing displacement.
    """
    coords=list(range(-56,65))+[72,90,92,106,135,-64,0]
    assert len(coords)==128
    table=b"".join(struct.pack(">128h",*(c*v for v in coords)) for c in range(-132,132))
    write(out/"ray_product.bin",table)
    def offset(x):
        return (coords.index(x)-56)*2
    code = [f"    .equ RAY_VERTS,{len(vertices)}",
            "    .equ RAY_TAIL,10",
            "    .equ RAY_STRIDE,2*(RAY_VERTS+RAY_TAIL)",
            "    .macro ray_axis"]
    for k in range(8):
        code+=["    movem.w (a3)+,d0-d2",
               "    move.w (a0,d0.w),d3",
               "    add.w (a1,d1.w),d3",
               "    add.w (a2,d2.w),d3",
               f"    move.w d3,{2*k}(a6)"]
    for name,i in indices.items():
        if name.startswith("L_"):
            continue
        x,y,z,hinge=vertices[i]
        code+=[f"    move.w {offset(y)}(a1),d0",f"    add.w {offset(z)}(a2),d0"]
        if x:
            partner=indices["L_"+name[2:]]
            _,_,_,other=vertices[partner]
            assert vertices[partner][:3]==(-x,y,z)
            code += [f"    move.w {offset(x)}(a0),d1",
                     "    move.w d0,d2","    sub.w d1,d2","    add.w d1,d0"]
            if hinge:
                code += [f"    add.w {(hinge-1)*2}(a6),d0",
                         f"    add.w {(other-1)*2}(a6),d2"]
            code += [f"    move.w d2,{2*partner}(a5)"]
        code += [f"    move.w d0,{2*i}(a5)"]
    code += ["    lea 2*RAY_VERTS(a5),a5",
             f"    move.w {offset(-64)}(a2),d4",
             f"    move.w {offset(-10)}(a2),d5",
             "    .endm"]
    write(out/"manta_axes.inc","\n".join(code)+"\n")
    # A third of the mean of k moving points, as a fraction of 65536.
    share=[0]+[round(65536/(3*k)) for k in range(1,4*len(vertices)+4)]
    write(out/"glide.inc","    .word "+",".join(map(str,share))+"\n")


def spans(out):
    """Compile full-resolution strokes in the VDP's tile layout.

    Both edge orders enter the same code. A partial byte keeps the pixel
    on the far side of the edge. Strokes ending at one X share a ladder
    of longword stores, with the DDA advance at its foot.
    """
    size = 72
    labels = {}
    code = []
    for right in range(1, size):
        def emit(x):
            run = right - x
            n = next(i for i in (8,4,2,1) if not x%i and i<=run)
            addr=f"{x//8*32+x%8//2}(a1)"
            if n==1:
                mask=15 if x&1 else 240
                code.extend([f"    move.b {addr},d5", "    eor.b d7,d5",
                             f"    andi.b #{mask},d5", f"    eor.b d5,{addr}"])
            else:
                suffix = {8: "l", 4: "w", 2: "b"}[n]
                code.append(f"    move.{suffix} d7,{addr}")
            return x+n
        def entry(left):
            labels[left,right]=f".Lg{left}_{right}"
            code.append(labels[left,right]+":")
        # A linear full-tile ladder. Aligned tail runs double as entries.
        x = 0
        while x < right:
            entry(x)
            x = emit(x)
        foot=f".Lfoot{right}"
        code.extend([foot+":","    add.w d2,d0","    add.l d3,d1",
                     "    addx.b d4,d1","    dbra d6,.Lray_line","    bra.w .Lray_done"])
        # An odd start falls through into the matching even start.
        for left in range(1,right,2):
            if (left,right) in labels:
                continue
            entry(left)
            x=emit(left)
            if x<right and (x,right) not in labels:
                entry(x)
            while x < right and x%8:
                x=emit(x)
            code.append("    bra.w " + (foot if x==right else labels[x,right]))
    table = []
    for left in range(size):
        for right in range(256):
            if right < size and right != left:
                table.append(labels[tuple(sorted((left,right)))])
            else:
                table.append(".Lray_next")
    lines = [".equ RAY_SPLIT_DDA,1",".Lray_code:"] + code + [".align 2", ".Lray_jump:"]
    for i in range(0, len(table), 8):
        lines += ["    .word " + ",".join(t+"-.Lray_code" for t in table[i:i+8])]
    for dx in range(-size,size):
        if dx==0: lines.append(".Lray_delta:")
        for y in range(0,64,8):
            lines += ["    .word " + ",".join(str(round(dx*256/max(1,n))) for n in range(y,y+8))]
    write(out/"manta_spans.inc", "\n".join(lines)+"\n")


def attitude(out):
    a = [round(256*math.sin(math.tau*i/1024)) for i in range(1024)]
    lines=["static const s16 turn[1024] = {"]
    for i in range(0,len(a),16):
        lines += ["    "+",".join(map(str,a[i:i+16]))+","]
    lines += ["};"]
    write(out/"bearing.h","\n".join(lines)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    model(args.out)
    spans(args.out)
    attitude(args.out)
    lamps=environment.emit(args.out,write)
    ascent.emit(args.out,write,lamps)


if __name__ == "__main__":
    main()
