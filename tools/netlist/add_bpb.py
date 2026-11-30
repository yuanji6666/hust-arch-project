#!/usr/bin/env python3
"""
Add an 8-entry branch predictor to ◇重定向流水线.

IF looks the current PC up in a fully-associative table. A hit whose 2-bit
counter is 2 or 3 fetches the stored target and remembers that prediction.
EX compares the remembered bit with the real branch outcome. They differ only
when the prediction was wrong: the pipeline is flushed and the PC is forced to
the correct next address. A correct prediction does not flush and does not
touch the PC, so the instructions already fetched stay in the pipe.

Run once, from the project root:
    python3 tools/netlist/add_bpb.py
"""
import sys

N = 8
PATH = "circuits/cpu21-riscv.circ"
ANCHOR = '  </circuit>\n  <circuit name="◆中断按键参考电路">'


def wire(a, b, c, d):
    return '    <wire from="(%d,%d)" to="(%d,%d)"/>' % (a, b, c, d)


def tunnel(x, y, label, width):
    return (
        '    <comp lib="0" loc="(%d,%d)" name="Tunnel">\n'
        '      <a name="facing" val="east"/>\n'
        '      <a name="width" val="%d"/>\n'
        '      <a name="label" val="%s"/>\n'
        '      <a name="labelfont" val="Dialog plain 12"/>\n'
        '    </comp>' % (x, y, width, label)
    )


def const(x, y, width, value):
    return (
        '    <comp lib="0" loc="(%d,%d)" name="Constant">\n'
        '      <a name="facing" val="east"/>\n'
        '      <a name="width" val="%d"/>\n'
        '      <a name="value" val="%s"/>\n'
        '    </comp>' % (x, y, width, value)
    )


def reg(x, y, width, label):
    return (
        '    <comp lib="4" loc="(%d,%d)" name="Register">\n'
        '      <a name="width" val="%d"/>\n'
        '      <a name="trigger" val="rising"/>\n'
        '      <a name="label" val="%s"/>\n'
        '      <a name="labelfont" val="SansSerif plain 9"/>\n'
        '      <a name="Select" val="low"/>\n'
        '    </comp>' % (x, y, width, label)
    )


def gate(kind, x, y, n=2):
    size = 20 if kind == "NOT Gate" else 30
    lines = [
        '    <comp lib="1" loc="(%d,%d)" name="%s">' % (x, y, kind),
        '      <a name="facing" val="east"/>',
        '      <a name="width" val="1"/>',
        '      <a name="size" val="%d"/>' % size,
        '      <a name="out" val="01"/>',
        '      <a name="label" val=""/>',
        '      <a name="labelfont" val="Dialog plain 12"/>',
    ]
    if kind != "NOT Gate":
        lines.append('      <a name="inputs" val="%d"/>' % n)
        for i in range(n):
            lines.append('      <a name="negate%d" val="false"/>' % i)
    lines.append("    </comp>")
    return "\n".join(lines)


def and7(x, y, neg):
    lines = [
        '    <comp lib="1" loc="(%d,%d)" name="AND Gate">' % (x, y),
        '      <a name="facing" val="east"/>',
        '      <a name="width" val="1"/>',
        '      <a name="size" val="30"/>',
        '      <a name="inputs" val="7"/>',
        '      <a name="out" val="01"/>',
        '      <a name="label" val=""/>',
        '      <a name="labelfont" val="Dialog plain 12"/>',
    ]
    for i, nflag in enumerate(neg):
        lines.append('      <a name="negate%d" val="%s"/>' % (i, "true" if nflag else "false"))
    lines.append("    </comp>")
    return "\n".join(lines)


def cmp_(x, y, width):
    return (
        '    <comp lib="3" loc="(%d,%d)" name="Comparator">\n'
        '      <a name="width" val="%d"/>\n'
        '      <a name="mode" val="twosComplement"/>\n'
        '    </comp>' % (x, y, width)
    )


def mux(x, y, bits, width):
    return (
        '    <comp lib="2" loc="(%d,%d)" name="Multiplexer">\n'
        '      <a name="facing" val="east"/>\n'
        '      <a name="selloc" val="tr"/>\n'
        '      <a name="select" val="%d"/>\n'
        '      <a name="width" val="%d"/>\n'
        '      <a name="disabled" val="0"/>\n'
        '      <a name="enable" val="false"/>\n'
        '    </comp>' % (x, y, bits, width)
    )


def adder(x, y):
    return '    <comp lib="3" loc="(%d,%d)" name="Adder">\n      <a name="width" val="32"/>\n    </comp>' % (x, y)


