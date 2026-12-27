"""Verify every visible bank during the uninterrupted Optics handoff."""

import numpy as np


class Shatter:
    """Read the actual VDP name tables, sprite addresses and tile data."""

    def __init__(self, rom, symbols, vram):
        def words(name, count=2048):
            return np.frombuffer(rom, ">u2", count=count, offset=symbols[name])

        self.front = words("optic_front")
        self.sky = words("optic_back")
        self.eye = words("fr_face")
        self.rim = words("fr_marks")
        self.arc = self.rim & 0x6000 == 0x6000
        self.a = vram[0xc000//2:0xd000//2]
        self.b = vram[0xe000//2:0xf000//2]
        self.sat = vram[0xf000//2:0xf000//2+67*4].reshape(67, 4)
        self.tiles = vram.reshape(2048, 16)
        self.sea = np.zeros_like(self.tiles)
        self.sea[769:1483] = words("optic_tiles", 714*16).reshape(-1, 16)
        self.camera = np.zeros_like(self.tiles)
        panels = words("fr_tiles", 1091*16).reshape(-1, 16)
        self.camera[1:1002] = panels[:1001]
        self.camera[1664:1754] = panels[1001:]
        self.frames = 0
        self.steps = set()
        self.samples = 0

    def backgrounds(self):
        """Check even the cells currently scrolled off the screen."""
        sky = np.array_equal(self.b, self.sky)
        assert sky or np.array_equal(self.b, self.eye)
        ids = np.unique(self.b & 2047)
        assert np.array_equal(self.tiles[ids], (self.sea if sky else self.camera)[ids])
        if np.array_equal(self.a, self.front):
            ids = np.unique(self.a & 2047)
            assert np.array_equal(self.tiles[ids], self.sea[ids])
            self.steps.add("coast")
        elif np.array_equal(self.a, self.rim):
            ids = np.unique(self.a & 2047)
            assert np.array_equal(self.tiles[ids], self.camera[ids])
            self.steps.add("ready")
        else:
            # Compare the actual engraving at its temporary addresses.
            actual = self.a[self.arc]
            final = self.rim[self.arc]
            assert np.all(self.a[~self.arc] == 0x8000)
            assert np.all((actual ^ final) & 0xf800 == 0)
            assert np.array_equal(self.tiles[actual & 2047], self.camera[final & 2047])
            self.steps.add("etched sky" if sky else "etched eye")

    def inspect(self, emu, work):
        t = emu.get("shown")
        if 1104 <= t < 1152:
            assert emu.get("on_screen")
            self.backgrounds()
            pieces = self.sat[3:27]
            y, _, pattern, x = pieces.T
            visible = (x > 96) & (x < 448) & (y > 96) & (y < 352)
            addresses = (pattern[:, None] & 2047) + np.arange(16)
            if not self.frames:
                assert visible.all()
                self.original = self.tiles[addresses].copy()
            assert np.array_equal(self.tiles[addresses[visible]], self.original[visible]), t
            self.survivors = pieces[visible].copy()
            self.frames += 1
            self.samples += int(visible.sum())
        elif self.frames and t == 0:
            assert emu.get("on_screen") and emu.get("entry_time") == 5760
            assert emu.get("primed_tick") == 0
            assert self.steps == {"coast", "etched sky", "etched eye", "ready"}
            assert len(self.survivors) == work[6500//2] == 6
            # The glass in Camera follows the 48-entry output SAT.
            saved = work[6308//2:6308//2+24].reshape(6, 4)
            assert np.array_equal(saved, self.survivors)
            assert np.array_equal(self.tiles[1:1002], self.camera[1:1002])
            assert np.array_equal(self.tiles[1664:1754], self.camera[1664:1754])
            print(self.frames, "continuous fields,", self.samples,
                  "visible shard checks, six live pieces at tick 5760")
            return True
        return False
