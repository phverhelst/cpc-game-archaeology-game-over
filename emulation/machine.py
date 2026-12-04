"""A CPC 464 with the DDI-1 disc interface: the firmware, BASIC, AMSDOS as ROM 7, and the floppy disc
controller reading a disk image (emulation/cpc464.py, emulation/fdc.py). Keys are typed as a person would.

The ROM images are not distributed: CPC464_ROM (OS then BASIC, 32 KB) and AMSDOS_ROM (16 KB), by default
cpc464.rom and amsdos.rom at the top of the repository.
"""
import os
from emulation.cpc464 import CPC464, render
from emulation.fdc import FDC
from emulation.keys import KEY

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROM = os.environ.get('CPC464_ROM', os.path.join(HERE, 'cpc464.rom'))
AMSDOS = os.environ.get('AMSDOS_ROM', os.path.join(HERE, 'amsdos.rom'))
ORIGINAL = os.path.join(HERE, 'original', 'Game_Over_UK_1987_Original.dsk')

# characters to keys (UK CPC keyboard)
SHIFTED = {'"': '2', '!': '1', '#': '3', '$': '4', '%': '5', '&': '6', "'": '7', '(': '8', ')': '9', '_': '0',
           '=': '-', '*': ':', '+': ';', '<': ',', '>': '.', '?': '/', '|': '@'}


def machine(dsk=ORIGINAL):
    c = CPC464(open(ROM, 'rb').read(), roms={7: open(AMSDOS, 'rb').read()}, fdc=FDC(open(dsk, 'rb').read()))
    c.run(4_000_000)                       # the firmware's start, AMSDOS's included, up to BASIC's "Ready"
    return c


def keys_for(ch):
    if ch == '\n':
        return ['return']
    if ch == ' ':
        return ['space']
    if ch in SHIFTED:
        return ['shift', SHIFTED[ch]]
    if ch.isupper():
        return ['shift', ch.lower()]
    return [ch]


def press(c, names, hold=60_000, after=60_000):
    c.keys = {KEY[k] for k in names}
    c.run(hold)
    c.keys = set()
    c.run(after)


def type_text(c, text):
    for ch in text:
        press(c, keys_for(ch))


def shot(c, path):
    return render(c.screen_ram(), c.pal, c.mode, path)


def save(c, path):
    """Saves the whole machine (RAM, registers, paging, ROM selection, video, FDC head) to a pickle."""
    import pickle
    st = {'ram_flat': bytes(list.__getitem__(c.mem, slice(0, 65536))), 'lo': c.ram_lo, 'hi': c.ram_hi,
          'lower_on': c.lower_on, 'upper_on': c.upper_on, 'rom_select': c.rom_select, 'R': list(c.R),
          'pal': list(c.pal), 'mode': c.mode, 'crtc': dict(c.crtc), 'next_int': c.next_int, 'ppi_c': c.ppi_c,
          'pen': c.pen, 'fdc_pcn': c.fdc.pcn if c.fdc else 0, 'slot_pal': [list(p) for p in c.slot_pal],
          'slot_mode': list(c.slot_mode)}
    pickle.dump(st, open(path, 'wb'))


def restore(path, dsk=ORIGINAL):
    import pickle
    st = pickle.load(open(path, 'rb'))
    c = CPC464(open(ROM, 'rb').read(), lower_on=False, upper_on=False, roms={7: open(AMSDOS, 'rb').read()},
               fdc=FDC(open(dsk, 'rb').read()))
    list.__setitem__(c.mem, slice(0, 65536), list(st['ram_flat']))
    c.ram_lo, c.ram_hi = list(st['lo']), list(st['hi'])
    c.rom_select = st['rom_select']
    c.upper_rom = c.roms.get(c.rom_select, c.basic_rom)
    c.lower_on, c.upper_on = st['lower_on'], st['upper_on']
    for i, v in enumerate(st['R']):
        c.R[i] = v
    c.pal, c.mode, c.crtc, c.next_int, c.ppi_c, c.pen = st['pal'], st['mode'], st['crtc'], st['next_int'], st['ppi_c'], st['pen']
    c.fdc.pcn = st['fdc_pcn']
    c.slot_pal, c.slot_mode = [list(p) for p in st['slot_pal']], list(st['slot_mode'])
    return c


def screenshot(c, path):
    from emulation.screen import render as crender
    return crender(c.ram_image(), c.crtc, c.pal, c.mode, path)