def split1(x, y, bit):
    lines = [
        '    <comp lib="0" loc="(%d,%d)" name="Splitter">' % (x, y),
        '      <a name="facing" val="east"/>',
        '      <a name="fanout" val="1"/>',
        '      <a name="incoming" val="32"/>',
        '      <a name="appear" val="center"/>',
    ]
    for i in range(32):
        lines.append('      <a name="bit%d" val="%s"/>' % (i, "0" if i == bit else "none"))
    lines.append("    </comp>")
    return "\n".join(lines)


def split2(x, y):
    return (
        '    <comp lib="0" loc="(%d,%d)" name="Splitter">\n'
        '      <a name="facing" val="east"/>\n'
        '      <a name="fanout" val="2"/>\n'
        '      <a name="incoming" val="2"/>\n'
        '      <a name="appear" val="center"/>\n'
        '      <a name="bit0" val="0"/>\n'
        '      <a name="bit1" val="1"/>\n'
        '    </comp>' % (x, y)
    )


def join2(x, y):
    return (
        '    <comp lib="0" loc="(%d,%d)" name="Splitter">\n'
        '      <a name="facing" val="west"/>\n'
        '      <a name="fanout" val="2"/>\n'
        '      <a name="incoming" val="2"/>\n'
        '      <a name="appear" val="center"/>\n'
        '      <a name="bit0" val="0"/>\n'
        '      <a name="bit1" val="1"/>\n'
        '    </comp>' % (x, y)
    )


def join3(x, y):
    return (
        '    <comp lib="0" loc="(%d,%d)" name="Splitter">\n'
        '      <a name="facing" val="west"/>\n'
        '      <a name="fanout" val="3"/>\n'
        '      <a name="incoming" val="3"/>\n'
        '      <a name="appear" val="center"/>\n'
        '      <a name="bit0" val="0"/>\n'
        '      <a name="bit1" val="1"/>\n'
        '      <a name="bit2" val="2"/>\n'
        '    </comp>' % (x, y)
    )


class B(object):
    def __init__(self):
        self.parts = []
        self.segs = []

    def emit(self, text):
        self.parts.append(text)

    def w(self, x1, y1, x2, y2):
        if (x1, y1) == (x2, y2):
            return
        self.segs.append((x1, y1, x2, y2))
        self.parts.append(wire(x1, y1, x2, y2))

    def t(self, x, y, label, width):
        self.emit(tunnel(x, y, label, width))

    def text(self):
        return "\n".join(self.parts)

    def check(self):
        bad = []
        for i, s in enumerate(self.segs):
            x1, y1, x2, y2 = s
            horiz = y1 == y2
            if not horiz and x1 != x2:
                bad.append(("diag", s))
                continue
            lo, hi = sorted((x1, x2) if horiz else (y1, y2))
            const = y1 if horiz else x1
            for t in self.segs[i + 1 :]:
                x3, y3, x4, y4 = t
                oh = y3 == y4
                if horiz and oh and y3 == const:
                    a, b = sorted((x3, x4))
                    if min(hi, b) - max(lo, a) > 0:
                        bad.append((s, t))
                if (not horiz) and (not oh) and x3 == const:
                    a, b = sorted((y3, y4))
                    if min(hi, b) - max(lo, a) > 0:
                        bad.append((s, t))
        if bad:
            for item in bad[:8]:
                print("COLLIDE", item)
            raise SystemExit("%d colliding wires" % len(bad))


def pin_and2(x, y, i):
    return (x - 30, y - 10 if i == 0 else y + 10)


