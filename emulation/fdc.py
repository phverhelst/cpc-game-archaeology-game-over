"""The CPC's floppy disc controller (NEC uPD765A) with one drive, reading an Extended DSK image as it is,
non-standard sector IDs and extra tracks included. Enough for AMSDOS and for loaders that call AMSDOS's
sector routines: Specify, Sense Drive Status, Recalibrate, Sense Interrupt Status, Seek, Read ID, Read Data.
Writing and formatting are refused (the image is never changed).

Ports: &FA7E motor (bit 0), &FB7E main status register, &FB7F data. The CPC does not connect the FDC's
terminal count: a multi-sector read ends at EOT with "end of cylinder" (ST0 abnormal, ST1 bit 7), which
AMSDOS expects.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
from dskinfo import tracks

RQM, DIO, EXM, CB = 0x80, 0x40, 0x20, 0x10
LENGTH = {0x03: 3, 0x04: 2, 0x07: 2, 0x08: 1, 0x0F: 3, 0x0A: 2, 0x06: 9, 0x0C: 9, 0x05: 9, 0x09: 9, 0x0D: 6, 0x02: 9,
          0x11: 9, 0x19: 9, 0x1D: 9}


class FDC:
    def __init__(self, dsk=None):
        self.tracks = {}
        if dsk:
            for tr, side, info, secs in tracks(dsk):
                if info and side == 0:
                    self.tracks[tr] = secs
        self.motor = 0
        self.pcn = 0                      # the head's cylinder
        self.cmd, self.result, self.data = [], [], []
        self.phase = 'command'
        self.int_pending = None           # (ST0, PCN) after Seek / Recalibrate
        self.index = 0                    # the next sector under the head, for Read ID
        self.log = []

    # ---------------------------------------------------------------- ports
    def status(self):
        if self.phase == 'command':
            return RQM | (CB if self.cmd else 0)
        if self.phase == 'exec':
            return RQM | DIO | EXM | CB
        return RQM | DIO | CB             # result

    def read(self):
        if self.phase == 'exec':
            v = self.data.pop(0)
            if not self.data:
                self.phase = 'result'
            return v
        if self.phase == 'result':
            v = self.result.pop(0)
            if not self.result:
                self.phase = 'command'
            return v
        return 0xFF

    def write(self, v):
        if self.phase != 'command':
            return
        self.cmd.append(v)
        op = self.cmd[0] & 0x1F
        if len(self.cmd) >= LENGTH.get(op, 1):
            c, self.cmd = self.cmd, []
            self.execute(c)

    # ---------------------------------------------------------------- commands
    def finish(self, result, data=None):
        self.result = list(result)
        if data:
            self.data = list(data)
            self.phase = 'exec'
        else:
            self.phase = 'result' if self.result else 'command'

    def st0(self, extra=0):
        return extra | 0x00                # drive 0, head 0

    def execute(self, c):
        op = c[0] & 0x1F
        self.log.append(('cmd', [hex(x) for x in c]))
        if op == 0x03:                     # Specify
            self.finish([])
        elif op == 0x04:                   # Sense Drive Status: ready, two-sided no, track 0
            self.finish([0x20 | (0x10 if self.pcn == 0 else 0) | 0x00])
        elif op == 0x07:                   # Recalibrate
            self.pcn = 0
            self.int_pending = (0x20, 0)
            self.finish([])
        elif op == 0x0F:                   # Seek
            self.pcn = c[2]
            self.int_pending = (0x20, self.pcn)
            self.finish([])
        elif op == 0x08:                   # Sense Interrupt Status
            if self.int_pending:
                st0, pcn = self.int_pending
                self.int_pending = None
                self.finish([st0, pcn])
            else:
                self.finish([0x80])
        elif op == 0x0A:                   # Read ID
            secs = self.tracks.get(self.pcn)
            if not secs:
                self.finish([0x40, 0x01, 0x00, 0, 0, 0, 0]); return
            s = secs[self.index % len(secs)]
            self.index += 1
            self.finish([self.st0(), 0, 0, s['c'], s['h'], s['r'], s['n']])
        elif op in (0x06, 0x0C):           # Read Data, Read Deleted Data
            C, H, R, N, EOT = c[2], c[3], c[4], c[5], c[6]
            skip = bool(c[0] & 0x20)       # SK: skip sectors of the other kind
            want_deleted = op == 0x0C
            secs = self.tracks.get(self.pcn, [])
            out = []
            while True:
                # the uPD765 matches the four bytes of the ID field (C, H, R and N): a sector whose ID
                # gives another size is not found
                s = next((s for s in secs if s['c'] == C and s['r'] == R and s['h'] == H and s['n'] == N), None)
                if s is None:              # sector not found
                    self.log.append(('missing', self.pcn, hex(R)))
                    self.finish([0x40, 0x04, 0x00, C, H, R, N], out); return
                deleted = bool(s['st2'] & 0x40)
                if deleted != want_deleted and skip:
                    pass                   # skipped, not transferred
                else:
                    out += list(s['data'][:128 << N])
                    if deleted != want_deleted:     # control mark: this sector is read, then the command ends
                        self.log.append(('control mark', self.pcn, hex(R)))
                        self.finish([0x40, s['st1'] & 0x7F, (s['st2'] & 0x7F) | 0x40, C, H, R, N], out); return
                    if s['st1'] & 0x20 or s['st2'] & 0x20:   # CRC error in the data: read, then the command ends
                        self.log.append(('data error', self.pcn, hex(R)))
                        self.finish([0x40, s['st1'] | 0x20, (s['st2'] & ~0x40 & 0xFF) | 0x20, C, H, R, N], out); return
                if R == EOT:               # end of cylinder: the CPC has no terminal count
                    self.finish([0x40, 0x80 | (s['st1'] & 0x5F), s['st2'] & 0x1F, C, H, R, N], out); return
                R = (R + 1) & 0xFF
        elif op in (0x05, 0x09, 0x0D):     # writes, format: write-protected
            self.finish([0x40, 0x02, 0x00, 0, 0, 0, 0])
        else:                              # invalid
            self.finish([0x80])
