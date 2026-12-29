"""Small single-cartridge libretro host for the Undertow test bench.

Each invocation gets its own temporary system, game and save directory.
Point UNDERTOW_CORES at a directory of libretro DLLs to run the tests.
"""
import ctypes as C
import hashlib
import os
from pathlib import Path
import shutil
import tempfile

import numpy as np


DEMO = Path(__file__).resolve().parent
ROOT = DEMO.parent
CORES = ROOT / "toolchain/retroarch/RetroArch-Win64/cores"
BLAST = ROOT / "out/undertow/extra/cores"
BLAST_HASH = "2b1aba46dbe9088ba55b8f4dc59d4e58f70d6ef03aaad04fad90539060bc5ba2"
RETROPAD = ("B", "Y", "Select", "Start", "Up", "Down", "Left", "Right", "A", "X", "L", "R")
PADS = {name: 1 << i for i, name in enumerate(RETROPAD)}
AUDIO = C.CFUNCTYPE(None, C.c_int16, C.c_int16)
BATCH = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)
VIDEO = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
ENV = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
POLL = C.CFUNCTYPE(None)
INPUT = C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)
LOG = C.CFUNCTYPE(None, C.c_int, C.c_char_p)


class Content(C.Structure):
    _fields_ = [("path", C.c_char_p), ("data", C.c_void_p), ("size", C.c_size_t), ("meta", C.c_char_p)]


class Format(C.Structure):
    _fields_ = [("name", C.c_char_p), ("version", C.c_char_p), ("suffixes", C.c_char_p),
                ("path_required", C.c_bool), ("block_extract", C.c_bool)]


class AV(C.Structure):
    _fields_ = [("base", C.c_uint * 2), ("limit", C.c_uint * 2), ("aspect", C.c_float),
                ("fps", C.c_double), ("rate", C.c_double)]


def library(name):
    if name not in ("genesis_plus_gx", "picodrive", "blastem"):
        raise ValueError(f"Unknown test core {name}")
    root = Path(os.environ["UNDERTOW_CORES"]) if "UNDERTOW_CORES" in os.environ else CORES
    dll = root / (name + "_libretro.dll")
    if name == "blastem" and not dll.exists():
        dll = BLAST / dll.name
    if not dll.is_file():
        raise FileNotFoundError(f"Set UNDERTOW_CORES to the folder containing {dll.name}")
    if name == "blastem" and hashlib.sha256(dll.read_bytes()).hexdigest() != BLAST_HASH:
        raise ValueError("Check BlastEm build provenance before updating the optional test pin")
    return dll.resolve()


def settings(name, pal):
    if name == "genesis_plus_gx":
        rows = (DEMO / "review/md.opt").read_text().splitlines()
        cfg = {k.strip(): v.strip().strip('"') for k, v in (r.split("=", 1) for r in rows if "=" in r)}
        if pal:
            cfg["genesis_plus_gx_region_detect"] = "pal"
    elif name == "picodrive":
        cfg = dict(picodrive_input1="6 button pad", picodrive_input2="3 button pad",
                   picodrive_frameskip="disabled", picodrive_renderer="accurate",
                   picodrive_overclk68k="disabled", picodrive_sprlim="disabled",
                   picodrive_sound_rate="44100", picodrive_fmchip="ym2612",
                   picodrive_fm_filter="off", picodrive_audio_filter="disabled",
                   picodrive_region="Europe" if pal else "Auto")
    else:
        # BlastEm's PAL auto border preserves 240 lines for 30-cell games.
        # Crop the eight border rows on each side of Undertow's 28 cells
        # in the core. This also aligns the callback with active video.
        cfg = (dict(blastem_region="E", blastem_force_region="on",
                    blastem_overscan_top="38", blastem_overscan_bottom="32") if pal else {})
    return {k.encode(): C.create_string_buffer(v.encode()) for k, v in cfg.items()}


def pad_button(core, name):
    """Map a three-button pad key to its RetroPad binding."""
    abc = {"A": "B", "B": "R", "C": "A"} if core == "blastem" else {"A": "Y", "B": "A", "C": "B"}
    return abc.get(name, name)