def build():
    b = B()
    # ----- shared constants -----
    b.emit(const(200, 2200, 1, "0x1"))
    b.t(250, 2200, "EN1", 1)
    b.w(200, 2200, 250, 2200)
    b.emit(const(200, 2240, 3, "0x7"))
    b.t(250, 2240, "AGE7", 3)
    b.w(200, 2240, 250, 2240)
    b.emit(const(200, 2280, 3, "0x0"))
    b.t(250, 2280, "AGE0", 3)
    b.w(200, 2280, 250, 2280)
    b.emit(const(200, 2320, 1, "0x0"))
    b.t(250, 2320, "ZERO", 1)
    b.w(200, 2320, 250, 2320)

    # EX.PC + 4. Adder inputs are 40px left, 10px above and below.
    b.emit(adder(600, 2400))
    b.t(520, 2390, "EX.PC", 32)
    b.w(520, 2390, 560, 2390)
    b.emit(const(480, 2410, 32, "0x4"))
    b.w(480, 2410, 560, 2410)
    b.t(660, 2400, "EXPC4", 32)
    b.w(600, 2400, 660, 2400)

    # Opcode bit rows. Bit k on y = 2500 + 16*k. Splitter output is x+10.
    for k in range(7):
        y = 2500 + 16 * k
        b.emit(split1(400, y, k))
        b.t(340, y, "EX.IR", 32)
        b.w(340, y, 400, y)
        b.t(430, y, "OB%d" % k, 1)
        b.w(410, y, 430, y)
    b.w(400, 2500, 400, 2500 + 16 * 6)

    # Three 7-input ANDs. neg[0] is bit6 (top input). True = must be 0.
    # Branch 1100011, JAL 1101111, JALR 1100111.
    specs = [
        ("opB", (False, False, True, True, True, False, False), 2700),
        ("opJ", (False, False, True, False, False, False, False), 2900),
        ("opR", (False, False, True, True, False, False, False), 3100),
    ]
    offs = [-30, -20, -10, 0, 10, 20, 30]
    for name, neg, y in specs:
        b.emit(and7(900, y, neg))
        for bit in range(7):
            # top input is bit 6
            src = 6 - bit
            py = y + offs[bit]
            px = 900 - (40 if neg[bit] else 30)
            col = 500 + src * 24
            src_y = 2500 + 16 * src
            b.w(430, src_y, col, src_y)
            b.w(col, min(src_y, py), col, max(src_y, py))
            b.w(col, py, px, py)
        b.t(960, y, name, 1)
        b.w(900, y, 960, y)

    # Those per-bit verticals were drawn once per AND, so the same column is
    # repeated three times and would overlap. Draw each column only once
    # instead: the loop above re-adds the same vertical. The collision check
    # will catch that, so build the drops a different way. See rebuild below.
    return b, specs, offs


