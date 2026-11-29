#!/usr/bin/env python3
"""
Finish the single-cycle CCAB instructions on the working circuit.

1. Reconnect the SLL minterm. Its AND inputs that are inverted were drawn to
   x=350, but a negated pin sits at x=340, so those literals were floating.
   The splice OR's output was drawn at x=460; the real output pin is the
   gate's own location (440,8670). A floating RegWrite input makes Logisim
   drive the register-file write enable with an error value, so a branch
   whose encoding happens to put a live register number in bits 11:7
   overwrites that register. That is the loop bug.

2. Decode SLTIU (~F14 F13 F12 ~OP6 ~OP5 OP4 ~OP3 ~OP2) and OR it into
   RegWrite, ALU_SRC and u1. OR the same minterm into ALU opcode bits S3 and
   S2, which is what SLTU/BLTU already do to select unsigned compare (1100).

3. Decode BGEU (F14 F13 F12 OP6 OP5 ~OP4 ~OP3 ~OP2). Same ALU opcode bits.
   In the single-cycle datapath, branch when that minterm is true AND the
   ALU's unsigned-less output is false (unsigned >=).

Usage: add_ccab.py <in.circ> <out.circ>
"""
import re
import sys

SLTIU = [
    ("F14", True), ("F13", False), ("F12", False), ("OP6", True),
    ("OP5", True), ("OP4", False), ("OP3", True), ("OP2", True),
]
BGEU = [
    ("F14", False), ("F13", False), ("F12", False), ("OP6", False),
    ("OP5", False), ("OP4", True), ("OP3", True), ("OP2", True),
]
CTRL_BUS_X = {
    "OP2": 60, "OP3": 80, "OP4": 100, "OP5": 120, "OP6": 140,
    "F12": 160, "F13": 180, "F14": 200, "F25": 220, "F30": 240,
}


def pin_offsets(n):
    if n % 2 == 0:
        half = n // 2
        return [-10 * k for k in range(half, 0, -1)] + [10 * k for k in range(1, half + 1)]
    half = (n - 1) // 2
    return ([-10 * k for k in range(half, 0, -1)] + [0]
            + [10 * k for k in range(1, half + 1)])


def circuit_span(text, name):
    m = re.search(r'<circuit name="' + re.escape(name) + r'">', text)
    if not m:
        raise SystemExit("missing circuit " + name)
    end = text.find("</circuit>", m.end())
    return m.end(), end


def parse_wires(body):
    segs = []
    for wm in re.finditer(r'<wire from="\((\d+),(\d+)\)" to="\((\d+),(\d+)\)"/>', body):
        x1, y1, x2, y2 = map(int, wm.groups())
        if x1 == x2:
            y1, y2 = sorted((y1, y2))
            segs.append(("v", x1, y1, y2))
        elif y1 == y2:
            x1, x2 = sorted((x1, x2))
            segs.append(("h", y1, x1, x2))
        else:
            raise SystemExit(f"diagonal wire {(x1, y1)} {(x2, y2)}")
    return segs


def on_seg(seg, x, y):
    k, a, b, c = seg
    if k == "h":
        return y == a and b <= x <= c
    return x == a and b <= y <= c


def covers_interior(seg, x, y):
    """Point lies on the segment but is not one of its two endpoints."""
    k, a, b, c = seg
    if k == "h":
        return y == a and b < x < c
    return x == a and b < y < c


def endpoints(seg):
    k, a, b, c = seg
    if k == "h":
        return [(b, a), (c, a)]
    return [(a, b), (a, c)]


def collide(existing, new_segs):
    """A new segment may only touch an old one at a shared endpoint."""
    problems = []
    for ns in new_segs:
        for es in existing:
            ne, ee = endpoints(ns), endpoints(es)
            # interior of one contains an endpoint of the other, or they overlap
            # along more than a point
            for p in ne:
                if covers_interior(es, *p):
                    problems.append((ns, es, p))
            for p in ee:
                if covers_interior(ns, *p):
                    problems.append((ns, es, p))
            if ns[0] == es[0] and ns[1] == es[1]:
                # same line: overlap length beyond a shared endpoint
                lo = max(ns[2], es[2])
                hi = min(ns[3], es[3])
                if hi - lo > 0:
                    problems.append((ns, es, "overlap"))
    return problems


