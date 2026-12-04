"""The sound effects of Game Over. There is no music during play: a small driver, called at every frame
flyback (50 Hz, from the interrupt handler at &7511), plays at most one effect per AY channel.

An effect is a list of 2-byte steps ended by &FF: [D][C]. D's high nibble is the volume, bit 2 asks for
noise, bits 0-1 are the tone period's high bits; C is its low byte. Each step lasts (speed + 1) frames,
the speed being poked into the driver by the caller (&8900 in part I, &8865 in part II).

    python3 tools/sfx.py 1 build/p1_play.state [build/sfx]    # list; with a folder, also renders WAV files
"""
import os, sys, struct, math, random
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); os.chdir(HERE)

# Effects: the three each part was seen starting during play (tools trace), and part I's others, read
# statically where they sit between the first ones.
EFFECTS = {
    1: {0x7174: 'seen on channel A', 0x71A6: 'not seen', 0x71CE: 'not seen', 0x7200: 'seen on channel B',
        0x7AC0: 'seen on channel C'},
    2: {0x2E4A: 'seen on channel A', 0x2F58: 'seen on channel B', 0x2E7C: 'seen on channel C'},
}
CLOCK, RATE = 1_000_000, 22050
VOL = [0, 0.0078, 0.011, 0.016, 0.023, 0.033, 0.047, 0.066, 0.094, 0.13, 0.19, 0.26, 0.37, 0.53, 0.75, 1.0]


def steps(ram, a):
    out = []
    while ram[a] != 0xFF and len(out) < 400:
        out.append((ram[a], ram[a + 1])); a += 2
    return out


def render(st, speed, path, noise_period=0x1F):
    """A plain AY model: square tone, 17-bit noise, logarithmic volume. One channel, as the step data asks
    (see analysis/SOUND.md for where the noise really goes)."""
    samples, phase, lfsr, nphase, out = [], 0.0, 1, 0.0, 0
    nfreq = CLOCK / (16 * noise_period)
    for d, c in st:
        period = ((d & 3) << 8 | c) or 1
        f, v, noise = CLOCK / (16 * period), VOL[d >> 4], bool(d & 4)
        for _ in range(int(RATE * (speed + 1) / 50)):
            phase = (phase + f / RATE) % 1.0
            nphase += nfreq / RATE
            while nphase >= 1:
                nphase -= 1
                lfsr = (lfsr >> 1) | (((lfsr ^ (lfsr >> 3)) & 1) << 16)
            tone = phase < 0.5
            bit = (lfsr & 1) if noise else 1
            samples.append(int(v * 12000 * (1 if (tone and bit) else -1)))
    with open(path, 'wb') as w:
        data = struct.pack('<%dh' % len(samples), *samples)
        w.write(b'RIFF' + struct.pack('<I', 36 + len(data)) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 1, RATE, RATE * 2, 2, 16)
                + b'data' + struct.pack('<I', len(data)) + data)


if __name__ == '__main__':
    from emulation.machine import restore
    part = int(sys.argv[1]); ram = restore(sys.argv[2]).ram_image()
    folder = sys.argv[3] if len(sys.argv) > 3 else None
    if folder:
        os.makedirs(folder, exist_ok=True)
    for a, note in EFFECTS[part].items():
        st = steps(ram, a)
        noise = sum(1 for d, c in st if d & 4)
        print('&%04X  %3d steps, %.2f s at speed 1, %d steps ask for noise, %s' % (a, len(st), len(st) * 2 / 50, noise, note))
        if folder:
            render(st, 1, os.path.join(folder, 'p%d_%04X.wav' % (part, a)))