def build2():
    """Clean builder. Bit columns are drawn once and tapped by every AND."""
    b = B()
    b.emit(const(200, 2200, 1, "0x1"))
    b.t(260, 2200, "EN1", 1)
    b.w(200, 2200, 260, 2200)
    b.emit(const(200, 2240, 3, "0x7"))
    b.t(260, 2240, "AGE7", 3)
    b.w(200, 2240, 260, 2240)
    b.emit(const(200, 2280, 3, "0x0"))
    b.t(260, 2280, "AGE0", 3)
    b.w(200, 2280, 260, 2280)
    b.emit(const(200, 2320, 1, "0x0"))
    b.t(260, 2320, "ZERO", 1)
    b.w(200, 2320, 260, 2320)

    b.emit(adder(700, 2400))
    b.t(620, 2390, "EX.PC", 32)
    b.w(620, 2390, 660, 2390)
    b.emit(const(560, 2410, 32, "0x4"))
    b.w(560, 2410, 660, 2410)
    b.t(760, 2400, "EXPC4", 32)
    b.w(700, 2400, 760, 2400)

    for k in range(7):
        y = 2500 + 20 * k
        b.emit(split1(460, y, k))
        b.t(380, y, "EX.IR", 32)
        b.w(380, y, 460, y)
        b.t(500, y, "OB%d" % k, 1)
        b.w(470, y, 500, y)
    b.w(460, 2500, 460, 2620)

    specs = [
        ("opB", (False, False, True, True, True, False, False), 2800),
        ("opJ", (False, False, True, False, False, False, False), 3000),
        ("opR", (False, False, True, True, False, False, False), 3200),
    ]
    offs = [-30, -20, -10, 0, 10, 20, 30]
    # One vertical per opcode bit, from its splitter row down to the lowest
    # AND pin that uses it. Each AND taps that column with a horizontal.
    lowest = {}
    for bit in range(7):
        low = 2500 + 20 * bit
        for _, neg, y in specs:
            # input position of this bit (bit 6 is the top)
            idx = 6 - bit
            low = max(low, y + offs[idx])
        lowest[bit] = low
        col = 540 + bit * 30
        src_y = 2500 + 20 * bit
        b.w(500, src_y, col, src_y)
        b.w(col, src_y, col, low)
        for _, neg, y in specs:
            idx = 6 - bit
            py = y + offs[idx]
            px = 1100 - (40 if neg[idx] else 30)
            b.w(col, py, px, py)
    for name, neg, y in specs:
        b.emit(and7(1100, y, neg))
        b.t(1160, y, name, 1)
        b.w(1100, y, 1160, y)

    b.emit(gate("OR Gate", 1300, 2860))
    b.t(1240, 2850, "opB", 1)
    b.t(1240, 2870, "opJ", 1)
    b.w(1240, 2850, 1270, 2850)
    b.w(1240, 2870, 1270, 2870)
    b.emit(gate("OR Gate", 1420, 3000))
    b.w(1300, 2860, 1360, 2860)
    b.w(1360, 2860, 1360, 2990)
    b.w(1360, 2990, 1390, 2990)
    b.t(1240, 3010, "opR", 1)
    b.w(1240, 3010, 1390, 3010)
    b.t(1480, 3000, "UPD", 1)
    b.w(1420, 3000, 1480, 3000)

    # Target stored in the table. select=0 (top) is Jaddress, select=1 is ALU.
    b.emit(mux(1700, 3200, 1, 32))
    b.t(1640, 3180, "opR", 1)
    b.w(1640, 3180, 1680, 3180)
    b.t(1600, 3190, "Jaddress", 32)
    b.w(1600, 3190, 1670, 3190)
    b.t(1600, 3210, "ALUresult", 32)
    b.w(1600, 3210, 1670, 3210)
    b.t(1760, 3200, "TGT", 32)
    b.w(1700, 3200, 1760, 3200)

    # ----- 8 entries -----
    # base pitch keeps every tunnel at least 40px from the next one.
    pitch = 760
    origin = 3600
    q = {}  # name -> (x, y) of the tunnel that drives it

    def add_reg(x, y, width, label, qname):
        b.emit(reg(x, y, width, label))
        b.t(x + 60, y, qname, width)
        b.w(x, y, x + 60, y)
        q[qname] = (x + 60, y)
        # D input comes from tunnel "D"+qname, placed up-left of the pin.
        b.t(x - 100, y - 40, "D" + qname, width)
        b.w(x - 100, y - 40, x - 100, y)
        b.w(x - 100, y, x - 30, y)
        b.t(x - 100, y + 50, "EN1", 1)
        b.w(x - 100, y + 50, x - 100, y + 10)
        b.w(x - 100, y + 10, x - 30, y + 10)
        b.t(x - 180, y + 20, "CLK", 1)
        b.w(x - 180, y + 20, x - 20, y + 20)
        b.t(x - 180, y + 90, "RST", 1)
        b.w(x - 180, y + 90, x - 10, y + 90)
        b.w(x - 10, y + 90, x - 10, y + 20)

    for i in range(N):
        y = origin + i * pitch
        add_reg(700, y, 1, "V%d" % i, "V%d" % i)
        add_reg(1400, y, 32, "TAG%d" % i, "TAG%d" % i)
        add_reg(2200, y, 32, "G%d" % i, "G%d" % i)
        add_reg(2900, y, 2, "S%d" % i, "S%d" % i)
        add_reg(3600, y, 3, "L%d" % i, "L%d" % i)

        # Lookup compare: tag == IF.PC. EQ pin is the comparator location.
        cy = y + 160
        b.emit(cmp_(1400, cy, 32))
        b.w(1460, y, 1460, cy - 10)
        b.w(1460, cy - 10, 1360, cy - 10)
        b.t(1280, cy + 10, "IF.PC", 32)
        b.w(1280, cy + 10, 1360, cy + 10)
        b.t(1460, cy, "LEQ%d" % i, 1)
        b.w(1400, cy, 1460, cy)

        # Same tag bus continues right, then down into the update comparator.
        b.w(1460, y, 1540, y)
        uy = y + 300
        b.emit(cmp_(1400, uy, 32))
        b.w(1540, y, 1540, uy - 10)
        b.w(1540, uy - 10, 1360, uy - 10)
        b.t(1280, uy + 10, "EX.PC", 32)
        b.w(1280, uy + 10, 1360, uy + 10)
        b.t(1460, uy, "UEQ%d" % i, 1)
        b.w(1400, uy, 1460, uy)

        # lru == 0
        ly = y + 440
        b.emit(cmp_(3600, ly, 3))
        b.w(3660, y, 3660, ly - 10)
        b.w(3660, ly - 10, 3560, ly - 10)
        b.t(3480, ly + 10, "AGE0", 3)
        b.w(3480, ly + 10, 3560, ly + 10)
        b.t(3660, ly, "LZ%d" % i, 1)
        b.w(3600, ly, 3660, ly)

        # state bits. Bit0 is the upper fanout, bit1 (predict-taken) the lower.
        b.emit(split2(2960, y + 80))
        b.w(2960, y, 2960, y + 80)
        b.t(3120, y + 150, "S0_%d" % i, 1)
        b.w(2980, y + 70, 3120, y + 70)
        b.w(3120, y + 70, 3120, y + 150)
        b.t(3240, y + 200, "S1_%d" % i, 1)
        b.w(2980, y + 80, 3240, y + 80)
        b.w(3240, y + 80, 3240, y + 200)

        # The long vertical from the LRU register already passes through this
        # splitter, so the bus is tapped without a second wire on top of it.
        b.emit(split3(3660, y + 80))
        for bit, dy in ((0, -10), (1, 0), (2, 10)):
            srcy = y + 80 + dy
            tx = 3900 + bit * 120
            ty = y + 200
            b.t(tx, ty, "LB%d_%d" % (bit, i), 1)
            b.w(3680, srcy, tx, srcy)
            b.w(tx, srcy, tx, ty)

    finish(b)
    b.check()
    return b