def wire_xml(x1, y1, x2, y2):
    return f'<wire from="({x1},{y1})" to="({x2},{y2})"/>'


def seg_of(x1, y1, x2, y2):
    if x1 == x2:
        y1, y2 = sorted((y1, y2))
        return ("v", x1, y1, y2)
    if y1 == y2:
        x1, x2 = sorted((x1, x2))
        return ("h", y1, x1, x2)
    raise SystemExit("diagonal")


def and_xml(loc, spec, label):
    x, y = loc
    n = len(spec)
    lines = [
        f'<comp lib="1" loc="({x},{y})" name="AND Gate">',
        '      <a name="facing" val="east"/>',
        '      <a name="width" val="1"/>',
        '      <a name="size" val="30"/>',
        f'      <a name="inputs" val="{n}"/>',
        '      <a name="out" val="01"/>',
        f'      <a name="label" val="{label}"/>',
        '      <a name="labelfont" val="Dialog plain 12"/>',
        '      <a name="labelcolor" val="#000000"/>',
    ]
    for i, (_, neg) in enumerate(spec):
        lines.append(f'      <a name="negate{i}" val="{"true" if neg else "false"}"/>')
    lines.append("    </comp>")
    return "\n    ".join(lines)


def or_xml(loc, n):
    x, y = loc
    lines = [
        f'<comp lib="1" loc="({x},{y})" name="OR Gate">',
        '      <a name="facing" val="east"/>',
        '      <a name="width" val="1"/>',
        '      <a name="size" val="30"/>',
        f'      <a name="inputs" val="{n}"/>',
        '      <a name="out" val="01"/>',
        '      <a name="label" val=""/>',
        '      <a name="labelfont" val="Dialog plain 12"/>',
        '      <a name="labelcolor" val="#000000"/>',
    ]
    for i in range(n):
        lines.append(f'      <a name="negate{i}" val="false"/>')
    lines.append("    </comp>")
    return "\n    ".join(lines)


def not_xml(loc):
    x, y = loc
    return "\n    ".join([
        f'<comp lib="1" loc="({x},{y})" name="NOT Gate">',
        '      <a name="facing" val="east"/>',
        '      <a name="width" val="1"/>',
        '      <a name="size" val="20"/>',
        '      <a name="out" val="01"/>',
        '      <a name="label" val=""/>',
        '      <a name="labelfont" val="Dialog plain 12"/>',
        '      <a name="labelcolor" val="#000000"/>',
        "    </comp>",
    ])


def tunnel_xml(loc, label, width, facing="east"):
    x, y = loc
    return "\n    ".join([
        f'<comp lib="0" loc="({x},{y})" name="Tunnel">',
        f'      <a name="facing" val="{facing}"/>',
        f'      <a name="width" val="{width}"/>',
        f'      <a name="label" val="{label}"/>',
        '      <a name="labelfont" val="Dialog plain 12"/>',
        "    </comp>",
    ])


def splitter_xml(loc, bit):
    x, y = loc
    lines = [
        f'<comp lib="0" loc="({x},{y})" name="Splitter">',
        '      <a name="facing" val="east"/>',
        '      <a name="fanout" val="1"/>',
        '      <a name="incoming" val="32"/>',
        '      <a name="appear" val="center"/>',
    ]
    for i in range(32):
        lines.append(f'      <a name="bit{i}" val="{"0" if i == bit else "none"}"/>')
    lines.append("    </comp>")
    return "\n    ".join(lines)


def remove_wire(body, a, b):
    for s in (wire_xml(*a, *b), wire_xml(*b, *a)):
        token = "    " + s + "\n"
        if token in body:
            return body.replace(token, "", 1)
        if s in body:
            return body.replace(s, "", 1)
    raise SystemExit(f"wire not found {a} -> {b}")