class Console:
    def __init__(self, folder, core="genesis_plus_gx", pal=False, *, model=None, system=None):
        folder = Path(folder).resolve()
        symbols = (folder / "symbol.txt").read_text().splitlines()
        self.syms = {p[2]: int(p[0], 16) & 65535 for r in symbols
                     if len(p := r.split()) == 3 and int(p[0], 16) >= 0xffff0000}
        self.options = settings(core, pal)
        if model is not None:
            if core!="blastem":
                raise ValueError("The model tests use BlastEm")
            self.options.update({k.encode(): C.create_string_buffer(v.encode()) for k,v in model.items()})
        self.system = C.create_string_buffer(str(system).encode()) if system is not None else None
        self.model_test = model is not None
        self.core = C.CDLL(str(library(core)))
        self.mask, self.fmt, self.pic = 0, 0, None
        self.open = self.loaded = False
        self.session = tempfile.TemporaryDirectory(prefix="core_", dir=folder)
        try:
            self._boot(folder)
            if bool(self.get("is_pal")) != pal:
                raise RuntimeError(f"Region mismatch. PAL flag {self.get('is_pal')}, {self.fps} Hz")
        except BaseException:
            self.quit()
            self.session.cleanup()
            raise

    def _boot(self, folder):
        directory = Path(self.session.name)
        rom = directory / "Undertow.md"
        shutil.copyfile(folder / rom.name, rom)
        self.path = C.create_string_buffer(str(directory).encode())
        self.logger = LOG(lambda level, fmt: None)
        self.callbacks = {
            "environment": ENV(self._environment), "video_refresh": VIDEO(self._picture),
            "audio_sample": AUDIO(lambda l, r: None), "audio_sample_batch": BATCH(lambda data, n: n),
            "input_poll": POLL(lambda: None), "input_state": INPUT(self._input)
        }
        lib = self.core
        for key, cb in self.callbacks.items():
            fn = getattr(lib, "retro_set_" + key)
            fn.argtypes, fn.restype = [type(cb)], None
        lib.retro_get_memory_data.argtypes, lib.retro_get_memory_data.restype = [C.c_uint], C.c_void_p
        lib.retro_get_memory_size.argtypes, lib.retro_get_memory_size.restype = [C.c_uint], C.c_size_t
        lib.retro_serialize_size.restype = C.c_size_t
        lib.retro_serialize.argtypes, lib.retro_serialize.restype = [C.c_void_p, C.c_size_t], C.c_bool
        lib.retro_load_game.argtypes, lib.retro_load_game.restype = [C.POINTER(Content)], C.c_bool
        lib.retro_set_environment(self.callbacks["environment"])
        lib.retro_init()
        self.open = True
        for key, cb in self.callbacks.items():
            if key != "environment":
                getattr(lib, "retro_set_" + key)(cb)
        info = Format()
        lib.retro_get_system_info(C.byref(info))
        self.version = b" ".join((info.name, info.version)).decode(errors="replace").strip()
        self.game = Content(str(rom).encode(), None, 0, None)
        if not info.path_required:
            source = rom.read_bytes()
            self.data = C.create_string_buffer(source, len(source))
            self.game.data, self.game.size = C.addressof(self.data), len(source)
        if not lib.retro_load_game(C.byref(self.game)):
            raise RuntimeError(f"{self.version} rejected {rom.name}")
        self.loaded = True
        av = AV()
        lib.retro_get_system_av_info(C.byref(av))
        self.fps, self.rate = av.fps, av.rate
        for port in (0, 1):
            lib.retro_set_controller_port_device(port, 1)
        ram = lib.retro_get_memory_data(2)
        if not ram or lib.retro_get_memory_size(2) < 65536:
            raise RuntimeError("Expected 64 KiB of work RAM")
        self._words = np.ctypeslib.as_array((C.c_uint16 * 32768).from_address(ram))
        # A modeled boot ROM runs before the cartridge vectors. The initial counter
        # could have any value on machines starting with randomized RAM.
        for field in range(600 if self.model_test else 90):
            self.step()
            if self.model_test:
                if not (0 < self.frame() < 12 and self.get("riff_length") in (160,192)
                        and not self.get("presents") and not self.get("fault")):
                    continue
            elif not self.frame():
                continue
            self.boot_fields = field+1
            return
        raise RuntimeError("The cartridge vertical counter did not start")

    def _environment(self, cmd, arg):
        # All backing strings and function pointers live for the full run.
        cmd &= 65535
        if cmd in (3, 17):  # CAN_DUPE, VARIABLE_UPDATE
            C.c_bool.from_address(arg).value = cmd == 3
        elif cmd in (9, 31):  # SYSTEM_DIRECTORY, SAVE_DIRECTORY
            directory = self.system if cmd == 9 and self.system is not None else self.path
            C.c_void_p.from_address(arg).value = C.addressof(directory)
        elif cmd == 10:  # SET_PIXEL_FORMAT
            self.fmt = C.c_int.from_address(arg).value
            return self.fmt in (0, 1, 2)
        elif cmd == 15:  # GET_VARIABLE, two char pointers
            key = C.c_char_p.from_address(arg).value
            if key not in self.options:
                return False
            C.cast(arg, C.POINTER(C.c_void_p))[1] = C.addressof(self.options[key])
        elif cmd == 27:  # LOG_INTERFACE
            C.c_void_p.from_address(arg).value = C.cast(self.logger, C.c_void_p).value
        else:
            return False
        return True

    def _picture(self, data, w, h, stride):
        if data:
            self.pic = (C.string_at(data, stride * h), w, h, stride)

    def _input(self, port, device, index, key):
        return (self.mask >> key) & 1 if port == 0 and device == 1 and key < 16 else 0

    def hold(self, names):
        self.mask = sum(PADS[key] for key in set(names))

    def get(self, name):
        return int(self._words[self.syms[name] // 2])

    def frame(self):
        i = self.syms["vtimer"] // 2
        return int(self._words[i]) << 16 | int(self._words[i + 1])

    def step(self):
        self.core.retro_run()
        return self.frame()

    def quit(self):
        if self.loaded:
            self.core.retro_unload_game()
            self.loaded = False
        if self.open:
            self.core.retro_deinit()
            self.open = False


open_core = Console