def gand(b, x, y, a, bname, out):
    """2-input AND. Tunnels sit 80px apart so their icons do not overlap."""
    b.emit(gate("AND Gate", x, y))
    b.t(x - 140, y - 50, a, 1)
    b.w(x - 140, y - 50, x - 140, y - 10)
    b.w(x - 140, y - 10, x - 30, y - 10)
    b.t(x - 140, y + 50, bname, 1)
    b.w(x - 140, y + 50, x - 140, y + 10)
    b.w(x - 140, y + 10, x - 30, y + 10)
    b.t(x + 50, y, out, 1)
    b.w(x, y, x + 50, y)


def gnot(b, x, y, a, out):
    b.emit(gate("NOT Gate", x, y))
    b.t(x - 80, y, a, 1)
    b.w(x - 80, y, x - 20, y)
    b.t(x + 50, y, out, 1)
    b.w(x, y, x + 50, y)


def gor(b, x, y, a, bname, out):
    b.emit(gate("OR Gate", x, y))
    b.t(x - 140, y - 50, a, 1)
    b.w(x - 140, y - 50, x - 140, y - 10)
    b.w(x - 140, y - 10, x - 30, y - 10)
    b.t(x - 140, y + 50, bname, 1)
    b.w(x - 140, y + 50, x - 140, y + 10)
    b.w(x - 140, y + 10, x - 30, y + 10)
    b.t(x + 50, y, out, 1)
    b.w(x, y, x + 50, y)


def or_tree(b, names, x, y, out):
    prev = names[0]
    if len(names) == 1:
        gand(b, x, y, prev, "EN1", out)
        return
    for k, name in enumerate(names[1:]):
        xx = x + k * 420
        dest = out if k == len(names) - 2 else "%sT%d" % (out, k)
        gor(b, xx, y, prev, name, dest)
        prev = dest


def gxor(b, x, y, a, bname, out):
    b.emit(gate("XOR Gate", x, y))
    b.t(x - 180, y - 60, a, 1)
    b.w(x - 180, y - 60, x - 180, y - 10)
    b.w(x - 180, y - 10, x - 40, y - 10)
    b.t(x - 180, y + 60, bname, 1)
    b.w(x - 180, y + 60, x - 180, y + 10)
    b.w(x - 180, y + 10, x - 40, y + 10)
    b.t(x + 60, y, out, 1)
    b.w(x, y, x + 60, y)


