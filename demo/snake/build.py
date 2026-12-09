#!/usr/bin/env python3
"""贪吃蛇。程序跑在课设单周期 CPU 的副本上，画面画到彩色液晶。

课上要交的 circuits/cpu21-riscv.circ 只读，不改。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "circuits" / "cpu21-riscv.circ"
DEST = ROOT / "demo" / "snake" / "snake.circ"

# 16x12 cells. Each cell is 7 pixels with a 1-pixel gap, so a cell is a solid block.
OX, OY = 0, 16
HEAD = (12 << 10) | (31 << 5) | 4
BODY = (2 << 10) | (16 << 5) | 2
FOOD = (31 << 10) | (4 << 5) | 2
HILITE = (31 << 10) | (31 << 5) | 16
DEAD = (31 << 10) | (8 << 5) | 4

REGS = {
    "zero": 0, "ra": 1, "t0": 5, "t1": 6, "t2": 7,
    "s0": 8, "s1": 9, "a0": 10, "a2": 12, "a3": 13, "a4": 14, "a5": 15,
    "a7": 17, "s2": 18, "s3": 19, "s4": 20, "s5": 21, "s6": 22, "s7": 23,
    "s8": 24, "s9": 25, "s10": 26, "s11": 27, "t3": 28, "t4": 29, "t5": 30, "t6": 31,
}


def reg(name):
    return name if isinstance(name, int) else REGS[name]


class Asm:
    def __init__(self):
        self.ops = []

    def label(self, name):
        self.ops.append(("label", name))

    def R(self, funct7, rs2, rs1, funct3, rd, opcode=0x33):
        self.ops.append(("R", funct7, rs2, rs1, funct3, rd, opcode))

    def I(self, imm, rs1, funct3, rd, opcode):
        self.ops.append(("I", imm, rs1, funct3, rd, opcode))

    def addi(self, rd, rs1, imm):
        self.I(imm, rs1, 0, rd, 0x13)

    def andi(self, rd, rs1, imm):
        self.I(imm, rs1, 7, rd, 0x13)

    def slli(self, rd, rs1, shamt):
        self.R(0, shamt, rs1, 1, rd, 0x13)

    def srli(self, rd, rs1, shamt):
        self.R(0, shamt, rs1, 5, rd, 0x13)

    def add(self, rd, rs1, rs2):
        self.R(0, rs2, rs1, 0, rd)

    def or_(self, rd, rs1, rs2):
        self.R(0, rs2, rs1, 6, rd)

    def lw(self, rd, imm, rs1):
        self.I(imm, rs1, 2, rd, 0x03)

    def sw(self, rs2, imm, rs1):
        self.ops.append(("S", imm, rs2, rs1, 2, 0x23))

    def B(self, funct3, rs1, rs2, label):
        self.ops.append(("B", funct3, rs1, rs2, label))

    def beq(self, rs1, rs2, label):
        self.B(0, rs1, rs2, label)

    def bne(self, rs1, rs2, label):
        self.B(1, rs1, rs2, label)

    def bgeu(self, rs1, rs2, label):
        self.B(7, rs1, rs2, label)

    def bltu(self, rs1, rs2, label):
        self.B(6, rs1, rs2, label)

    def jal(self, rd, label):
        self.ops.append(("J", rd, label))

    def jalr(self, rd, imm, rs1):
        self.I(imm, rs1, 0, rd, 0x67)

    def lui(self, rd, imm20):
        self.ops.append(("U", rd, imm20))

    def ecall(self):
        self.ops.append(("ECALL",))

    def li(self, rd, val):
        val &= 0xFFFFFFFF
        lo = val & 0xFFF
        if lo & 0x800:
            lo -= 0x1000
        hi = ((val - lo) >> 12) & 0xFFFFF
        self.lui(rd, hi)
        if lo:
            self.addi(rd, rd, lo)

    def encode(self):
        pc, labels, items = 0, {}, []
        for op in self.ops:
            if op[0] == "label":
                labels[op[1]] = pc
            else:
                items.append((pc, op))
                pc += 4
        return [self.enc(at, op, labels) for at, op in items]

    def enc(self, pc, op, labels):
        kind = op[0]
        if kind == "R":
            _, f7, rs2, rs1, f3, rd, opcode = op
            return ((f7 & 0x7F) << 25 | (reg(rs2) & 0x1F) << 20 | (reg(rs1) & 0x1F) << 15
                    | (f3 & 7) << 12 | (reg(rd) & 0x1F) << 7 | opcode) & 0xFFFFFFFF
        if kind == "I":
            _, imm, rs1, f3, rd, opcode = op
            imm &= 0xFFF
            return (imm << 20 | (reg(rs1) & 0x1F) << 15 | (f3 & 7) << 12
                    | (reg(rd) & 0x1F) << 7 | opcode) & 0xFFFFFFFF
        if kind == "S":
            _, imm, rs2, rs1, f3, opcode = op
            imm &= 0xFFF
            return (((imm >> 5) & 0x7F) << 25 | (reg(rs2) & 0x1F) << 20 | (reg(rs1) & 0x1F) << 15
                    | (f3 & 7) << 12 | (imm & 0x1F) << 7 | opcode) & 0xFFFFFFFF
        if kind == "B":
            _, f3, rs1, rs2, label = op
            off = labels[label] - pc
            bit = lambda n: (off >> n) & 1
            return (bit(12) << 31 | ((off >> 5) & 0x3F) << 25 | (reg(rs2) & 0x1F) << 20
                    | (reg(rs1) & 0x1F) << 15 | (f3 & 7) << 12 | ((off >> 1) & 0xF) << 8
                    | bit(11) << 7 | 0x63) & 0xFFFFFFFF
        if kind == "J":
            _, rd, label = op
            off = labels[label] - pc
            bit = lambda n: (off >> n) & 1
            return (bit(20) << 31 | ((off >> 1) & 0x3FF) << 21 | bit(11) << 20
                    | ((off >> 12) & 0xFF) << 12 | (reg(rd) & 0x1F) << 7 | 0x6F) & 0xFFFFFFFF
        if kind == "U":
            _, rd, imm20 = op
            return ((imm20 & 0xFFFFF) << 12) | ((reg(rd) & 0x1F) << 7) | 0x37
        if kind == "ECALL":
            return 0x73
        raise SystemExit("bad op " + kind)


def program():
    a = Asm()
    # s0 length, s1 dir (4 = waiting), s2 foodx, s3 foody, s4 score, s11 dead
    # s7 snake words at 0x400, packed x in the low byte and y in the next byte
    a.addi("s0", "zero", 3)
    a.addi("s1", "zero", 4)
    a.addi("s2", "zero", 12)
    a.addi("s3", "zero", 6)
    a.addi("s4", "zero", 0)
    a.addi("s11", "zero", 0)
    a.li("s5", 0x900)
    a.li("s6", 0x1000)
    a.addi("s7", "zero", 1024)
    for index, (x, y) in enumerate(((8, 6), (7, 6), (6, 6))):
        a.addi("t0", "zero", x | (y << 8))
        a.sw("t0", index * 4, "s7")
    a.addi("t0", "zero", -1)
    a.sw("t0", -16, "s7")

    a.label("loop")
    a.jal("ra", "draw")
    a.jal("ra", "show")
    a.bne("s11", "zero", "frozen")
    a.jal("ra", "delay")
    a.jal("ra", "keys")
    a.jal("ra", "step")
    a.jal("zero", "loop")

    a.label("frozen")
    a.jal("zero", "frozen")

    a.label("delay")
    a.addi("t0", "zero", 40)
    a.label("delay_loop")
    a.addi("t0", "t0", -1)
    a.bne("t0", "zero", "delay_loop")
    a.jalr("zero", 0, "ra")

    a.label("show")
    a.add("a0", "s4", "zero")
    a.addi("a7", "zero", 34)
    a.ecall()
    a.jalr("zero", 0, "ra")

    # a2,a3 grid cell, a0 color. One 7x7 block.
    a.label("square")
    a.sw("ra", -64, "s7")
    a.slli("t0", "a2", 3)
    a.add("a2", "t0", "zero")
    a.slli("t0", "a3", 3)
    a.addi("a3", "t0", OY)
    a.addi("a4", "zero", 7)
    a.addi("a5", "zero", 7)
    a.jal("ra", "rect")
    a.lw("t0", -64, "s7")
    a.jalr("zero", 0, "t0")

    # s9 = grid x, t6 = grid y. Two 2x2 black eyes, facing s1.
    a.label("paint_eyes")
    a.sw("ra", -48, "s7")
    a.addi("a4", "zero", 0)
    a.jal("ra", "eye_off")
    a.jal("ra", "eye_dot")
    a.addi("a4", "zero", 1)
    a.jal("ra", "eye_off")
    a.jal("ra", "eye_dot")
    a.lw("t0", -48, "s7")
    a.jalr("zero", 0, "t0")

    a.label("eye_dot")
    a.sw("ra", -32, "s7")
    a.slli("a2", "s9", 3)
    a.add("a2", "a2", "t2")
    a.slli("a3", "t6", 3)
    a.addi("a3", "a3", OY)
    a.add("a3", "a3", "t3")
    a.addi("a4", "zero", 2)
    a.addi("a5", "zero", 2)
    a.addi("a0", "zero", 0)
    a.jal("ra", "rect")
    a.lw("t0", -32, "s7")
    a.jalr("zero", 0, "t0")

    # a4 = 0 first eye, 1 second eye. ox in t2, oy in t3.
    a.label("eye_off")
    a.addi("t2", "zero", 4)
    a.addi("t3", "zero", 1)
    a.addi("t4", "zero", 2)
    a.bne("s1", "t4", "eo_not_left")
    a.addi("t2", "zero", 1)
    a.label("eo_not_left")
    a.addi("t4", "zero", 3)
    a.bne("s1", "t4", "eo_not_up")
    a.addi("t2", "zero", 1)
    a.addi("t3", "zero", 1)
    a.label("eo_not_up")
    a.addi("t4", "zero", 1)
    a.bne("s1", "t4", "eo_not_down")
    a.addi("t2", "zero", 1)
    a.addi("t3", "zero", 4)
    a.label("eo_not_down")
    a.beq("a4", "zero", "eo_ret")
    a.addi("t4", "zero", 1)
    a.beq("s1", "t4", "eo_addx")
    a.addi("t4", "zero", 3)
    a.beq("s1", "t4", "eo_addx")
    a.addi("t3", "t3", 3)
    a.jalr("zero", 0, "ra")
    a.label("eo_addx")
    a.addi("t2", "t2", 3)
    a.label("eo_ret")
    a.jalr("zero", 0, "ra")

    a.label("draw")
    a.addi("s8", "ra", 0)
    a.lw("t0", -16, "s7")
    a.addi("t1", "zero", -1)
    a.beq("t0", "t1", "draw_segs")
    a.andi("a2", "t0", 255)
    a.srli("a3", "t0", 8)
    a.andi("a3", "a3", 255)
    a.addi("a0", "zero", 0)
    a.jal("ra", "square")
    a.label("draw_segs")
    a.addi("s10", "zero", 0)
    a.label("draw_seg")
    a.bgeu("s10", "s0", "draw_food")
    a.slli("t0", "s10", 2)
    a.add("t0", "s7", "t0")
    a.lw("t1", 0, "t0")
    a.andi("s9", "t1", 255)
    a.srli("t6", "t1", 8)
    a.andi("t6", "t6", 255)
    a.li("a0", BODY)
    a.bne("s10", "zero", "seg_dead")
    a.li("a0", HEAD)
    a.label("seg_dead")
    a.beq("s11", "zero", "seg_paint")
    a.li("a0", DEAD)
    a.label("seg_paint")
    a.add("a2", "s9", "zero")
    a.add("a3", "t6", "zero")
    a.jal("ra", "square")
    a.bne("s10", "zero", "seg_next")
    a.bne("s11", "zero", "seg_next")
    a.jal("ra", "paint_eyes")
    a.label("seg_next")
    a.addi("s10", "s10", 1)
    a.jal("zero", "draw_seg")

    a.label("draw_food")
    a.add("a2", "s2", "zero")
    a.add("a3", "s3", "zero")
    a.li("a0", FOOD)
    a.jal("ra", "square")
    a.slli("a2", "s2", 3)
    a.addi("a2", "a2", 2)
    a.slli("a3", "s3", 3)
    a.addi("a3", "a3", OY + 2)
    a.addi("a4", "zero", 2)
    a.addi("a5", "zero", 2)
    a.li("a0", HILITE)
    a.jal("ra", "rect")
    a.jalr("zero", 0, "s8")

    # bit0 up, bit1 down, bit2 left, bit3 right. A live press wins.
    a.label("keys")
    a.lw("t0", 0, "s6")
    a.beq("t0", "zero", "keys_ret")
    a.andi("t1", "t0", 1)
    a.beq("t1", "zero", "key_down")
    a.addi("s1", "zero", 3)
    a.jal("zero", "keys_ret")
    a.label("key_down")
    a.andi("t1", "t0", 2)
    a.beq("t1", "zero", "key_left")
    a.addi("s1", "zero", 1)
    a.jal("zero", "keys_ret")
    a.label("key_left")
    a.andi("t1", "t0", 4)
    a.beq("t1", "zero", "key_right")
    a.addi("s1", "zero", 2)
    a.jal("zero", "keys_ret")
    a.label("key_right")
    a.andi("t1", "t0", 8)
    a.beq("t1", "zero", "keys_ret")
    a.addi("s1", "zero", 0)
    a.label("keys_ret")
    a.jalr("zero", 0, "ra")

    a.label("step")
    a.addi("t0", "zero", 4)
    a.beq("s1", "t0", "step_ret")
    a.addi("t0", "zero", -1)
    a.sw("t0", -16, "s7")
    a.addi("t2", "zero", 0)
    a.addi("t3", "zero", 0)
    a.beq("s1", "zero", "go_right")
    a.addi("t0", "zero", 1)
    a.beq("s1", "t0", "go_down")
    a.addi("t0", "zero", 2)
    a.beq("s1", "t0", "go_left")
    a.addi("t3", "zero", -1)
    a.jal("zero", "have_delta")
    a.label("go_right")
    a.addi("t2", "zero", 1)
    a.jal("zero", "have_delta")
    a.label("go_down")
    a.addi("t3", "zero", 1)
    a.jal("zero", "have_delta")
    a.label("go_left")
    a.addi("t2", "zero", -1)
    a.label("have_delta")
    a.lw("t0", 0, "s7")
    a.andi("t4", "t0", 255)
    a.srli("t5", "t0", 8)
    a.andi("t5", "t5", 255)
    a.add("t4", "t4", "t2")
    a.add("t5", "t5", "t3")
    a.addi("t0", "zero", 16)
    a.bgeu("t4", "t0", "hit")
    a.addi("t0", "zero", 12)
    a.bgeu("t5", "t0", "hit")
    a.addi("t6", "zero", 0)
    a.bne("t4", "s2", "no_food")
    a.bne("t5", "s3", "no_food")
    a.addi("t6", "zero", 1)
    a.label("no_food")
    a.addi("t0", "zero", 2)
    a.addi("t1", "s0", -1)
    a.beq("t6", "zero", "self_loop")
    a.addi("t0", "zero", 1)
    a.add("t1", "s0", "zero")
    a.label("self_loop")
    a.bgeu("t0", "t1", "self_clear")
    a.slli("t2", "t0", 2)
    a.add("t2", "s7", "t2")
    a.lw("t3", 0, "t2")
    a.andi("a2", "t3", 255)
    a.srli("a3", "t3", 8)
    a.andi("a3", "a3", 255)
    a.bne("a2", "t4", "self_next")
    a.beq("a3", "t5", "hit")
    a.label("self_next")
    a.addi("t0", "t0", 1)
    a.jal("zero", "self_loop")
    a.label("self_clear")
    a.bne("t6", "zero", "shift_start")
    a.addi("t0", "s0", -1)
    a.slli("t0", "t0", 2)
    a.add("t0", "s7", "t0")
    a.lw("t1", 0, "t0")
    a.sw("t1", -16, "s7")
    a.label("shift_start")
    a.add("t0", "s0", "zero")
    a.label("shift")
    a.beq("t0", "zero", "plant")
    a.addi("t3", "t0", -1)
    a.slli("t1", "t3", 2)
    a.add("t1", "s7", "t1")
    a.lw("t2", 0, "t1")
    a.slli("t1", "t0", 2)
    a.add("t1", "s7", "t1")
    a.sw("t2", 0, "t1")
    a.addi("t0", "t0", -1)
    a.jal("zero", "shift")
    a.label("plant")
    a.slli("t5", "t5", 8)
    a.add("t4", "t4", "t5")
    a.sw("t4", 0, "s7")
    a.beq("t6", "zero", "step_ret")
    a.addi("s0", "s0", 1)
    a.addi("s4", "s4", 1)
    a.addi("s9", "zero", 6)
    a.label("food_try")
    a.addi("s2", "s2", 5)
    a.andi("s2", "s2", 15)
    a.addi("s3", "s3", 3)
    a.addi("t0", "zero", 12)
    a.bltu("s3", "t0", "food_scan")
    a.addi("s3", "s3", -12)
    a.label("food_scan")
    a.addi("t0", "zero", 0)
    a.label("food_seg")
    a.bgeu("t0", "s0", "step_ret")
    a.slli("t1", "t0", 2)
    a.add("t1", "s7", "t1")
    a.lw("t2", 0, "t1")
    a.andi("t3", "t2", 255)
    a.srli("t2", "t2", 8)
    a.andi("t2", "t2", 255)
    a.bne("t3", "s2", "food_seg_next")
    a.bne("t2", "s3", "food_seg_next")
    a.addi("s9", "s9", -1)
    a.bne("s9", "zero", "food_try")
    a.jal("zero", "step_ret")
    a.label("food_seg_next")
    a.addi("t0", "t0", 1)
    a.jal("zero", "food_seg")
    a.label("hit")
    a.addi("s11", "zero", 1)
    a.label("step_ret")
    a.jalr("zero", 0, "ra")

    # a0 color, a2 x, a3 y, a4 w, a5 h. Waits until the painter finishes.
    a.label("rect")
    a.sw("a0", 0, "s5")
    a.add("t5", "a2", "zero")
    a.slli("t1", "a3", 7)
    a.or_("t5", "t5", "t1")
    a.slli("t1", "a4", 14)
    a.or_("t5", "t5", "t1")
    a.slli("t1", "a5", 21)
    a.or_("t5", "t5", "t1")
    a.sw("t5", 4, "s5")
    a.label("rect_poll")
    a.lw("t0", 8, "s5")
    a.bne("t0", "zero", "rect_poll")
    a.jalr("zero", 0, "ra")
    return a.encode()


# ---------------------------------------------------------------------------
# Circuit. The painter is the same one that draws 奶龙: one rectangle per store.
# ---------------------------------------------------------------------------

L = []


def emit(s):
    L.append(s)


def W(x1, y1, x2, y2):
    emit('    <wire from="(%d,%d)" to="(%d,%d)"/>' % (x1, y1, x2, y2))


def tunnel(x, y, name, width, facing="east", font=12):
    emit(
        "    <comp lib=\"0\" loc=\"(%d,%d)\" name=\"Tunnel\">\n"
        "      <a name=\"facing\" val=\"%s\"/>\n"
        "      <a name=\"width\" val=\"%d\"/>\n"
        "      <a name=\"label\" val=\"%s\"/>\n"
        "      <a name=\"labelfont\" val=\"Dialog plain %d\"/>\n"
        "    </comp>" % (x, y, facing, width, name, font)
    )


def const(x, y, width, value, name=None):
    emit(
        "    <comp lib=\"0\" loc=\"(%d,%d)\" name=\"Constant\">\n"
        "      <a name=\"facing\" val=\"east\"/>\n"
        "      <a name=\"width\" val=\"%d\"/>\n"
        "      <a name=\"value\" val=\"%s\"/>\n"
        "    </comp>" % (x, y, width, value)
    )
    if name:
        tunnel(x + 40, y, name, width)
        W(x, y, x + 40, y)


def text(x, y, s, size=16):
    emit(
        "    <comp lib=\"6\" loc=\"(%d,%d)\" name=\"Text\">\n"
        "      <a name=\"text\" val=\"%s\"/>\n"
        "      <a name=\"font\" val=\"SansSerif plain %d\"/>\n"
        "    </comp>" % (x, y, s, size)
    )


def gate(kind, x, y, n, width=1):
    neg = "".join('      <a name="negate%d" val="false"/>\n' % i for i in range(n))
    emit(
        "    <comp lib=\"1\" loc=\"(%d,%d)\" name=\"%s\">\n"
        "      <a name=\"facing\" val=\"east\"/>\n"
        "      <a name=\"width\" val=\"%d\"/>\n"
        "      <a name=\"size\" val=\"%d\"/>\n"
        "      <a name=\"inputs\" val=\"%d\"/>\n"
        "      <a name=\"out\" val=\"01\"/>\n"
        "%s    </comp>" % (x, y, kind, width, 20 if n == 1 else 30, n, neg)
    )


def AND(x, y, a, b, dst, width=1):
    gate("AND Gate", x, y, 2, width)
    tunnel(x - 70, y - 10, a, width)
    W(x - 70, y - 10, x - 30, y - 10)
    tunnel(x - 70, y + 10, b, width)
    W(x - 70, y + 10, x - 30, y + 10)
    tunnel(x + 30, y, dst, width)
    W(x, y, x + 30, y)


def OR(x, y, a, b, dst, width=1):
    gate("OR Gate", x, y, 2, width)
    tunnel(x - 70, y - 10, a, width)
    W(x - 70, y - 10, x - 30, y - 10)
    tunnel(x - 70, y + 10, b, width)
    W(x - 70, y + 10, x - 30, y + 10)
    tunnel(x + 30, y, dst, width)
    W(x, y, x + 30, y)


def NOT(x, y, src, dst):
    gate("NOT Gate", x, y, 1)
    tunnel(x - 60, y, src, 1)
    W(x - 60, y, x - 20, y)
    tunnel(x + 30, y, dst, 1)
    W(x, y, x + 30, y)


def cmp_eq(x, y, width, a, b, dst):
    emit(
        "    <comp lib=\"3\" loc=\"(%d,%d)\" name=\"Comparator\">\n"
        "      <a name=\"width\" val=\"%d\"/>\n"
        "      <a name=\"mode\" val=\"unsigned\"/>\n"
        "    </comp>" % (x, y, width)
    )
    tunnel(x - 80, y - 10, a, width)
    W(x - 80, y - 10, x - 40, y - 10)
    tunnel(x - 80, y + 10, b, width)
    W(x - 80, y + 10, x - 40, y + 10)
    tunnel(x + 30, y, dst, 1)
    W(x, y, x + 30, y)


def mux(x, y, width, sel, d0, d1, dst):
    emit(
        "    <comp lib=\"2\" loc=\"(%d,%d)\" name=\"Multiplexer\">\n"
        "      <a name=\"facing\" val=\"east\"/>\n"
        "      <a name=\"selloc\" val=\"tr\"/>\n"
        "      <a name=\"select\" val=\"1\"/>\n"
        "      <a name=\"width\" val=\"%d\"/>\n"
        "      <a name=\"disabled\" val=\"0\"/>\n"
        "      <a name=\"enable\" val=\"false\"/>\n"
        "    </comp>" % (x, y, width)
    )
    tunnel(x - 80, y - 40, sel, 1)
    W(x - 80, y - 40, x - 20, y - 40)
    W(x - 20, y - 40, x - 20, y - 20)
    tunnel(x - 80, y - 10, d0, width)
    W(x - 80, y - 10, x - 30, y - 10)
    tunnel(x - 80, y + 10, d1, width)
    W(x - 80, y + 10, x - 30, y + 10)
    tunnel(x + 30, y, dst, width)
    W(x, y, x + 30, y)


def adder(x, y, width, a, b, dst):
    emit(
        "    <comp lib=\"3\" loc=\"(%d,%d)\" name=\"Adder\">\n"
        "      <a name=\"width\" val=\"%d\"/>\n"
        "    </comp>" % (x, y, width)
    )
    tunnel(x - 80, y - 10, a, width)
    W(x - 80, y - 10, x - 40, y - 10)
    tunnel(x - 80, y + 10, b, width)
    W(x - 80, y + 10, x - 40, y + 10)
    tunnel(x + 40, y, dst, width)
    W(x, y, x + 40, y)
    const(x - 80, y - 50, 1, "0x0")
    W(x - 80, y - 50, x - 20, y - 50)
    W(x - 20, y - 50, x - 20, y - 20)


def add_reg(x, y, width, dname, qname, enname):
    emit(
        "    <comp lib=\"4\" loc=\"(%d,%d)\" name=\"Register\">\n"
        "      <a name=\"width\" val=\"%d\"/>\n"
        "      <a name=\"trigger\" val=\"rising\"/>\n"
        "      <a name=\"label\" val=\"%s\"/>\n"
        "      <a name=\"labelfont\" val=\"SansSerif plain 9\"/>\n"
        "      <a name=\"Select\" val=\"low\"/>\n"
        "    </comp>" % (x, y, width, qname)
    )
    tunnel(x + 40, y, qname, width)
    W(x, y, x + 40, y)
    tunnel(x - 80, y, dname, width)
    W(x - 80, y, x - 30, y)
    tunnel(x - 80, y + 10, enname, 1)
    W(x - 80, y + 10, x - 30, y + 10)
    tunnel(x - 80, y - 10, "NL0", 1)
    W(x - 80, y - 10, x - 30, y - 10)
    tunnel(x - 80, y + 20, "CLK", 1)
    W(x - 80, y + 20, x - 20, y + 20)
    tunnel(x - 40, y + 50, "NL0", 1)
    W(x - 40, y + 50, x - 10, y + 50)
    W(x - 10, y + 20, x - 10, y + 50)


def splitter_groups(x, y, incoming, groups):
    bits = ["none"] * incoming
    for gi, (lo, hi) in enumerate(groups):
        for b in range(lo, hi + 1):
            bits[b] = str(gi)
    body = "\n".join('      <a name="bit%d" val="%s"/>' % (i, bits[i]) for i in range(incoming))
    emit(
        "    <comp lib=\"0\" loc=\"(%d,%d)\" name=\"Splitter\">\n"
        "      <a name=\"facing\" val=\"east\"/>\n"
        "      <a name=\"fanout\" val=\"%d\"/>\n"
        "      <a name=\"incoming\" val=\"%d\"/>\n"
        "      <a name=\"appear\" val=\"center\"/>\n"
        "%s\n"
        "    </comp>" % (x, y, len(groups), incoming, body)
    )


def bit_extend(x, y, src, dst):
    emit(
        "    <comp lib=\"0\" loc=\"(%d,%d)\" name=\"Bit Extender\">\n"
        "      <a name=\"in_width\" val=\"1\"/>\n"
        "      <a name=\"out_width\" val=\"32\"/>\n"
        "      <a name=\"type\" val=\"sign\"/>\n"
        "    </comp>" % (x, y)
    )
    tunnel(x - 80, y, src, 1)
    W(x - 80, y, x - 40, y)
    tunnel(x + 40, y, dst, 32)
    W(x, y, x + 40, y)


def cpu_logic():
    L.clear()
    const(3600, 160, 1, "0x0", "NL0")
    const(3600, 200, 1, "0x1", "NL1")
    const(3600, 250, 32, "0x900", "NL_A900")
    const(3600, 290, 32, "0x904", "NL_A904")
    const(3600, 330, 32, "0x908", "NL_A908")
    const(3600, 370, 32, "0x1000", "NL_AKEY")
    const(3600, 420, 32, "0x1", "NL_ONE32")

    for bit, y, name in ((11, 500, "NL_B11"), (12, 560, "NL_B12")):
        body = "\n".join(
            '      <a name="bit%d" val="%s"/>' % (i, "0" if i == bit else "none") for i in range(32)
        )
        emit(
            "    <comp lib=\"0\" loc=\"(4200,%d)\" name=\"Splitter\">\n"
            "      <a name=\"facing\" val=\"east\"/>\n"
            "      <a name=\"fanout\" val=\"1\"/>\n"
            "      <a name=\"incoming\" val=\"32\"/>\n"
            "      <a name=\"appear\" val=\"center\"/>\n"
            "%s\n"
            "    </comp>" % (y, body)
        )
        tunnel(4140, y, "ALUresult", 32)
        W(4140, y, 4200, y)
        tunnel(4220, y, name, 1)
        W(4220, y, 4240, y)
    OR(4500, 520, "NL_B11", "NL_B12", "NL_HI")
    NOT(4800, 520, "NL_HI", "NL_NHI")
    AND(5100, 520, "MemWrite", "NL_NHI", "NL_RAMWE")

    cmp_eq(4500, 250, 32, "ALUresult", "NL_A900", "NL_C900")
    cmp_eq(4500, 330, 32, "ALUresult", "NL_A904", "NL_C904")
    cmp_eq(4500, 410, 32, "ALUresult", "NL_A908", "NL_C908")
    cmp_eq(4500, 640, 32, "ALUresult", "NL_AKEY", "NL_C1000")

    # Remember each direction until the program reads 0x1000.
    # If a finger is down right now, that live direction replaces the memory.
    AND(5200, 1500, "NL_C1000", "MemToReg", "NL_SEEND")
    add_reg(5800, 1500, 1, "NL_SEEND", "NL_SEEN", "NL1")
    NOT(5200, 1580, "NL_SEEN", "NL_NSEEN")

    dirs = (
        ("SN_BU", "0x1", 1800),
        ("SN_BD", "0x2", 2140),
        ("SN_BL", "0x4", 2480),
        ("SN_BR", "0x8", 2820),
    )
    for live, val, y in dirs:
        stick = live + "_S"
        const(3600, y, 32, val, live + "_K")
        AND(4700, y, stick, "NL_NSEEN", live + "_H")
        OR(5200, y, live, live + "_H", live + "_D")
        add_reg(5800, y, 1, live + "_D", stick, "NL1")
        OR(6500, y, live, stick, live + "_P")
        bit_extend(7200, y - 50, live, live + "_EL")
        AND(7800, y - 50, live + "_EL", live + "_K", live + "_R", 32)
        bit_extend(7200, y + 50, live + "_P", live + "_EP")
        AND(7800, y + 50, live + "_EP", live + "_K", live + "_M", 32)

    OR(8600, 1900, "SN_BU_R", "SN_BD_R", "SN_RAW_UD", 32)
    OR(8600, 2580, "SN_BL_R", "SN_BR_R", "SN_RAW_LR", 32)
    OR(9100, 2240, "SN_RAW_UD", "SN_RAW_LR", "SN_RAW", 32)
    OR(8600, 1980, "SN_BU_M", "SN_BD_M", "SN_MEM_UD", 32)
    OR(8600, 2660, "SN_BL_M", "SN_BR_M", "SN_MEM_LR", 32)
    OR(9100, 2320, "SN_MEM_UD", "SN_MEM_LR", "SN_MEM", 32)
    OR(8600, 1500, "SN_BU", "SN_BD", "SN_HUD")
    OR(8600, 1580, "SN_BL", "SN_BR", "SN_HLR")
    OR(9100, 1540, "SN_HUD", "SN_HLR", "SN_HELD")
    mux(9600, 2240, 32, "SN_HELD", "SN_MEM", "SN_RAW", "NL_BTN32")

    bit_extend(6400, 1200, "BUSY", "NL_BUSY32S")
    AND(7000, 1200, "NL_BUSY32S", "NL_ONE32", "NL_BUSY32", 32)
    mux(4500, 1100, 32, "NL_C908", "NL_RAMWORD", "NL_BUSY32", "NL_MID")
    mux(5000, 1100, 32, "NL_C1000", "NL_MID", "NL_BTN32", "NL_MDR")

    for name, y in (("SN_BU", 1000), ("SN_BD", 1040), ("SN_BL", 1080), ("SN_BR", 1120), ("BUSY", 1160)):
        emit(
            "    <comp lib=\"0\" loc=\"(3000,%d)\" name=\"Pin\">\n"
            "      <a name=\"facing\" val=\"east\"/>\n"
            "      <a name=\"output\" val=\"false\"/>\n"
            "      <a name=\"width\" val=\"1\"/>\n"
            "      <a name=\"tristate\" val=\"false\"/>\n"
            "      <a name=\"label\" val=\"%s\"/>\n"
            "    </comp>" % (y, name)
        )
        tunnel(3060, y, name, 1)
        W(3000, y, 3060, y)
    for name, y, width, src in (
        ("ADDR", 240, 32, "ALUresult"),
        ("CLK", 280, 1, "CLK"),
        ("WE", 320, 1, "MemWrite"),
        ("MD", 360, 32, "MDin"),
    ):
        emit(
            "    <comp lib=\"0\" loc=\"(1700,%d)\" name=\"Pin\">\n"
            "      <a name=\"facing\" val=\"west\"/>\n"
            "      <a name=\"output\" val=\"true\"/>\n"
            "      <a name=\"width\" val=\"%d\"/>\n"
            "      <a name=\"tristate\" val=\"false\"/>\n"
            "      <a name=\"label\" val=\"%s\"/>\n"
            "    </comp>" % (y, width, name)
        )
        tunnel(1640, y, src, width)
        W(1640, y, 1700, y)
    return "\n".join(L)


def painter():
    L.clear()
    const(1800, 80, 1, "0x0", "NL0")
    const(1800, 120, 1, "0x1", "NL1")
    const(1800, 160, 7, "0x0", "NL_Z7")
    const(1800, 200, 7, "0x1", "NL_ONE7")
    AND(2300, 200, "WE", "NL_C900", "NL_ENCOL")
    AND(2300, 280, "WE", "NL_C904", "NL_FIRE")
    const(1900, 260, 32, "0x900", "NL_A900")
    const(1900, 340, 32, "0x904", "NL_A904")
    cmp_eq(2100, 260, 32, "ADDR", "NL_A900", "NL_C900")
    cmp_eq(2100, 340, 32, "ADDR", "NL_A904", "NL_C904")
    add_reg(2700, 200, 16, "NL_COLD", "NL_COL", "NL_ENCOL")
    splitter_groups(2400, 200, 32, [(0, 15)])
    tunnel(2340, 200, "MD", 32)
    W(2340, 200, 2400, 200)
    tunnel(2420, 200, "NL_COLD", 16)
    W(2420, 200, 2460, 200)
    add_reg(2700, 360, 32, "MD", "NL_CMD", "NL_FIRE")
    splitter_groups(3100, 360, 32, [(0, 6), (7, 13), (14, 20), (21, 27)])
    tunnel(3040, 360, "NL_CMD", 32)
    W(3040, 360, 3100, 360)
    for name, dy in (("NL_X0", -20), ("NL_Y0", -10), ("NL_W", 0), ("NL_H", 10)):
        tunnel(3140, 360 + dy, name, 7)
        W(3120, 360 + dy, 3140, 360 + dy)
    adder(3600, 200, 7, "NL_CX", "NL_ONE7", "NL_CX1")
    cmp_eq(4000, 200, 7, "NL_CX1", "NL_W", "NL_WRAPX")
    mux(4400, 200, 7, "NL_WRAPX", "NL_CX1", "NL_Z7", "NL_NX")
    mux(4800, 200, 7, "NL_FIRE", "NL_NX", "NL_Z7", "NL_CXD")
    adder(3600, 360, 7, "NL_CY", "NL_ONE7", "NL_CY1")
    mux(4400, 360, 7, "NL_WRAPX", "NL_CY", "NL_CY1", "NL_NY")
    mux(4800, 360, 7, "NL_FIRE", "NL_NY", "NL_Z7", "NL_CYD")
    cmp_eq(4000, 480, 7, "NL_CX1", "NL_W", "NL_XDONE")
    cmp_eq(4000, 560, 7, "NL_CY1", "NL_H", "NL_YDONE")
    AND(4500, 520, "NL_XDONE", "NL_YDONE", "NL_LAST")
    NOT(4800, 520, "NL_LAST", "NL_NLAST")
    AND(5100, 480, "NL_RUN", "NL_NLAST", "NL_KEEP")
    OR(5400, 480, "NL_FIRE", "NL_KEEP", "NL_RUND")
    OR(5400, 560, "NL_FIRE", "NL_KEEP", "NL_CNTEN")
    add_reg(5800, 200, 7, "NL_CXD", "NL_CX", "NL_CNTEN")
    add_reg(5800, 360, 7, "NL_CYD", "NL_CY", "NL_CNTEN")
    add_reg(5800, 500, 1, "NL_RUND", "NL_RUN", "NL1")
    adder(6400, 200, 7, "NL_X0", "NL_CX", "NL_PX")
    adder(6400, 360, 7, "NL_Y0", "NL_CY", "NL_PY")
    tunnel(6600, 500, "NL_COL", 16)
    tunnel(6600, 540, "NL_RUN", 1)
    const(6600, 580, 1, "0x0", "NL_RST")
    return "\n".join(L)


def pad(cx, cy, label, out, or_x, or_y):
    sigs = []
    for i in range(9):
        x = cx + (i % 3) * 90 - 90
        y = cy + (i // 3) * 90 - 90
        shown = label if i == 4 else ""
        emit(
            "    <comp lib=\"5\" loc=\"(%d,%d)\" name=\"Button\">\n"
            "      <a name=\"facing\" val=\"east\"/>\n"
            "      <a name=\"label\" val=\"%s\"/>\n"
            "      <a name=\"labelloc\" val=\"center\"/>\n"
            "    </comp>" % (x, y, shown)
        )
        sig = "%s_%d" % (out, i)
        tunnel(x + 50, y, sig, 1, font=1)
        W(x, y, x + 50, y)
        sigs.append(sig)
    prev = sigs[0]
    for i, sig in enumerate(sigs[1:]):
        dst = out if i == len(sigs) - 2 else "%sT%d" % (out, i)
        OR(or_x, or_y + i * 60, prev, sig, dst)
        prev = dst


def screen():
    L.clear()
    text(250, 28, "贪吃蛇", 26)
    text(250, 54, "绿的是蛇，红的是食物。频率选 512 Hz，按 ⌘K，等蛇出现后再按方向。", 14)
    emit(
        '    <comp lib="7" loc="(520,250)" name="LCD Video">\n'
        '      <a name="cursor" val="No Cursor"/>\n'
        '      <a name="reset" val="Asynchronous"/>\n'
        '    </comp>'
    )
    lcd_x, lcd_y = 520, 250
    for name, dx, width in (
        ("NL_RST", -240, 1),
        ("CLK", -220, 1),
        ("NL_RUN", -200, 1),
        ("NL_PX", -140, 7),
        ("NL_PY", -130, 7),
        ("NL_COL", -120, 16),
    ):
        x, y = lcd_x + dx, lcd_y + 130
        tunnel(x, y + 40, name, width, font=1)
        W(x, y, x, y + 40)

    # Under the picture. Each pad is 3x3 so the labelled square is easy to hit.
    pad(385, 560, "上", "SN_BU", 1100, 1400)
    pad(175, 820, "左", "SN_BL", 1450, 1400)
    pad(595, 820, "右", "SN_BR", 1750, 1400)
    pad(385, 1080, "下", "SN_BD", 2050, 1400)

    hx, hy = 640, 80
    bits = "\n".join(
        '      <a name="bit%d" val="%s"/>' % (i, "0" if i < 4 else "1" if i < 8 else "none")
        for i in range(32)
    )
    emit(
        "    <comp lib=\"0\" loc=\"(%d,%d)\" name=\"Splitter\">\n"
        "      <a name=\"facing\" val=\"east\"/>\n"
        "      <a name=\"fanout\" val=\"2\"/>\n"
        "      <a name=\"incoming\" val=\"32\"/>\n"
        "      <a name=\"appear\" val=\"center\"/>\n"
        "%s\n"
        "    </comp>" % (hx, hy + 40, bits)
    )
    tunnel(hx - 40, hy + 40, "LedData", 32)
    W(hx - 40, hy + 40, hx, hy + 40)
    for dx in (80, 150):
        emit(
            "    <comp lib=\"5\" loc=\"(%d,%d)\" name=\"Hex Digit Display\">\n"
            "      <a name=\"color\" val=\"#66ff88\"/>\n"
            "      <a name=\"offcolor\" val=\"#14301c\"/>\n"
            "      <a name=\"bg\" val=\"#06140c\"/>\n"
            "    </comp>" % (hx + dx, hy + 70)
        )
    W(hx + 20, hy + 30, hx + 150, hy + 30)
    W(hx + 150, hy + 30, hx + 150, hy + 70)
    W(hx + 20, hy + 40, hx + 80, hy + 40)
    W(hx + 80, hy + 40, hx + 80, hy + 70)
    text(hx, hy, "吃到", 14)

    emit('    <comp loc="(200,1500)" name="◇单周期RISC-V"/>')
    # Measured rule for this CPU: output i at (loc, locy+10*i), input i at (locx-30, locy+30+10*i).
    pins = [
        ("SN_BU", 170, 1540, 1, "in"),
        ("SN_BD", 170, 1550, 1, "in"),
        ("SN_BL", 170, 1560, 1, "in"),
        ("SN_BR", 170, 1570, 1, "in"),
        ("NL_RUN", 170, 1580, 1, "in"),
        ("LedData", 200, 1560, 32, "out"),
        ("ADDR", 200, 1570, 32, "out"),
        ("CLK", 200, 1580, 1, "out"),
        ("WE", 200, 1590, 1, "out"),
        ("MD", 200, 1600, 32, "out"),
    ]
    for i, (name, x, y, width, kind) in enumerate(pins):
        if kind == "in":
            tunnel(x - 50, y, name, width)
            W(x - 50, y, x, y)
        else:
            far = x + 70 + (i - 5) * 40
            tunnel(far, y, name, width)
            W(x, y, far, y)
    return "\n".join(L)


def patch(words):
    text = SRC.read_text()
    old_wire = '<wire from="(1390,580)" to="(1390,600)"/>'
    new_wire = (
        '<wire from="(1390,540)" to="(1390,580)"/>\n'
        '    <comp lib="0" loc="(1390,540)" name="Tunnel">\n'
        '      <a name="facing" val="east"/>\n'
        '      <a name="width" val="32"/>\n'
        '      <a name="label" val="NL_MDR"/>\n'
        '      <a name="labelfont" val="Dialog plain 12"/>\n'
        '    </comp>\n'
        '    <comp lib="0" loc="(1390,600)" name="Tunnel">\n'
        '      <a name="facing" val="east"/>\n'
        '      <a name="width" val="32"/>\n'
        '      <a name="label" val="NL_RAMWORD"/>\n'
        '      <a name="labelfont" val="Dialog plain 12"/>\n'
        '    </comp>'
    )
    if text.count(old_wire) != 1:
        raise SystemExit("RAM read wire not unique")
    text = text.replace(old_wire, new_wire, 1)
    old_we_tunnel = (
        '<comp lib="0" loc="(1210,590)" name="Tunnel">\n'
        '      <a name="facing" val="north"/>\n'
        '      <a name="width" val="1"/>\n'
        '      <a name="label" val="MemWrite"/>'
    )
    new_we_tunnel = old_we_tunnel.replace('val="MemWrite"', 'val="NL_RAMWE"')
    if text.count(old_we_tunnel) != 1:
        raise SystemExit("RAM write tunnel not unique")
    text = text.replace(old_we_tunnel, new_we_tunnel, 1)
    marker = '  </circuit>\n  <circuit name="◇控制信号自动生成">'
    if text.count(marker) != 1:
        raise SystemExit("circuit boundary not unique")
    text = text.replace(marker, cpu_logic() + "\n" + marker, 1)
    rom_at = text.find('<comp lib="4" loc="(440,520)" name="ROM">')
    contents_at = text.find('<a name="contents">', rom_at)
    contents_end = text.find("</a>", contents_at)
    body = "addr/data: 10 32\n" + " ".join("%08x" % w for w in words) + "\n"
    text = text[:contents_at] + '<a name="contents">' + body + text[contents_end:]
    text = text.replace('<main name="◇单周期RISC-V"/>', '<main name="贪吃蛇"/>', 1)
    top = (
        '  <circuit name="贪吃蛇">\n'
        '    <a name="circuit" val="贪吃蛇"/>\n'
        + painter() + "\n"
        + screen() + "\n"
        '  </circuit>\n'
    )
    text = text.replace("</project>", top + "</project>", 1)
    DEST.write_text(text)
    print("wrote", DEST, "instructions", len(words), "lines", text.count("\n"))


def main():
    words = program()
    print("program words", len(words))
    if len(words) > 1000:
        raise SystemExit("program does not fit in the ROM")
    if words[0] == 0:
        raise SystemExit("first instruction is empty")
    patch(words)


if __name__ == "__main__":
    main()
