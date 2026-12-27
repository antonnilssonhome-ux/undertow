"""A small tracker compiler for the cartridge's two sound processors.

The score is written in ticks (six per sixteenth). Notes, envelopes and bends
become changes to live chip registers. The only sampled sound is the drum kit.
"""
import math
from pathlib import Path
import random
import struct
import subprocess


HERE = Path(__file__).resolve().parent
FM_CLOCK = 7_670_453
PSG_CLOCK = 3_579_545
DRUM_HZ = PSG_CLOCK / 264
L, R, C = 0x80, 0x40, 0xc0
END = 128 * 96
KEY = 0x28
SIL = 0xdc
DRUM = 0xfe
REGISTERS = (
    [0x22, 0x27, KEY]
    + [r for r in range(0x30, 0xa0) if r % 4 != 3]
    + [r + i for r in (0xa0, 0xa4, 0xa8, 0xac, 0xb0, 0xb4) for i in range(3)]
)
assert len(REGISTERS) < 127
REG = {v: k << 1 for k, v in enumerate(REGISTERS)}
CH_ID = (0, 1, 2, 4, 5)
MIDI = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
SLOTS = (0, 8, 4, 12)  # musical operator order
KIT = {'kick': 0xe0, 'soft': 0xe2, 'knock': 0xe4, 'tap': 0xe6, 'mute1': 0xee,
       'snare': 0xf0, 'ghost': 0xf2, 'rim': 0xf4, 'clap': 0xf6, 'tick': 0xf8, 'mute2': 0xfe}


# Bars whose arrangement is bright already: Flight, Optics, Fracture, Trench, Reactor.
BUSY = frozenset((*range(8, 16), *range(48, 64), *range(72, 80), *range(96, 104)))


def midi(note):
    if not isinstance(note, str):
        return note
    return MIDI[note[0]] + {'': 0, '#': 1, 'b': -1}[note[1:-1]] + (int(note[-1]) + 1) * 12


def freq(n):
    return 440 * 2 ** ((n - 69) / 12)