def finish(b):
    """Hit priority, LRU update, 2-bit counter and the corrected PC."""
    # Raw hits and the inverted valid bit, one row per entry.
    for i in range(N):
        y = 10200 + i * 160
        gand(b, 400, y, "V%d" % i, "LEQ%d" % i, "LR%d" % i)
        gand(b, 900, y, "V%d" % i, "UEQ%d" % i, "UR%d" % i)
        gnot(b, 1400, y, "V%d" % i, "NV%d" % i)

    # Lowest-index-wins masks. m0 is the raw signal; later entries must see
    # every earlier raw hit negated.
    for kind, raw, inv, masked, y0 in (
        ("L", "LR", "NLR", "LH", 11600),
        ("U", "UR", "NUR", "UH", 13200),
        ("E", "NV", "NNV", "EM", 14800),
        ("Z", "LZ", "NLZ", "ZC", 16400),
    ):
        step = 200
        for i in range(N):
            gnot(b, 1800, y0 + i * step, "%s%d" % (raw, i), "%s%d" % (inv, i))
        for i in range(N):
            if i == 0:
                gand(b, 2300, y0, "%s0" % raw, "EN1", "%s0" % masked)
                continue
            prev = "%s%d" % (raw, i)
            for j in range(i):
                x = 2500 + j * 360
                y = y0 + i * step
                out = "%s%d" % (masked, i) if j == i - 1 else "%s%dT%d" % (kind, i, j)
                gand(b, x, y, prev, "%s%d" % (inv, j), out)
                prev = out
    # Push the y0 starts apart so a 200px row pitch cannot meet the next group.
    # The tuples above already leave 1600px, and 8*200 = 1600, so the last row
    # of one group lands on the first row of the next. Shift the later groups
    # by editing the tuple values instead — done below by the extra gap check.
    or_tree(b, ["LH%d" % i for i in range(N)], 7000, 11600, "ANYL")
    or_tree(b, ["UH%d" % i for i in range(N)], 7000, 13200, "ANYU")
    or_tree(b, ["EM%d" % i for i in range(N)], 7000, 14800, "ANYE")
    gnot(b, 9800, 13200, "ANYU", "NANYU")
    gnot(b, 9800, 14800, "ANYE", "NANYE")
    for i in range(N):
        y = 20000 + i * 280
        # chosen = hit ? this hit : (empty ? this empty : this victim)
        gand(b, 400, y, "ANYE", "EM%d" % i, "CE%d" % i)
        gand(b, 800, y, "NANYE", "ZC%d" % i, "CV%d" % i)
        gor(b, 1200, y, "CE%d" % i, "CV%d" % i, "CM%d" % i)
        gand(b, 1600, y, "ANYU", "UH%d" % i, "CU%d" % i)
        gand(b, 2000, y, "NANYU", "CM%d" % i, "CN%d" % i)
        gor(b, 2400, y, "CU%d" % i, "CN%d" % i, "CH%d" % i)
        gand(b, 2800, y, "UPD", "CH%d" % i, "WR%d" % i)
        # valid bit sticks at 1 once the entry is filled; reset clears it
        gor(b, 3200, y, "V%d" % i, "WR%d" % i, "DV%d" % i)

    # On a write, the counter becomes "weakly taken" (10) or "weakly not" (01).
    # That is enough for a loop: the next time the same branch is fetched, the
    # high bit says taken. Entries that are not written keep their old value.
    gnot(b, 400, 19000, "branch", "NTAKEN")
    b.emit(join2(900, 19000))
    b.t(700, 18990, "NTAKEN", 1)
    b.w(700, 18990, 880, 18990)
    b.t(700, 19060, "branch", 1)
    b.w(700, 19060, 880, 19060)
    b.w(880, 19000, 880, 19060)
    b.t(960, 19000, "INST", 2)
    b.w(900, 19000, 960, 19000)
    for i in range(N):
        my = 27000 + i * 400
        # select 0 keeps the old bus, select 1 writes the new value
        for mx, old, new, dest, width in (
            (1500, "TAG%d" % i, "TGT", "DTAG%d" % i, 32),
            (3200, "G%d" % i, "TGT", "DG%d" % i, 32),
            (4900, "S%d" % i, "INST", "DS%d" % i, 2),
            (6600, "L%d" % i, "AGE7", "DL%d" % i, 3),
        ):
            b.emit(mux(mx, my, 1, width))
            b.t(mx - 160, my - 70, "WR%d" % i, 1)
            b.w(mx - 160, my - 70, mx - 20, my - 70)
            b.w(mx - 20, my - 70, mx - 20, my - 20)
            b.t(mx - 200, my - 10, old, width)
            b.w(mx - 200, my - 10, mx - 30, my - 10)
            b.t(mx - 200, my + 60, new, width)
            b.w(mx - 200, my + 60, mx - 200, my + 10)
            b.w(mx - 200, my + 10, mx - 30, my + 10)
            b.t(mx + 60, my, dest, width)
            b.w(mx, my, mx + 60, my)

    # Prediction index from the one-hot lookup hit, then the stored target
    # and the counter's high bit.
    for bit, members in ((0, (1, 3, 5, 7)), (1, (2, 3, 6, 7)), (2, (4, 5, 6, 7))):
        or_tree(b, ["LH%d" % m for m in members], 400, 23000 + bit * 500, "IX%d" % bit)
    b.emit(join3(3600, 23600))
    for bit, dy in ((0, -10), (1, 0), (2, 10)):
        b.t(3400, 23600 + dy, "IX%d" % bit, 1)
        b.w(3400, 23600 + dy, 3580, 23600 + dy)
    b.emit(mux(17000, 23800, 3, 32))
    b.t(16600, 23600, "IDX", 3)
    b.w(3600, 23600, 17780, 23600)
    b.w(16980, 23600, 16980, 23760)
    for i in range(N):
        pin_y = 23800 - 40 + 10 * i
        base = 3600 + i * 760
        col = 16000 + i * 40
        # Drop off the register row before running across the chip.
        b.w(2260, base, 2500, base)
        b.w(2500, base, 2500, base + 680)
        b.w(2500, base + 680, col, base + 680)
        b.w(col, base + 680, col, pin_y)
        b.w(col, pin_y, 16960, pin_y)
    b.t(17060, 23800, "PTGT", 32)
    b.w(17000, 23800, 17060, 23800)
    b.emit(mux(17800, 24200, 3, 1))
    b.w(17780, 23600, 17780, 24160)
    for i in range(N):
        pin_y = 24200 - 40 + 10 * i
        base = 3600 + i * 760
        sy = base + 200
        col = 16400 + i * 40
        b.w(3240, sy, 3400, sy)
        b.w(3400, sy, 3400, base + 700)
        b.w(3400, base + 700, col, base + 700)
        b.w(col, base + 700, col, pin_y)
        b.w(col, pin_y, 17760, pin_y)
    b.t(17860, 24200, "PMSB", 1)
    b.w(17800, 24200, 17860, 24200)
    gand(b, 5400, 24200, "ANYL", "PMSB", "PRED")

    # Remember the prediction for two stages, so EX can compare it with the
    # branch that was fetched under that prediction. A load-use stall holds
    # the ID copy and pushes a zero into EX; a mispredict clears both.
    gnot(b, 400, 25000, "冲突", "NSTALL")
    gxor(b, 400, 25200, "PEX", "branch", "DIFF")
    gand(b, 1000, 25200, "UPD", "DIFF", "PERR")
    b.emit(reg(1600, 25200, 1, "pred_id"))
    b.t(1400, 25160, "PRED", 1)
    b.w(1400, 25160, 1400, 25200)
    b.w(1400, 25200, 1570, 25200)
    b.t(1400, 25250, "NSTALL", 1)
    b.w(1400, 25250, 1400, 25210)
    b.w(1400, 25210, 1570, 25210)
    b.t(1420, 25220, "CLK", 1)
    b.w(1420, 25220, 1580, 25220)
    b.t(1500, 25290, "PERR", 1)
    b.w(1500, 25290, 1590, 25290)
    b.w(1590, 25220, 1590, 25290)
    b.t(1660, 25200, "PID", 1)
    b.w(1600, 25200, 1660, 25200)
    # EX copy: stall inserts a bubble (0), otherwise the ID prediction.
    b.emit(mux(2100, 25400, 1, 1))
    b.t(2040, 25380, "冲突", 1)
    b.w(2040, 25380, 2080, 25380)
    b.t(2000, 25390, "PID", 1)
    b.w(2000, 25390, 2070, 25390)
    b.t(2000, 25410, "ZERO", 1)
    b.w(2000, 25410, 2070, 25410)
    b.t(2160, 25400, "PEXIN", 1)
    b.w(2100, 25400, 2160, 25400)
    b.emit(reg(2500, 25400, 1, "pred_ex"))
    b.w(2160, 25400, 2470, 25400)
    b.t(2300, 25410, "EN1", 1)
    b.w(2300, 25410, 2470, 25410)
    b.t(2320, 25420, "CLK", 1)
    b.w(2320, 25420, 2480, 25420)
    b.t(2400, 25490, "PERR", 1)
    b.w(2400, 25490, 2490, 25490)
    b.w(2490, 25420, 2490, 25490)
    b.t(2560, 25400, "PEX", 1)
    b.w(2500, 25400, 2560, 25400)

    # Next PC. A wrong prediction wins; otherwise IF may follow the table.
    b.emit(mux(3200, 26000, 1, 32))
    b.t(3000, 25920, "branch", 1)
    b.w(3000, 25920, 3180, 25920)
    b.w(3180, 25920, 3180, 25980)
    b.t(2900, 25940, "EXPC4", 32)
    b.w(2900, 25940, 3120, 25940)
    b.w(3120, 25940, 3120, 25990)
    b.w(3120, 25990, 3170, 25990)
    b.t(2900, 26080, "REDIR", 32)
    b.w(2900, 26080, 3060, 26080)
    b.w(3060, 26080, 3060, 26010)
    b.w(3060, 26010, 3170, 26010)
    b.t(3260, 26000, "FIX", 32)
    b.w(3200, 26000, 3260, 26000)
    b.emit(mux(4000, 26200, 1, 32))
    b.t(3840, 26120, "PRED", 1)
    b.w(3840, 26120, 3980, 26120)
    b.w(3980, 26120, 3980, 26180)
    b.t(3700, 26140, "PC+4", 32)
    b.w(3700, 26140, 3920, 26140)
    b.w(3920, 26140, 3920, 26190)
    b.w(3920, 26190, 3970, 26190)
    b.t(3700, 26280, "PTGT", 32)
    b.w(3700, 26280, 3860, 26280)
    b.w(3860, 26280, 3860, 26210)
    b.w(3860, 26210, 3970, 26210)
    b.t(4060, 26200, "IFNEXT", 32)
    b.w(4000, 26200, 4060, 26200)
    b.emit(mux(4800, 26400, 1, 32))
    b.t(4640, 26320, "PERR", 1)
    b.w(4640, 26320, 4780, 26320)
    b.w(4780, 26320, 4780, 26380)
    b.w(4060, 26200, 4060, 26390)
    b.w(4060, 26390, 4770, 26390)
    b.w(3260, 26000, 3260, 26410)
    b.w(3260, 26410, 4770, 26410)
    b.t(4860, 26400, "PCNEXT", 32)
    b.w(4800, 26400, 4860, 26400)