def south_tip(body, name):
    """Lowest endpoint of the vertical bus column for a decoder literal."""
    x = CTRL_BUS_X[name]
    best = None
    for seg in parse_wires(body):
        if seg[0] == "v" and seg[1] == x:
            best = seg[3] if best is None else max(best, seg[3])
    if best is None:
        raise SystemExit("no bus column for " + name)
    return (x, best)


def alu_pin(body, label):
    for pm in re.finditer(r'<comp lib="0" loc="\((\d+),(\d+)\)" name="Pin">(.*?)</comp>', body, re.S):
        lab = re.search(r'name="label" val="([^"]*)"', pm.group(3)).group(1)
        if lab == label:
            return (int(pm.group(1)), int(pm.group(2)))
    raise SystemExit("pin not found " + label)


def net_south(body, origin):
    """Southernmost endpoint on the wire net that contains origin."""
    segs = parse_wires(body)
    parent = list(range(len(segs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    ends = []
    for i, s in enumerate(segs):
        for p in endpoints(s):
            ends.append((i, p))
    for i, p in ends:
        for j, s in enumerate(segs):
            if on_seg(s, *p):
                union(i, j)
    host = None
    for i, s in enumerate(segs):
        if on_seg(s, *origin):
            host = find(i)
            break
    if host is None:
        raise SystemExit(f"origin {origin} is not on a wire")
    best = None
    for i, s in enumerate(segs):
        if find(i) != host:
            continue
        for p in endpoints(s):
            if best is None or p[1] > best[1]:
                best = p
    return best


class Patch:
    def __init__(self, body):
        self.body = body
        self.segs = parse_wires(body)
        self.added_wires = []
        self.added_comps = []

    def add_wire(self, x1, y1, x2, y2, allow=()):
        if (x1, y1) == (x2, y2):
            return
        seg = seg_of(x1, y1, x2, y2)
        problems = []
        for item in collide(self.segs, [seg]):
            point = item[2]
            if point in allow:
                continue
            problems.append(item)
        if problems:
            raise SystemExit(f"wire ({x1},{y1})-({x2},{y2}) collides with {problems[0]}")
        self.segs.append(seg)
        self.added_wires.append(wire_xml(x1, y1, x2, y2))

    def route(self, points):
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            if x1 != x2 and y1 != y2:
                raise SystemExit(f"route not orthogonal {points}")
            self.add_wire(x1, y1, x2, y2)

    def drop_bus(self, name, pin):
        bx, by = south_tip(self.body, name)
        px, py = pin
        if py <= by:
            raise SystemExit(f"{name} bus already reaches y={by}, pin at {py}")
        self.add_wire(bx, by, bx, py)
        self.add_wire(bx, py, px, py)

    def resync(self):
        """Rebuild the collision map from the body plus wires added so far."""
        self.segs = parse_wires(self.body)
        for w in self.added_wires:
            m = re.search(r'\((\d+),(\d+)\)" to="\((\d+),(\d+)\)', w)
            self.segs.append(seg_of(*map(int, m.groups())))

    def net_endpoints(self, origin):
        segs = self.segs
        parent = list(range(len(segs)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        def union(i, j):
            ri, rj = find(i), find(j)
            if ri != rj:
                parent[ri] = rj

        for i, s in enumerate(segs):
            for pt in endpoints(s):
                for j, t in enumerate(segs):
                    if on_seg(t, *pt):
                        union(i, j)
        host = None
        for i, s in enumerate(segs):
            if on_seg(s, *origin):
                host = find(i)
                break
        if host is None:
            raise SystemExit(f"{origin} is not on a wire")
        pts = []
        for i, s in enumerate(segs):
            if find(i) != host:
                continue
            pts.extend(endpoints(s))
        return pts

    def south_of(self, origin):
        segs = self.segs
        parent = list(range(len(segs)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        def union(i, j):
            ri, rj = find(i), find(j)
            if ri != rj:
                parent[ri] = rj

        for i, s in enumerate(segs):
            for p in endpoints(s):
                for j, t in enumerate(segs):
                    if on_seg(t, *p):
                        union(i, j)
        host = None
        for i, s in enumerate(segs):
            if on_seg(s, *origin):
                host = find(i)
                break
        if host is None:
            raise SystemExit(f"{origin} is not on a wire")
        best = None
        for i, s in enumerate(segs):
            if find(i) != host:
                continue
            for p in endpoints(s):
                if best is None or p[1] > best[1] or (p[1] == best[1] and p[0] > best[0]):
                    best = p
        return best

    def finish(self):
        block = ""
        if self.added_comps:
            block += "\n    " + "\n    ".join(self.added_comps)
        if self.added_wires:
            block += "\n    " + "\n    ".join(self.added_wires)
        return self.body + block + "\n  "


def patch_control(body):
    # Negated SLL inputs were left 10px short of the bubble pin.
    negated_rows = (8410, 8420, 8450, 8480, 8490, 8500, 8510)
    for y in negated_rows:
        old = wire_xml(CTRL_BUS_X[{
            8410: "OP2", 8420: "OP3", 8450: "OP6", 8480: "F13",
            8490: "F14", 8500: "F25", 8510: "F30",
        }[y]], y, 350, y)
        # the horizontal runs from the bus x, which for these rows is the
        # second segment: (bus,y)->(350,y)
        src_x = {8410: 60, 8420: 80, 8450: 140, 8480: 180, 8490: 200, 8500: 220, 8510: 240}[y]
        old = wire_xml(src_x, y, 350, y)
        new = wire_xml(src_x, y, 340, y)
        if old not in body:
            raise SystemExit("SLL wire missing " + old)
        body = body.replace(old, new, 1)
    # Splice-OR output pin is the component location, not x+20.
    if wire_xml(440, 8670, 460, 8670) not in body:
        body = body.replace(
            wire_xml(460, 8670, 460, 2880),
            wire_xml(440, 8670, 460, 8670) + "\n    " + wire_xml(460, 8670, 460, 2880),
            1,
        )
    # The SLL splice ran this minterm straight down x=440, across other
    # signals that also use that column. Pull it out to an empty column.
    body = remove_wire(body, (440, 2880), (440, 8680))

    p = Patch(body)
    p.route([(440, 3430), (560, 3430), (560, 8680), (440, 8680)])
    and_loc = (380, 9000)
    p.added_comps.append(and_xml(and_loc, SLTIU, "SLTIU_decode"))
    offs = pin_offsets(len(SLTIU))
    for (name, neg), off in zip(SLTIU, offs):
        pin_x = and_loc[0] - (40 if neg else 30)
        p.drop_bus(name, (pin_x, and_loc[1] + off))

    # RegWrite: cut the long vertical and OR in the new minterm.
    # The minterm net is tapped at elbows so every joint is a shared endpoint.
    p.body = remove_wire(p.body, (460, 8670), (460, 2880))
    p.resync()
    p.added_comps.append(or_xml((620, 9000), 2))
    p.route([(380, 9000), (500, 9000)])
    p.route([(500, 9000), (520, 9000)])
    p.route([(520, 9000), (590, 9000)])
    p.route([(590, 9000), (590, 8990)])                       # RegWrite OR, top
    p.route([(460, 8670), (460, 9010), (590, 9010)])          # old | SLL, bottom
    p.route([(620, 9000), (620, 2880), (460, 2880)])

    # ALU_SRC arrives on the vertical (430,1290)-(430,1840) and steps
    # across to the pin. Split that vertical and bring the result back
    # on a different row so the two nets never touch.
    p.body = remove_wire(p.body, (430, 1290), (450, 1290))
    p.body = remove_wire(p.body, (430, 1290), (430, 1840))
    p.resync()
    p.added_comps.append(or_xml((700, 9200), 2))
    p.route([(500, 9000), (500, 9190), (670, 9190)])          # SLTIU, top
    p.route([(430, 1840), (430, 1310), (680, 1310), (680, 9210), (670, 9210)])
    p.route([(700, 9200), (700, 1300), (450, 1300), (450, 1290)])

    # u1 arrives on (450,6050)-(450,6960), then steps to the pin.
    p.body = remove_wire(p.body, (450, 6050), (470, 6050))
    p.body = remove_wire(p.body, (450, 6050), (450, 6960))
    p.resync()
    p.added_comps.append(or_xml((780, 9400), 2))
    p.route([(520, 9000), (520, 9390), (750, 9390)])          # SLTIU, top
    p.route([(450, 6960), (450, 6080), (760, 6080), (760, 9410), (750, 9410)])
    p.route([(780, 9400), (780, 6060), (470, 6060), (470, 6050)])
    return p.finish()


def patch_alu(body):
    p = Patch(body)

    jog_x = {
        "OP2": 810, "OP3": 820, "OP4": 830, "OP5": 840, "OP6": 850,
        "F12": 860, "F13": 870, "F14": 880,
    }

    def column_clear(x, y_from, y_to):
        lo, hi = sorted((y_from, y_to))
        for s in p.segs:
            for px, py in endpoints(s):
                if px == x and lo < py < hi:
                    return False
            if s[0] == "v" and s[1] == x and min(s[3], hi) > max(s[2], lo):
                return False
        return True

    def row_clear(y, x_from, x_to):
        lo, hi = sorted((x_from, x_to))
        for s in p.segs:
            for px, py in endpoints(s):
                if py == y and lo < px < hi:
                    return False
            if s[0] == "h" and s[1] == y and min(s[3], hi) > max(s[2], lo):
                return False
        return True

    def extend_literal(tip, ix, iy, fx):
        if iy == tip[1] and ix == tip[0]:
            return
        if column_clear(tip[0], tip[1], iy):
            p.add_wire(tip[0], tip[1], tip[0], iy)
            if tip[0] != ix:
                p.add_wire(tip[0], iy, ix, iy)
            return
        # The tip is the right-hand end of its bus, so the same row to the
        # right is usually empty. Cross there, then drop in a free column.
        if row_clear(tip[1], tip[0], fx) and column_clear(fx, tip[1], iy) and row_clear(iy, fx, ix):
            p.add_wire(tip[0], tip[1], fx, tip[1])
            p.add_wire(fx, tip[1], fx, iy)
            if fx != ix:
                p.add_wire(fx, iy, ix, iy)
            return
        for y in range(tip[1] - 10, tip[1] - 800, -10):
            if (column_clear(tip[0], tip[1], y) and row_clear(y, tip[0], fx)
                    and column_clear(fx, y, iy) and row_clear(iy, fx, ix)):
                p.add_wire(tip[0], tip[1], tip[0], y)
                p.add_wire(tip[0], y, fx, y)
                p.add_wire(fx, y, fx, iy)
                if fx != ix:
                    p.add_wire(fx, iy, ix, iy)
                return
        raise SystemExit(f"no route from {tip} to {(ix, iy)}")

    def own_cells(start):
        """Grid points already on the same wire net as start. The route may
        walk along them to find a way off a boxed-in endpoint."""
        parent = list(range(len(p.segs)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        def union(i, j):
            ri, rj = find(i), find(j)
            if ri != rj:
                parent[ri] = rj

        for i, s in enumerate(p.segs):
            for pt in endpoints(s):
                for j, t in enumerate(p.segs):
                    if on_seg(t, *pt):
                        union(i, j)
        host = None
        for i, s in enumerate(p.segs):
            if on_seg(s, *start):
                host = find(i)
                break
        cells = set()
        if host is None:
            return cells
        for i, s in enumerate(p.segs):
            if find(i) != host:
                continue
            if s[0] == "h":
                for x in range(s[2], s[3] + 1, 10):
                    cells.add((x, s[1]))
            else:
                for y in range(s[2], s[3] + 1, 10):
                    cells.add((s[1], y))
        return cells

    def route_to(start, goal):
        import heapq
        if start == goal:
            return
        own = own_cells(start)
        blocked.discard(start)
        blocked.discard(goal)
        def heur(pt):
            return abs(pt[0] - goal[0]) + abs(pt[1] - goal[1])
        dist = {start: 0}
        prev = {}
        heap = [(heur(start), 0, start)]
        found = False
        while heap:
            _, g, cur = heapq.heappop(heap)
            if g != dist[cur]:
                continue
            if cur == goal:
                found = True
                break
            x, y = cur
            for nxt in ((x + 10, y), (x - 10, y), (x, y + 10), (x, y - 10)):
                if nxt in dist:
                    continue
                if nxt in blocked and nxt not in own:
                    continue
                if not (0 <= nxt[0] <= 900 and 0 <= nxt[1] <= 11000):
                    continue
                # Prefer the empty band on the right over threading the decoder.
                step = 8 if nxt[0] < 760 and nxt[1] < 9500 and nxt != goal else 1
                ng = g + step
                dist[nxt] = ng
                prev[nxt] = cur
                heapq.heappush(heap, (ng + heur(nxt), ng, nxt))
        if not found:
            raise SystemExit(f"no route {start} -> {goal}")
        path = [goal]
        while path[-1] != start:
            path.append(prev[path[-1]])
        path.reverse()
        # Don't redraw the part of the path that already exists on this net.
        while len(path) > 2 and path[1] in own:
            path.pop(0)
        anchor = path[0]
        for i in range(1, len(path) - 1):
            x0, y0 = path[i - 1]
            x1, y1 = path[i]
            x2, y2 = path[i + 1]
            if (x1 - x0, y1 - y0) != (x2 - x1, y2 - y1):
                p.add_wire(anchor[0], anchor[1], path[i][0], path[i][1], allow=own)
                occupy_wire(anchor[0], anchor[1], path[i][0], path[i][1])
                anchor = path[i]
        p.add_wire(anchor[0], anchor[1], path[-1][0], path[-1][1], allow=own)
        occupy_wire(anchor[0], anchor[1], path[-1][0], path[-1][1])
        blocked.add(goal)

    def place(spec, loc, label):
        p.added_comps.append(and_xml(loc, spec, label))
        offs = pin_offsets(len(spec))
        for (name, neg), off in zip(spec, offs):
            pin = alu_pin(body, name)
            ix = loc[0] - (40 if neg else 30)
            iy = loc[1] + off
            # Prefer a point on the bottom row whose column is already clear
            # below it (that is the literal's spine). Otherwise use the
            # right-hand end, which usually has empty space further right.
            pts = p.net_endpoints(pin)
            bottom = max(pt[1] for pt in pts)
            row = [pt for pt in pts if pt[1] == bottom]
            clear = [pt for pt in row if column_clear(pt[0], pt[1], iy)]
            tip = min(clear) if clear else max(row)
            extend_literal(tip, ix, iy, jog_x[name])

    place(SLTIU, (390, 9700), "SLTIU_alu")
    place(BGEU, (390, 10100), "BGEU_alu")

    # S3: old term, SLTIU, BGEU. SLTIU's output wire continues past the S3
    # pin so the same net also reaches the S2 OR.
    # The old minterm arrives on the vertical (440,8650)-(440,9230) and
    # steps right into the pin. Take it from the vertical, on a row that
    # does not pass through the pin, and bring the OR result back one row
    # below the pin.
    p.body = remove_wire(p.body, (440, 8650), (460, 8650))
    p.body = remove_wire(p.body, (440, 8650), (440, 9230))
    p.resync()
    p.added_comps.append(or_xml((700, 9700), 3))
    p.route([(440, 9230), (440, 8670), (740, 8670), (740, 9690), (670, 9690)])
    p.route([(390, 9700), (650, 9700)])
    p.route([(650, 9700), (670, 9700)])                       # S3 middle input
    p.route([(650, 9700), (650, 10100), (730, 10100)])        # S2 middle input
    p.route([(390, 10100), (390, 9710), (670, 9710)])         # BGEU into S3
    p.route([(670, 9710), (670, 10110), (730, 10110)])        # and into S2
    p.route([(700, 9700), (700, 8660), (460, 8660), (460, 8650)])

    # S2 bottom input was (470,6490)-(490,6490). Center and lower inputs are
    # the two minterms routed above.
    p.body = remove_wire(p.body, (470, 6490), (490, 6490))
    p.body = remove_wire(p.body, (470, 6490), (470, 7650))
    p.resync()
    p.added_comps.append(or_xml((760, 10100), 3))
    p.route([(470, 7650), (470, 6510), (800, 6510), (800, 10090), (730, 10090)])
    # y=6480 is the next OR pin up. Come in from below the bottom pin.
    p.route([(760, 10100), (760, 6500), (490, 6500), (490, 6490)])
    return p.finish()


def patch_datapath(body):
    """Branch when BGEU matches and ALUl (unsigned less) is false."""
    p = Patch(body)
    and_loc = (320, 1080)
    # Bit index in the instruction word for each literal, top pin first.
    bit_of = {"F14": 14, "F13": 13, "F12": 12, "OP6": 6, "OP5": 5, "OP4": 4, "OP3": 3, "OP2": 2}
    # Inversion is done by the NOT gates. The AND inputs themselves stay
    # non-inverting; setting negate here as well would flip the bit twice.
    p.added_comps.append(and_xml(and_loc, [(n, False) for n, _ in BGEU], "BGEU_decode"))
    p.added_comps.append(tunnel_xml((100, 1040), "IR", 32))
    offs = pin_offsets(len(BGEU))
    splitter_ys = []
    pin_x = and_loc[0] - 30
    for (name, neg), off in zip(BGEU, offs):
        iy = and_loc[1] + off
        splitter_ys.append(iy)
        p.added_comps.append(splitter_xml((180, iy), bit_of[name]))
        if neg:
            p.added_comps.append(not_xml((250, iy)))
            p.route([(190, iy), (230, iy)])
            p.route([(250, iy), (pin_x, iy)])
        else:
            p.route([(190, iy), (pin_x, iy)])
    p.route([(100, 1040), (180, 1040)])
    p.add_wire(180, min(splitter_ys), 180, max(splitter_ys))

    p.added_comps.append(tunnel_xml((100, 1180), "ALUl", 1))
    p.added_comps.append(not_xml((160, 1180)))
    p.route([(100, 1180), (140, 1180)])
    p.added_comps.append(and_xml((360, 1160), [("a", False), ("b", False)], "BGEU_taken"))
    p.route([(320, 1080), (320, 1150), (330, 1150)])
    p.route([(160, 1180), (300, 1180), (300, 1170), (330, 1170)])

    # Old BLTU-taken wire into the branch OR, plus this new condition.
    p.body = remove_wire(p.body, (210, 310), (340, 310))
    p.resync()
    p.added_comps.append(or_xml((360, 1240), 2))
    p.route([(340, 310), (450, 310), (450, 1250), (330, 1250)])
    p.route([(360, 1160), (360, 1230), (330, 1230)])
    # x=280 is now full of the new decoder. Drop in a column the original
    # circuit leaves empty and come back to the branch OR just off its row.
    p.route([(360, 1240), (50, 1240), (50, 280), (210, 280), (210, 310)])
    return p.finish()


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    text = open(sys.argv[1], encoding="utf-8").read()
    if "SLTIU_decode" in text:
        raise SystemExit("circuit already contains SLTIU_decode; refusing to patch twice")

    for name, fn in (
        ("◇控制信号自动生成", patch_control),
        ("◇运算控制器自动生成", patch_alu),
        ("◇单周期RISC-V", patch_datapath),
    ):
        start, end = circuit_span(text, name)
        text = text[:start] + fn(text[start:end]) + text[end:]
        print("patched", name)

    open(sys.argv[2], "w", encoding="utf-8", newline="\n").write(text)
    print("wrote", sys.argv[2])


if __name__ == "__main__":
    main()