def pitch(n):
    # Keep a typical C through B in one block. The chip latches the high
    # half of a pitch for the entire port, so always emit both halves.
    block = min(max(int(n) // 12 - 1, 0), 7)
    f = round(freq(n) * 144 * (1 << (21 - block)) / FM_CLOCK)
    return (block << 11) + min(f, 2047)


def kit(mix='original', bright=None):
    """Two signed sample lanes. Every sample and its decay are synthesized."""
    rng = random.Random(2612)
    sin = math.sin
    exp = math.exp
    tau = math.tau
    tanh = math.tanh
    warmth = {'original': 0, 'A': .5, 'B': 1}[mix]
    if bright:
        warmth = .35

    def make(kind, count):
        data = bytearray()
        lp = 0.0
        wave = 0.0
        for i in range(count):
            t = i / DRUM_HZ
            n = rng.uniform(-1, 1)
            lp += 0.42 * (n - lp)
            if kind == 'kick':
                # Extend the body and add harmonics for small speakers.
                wave += tau * (49 + 75*exp(-t*40) + 490*exp(-t*275)) / DRUM_HZ
                body = sin(wave) + .30*sin(2*wave+.2) + .13*sin(3*wave)*exp(-t*17)
                click = (.80*n + .7*sin(tau*1380*t))*exp(-t*420)
                val = 127*tanh(1.95*body + (1-.32*warmth)*click)*exp(-t*(3-.85*warmth))
            elif kind == 'snare':
                wave += tau * (182 + 172*exp(-t*171)) / DRUM_HZ
                drum = (sin(wave) + .37*sin(1.83*wave))*exp(-t*23)
                fizz = (n - .50*lp)*(1 + .22*sin(t*581))
                claps = sum(exp(-(t - d) * 120) for d in (0, .011, .022) if t >= d)
                val = 118*tanh(1.63*drum + (1-.33*warmth)*fizz*(1.35*exp(-t*20) + .75*claps))
            elif kind == 'knock':
                wave += tau * (122 + 288 * exp(-t * 90)) / DRUM_HZ
                val = 111 * tanh(1.4 * (sin(wave) + 0.42 * sin(2.07 * wave))) * exp(-t * 50)
            else:
                body = 0.65 * sin(tau * 1177 * t) + 0.45 * sin(tau * 790 * t)
                val = 106 * tanh(body + 0.7 * n) * exp(-t * 103)
            taper = .035 if kind in ('kick', 'snare') else .022
            val *= min((count - i) / (DRUM_HZ * taper), 1)
            # Zero ends a sample. Preserve the polarity near a zero crossing.
            data.append((round(val) or (1 if val > 0 else -1)) & 255)
        return bytes(data) + b'\0'

    return dict(kick=make('kick', 2570), snare=make('snare', 2340),
                knock=make('knock', 1040), rim=make('rim', 674))


def player(out, verify=False, mix='original', bright=None):
    code = bytes.fromhex((HERE / 'tide.hex').read_text())
    if verify:
        path = out / 'tide.bin'
        tool = HERE.parents[1] / 'toolchain' / 'SGDK' / 'bin' / 'sjasm.exe'
        subprocess.run([tool, HERE / 'tide.s80', path, out / 'tide.lst'], check=True)
        assert path.read_bytes() == code, 'Refresh tide.hex after changes to tide.s80'
    assert len(code) == 224 and code[SIL:] == b'\0\xff\0\0'
    image = bytearray(0x600)
    image[:len(code)] = code
    for i, register in enumerate(REGISTERS):
        image[0x100 + i*2:0x102 + i*2] = bytes([register, register])
    samples = kit(mix, bright)
    addresses = {'mute1': SIL, 'mute2': SIL}
    for drum, payload in samples.items():
        addresses[drum] = len(image)
        image += payload
    # Alternate velocities share storage. Start at the nearest zero crossing.
    for source, target, skip in (('kick', 'soft', 1250), ('kick', 'tap', 2040),
                                  ('snare', 'clap', 269), ('snare', 'ghost', 648),
                                  ('snare', 'tick', 1010)):
        data = samples[source]
        z = min(range(skip, skip+160), key=lambda i: abs((data[i]+128) % 256 - 128))
        addresses[target] = addresses[source] + z
    for drum, position in addresses.items():
        struct.pack_into('<H', image, KIT[drum], position)
    assert len(image) <= 8192
    assert all(0 not in v[:-1] and v[-1] == 0 for v in samples.values())
    return bytes(image)


def op(mult, tl, attack=31, d1=0, sl=0, d2=0, release=10, detune=0, scale=0):
    """Operator. tl is attenuation in steps of 0.75 dB."""
    return ((detune + 8 if detune < 0 else detune) << 4 | mult,
            tl, (scale << 6) | attack, d1, d2, (sl << 4) | release)


def patch(algorithm, feedback, *operators):
    assert len(operators) == 4
    carriers = ((3,), (3,), (3,), (3,), (1, 3), (1, 2, 3), (1, 2, 3), (0, 1, 2, 3))
    return (feedback << 3) | algorithm, operators, carriers[algorithm]


def packet(fm, psg):
    assert len(fm) <= 200 and len(psg) <= 11
    header = bytes(((min(15, len(fm)) << 4) | len(psg),))
    if len(fm) >= 15:
        header += bytes((len(fm),))
    return header + bytes(b for op in fm for b in op) + bytes(psg)


def c_data(name, data, kind='u8', exported=False):
    storage = '' if exported else 'static '
    body = '\n'.join('    ' + ','.join(map(str, data[i:i+32])) + ','
                     for i in range(0, len(data), 32))
    return f'{storage}const {kind} {name}[{len(data)}] = {{\n{body}\n}};\n'


class Song:
    def __init__(self, mix='original'):
        # Air has bright hats, sparkle has bright bells and blend has both.
        # All three start from the arrangement of mix B.
        self.bright = mix if mix in ('air', 'sparkle', 'blend') else None
        self.airy = mix in ('air', 'blend')
        self.shiny = mix in ('sparkle', 'blend')
        self.mix = 'B' if self.bright else mix
        self.hats = {}
        self.polished = {}
        self.fm = [dict() for _ in range(5)]
        self.tones = [dict() for _ in range(3)]
        self.noise = {}
        self.drums = [dict() for _ in range(END)]
        self.low = bytearray(END)
        self.high = bytearray(END)
        self.pump = bytearray(END)
        self.trim = bytearray(END)

    def accent(self, t, strength=12, length=12, bass=False):
        arr = self.low if bass else self.high
        for i in range(min(length, END-t)):
            arr[t+i] = max(arr[t+i], round(strength * (1 - i/length) ** 1.6))

    def drum(self, t, name):
        if t >= END:
            return
        self.drums[t][KIT[name] & 16] = KIT[name]
        if name == 'kick':
            self.accent(t, 15, 18, True)
            for i, att in enumerate((8, 8, 7, 5, 4, 3, 2, 2, 1, 1)):
                if t + i < END:
                    self.pump[t+i] = max(self.pump[t+i], att)
        elif name == 'soft':
            self.accent(t, 11, 12, True)
        elif name in ('knock', 'tap'):
            self.accent(t, 9, 9, True)
        elif name == 'snare':
            self.accent(t, 15, 16)
        elif not name.startswith('mute'):
            self.accent(t, 10, 8)

    def note(self, ch, t, duration, name, voice, level=0, pan=C, *,
             bend=0, slide=0, sweep=0, vib=0, breath=0, duck=0, shape=None,
             color=0, motion=None, lfo=0):
        """Pitch changes are in semitones, positive levels attenuate.

        bend is an initial offset falling to zero over slide ticks. sweep
        moves the entire note. shape and motion are extra volume and FM
        depth envelopes. duck is the amount of kick-driven attenuation.
        """
        if t >= END:
            return
        assert t >= 0 and duration > 0
        pitch0 = midi(name)
        if self.shiny and ch:
            voice = self.polish(voice, 1 if t//96 in BUSY else 2)

        def envelopes(i):
            n = pitch0 + sweep * i / duration
            if bend and i < slide:
                n += bend * (1 - i / slide) ** 2
            if vib and i >= 5:
                n += vib * min((i - 5) / 8, 1) * math.sin((i-5) * .555)
            a = level + self.trim[t+i]
            if breath:
                a += breath * i / duration
            if shape:
                a += shape(i)
            if duck:
                a += self.pump[t+i] * duck
            shade = color + (motion(i) if motion else 0)
            return pitch(n), round(a), round(shade)

        self.fm[ch][t] = duration, voice, pan | lfo, envelopes

    def split(self, t, duration, notes, *, levels=(22, 23, 24, 25), delays=(0, 0, 0, 0),
              glide=None, slide=12, pan=C, duck=0, attack=15, decay=5, release=8,
              breath=0, shape=None):
        """One channel, four independently pitched and keyed piano wires.

        A staggered entry can grow a chord from a single note. An initial
        bend can start on the preceding voicing and converge in four parts.
        """
        assert len(notes) == len(levels) == len(delays) == 4
        assert 0 < duration and t >= 0 and min(delays) == 0
        notes = tuple(map(midi, notes))
        bank = patch(7, 0, *(op(1, a, attack, decay, 2, 1, release) for a in levels))

        def envelopes(i):
            mask = sum(16 << k for k, delay in enumerate(delays) if i >= delay)
            pos = max(0, 1 - i/slide)**2
            pitches = tuple(pitch(n + (glide[k] * pos if glide else 0))
                            for k, n in enumerate(notes))
            att = self.trim[t+i] + self.pump[t+i]*duck + breath*i/duration
            return pitches, round(att + (shape(i) if shape else 0)), mask

        self.fm[2][t] = duration, bank, pan, envelopes

    def siren(self, t, duration, name, *, bend=0):
        """A vowel-like solo. Three bands open over a moving fundamental."""
        n = midi(name)
        bank = patch(7, 2, *(op(1, 0, 17, 0, 0, 0, 8) for _ in range(4)))
        # Select one harmonic near each resonance and keep it through the
        # portamento. Retracing the nearest harmonic per tick clicks on bends.
        partials = [0] + [12 * math.log2(max(2, round(centre/freq(n))))
                          for centre in (740, 1210, 2580)]

        def envelopes(i):
            curve = math.sin(min(i/14, (duration-i)/10, 1) * math.pi/2)
            mod = .19 * math.sin(i*.566) * min(1, max(0, i-6)/10)
            pos = n + mod + bend * max(0, 1-i/8)**2
            frequencies = tuple(pitch(pos+f) for f in partials)
            lift = {'air': 3, 'sparkle': 6, 'blend': 6}.get(self.bright, 0)
            levels = (12, 31 - 13*curve, 39 - lift*.6 - 17*curve, 51 - lift - 18*curve)
            return frequencies, tuple(round(v) for v in levels), 0xf0

        self.fm[2][t] = duration, bank, C, envelopes
        self.accent(t, 11, 24)

    def spiral(self, t, duration):
        """Continuously rising four-octave Shepard glissando, speeding up."""
        bank = patch(7, 0, *(op(1, 0, 27, 0, 0, 0, 10) for _ in range(4)))

        def envelopes(i):
            phase = i / duration
            shift = 2*phase + 2*phase*phase
            # Each wire wraps to the bottom only at minimum gain.
            bands = [(j + shift) % 4 for j in range(4)]
            frequencies = tuple(pitch(42 + 12*x) for x in bands)
            levels = tuple(round(15 + 8*(1-phase)
                                 - 16*math.log2(max(.015625, math.sin(x*math.pi/4))))
                           for x in bands)
            return frequencies, levels, 0xf0

        self.fm[2][t] = duration, bank, C, envelopes

    def impact(self, t, harmony):
        """One channel plays the beater, a delayed sub and two chord tones."""
        bank = patch(7, 0, *(op(1, 0, 31, 0, 0, 0, 12) for _ in range(4)))

        def envelopes(i):
            beater = (55, 48, 44, 41, 40, 39, 38)[min(i, 6)]
            freqs = tuple(map(pitch, (beater, *harmony[:3])))
            levels = ((3, 6, 9, 13, 17, 21, 28, 40, 60, 90)[min(i, 9)],
                      max(13, 25-i*3), max(23, 34-i*2), max(23, 34-i*2))
            return freqs, levels, 0xf0

        self.fm[2][t] = 23, bank, C, envelopes

    def tone(self, ch, t, duration, name, volume=10, fade=5, bend=0, vibrato=0):
        if t >= END:
            return
        assert t >= 0 and duration > 0
        self.tones[ch][t] = duration, midi(name), volume, fade, bend, vibrato

    def hiss(self, t, length, volume=8, fade=7, mode=0xe4, rise=0):
        if t >= END:
            return
        assert t >= 0 and length > 0
        self.noise[t] = length, mode, volume, fade, rise

    def polish(self, voice, amount):
        """Lift the bell overtones of a patch and leave its body alone."""
        if (voice, amount) not in self.polished:
            algorithm, operators, carriers = voice
            shiny = []
            for i, (tune, tl, *rest) in enumerate(operators):
                ratio = tune & 15
                if i in carriers:
                    tl -= (2 if ratio > 1 else 0) * amount
                else:
                    tl -= (4 if ratio > 2 else 1) * amount
                shiny.append((tune, max(0, tl), *rest))
            self.polished[voice, amount] = algorithm, tuple(shiny), carriers
        return self.polished[voice, amount]

    def hat(self, t, length, volume, fade, *, rise=0, period=5):
        """Noise clocked by the muted third oscillator, well above its own
        fastest rate. A period of 5 shifts at 22 kHz, against 7 kHz."""
        if t < END:
            self.hats[t] = min(length, END-t), max(0, volume), fade, rise, period

    def place_hats(self):
        """Give way to octave doublings and sweeps that need the oscillator."""
        busy = bytearray(END)
        for t, (length, _, volume, _, _, _) in self.tones[2].items():
            if volume < 15 or self.noise.get(t, (0, 0))[1] == 0xe7:
                busy[t:t+length] = b'\1' * len(busy[t:t+length])
        for t, (length, volume, fade, rise, period) in self.hats.items():
            if length > 48 and any(busy[t:t+length]):
                # Fit a long wave into the gaps between the star notes.
                a = t
                while a < t+length:
                    b = a
                    while b < t+length and not busy[b]:
                        b += 1
                    if b-a >= 16:
                        self.swell(a, b-a, volume, fade, (b-a)*2//5, period)
                    a = b+1
                continue
            if any(busy[t:t+length]):
                self.hiss(t, length, volume, fade, 0xe4, rise)
                continue
            self.swell(t, length, volume, fade, rise, period)

    def swell(self, t, length, volume, fade, rise, period):
        n = 69 + 12*math.log2(PSG_CLOCK / (32*period) / 440)
        self.tone(2, t, length, n, 15, 0)
        self.hiss(t, length, volume, fade, 0xe7, rise)

    def free(self, lane, t, length):
        """True if nothing on this noise or tone lane sounds in the span."""
        return not any(a < t+length and a+v[0] > t for a, v in lane.items())

    def fm_lane(self, channel, events):
        ops = self.fm[channel]
        part = channel // 3
        idx = channel % 3
        key = CH_ID[channel]
        regs = {}

        def write(t, r, value):
            if regs.get(r) != value:
                regs[r] = value
                events[t].append((REG[r] | part, value))

        times = sorted(ops)
        last_pitch = {}
        split_freq = (0xa9, 0xaa, 0xa8, 0xa2)
        for t, limit in zip(times, times[1:] + [END]):
            duration, (alg, operators, carriers), stereo, env = ops[t]
            stop = min(t + duration, limit, END)
            split = isinstance(env(0)[0], tuple)
            if channel == 2:
                write(t, 0x27, 0x40 if split else 0)
            write(t, 0xb0 + idx, alg)
            write(t, 0xb4 + idx, stereo)
            for s, operator in enumerate(operators):
                for j, value in enumerate(operator):
                    if j != 1:
                        write(t, 0x30 + j * 16 + SLOTS[s] + idx, value)
            playing = 0
            for cursor in range(t, stop):
                f, level, color = env(cursor - t)
                for s, operator in enumerate(operators):
                    offset = level[s] if isinstance(level, tuple) else (level if s in carriers else color)
                    tl = operator[1] + offset
                    write(cursor, 0x40 + SLOTS[s] + idx, max(0, min(127, tl)))
                # Special mode frequency ports in key-bit order. The order
                # has been verified with four isolated pitches on both cores.
                freqs = zip(split_freq, f) if split else ((0xa0+idx, f),)
                for r, freqnum in freqs:
                    if last_pitch.get(r) != freqnum:
                        events[cursor].extend(((REG[r+4] | part, freqnum >> 8),
                                               (REG[r] | part, freqnum & 255)))
                        last_pitch[r] = freqnum
                mask = color if split else 0xf0
                if mask != playing:
                    events[cursor].append((REG[KEY], key | mask))
                    playing = mask
            if stop < END:
                events[stop].append((REG[KEY], key))

    def psg_lane(self, ch, events):
        base = 0x80 + ch * 32
        notes = self.tones[ch] if ch != 3 else self.noise
        times = sorted(notes)
        last_period = 0
        last_volume = 15
        for t, limit in zip(times, times[1:] + [END]):
            length, n, att, decay, *mods = notes[t]
            stop = min(t + length, limit)
            if ch == 3:
                events[t].append(n)
            for i in range(stop - t):
                f = i / length
                if ch != 3:
                    bend, vib = mods
                    p = n + bend * f + vib * math.sin(i * 0.48)
                    period = min(1023, max(1, round(PSG_CLOCK / (32 * freq(p)))))
                    if period != last_period:
                        events[t+i].extend((base | (period & 15), period >> 4))
                        last_period = period
                    delta = round(decay * f)
                else:
                    rise = mods[0]
                    delta = round(decay * ((i-rise) / (length-rise))) if i >= rise else round((14-att) * (1-i/rise))
                value = max(0, min(15, att + delta + self.trim[t+i] * 3 // 8))
                if value != last_volume:
                    events[t+i].append(base | 16 | value)
                    last_volume = value
            if stop < limit and last_volume != 15:
                events[stop].append(base | 31)
                last_volume = 15

    def compile(self, out, verify=False, solo=None):
        import lead
        self.place_hats()
        fm = [[] for _ in range(END)]
        psg = [[] for _ in range(END)]
        fm[0].extend(((REG[0x22], 0x0b), (REG[0x27], 0)))
        for chan in range(5):
            if solo is None or '12345'[chan] in solo:
                self.fm_lane(chan, fm)
        for chan in range(4):
            if solo is None or 'abcn'[chan] in solo:
                self.psg_lane(chan, psg)
        score, keys = bytearray(), bytearray()
        key_index, after_key = [], []
        state = {}
        key_on = {}
        tone_state = [1023, 1023, 1023, 4]
        level = [15, 15, 15, 15]
        restore = []
        ch = 0
        peak = 0
        for t in range(END):
            hits = self.drums[t] if solo is None or 'd' in solo else {}
            for op, value in fm[t]:
                if op == REG[KEY]:
                    key_on[value & 7] = value
                else:
                    state[op] = value
            for b in psg[t]:
                if b & 128:
                    ch = (b >> 5) & 3
                    if b & 16:
                        level[ch] = b & 15
                    else:
                        tone_state[ch] = b & 15
                else:
                    tone_state[ch] |= b << 4
            restore.append((tone_state[1] << 4) | level[1])
            data = [(DRUM, cmd) for cmd in hits.values()] + fm[t]
            peak = max(peak, len(data))
            score += packet(data, psg[t])
            if t % 384:
                continue
            # Controller jumps get the current patch and re-key only held
            # notes. The playing stream never pays for a full patch restore.
            key_index.append(len(keys))
            after_key.append(len(score))
            base = [(REG[KEY], k) for k in CH_ID]
            base.extend(((DRUM, hits.get(0, KIT['mute1'])), (DRUM, hits.get(16, KIT['mute2']))))
            base.extend(state.items())
            base.extend((REG[KEY], v) for v in key_on.values() if v & 0xf0)
            tone = []
            for i, value in enumerate(tone_state):
                cmd = 0x80 | (i << 5)
                tone.append(cmd | (value & 15))
                if i < 3:
                    tone.append(value >> 4)
                tone.append(cmd | 0x10 | level[i])
            keys += packet(base, tone)

        # A PAL pair and every seek must fit one complete page pair.
        assert all(len(fm[t]) + len(fm[t+1]) + 4 < 255 for t in range(END-1))
        assert len(keys) <= 65535
        assert len(key_index) == 32
        pulses = bytes((l << 4) | h for l, h in zip(self.low, self.high))
        out.mkdir(exist_ok=True, parents=True)
        image = player(out, verify, self.mix, self.bright)
        assert len(image) % 2 == 0
        live, extra = lead.build(restore)
        # The two mailboxes fill at playback. Don't store or upload 1 KiB of zeros.
        text = ('/* Generated by demo/music/compose.py */\n'
                + c_data('tide', image[:0x200])
                + c_data('percussion', image[0x600:])
                + c_data('score_bytes', score)
                + c_data('keyframes', keys)
                + c_data('key_index', key_index, 'u16')
                + c_data('after_key', after_key, 'u32')
                + c_data('music_pulse', pulses, exported=True)
                + live)
        path = out / 'undertow_score.h'
        if not path.exists() or path.read_bytes() != text.encode('ascii'):
            path.write_bytes(text.encode('ascii'))
        size = len(image) - 1024 + len(score) + len(keys) + len(pulses) + len(after_key) * 6
        print(f'UNDERTOW music {size+extra:,} bytes / {len(score):,} score / {extra} live / {len(image)} Z80 / peak {peak} FM pairs')