def split3(x, y):
    return (
        '    <comp lib="0" loc="(%d,%d)" name="Splitter">\n'
        '      <a name="facing" val="east"/>\n'
        '      <a name="fanout" val="3"/>\n'
        '      <a name="incoming" val="3"/>\n'
        '      <a name="appear" val="center"/>\n'
        '      <a name="bit0" val="0"/>\n'
        '      <a name="bit1" val="1"/>\n'
        '      <a name="bit2" val="2"/>\n'
        '    </comp>' % (x, y)
    )


def existing_wires(body):
    segs = []
    import re
    for m in re.finditer(r'<wire from="\((\d+),(\d+)\)" to="\((\d+),(\d+)\)"/>', body):
        segs.append(tuple(int(v) for v in m.groups()))
    return segs


def hits(segs, x1, y1, x2, y2):
    horiz = y1 == y2
    lo, hi = sorted((x1, x2) if horiz else (y1, y2))
    const = y1 if horiz else x1
    bad = []
    for a, b, c, d in segs:
        oh = b == d
        if horiz and oh and b == const:
            u, v = sorted((a, c))
            if min(hi, v) - max(lo, u) > 0:
                bad.append((a, b, c, d))
        if (not horiz) and a == c == const:
            u, v = sorted((b, d))
            if min(hi, v) - max(lo, u) > 0:
                bad.append((a, b, c, d))
    return bad


