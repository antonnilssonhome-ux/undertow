"""Repeat the cartridge checks, with optional PAL, controller and effect tests."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import sys

from host import DEMO, ROOT, library

CASES = {
    "genesis_plus_gx": ("genesis_plus_gx", False), "pal": ("genesis_plus_gx", True),
    "picodrive": ("picodrive", False), "picopal": ("picodrive", True),
    "blastem": ("blastem", False), "blastpal": ("blastem", True)
}
BENDS = "0-140=B,141-255=B+Down,256-500=B+Up,515-589=B+Down,600-680=B"
LAB = [
    ("optics", "--only optics -D OPT_CHECK_RAYS", "optics/check", ("", "--solo", "--core picodrive --pal")),
    ("trench", "--only trench -D TRENCH_CHECK", "trench/check", ("", "--solo", "--core picodrive --pal")),
    ("reactor", "--only reactor", "reactor/check", ("", "--pal", "--pad "+BENDS)),
    ("daybreak", "--only daybreak -D DAYBREAK_CHECK", "daybreak/check", ("", "--core picodrive --pal", "--pad "+BENDS)),
    ("arrival", "--pair bloom", "optics/check_arrival", ("", "--pal")),
    ("fracture", "--pair optics", "fracture/check", ("", "--pal", "--core picodrive", "--core picodrive --pal",
                                                        "--play sweep", "--core picodrive --pal --play up")),
    ("portico", "--pair trench", "trench/check_portico", ("", "--pal")),
    ("orbit", "--pair daybreak", "daybreak/check_orbit", ("", "--pal")),
]


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def run(output, name, sequence):
    """Keep the original command and complete diagnostic stream for every task."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONOPTIMIZE="0")
    log = output / (name+".txt")
    with log.open("w", encoding="utf-8", newline="\n") as f:
        for tool, *argv in sequence:
            exe = DEMO / (tool+".py")
            cmd = [sys.executable, "-B", str(exe), *map(str, argv)]
            print("$", subprocess.list2cmdline(cmd), file=f, flush=True)
            result = subprocess.run(cmd, cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(f"{name} returned {result.returncode}. Inspect {log}")
            print(file=f)
    print("PASS", name, flush=True)
    return sha(log)


def schedule(rom, dest, mode, blast):
    yield "budget", [("budget", rom, "--json", dest/"budget.json")]
    yield "music", [("music/check", rom)]
    if mode == "effects":
        yield "film", [("fx/check_film", rom, "--json", dest/"film.json")]
        yield "manta", [("geometry/check", rom, "--solo")]
        yield "shore", [("fx/check_launch", rom), ("fx/check_waterline", rom),
                        ("fx/check_waterline", rom, "--pal"), ("fx/check_wake", rom)]
        yield "road", [("fx/check_road", rom)]
        yield "inlet", [("geometry/check_inlet", rom)]
        if blast:
            yield "shadow", [("fx/check_waterline", rom, "--core", "blastem"),
                             ("fx/check_waterline", rom, "--core", "blastem", "--pal")]
        for name, options, tool, cases in LAB:
            directory = dest / name
            if name == "fracture" and blast:
                cases += ("--core blastem", "--core blastem --pal")
            yield name, [("build", *options.split(), "--sound", "--out", directory),
                         *((tool, directory, *arg.split()) for arg in cases)]
        return

    for tag, (core, pal) in CASES.items():
        if mode == "quick" and tag != "genesis_plus_gx":
            continue
        if core == "blastem" and not blast:
            continue
        region = ("--pal",) if pal else ()
        flags = ("--core", core, *region)
        loops = {"quick":1, "matrix":3, "endurance":10}[mode]
        yield "show_"+tag, [("check_show", rom, *flags, "--passes", loops,
                             "--colors", "--json", dest/f"show_{tag}.json")]
        if mode != "matrix":
            continue
        yield "pad_"+tag, [("check_pad", rom, *flags, "--cuts", "--reset", "--json", dest/f"pad_{tag}.json")]
        yield "solo_"+tag, [("check_solo", rom, *flags, "--play", "sweep", "loop", "high", "low", "hold",
                             "--json", dest/f"solo_{tag}.json")]
        if core == "genesis_plus_gx":
            hz = 50 if pal else 60
            yield f"dma{hz}", [("check_dma", rom, *region, "--setup", "--json", dest/f"dma{hz}.json")]
            yield f"live{hz}", [("music/check_live", rom, *region, "--loop")]
            for kind, buttons in [("idle", ""), ("high", "0-12400=B+Up"), ("low", "0-12400=B+Down")]:
                yield f"sat{hz}_{kind}", [("check_sat", rom, *region, "--pad", buttons,
                                          "--csv", dest/f"sat{hz}_{kind}.csv")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=ROOT/"out/undertow")
    which = parser.add_mutually_exclusive_group()
    which.add_argument("--matrix", action="store_true", help="three loops and five controller performances per system")
    which.add_argument("--effects", action="store_true", help="also build diagnostic cartridges for the reference renderers")
    which.add_argument("--endurance", action="store_true", help="ten uninterrupted loops, including 16-bit counter wraps")
    parser.add_argument("--blastem", action="store_true", help="add the pinned BlastEm core in both regions")
    parser.add_argument("--jobs", type=int, default=2, choices=range(1,9))
    args = parser.parse_args()
    folder = args.folder.resolve()
    mode = "endurance" if args.endurance else "matrix" if args.matrix else "effects" if args.effects else "quick"
    dest = folder / "checks" / mode
    dest.mkdir(parents=True, exist_ok=True)
    manifest = dict(mode=mode, sha256=sha(folder/"Undertow.md"), passed=False)
    report = dest / "results.json"

    def save():
        report.write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")

    save()
    cores = ["genesis_plus_gx"] if mode == "quick" else ["genesis_plus_gx", "picodrive"]
    if args.blastem and mode != "quick":
        cores.append("blastem")
    manifest["cores"] = {name: sha(library(name)) for name in cores}
    tasks = dict(schedule(folder, dest, mode, args.blastem))
    print(mode, len(tasks), "checks on", manifest["sha256"], flush=True)
    logs, failed = {}, []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        table = {pool.submit(run, dest, key, seq): key for key, seq in tasks.items()}
        for future in as_completed(table):
            try:
                logs[table[future]] = future.result()
            except Exception as exc:
                print("FAILED", exc, flush=True)
                failed.append(table[future])
    manifest["logs"] = dict(sorted(logs.items()))
    if sha(folder/"Undertow.md") != manifest["sha256"]:
        failed.append("cartridge changed during tests")
    manifest.update(passed=not failed, failed=sorted(failed))
    save()
    if failed:
        raise SystemExit("Check " + ", ".join(sorted(failed)))
    print("Verified", len(tasks), "checks.", report)


if __name__ == "__main__":
    main()
