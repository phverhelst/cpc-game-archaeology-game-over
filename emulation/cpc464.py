"""A CPC 464 with its firmware: cpcarch.emu.CPC plus ROM paging.

The ROM images are not distributed; pass their path (caprice32's rom/cpc464.rom: OS then BASIC, 32 KB).

The simulator works on one flat 64 KB list, which is what the Z80 reads. When the lower ROM (&0000-&3FFF) or
the upper ROM (&C000-&FFFF) is paged in, the list holds the ROM there, and the RAM underneath is kept aside:
writes to those addresses go to the RAM kept aside, as on the real machine (the Z80 always writes to RAM).
Gate Array function 2 bits 2 and 3 disable the lower and upper ROMs; port &DFxx selects the upper ROM: BASIC
is ROM 0, and other ROMs can be given (AMSDOS as ROM 7); an empty slot answers with BASIC, as on the machine.
With a disk image, the floppy disc controller (emulation/fdc.py) answers at &FA7E, &FB7E and &FB7F.
"""
from cpcarch.emu import CPC, FRAME


class PagedMem(list):
    def __init__(self, ram, cpc):
        super().__init__(ram)
        self.cpc = cpc

    def __setitem__(self, a, v):
        if type(a) is int:
            c = self.cpc
            if a < 0x4000 and c.lower_on:
                c.ram_lo[a] = v
                return
            if a >= 0xC000 and c.upper_on:
                c.ram_hi[a - 0xC000] = v
                return
        list.__setitem__(self, a, v)


class CPC464(CPC):
    vsync_lines = 8

    def __init__(self, rom, ram=None, pc=0, sp=0xC000, lower_on=True, upper_on=True, roms=None, fdc=None):
        self.os_rom, self.basic_rom = list(rom[:16384]), list(rom[16384:32768])
        self.roms = {k: list(v) for k, v in (roms or {}).items()}
        self.rom_select, self.upper_rom = 0, self.basic_rom
        self.fdc = fdc
        self.lower_on = self.upper_on = False
        self.ram_lo, self.ram_hi = [0] * 16384, [0] * 16384
        mem = PagedMem(ram or [0] * 65536, self)
        CPC.__init__(self, [], pc, sp)          # sets up the devices; the simulator is rebuilt below
        from cpcarch.cpcsim import Simulator
        self.mem = mem
        self.sim = Simulator(self.mem, {"PC": pc, "SP": sp})
        self.R = self.sim.registers
        self.R[27] = 1
        self.sim.set_tracer(self)
        self.paging(lower_on, upper_on)

    def paging(self, lower_on, upper_on):
        m = self.mem
        if lower_on != self.lower_on:
            if lower_on:
                self.ram_lo = list.__getitem__(m, slice(0, 0x4000))
                list.__setitem__(m, slice(0, 0x4000), self.os_rom)
            else:
                list.__setitem__(m, slice(0, 0x4000), self.ram_lo)
            self.lower_on = lower_on
        if upper_on != self.upper_on:
            if upper_on:
                self.ram_hi = list.__getitem__(m, slice(0xC000, 0x10000))
                list.__setitem__(m, slice(0xC000, 0x10000), self.upper_rom)
            else:
                list.__setitem__(m, slice(0xC000, 0x10000), self.ram_hi)
            self.upper_on = upper_on

    def ram(self, a):
        """What RAM holds at a, whatever is paged in."""
        if a < 0x4000 and self.lower_on:
            return self.ram_lo[a]
        if a >= 0xC000 and self.upper_on:
            return self.ram_hi[a - 0xC000]
        return list.__getitem__(self.mem, a)

    def ram_image(self):
        return bytes(self.ram(a) for a in range(65536))

    def select_rom(self, n):
        self.rom_select = n
        new = self.roms.get(n, self.basic_rom)
        if new is not self.upper_rom:
            self.upper_rom = new
            if self.upper_on:
                list.__setitem__(self.mem, slice(0xC000, 0x10000), new)

    def write_port(self, registers, port, value, *a):
        if not port & 0x2000:
            self.select_rom(value)
        if self.fdc and not port & 0x0480:
            if port & 0x0100:
                if port & 1:
                    self.fdc.write(value)
            else:
                self.fdc.motor = value & 1
        super().write_port(registers, port, value, *a)
        if not port & 0x8000 and port & 0x4000 and value >> 6 == 2:
            self.paging(not value & 4, not value & 8)
            if value & 0x10:
                self.int_count_reset = True

    def read_port(self, registers, port, *a):
        if self.fdc and not port & 0x0480 and port & 0x0100:
            return self.fdc.read() if port & 1 else self.fdc.status()
        if not port & 0x0800 and (port >> 8) & 3 == 1:
            return 0xFE | (1 if (registers[25] + 512) % FRAME < self.vsync_lines * 256 else 0)
        return super().read_port(registers, port, *a)

    def screen_ram(self):
        """The 16 KB screen as RAM holds it (the screen is read from RAM even when the upper ROM is in)."""
        base = (self.crtc.get(12, 0x30) & 0x30) << 10
        return [self.ram(base + i) for i in range(16384)]


def render(scr, pal_hw, mode, path=None, scale=2):
    """Renders a 16 KB screen (80 bytes a line, 200 lines) in mode 0, 1 or 2 with a hardware palette."""
    from PIL import Image
    from cpcarch.cpcgfx import HW
    pal = [HW[c & 31] for c in pal_hw[:16]]
    img = Image.new('RGB', (640, 200))
    px = img.load()
    for y in range(200):
        for x in range(80):
            b = scr[(y % 8) * 0x800 + (y // 8) * 80 + x]
            if mode == 2:
                for i in range(8):
                    px[x * 8 + i, y] = pal[(b >> (7 - i)) & 1]
            elif mode == 1:
                for i in range(4):
                    p = ((b >> (7 - i)) & 1) | ((b >> (3 - i)) & 1) << 1
                    for k in range(2): px[x * 8 + i * 2 + k, y] = pal[p]
            else:
                for i in range(2):
                    p = (((b >> (7 - i)) & 1) | (((b >> (3 - i)) & 1) << 1) | (((b >> (5 - i)) & 1) << 2)
                         | (((b >> (1 - i)) & 1) << 3))
                    for k in range(4): px[x * 8 + i * 4 + k, y] = pal[p]
    img = img.resize((640, 400))
    if path: img.save(path)
    return img