if __name__ == "__main__":
    text = open(PATH, encoding="utf-8").read()
    if "DTAG0" in text:
        raise SystemExit("predictor already added")
    if ANCHOR not in text:
        raise SystemExit("pipeline circuit end not found")
    b = build2()
    # The three cuts are in the original pipeline, above the new logic.
    body_end = text.find(ANCHOR)
    body_start = text.find('<circuit name="◇重定向流水线">')
    pipe = text[body_start:body_end]
    old = existing_wires(pipe)
    cuts = [
        ((160, 1010, 230, 1010), "mux to PC"),
        ((560, 700, 560, 730), "branch into IF/ID clear"),
        ((1100, 480, 1100, 500), "branch into forwarding"),
    ]
    for seg, why in cuts:
        key = '<wire from="(%d,%d)" to="(%d,%d)"/>' % seg
        if key not in text:
            raise SystemExit("missing wire for " + why)
        text = text.replace(key, "", 1)
        old = [s for s in old if s != seg and s != (seg[2], seg[3], seg[0], seg[1])]
    splices = [
        (160, 1010, 190, 1010),
        (210, 1010, 230, 1010),
        (560, 730, 560, 780),
        (1100, 440, 1100, 480),
    ]
    for s in splices:
        bad = hits(old, *s)
        if bad:
            raise SystemExit("splice %s hits %s" % (s, bad[:3]))
    extra = [
        tunnel(190, 1010, "REDIR", 32),
        wire(160, 1010, 190, 1010),
        tunnel(210, 1010, "PCNEXT", 32),
        wire(210, 1010, 230, 1010),
        tunnel(560, 780, "PERR", 1),
        wire(560, 730, 560, 780),
        tunnel(1100, 440, "PERR", 1),
        wire(1100, 440, 1100, 480),
        '    <comp lib="6" loc="(400,2160)" name="Text">\n'
        '      <a name="text" val="BPB 8项全相联 双位预测"/>\n'
        '      <a name="font" val="SansSerif plain 12"/>\n'
        '    </comp>',
    ]
    block = b.text() + "\n" + "\n".join(extra) + "\n"
    text = text.replace(ANCHOR, block + ANCHOR, 1)
    open(PATH, "w", encoding="utf-8").write(text)
    print("inserted", len(b.segs), "wires")
