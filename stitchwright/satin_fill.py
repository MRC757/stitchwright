"""Satin fill: narrow shapes sewn as satin columns that follow the shape.

Commercial designs sew narrow parts (lettering, dashes, eyes, borders drawn as
shapes) as satin: every stitch goes from one edge of the shape to the other, so
the stitches turn with the shape and the column is exactly as wide as the shape
is. Wide parts are sewn as rows instead: satin stitches much over 6 mm lie loose
and snag. `satin_fill` sews the narrow parts and hands back the wide ones.

How a narrow part is sewn:
- it is drawn on a 0.1 mm grid and thinned to its centre line (its skeleton);
  the spurs thinning leaves in the corners of a stroke's end are trimmed off;
- each branch of the skeleton becomes a column: at every `spacing` mm along the
  branch a "rung" is measured at right angles to it, from edge to edge of the
  shape, and the needle goes to the ends of successive rungs in turn, so each
  stitch advances `spacing` and the drops on each edge are 2 * spacing apart
  (0.4 mm by default, as in commercial designs). On curves the rungs are closer
  together, so the outside of the curve stays covered; on the inside, drops that
  would crowd into the same holes are pulled in (short stitches);
- a branch that turns a sharp corner is split into two columns there, each run on
  to the edge, overlapping like a mitre; at the free end of a stroke the column
  runs on to the edge and its stitches keep their direction, so the end is
  covered square instead of fanning out;
- parts narrower than SATIN_MIN_MM are sewn that wide (shorter satin stitches
  come in runs, which wear the thread), and the thin strokes of a thick-and-thin
  letter at least THIN_MIN_MM;
- each branch is sewn out and back: a centre walk goes out (the underlay, which
  also carries the needle to the far end of the branch) and the satin comes back
  over it, branch inside branch, so a whole letter is sewn without a jump and the
  walking is hidden under the satin; a short walk back into the column at the
  end gives the tie-off something to lock on;
- a shape whose skeleton is hardly longer than it is wide (a dot, a square)
  becomes one straight column across its narrow way.

Only numpy is used, as in contour.py.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw

from .geometry import drop_close, resample

Point = tuple[float, float]

GRID_MM = 0.1           # grid the shape is drawn on to find its centre lines
SATIN_MAX_MM = 6.0      # parts wider than this are sewn as rows
SATIN_SPLIT_MM = 7.0    # a stitch longer than this (where a column turns) gets a drop midway
PRUNE_K = 1.6           # skeleton spurs shorter than this many radii are corners, not strokes
CLAMP_K = 1.5           # a rung reaches at most this many radii from the centre line
BLOB_RATIO = 0.75       # skeleton shorter than this times the width: sewn straight across
WALK_MM = 2.0           # centre-walk stitch length
LOCK_RUN_MM = 1.8       # the walk back into the column at the end, for the tie-off (short of
                        # the walk's first drop, 2 mm in, so it doesn't use that hole again)
HOLE_MM = 0.15          # needle drops closer than this to an earlier one count as the same hole
THREAD_MM = 0.4         # thread width, for finding what the stitches leave bare
GAP_MM = 0.3            # bare patches wider than this get a few stitches of their own
GAP_REACH_MM = 0.2      # ... reaching this far onto the stitches round them
CORNER_DEG = 60.0       # a centre line turning more sharply than this is split into two columns
HAIRPIN_DEG = 120.0     # ... and so is one turning this far within two strokes' width
SHORT_FRACTION = 0.55   # on the crowded inside of a bend, every other stitch stops this far across
JOIN_OVERLAP_MM = 0.4   # where strokes meet, a branch's satin reaches this far under the other's
SATIN_MIN_MM = 0.8      # narrower parts are sewn this wide: satin stitches much shorter than this
                        # come in runs that wear the thread (stroke ends still taper)
# A thick-and-thin letter (Broadway) with stems of STEM_MM or more gets rows in the stems even
# where they would fit satin, and its thin strokes are sewn first, at least THIN_MIN_MM wide.
# Sewn as satin throughout, an 11 mm Broadway R on the PE540D had its 5 mm stem sewn between
# the thin curve's centre walk and its satin: the stem pulled the fabric in, and the 0.8 mm
# satin came down 2 mm beside the walk. Of four versions sewn side by side, this one was right.
STEM_MM = 4.0
THIN_MIN_MM = 1.3
THIN_RATIO = 1 / 3      # strokes up to this much of the stem's width make it thick-and-thin
_NEIGHBOURS = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))


# --------------------------------------------------------------------- grid
def raster(rings, rule: str, px: float):
    """The area the rings enclose (under the fill rule) on a grid of px-sized cells:
    (inside, x of column 0, y of row 0), cell centres at x0 + col*px, y0 + row*px,
    with an empty border. A cell is inside when its centre is, as fill rows decide."""
    segs = [(p[0], p[1], q[0], q[1]) for r in rings for p, q in zip(r, r[1:]) if p[1] != q[1]]
    if not segs:
        return np.zeros((1, 1), dtype=bool), 0.0, 0.0
    e = np.asarray(segs, dtype=float)
    x1, y1, x2, y2 = e.T
    xs = np.concatenate([x1, x2])
    ys = np.concatenate([y1, y2])
    x0, y0 = xs.min() - px, ys.min() - px
    w = int(math.ceil((xs.max() - x0) / px)) + 2
    h = int(math.ceil((ys.max() - y0) / px)) + 2
    lo, hi = np.minimum(y1, y2), np.maximum(y1, y2)
    # rows whose centre y lies in [lo, hi): each edge crosses those rows once
    r_lo = np.ceil((lo - y0) / px).astype(np.int64)
    r_hi = np.ceil((hi - y0) / px).astype(np.int64) - 1
    count = np.maximum(r_hi - r_lo + 1, 0)
    total = int(count.sum())
    inside = np.zeros((h, w), dtype=bool)
    if total == 0:
        return inside, x0, y0
    k = np.repeat(np.arange(len(e)), count)
    first = np.repeat(np.cumsum(count) - count, count)
    rows = r_lo[k] + (np.arange(total) - first)
    yc = y0 + rows * px
    xc = x1[k] + (yc - y1[k]) * (x2[k] - x1[k]) / (y2[k] - y1[k])
    d = np.where(y2[k] > y1[k], 1, -1)
    order = np.lexsort((xc, rows))
    rows, xc, d = rows[order], xc[order], d[order]
    # winding (or crossing count) after each crossing, row by row
    starts = np.flatnonzero(np.r_[True, rows[1:] != rows[:-1]])
    seg_id = np.cumsum(np.r_[True, rows[1:] != rows[:-1]]) - 1
    if rule == "evenodd":
        n_in_row = np.arange(len(rows)) - starts[seg_id]
        now_in = (n_in_row % 2) == 0             # after an odd number of crossings
    else:
        wind = np.cumsum(d)
        base = np.r_[0, wind][starts][seg_id]
        now_in = (wind - base) != 0
    was_in = np.r_[False, now_in[:-1]]
    was_in[starts] = False
    begin = now_in & ~was_in
    end = ~now_in & was_in
    # spans [x_begin, x_end): cells whose centre is inside
    bx, ex = xc[begin], xc[end]
    br = rows[begin]
    c0 = np.ceil((bx - x0) / px).astype(np.int64)
    c1 = np.ceil((ex - x0) / px).astype(np.int64)
    diff = np.zeros((h, w + 1), dtype=np.int32)
    np.add.at(diff, (br, np.clip(c0, 0, w)), 1)
    np.add.at(diff, (br, np.clip(c1, 0, w)), -1)
    inside = np.cumsum(diff[:, :w], axis=1) > 0
    return inside, x0, y0


def distance(inside: np.ndarray, px: float, cap_px: int) -> np.ndarray:
    """Distance (mm) from each inside cell's centre to the nearest outside cell's
    centre, exact up to cap_px cells (deeper cells get at least that)."""
    h, w = inside.shape
    cap = cap_px + 1
    g = np.where(inside, cap, 0).astype(np.int64)
    for r in range(1, h):                       # down each column
        g[r] = np.where(inside[r], np.minimum(g[r], g[r - 1] + 1), 0)
    for r in range(h - 2, -1, -1):              # and up
        g[r] = np.minimum(g[r], g[r + 1] + 1)
    d2 = np.minimum(g, cap) ** 2
    g2 = d2.copy()
    for k in range(1, min(w, cap + 1)):         # along the rows
        kk = k * k
        np.minimum(d2[:, :-k], g2[:, k:] + kk, out=d2[:, :-k])
        np.minimum(d2[:, k:], g2[:, :-k] + kk, out=d2[:, k:])
    return np.sqrt(d2) * px


def label(inside: np.ndarray) -> tuple[np.ndarray, int]:
    """The separate pieces of the grid (cells touching at a corner count as joined):
    (labels, count), labels 1..count, 0 outside."""
    h, w = inside.shape
    parent: list[int] = []

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    runs: list[list[tuple[int, int, int]]] = []
    for r in range(h):
        row = np.r_[False, inside[r], False]
        ch = np.flatnonzero(row[1:] != row[:-1])
        mine = []
        for s, e in zip(ch[0::2].tolist(), ch[1::2].tolist()):
            n = len(parent)
            parent.append(n)
            mine.append((s, e, n))
            for ps, pe, pn in (runs[-1] if runs else ()):
                if ps <= e and pe >= s:            # overlap, corners included
                    a, b = find(n), find(pn)
                    if a != b:
                        parent[max(a, b)] = min(a, b)
        runs.append(mine)
    labels = np.zeros((h, w), dtype=np.int32)
    ids: dict[int, int] = {}
    for r, mine in enumerate(runs):
        for s, e, n in mine:
            root = find(n)
            if root not in ids:
                ids[root] = len(ids) + 1
            labels[r, s:e] = ids[root]
    return labels, len(ids)


def thin(img: np.ndarray) -> np.ndarray:
    """Zhang-Suen thinning: the 1-cell-wide centre lines of a grid shape (with an
    empty border), keeping its branches and holes."""
    img = img.astype(np.uint8)
    while True:
        changed = False
        for step in (0, 1):
            p2, p3, p4 = img[:-2, 1:-1], img[:-2, 2:], img[1:-1, 2:]
            p5, p6, p7 = img[2:, 2:], img[2:, 1:-1], img[2:, :-2]
            p8, p9 = img[1:-1, :-2], img[:-2, :-2]
            ring = (p2, p3, p4, p5, p6, p7, p8, p9)
            b = sum(x.astype(np.int8) for x in ring)
            a = sum(((x == 0) & (y == 1)).astype(np.int8) for x, y in zip(ring, ring[1:] + ring[:1]))
            if step == 0:
                keep_out = ((p2 * p4 * p6) == 0) & ((p4 * p6 * p8) == 0)
            else:
                keep_out = ((p2 * p4 * p8) == 0) & ((p2 * p6 * p8) == 0)
            rm = (img[1:-1, 1:-1] == 1) & (b >= 2) & (b <= 6) & (a == 1) & keep_out
            if rm.any():
                img[1:-1, 1:-1][rm] = 0
                changed = True
        if not changed:
            return img.astype(bool)


# --------------------------------------------------------------------- skeleton graph
def skeleton_graph(skel: np.ndarray):
    """Nodes and branches of a thinned grid shape. Returns (nodes, edges): nodes is a
    list of cell lists (ends of branches, and junctions, a junction possibly several
    touching cells); edges is a list of [node a, node b, cells from a to b]. A ring
    with no junction on it gets a node of its own."""
    pix = set(zip(*(v.tolist() for v in np.nonzero(skel))))
    adj: dict[tuple, list[tuple]] = {}
    for p in pix:
        r, c = p
        out = []
        for dr, dc in _NEIGHBOURS:
            q = (r + dr, c + dc)
            if q not in pix:
                continue
            # a diagonal step that is also two straight steps: keep only those
            if dr and dc and ((r + dr, c) in pix or (r, c + dc) in pix):
                continue
            out.append(q)
        adj[p] = out
    node_of: dict[tuple, int] = {}
    nodes: list[list[tuple]] = []
    for p in pix:
        if len(adj[p]) != 2 and p not in node_of:
            stack, cells = [p], []
            node_of[p] = len(nodes)
            while stack:                            # touching junction cells: one node
                q = stack.pop()
                cells.append(q)
                for n in adj[q]:
                    if len(adj[n]) != 2 and n not in node_of:
                        node_of[n] = len(nodes)
                        stack.append(n)
            nodes.append(cells)
    edges: list[list] = []
    used: set[tuple] = set()
    walked: set[tuple] = set()

    def trace(p, q):
        chain, prev, cur = [p, q], p, q
        while cur not in node_of:
            walked.add(cur)
            nxt = [x for x in adj[cur] if x != prev]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            chain.append(cur)
        used.add((p, chain[1]))
        used.add((cur, chain[-2]))
        return chain

    for p in list(node_of):
        for q in adj[p]:
            if node_of.get(q) == node_of[p] or (p, q) in used:
                continue
            chain = trace(p, q)
            end = node_of.get(chain[-1])
            if end is None:                          # ran off (shouldn't happen)
                end = len(nodes)
                node_of[chain[-1]] = end
                nodes.append([chain[-1]])
            edges.append([node_of[p], end, chain])
    for p in pix:                                    # rings with no junction on them
        if p in node_of or p in walked or len(adj[p]) != 2:
            continue
        node_of[p] = len(nodes)
        nodes.append([p])
        chain = trace(p, adj[p][0])
        edges.append([node_of[p], node_of[p], chain])
    return nodes, edges


def _chain_length(chain) -> float:
    return sum(math.dist(a, b) for a, b in zip(chain, chain[1:]))


def prune(nodes, edges, radius):
    """Remove the spurs thinning leaves in the corners at the end of a stroke (short
    branches from a junction to a free end, under PRUNE_K times the junction's
    radius, in cells) where that leaves the junction as the stroke's end: carried on
    to the edge, the stroke then covers those corners itself. Elsewhere a short
    branch is kept (a little tongue, or the outside corner of a bend, which it covers
    with a mitre), unless it is a mere bump (under a third of the radius). Branches
    through junctions left with two are then joined. Returns the edges."""
    edges = [e for e in edges]
    while True:
        deg = [0] * len(nodes)
        for a, b, _ in edges:
            deg[a] += 1
            deg[b] += 1
        by_root: dict[int, list[int]] = {}
        for i, (a, b, chain) in enumerate(edges):
            if a == b:
                continue
            for tip, root in ((a, b), (b, a)):
                if deg[tip] == 1 and deg[root] >= 3 and \
                        _chain_length(chain) < PRUNE_K * radius[root]:
                    by_root.setdefault(root, []).append(i)
                    break
        drop = set()
        for root, idx in by_root.items():
            idx = sorted(idx, key=lambda i: _chain_length(edges[i][2]))
            if len(idx) >= deg[root]:               # only spurs: keep the longest
                drop.update(idx[:-1])
            elif len(idx) == deg[root] - 1:         # the end of one stroke
                drop.update(idx)
            else:
                drop.update(i for i in idx if _chain_length(edges[i][2]) < radius[root] / 3)
        merged = False
        if drop:
            edges = [e for i, e in enumerate(edges) if i not in drop]
        deg = [0] * len(nodes)
        for a, b, _ in edges:
            deg[a] += 1
            deg[b] += 1
        for v in range(len(nodes)):
            ends = [i for i, (a, b, _) in enumerate(edges) if a == v or b == v]
            if deg[v] != 2 or len(ends) != 2:
                continue
            (i, j) = ends
            ea, eb = edges[i], edges[j]
            ca = ea[2] if ea[1] == v else ea[2][::-1]     # ... -> v
            cb = eb[2] if eb[0] == v else eb[2][::-1]     # v -> ...
            far_a = ea[0] if ea[1] == v else ea[1]
            far_b = eb[1] if eb[0] == v else eb[0]
            edges = [e for k, e in enumerate(edges) if k not in (i, j)]
            edges.append([far_a, far_b, ca + cb[1:] if ca[-1] == cb[0] else ca + cb])
            merged = True
            break
        if not drop and not merged:
            return edges


# --------------------------------------------------------------------- columns
class _Grid:
    """One piece of the shape on the grid, for measuring rungs."""

    def __init__(self, inside, dist, x0, y0, px):
        self.inside, self.dist, self.x0, self.y0, self.px = inside, dist, x0, y0, px
        self.h, self.w = inside.shape

    def mm(self, cell) -> Point:
        return (self.x0 + cell[1] * self.px, self.y0 + cell[0] * self.px)

    def radius(self, p: Point) -> float:
        """Distance from p to the edge (mm), from the nearest cell."""
        c = int(round((p[0] - self.x0) / self.px))
        r = int(round((p[1] - self.y0) / self.px))
        if 0 <= r < self.h and 0 <= c < self.w:
            return max(float(self.dist[r, c]) - self.px / 2, self.px / 2)
        return self.px / 2

    def exits(self, origins, dirs, tmax):
        """How far each ray goes from its origin before leaving the shape (mm), at
        most tmax (one per ray)."""
        origins = np.asarray(origins, dtype=float).reshape(-1, 2)
        dirs = np.asarray(dirs, dtype=float).reshape(-1, 2)
        tmax = np.asarray(tmax, dtype=float).reshape(-1)
        if len(origins) == 0:
            return np.zeros(0)
        step = self.px / 2
        n = int(math.ceil(float(tmax.max()) / step)) + 1
        ts = np.arange(1, n + 1) * step
        xs = origins[:, :1] + dirs[:, :1] * ts
        ys = origins[:, 1:] + dirs[:, 1:] * ts
        cols = np.rint((xs - self.x0) / self.px).astype(np.int64)
        rows = np.rint((ys - self.y0) / self.px).astype(np.int64)
        ok = (rows >= 0) & (rows < self.h) & (cols >= 0) & (cols < self.w)
        ins = np.zeros(ok.shape, dtype=bool)
        ins[ok] = self.inside[rows[ok], cols[ok]]
        out = ~ins
        first = np.where(out.any(axis=1), out.argmax(axis=1), n)
        return np.minimum((first + 0.5) * step, tmax)


def _smooth(pts: list[Point], closed: bool, k: int = 3) -> list[Point]:
    """Moving average over 2k+1 points (ends kept unless the line is a ring)."""
    n = len(pts)
    if n < 2 * k + 1:
        return pts
    a = np.asarray(pts, dtype=float)
    if closed:
        core = a[:-1]
        ext = np.concatenate([core[-k:], core, core[:k]])
        kern = np.ones(2 * k + 1) / (2 * k + 1)
        sm = np.stack([np.convolve(ext[:, i], kern, mode="valid") for i in (0, 1)], axis=1)
        out = [tuple(p) for p in sm.tolist()]
        return out + [out[0]]
    kern = np.ones(2 * k + 1)
    num = np.stack([np.convolve(a[:, i], kern, mode="same") for i in (0, 1)], axis=1)
    cnt = np.convolve(np.ones(n), kern, mode="same")[:, None]
    sm = num / cnt
    sm[0], sm[-1] = a[0], a[-1]
    return [tuple(p) for p in sm.tolist()]


class _Column:
    """One branch: its centre line, the walk along it and the rungs across it."""

    def __init__(self, a: int, b: int, line: list[Point], walk: list[Point]):
        self.a, self.b = a, b
        self.line = line          # centre line a -> b, carried on to the edge at free ends
        self.walk = walk          # centre line a -> b inside the shape (for the walk out)
        # rungs: (centre, normal, reach +, reach -, + is edge, - is edge, at a free end)
        self.rungs: list = []
        # at a free end: (length of the end zone along `line`, the stroke's half-width)
        self.ends = ((0.0, 0.0), (0.0, 0.0))
        self.branch_at: set[int] = set()   # nodes where it stops at a through stroke


def _corners(grid: _Grid, pts: list[Point]) -> list[int]:
    """Indices where a centre line turns a corner (more than CORNER_DEG within about a
    stroke's width, and most of that turn right there: a bend, not a curve)."""
    from .fill import _Line                 # here, to avoid a circular import
    ln = _Line(pts)
    found: list[tuple[float, int, float]] = []
    for i in range(1, len(pts) - 1):
        s = ln.cum[i]
        d = max(1.2 * grid.radius(pts[i]), 0.4)
        if s < d or ln.total - s < d:
            continue

        def turn(h):
            p0, p1, p2 = ln.at(s - h), pts[i], ln.at(s + h)
            u = (p1[0] - p0[0], p1[1] - p0[1])
            v = (p2[0] - p1[0], p2[1] - p1[1])
            nu, nv = math.hypot(*u), math.hypot(*v)
            if nu < 1e-9 or nv < 1e-9:
                return 0.0
            return math.degrees(math.acos(max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) / (nu * nv)))))

        t1 = turn(d)
        t2 = turn(min(2 * d, s, ln.total - s))
        # a bend, not a curve: most of the turn right there, or a hairpin (doubling
        # back within two strokes' width), which a single column only fans round
        if t1 > CORNER_DEG and (t1 >= 0.75 * t2 or t2 > HAIRPIN_DEG):
            found.append((t1, i, d))
    cuts: list[tuple[int, float]] = []
    for t1, i, d in sorted(found, reverse=True):          # sharpest first, kept apart
        if all(abs(ln.cum[i] - ln.cum[j]) > 2 * max(d, dj) for j, dj in cuts):
            cuts.append((i, d))
    return sorted(i for i, _ in cuts)


def _away(pts: list[Point], from_start: bool, d: float) -> Point:
    """Unit direction from one end of a line along it, over d mm."""
    from .fill import _Line                 # here, to avoid a circular import
    ln = _Line(pts if from_start else pts[::-1])
    p0, p1 = ln.at(0.0), ln.at(min(d, ln.total))
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    n = math.hypot(dx, dy)
    return (dx / n, dy / n) if n > 1e-9 else (0.0, 0.0)


def _width_near(grid: _Grid, pts: list[Point], from_start: bool) -> float:
    """A line's stroke half-width just after one of its ends."""
    from .fill import _Line
    ln = _Line(pts if from_start else pts[::-1])
    probe = [ln.at(d) for d in np.linspace(0.3, min(1.5, ln.total), 5)]
    return float(np.median([grid.radius(q) for q in probe]))


def _columns(grid: _Grid, edges, deg, spacing: float):
    """The branches as columns, with their rungs measured. Where strokes meet, each
    spot is sewn once, not two or three times over (thick, hard lumps): the stroke
    that goes through (at a junction the two branches that line up best, at a sharp
    corner the wider piece) keeps its stitches, and the others keep only the parts
    of theirs it doesn't cover, plus JOIN_OVERLAP_MM. Returns (columns, node degrees
    with the corners added); a column's `branch_at` holds the nodes where it gives way."""
    from .fill import _Line                 # here, to avoid a circular import
    deg = list(deg)
    pieces = []                             # [a, b, points, free at a, free at b]
    corners = set()
    for a, b, chain in edges:
        pts = [grid.mm(c) for c in chain]
        ring = a == b and deg[a] == 2 and chain[0] == chain[-1]
        pts = _smooth(pts, ring)
        cuts = _corners(grid, pts) if len(pts) > 2 else []
        bounds = [0] + cuts + [len(pts) - 1]
        prev = a
        for j in range(len(bounds) - 1):
            last = j == len(bounds) - 2
            nxt = b if last else len(deg)
            if not last:
                deg.append(2)
                corners.add(nxt)
            pieces.append([prev, nxt, pts[bounds[j]:bounds[j + 1] + 1],
                           deg[prev] == 1 or j > 0, deg[nxt] == 1 or not last])
            prev = nxt
    # who goes through at each join
    ends_at: dict[int, list[tuple[int, int]]] = {}       # node -> [(piece, 0 = at a, 1 = at b)]
    for k, (a, b, pts, _, _) in enumerate(pieces):
        ends_at.setdefault(a, []).append((k, 0))
        ends_at.setdefault(b, []).append((k, 1))
    trims = []                              # (piece, end, through pieces, node)
    for v, ends in ends_at.items():
        if len(ends) < 2 or (len(ends) == 2 and ends[0][0] == ends[1][0]):
            continue                        # a free end, or a ring's own node
        if v in corners:
            key = [(round(_width_near(grid, pieces[k][2], e == 0), 2), _Line(pieces[k][2]).total)
                   for k, e in ends]
            (kt, et), (kb, eb) = ((ends[0], ends[1]) if key[0] >= key[1] else (ends[1], ends[0]))
            # both run on to the edge (the corner's point belongs to both); the narrower
            # one keeps only what the wider one hasn't covered (below)
            trims.append((kb, eb, [kt], v))
            continue
        dirs = [_away(pieces[k][2], e == 0, 1.5) for k, e in ends]
        best = None
        for i in range(len(ends)):
            for j in range(i + 1, len(ends)):
                d = dirs[i][0] * dirs[j][0] + dirs[i][1] * dirs[j][1]
                if best is None or d < best[0]:
                    best = (d, i, j)
        through = {ends[best[1]][0], ends[best[2]][0]}
        for i, (k, e) in enumerate(ends):
            if i not in best[1:]:
                trims.append((k, e, sorted(through), v))
    cols = []
    for a, b, pts, free_a, free_b in pieces:
        walk_len = _Line(pts).total
        heads, ends = [], []
        for end in (0, 1):                  # free ends and corners: carried on to the edge
            if not (free_b if end else free_a) or len(pts) < 2:
                heads.append(None)
                ends.append((0.0, 0.0))
                continue
            head, body = _free_end(grid, pts if end == 1 else pts[::-1])
            heads.append(head)
            zone = min(1.5 * body, walk_len / 3)
            ends.append((zone + (math.dist(head, pts[-1 if end else 0]) if head else 0.0), body))
        line = ([heads[0]] if heads[0] else []) + pts + ([heads[1]] if heads[1] else [])
        col = _Column(a, b, line, list(pts))
        col.ends = tuple(ends)
        cols.append(col)
    # rungs, measured for all branches at once
    samples = []
    for k, col in enumerate(cols):
        ln = _Line(col.line)
        if ln.total <= 0:
            continue
        # near a free end the stitches keep the direction they had just before it:
        # thinning bends the end of a centre line towards a corner, and stitches
        # turning with it would fan out and leave the stroke's end bare
        (z0, w0), (z1, w1) = col.ends
        if z0 + z1 > ln.total:                      # a short branch: the zones meet
            z0, z1 = (z * ln.total / (z0 + z1) for z in (z0, z1))

        def across(s):
            r = grid.radius(ln.at(s))
            tx, ty = ln.tangent(s, min(1.0, max(0.25, r)))
            return (-ty, tx), r

        n0 = across(z0)[0] if z0 > 0 else None
        n1 = across(ln.total - z1)[0] if z1 > 0 else None
        for s in _stations(ln, grid, spacing):
            c = ln.at(s)
            if n0 is not None and s < z0:
                samples.append((k, c, n0, w0, True))
            elif n1 is not None and s > ln.total - z1:
                samples.append((k, c, n1, w1, True))
            else:
                nrm, r = across(s)
                samples.append((k, c, nrm, r, False))
    if not samples:
        return cols, deg
    origins = [c for _, c, _, _, _ in samples] * 2
    dirs = [n for _, _, n, _, _ in samples] + [(-n[0], -n[1]) for _, _, n, _, _ in samples]
    caps = [max(CLAMP_K * r, r + 0.3) for _, _, _, r, _ in samples] * 2
    reach = grid.exits(origins, dirs, caps)
    m = len(samples)
    for i, (k, c, nrm, r, end) in enumerate(samples):
        tp, tm = float(reach[i]), float(reach[m + i])
        ep, em = tp < caps[i] - 1e-9, tm < caps[m + i] - 1e-9
        # one side open (into a join) and one on the edge: the stroke is about as wide
        # on the open side, so it stops there instead of sweeping into the other stroke
        # (not where a stroke runs on to its end: its centre line is off-centre there)
        if not end and ep and not em:
            tm = min(tm, 1.25 * tp + 0.1)
        elif not end and em and not ep:
            tp = min(tp, 1.25 * tm + 0.1)
        cols[k].rungs.append((c, nrm, tp, tm, ep, em, end))
    # where strokes overlap, each spot is sewn once: the strokes that go through a join
    # (then the longer ones) claim their area first, and every other stroke keeps only
    # the part of each stitch that isn't claimed yet, plus a little overlap
    for k, e, through, v in trims:
        cols[k].branch_at.add(v)
    score = {k: 0 for k in range(len(cols))}
    for k, e, through, v in trims:
        score[k] -= 1
        for t in through:
            score[t] += 1
    order = sorted(range(len(cols)), key=lambda k: (-score[k], -_Line(cols[k].line).total))
    claimed = Image.new("1", (grid.w, grid.h), 0)
    draw = ImageDraw.Draw(claimed)
    for k in order:
        col = cols[k]
        taken = np.array(claimed, dtype=bool)
        kept = []
        for rung in col.rungs:
            r = _unclaimed(rung, taken, grid)
            if r is not None:
                kept.append(r)
        col.rungs = kept
        for c, nrm, tp, tm, *_ in kept:            # this stroke's own area, claimed
            a = (c[0] + nrm[0] * tp, c[1] + nrm[1] * tp)
            b = (c[0] - nrm[0] * tm, c[1] - nrm[1] * tm)
            draw.line([((a[0] - grid.x0) / grid.px, (a[1] - grid.y0) / grid.px),
                       ((b[0] - grid.x0) / grid.px, (b[1] - grid.y0) / grid.px)],
                      fill=1, width=3)
    return cols, deg


def _unclaimed(rung, taken: np.ndarray, grid: _Grid):
    """The rung cut back where its ends lie on claimed cells (another stroke), to
    reach just JOIN_OVERLAP_MM onto them; None if too little of it is unclaimed."""
    c, nrm, tp, tm, ep, em, end = rung
    length = tp + tm
    if length <= 0:
        return None
    n = max(2, int(math.ceil(length / (grid.px / 2))) + 1)
    u = np.linspace(-tm, tp, n)                      # along the rung, + side positive
    cols_ = np.rint((c[0] + nrm[0] * u - grid.x0) / grid.px).astype(np.int64)
    rows_ = np.rint((c[1] + nrm[1] * u - grid.y0) / grid.px).astype(np.int64)
    ok = (rows_ >= 0) & (rows_ < grid.h) & (cols_ >= 0) & (cols_ < grid.w)
    free = np.ones(n, dtype=bool)
    free[ok] = ~taken[rows_[ok], cols_[ok]]
    if free.all():
        return rung
    if not free.any():
        return None
    # from the first unclaimed point to the last: a claimed stretch in the middle (the
    # other stroke crossing) is sewn over, so the unclaimed parts on both sides stay sewn
    idx = np.flatnonzero(free)
    lo, hi = u[idx[0]], u[idx[-1]]
    if free.sum() * (u[1] - u[0]) < max(0.3, 0.25 * length):
        return None
    lo, hi = max(-tm, lo - JOIN_OVERLAP_MM), min(tp, hi + JOIN_OVERLAP_MM)
    # a cut end is inside the shape, not on its edge: no pull compensation there
    return (c, nrm, hi, -lo, ep and hi >= tp - 1e-9, em and -lo >= tm - 1e-9, end)


def _free_end(grid: _Grid, pts: list[Point]):
    """A branch ending at a free end (its last point): (head, half-width). The head
    is where the line, carried on from its end, meets the edge (None if it doesn't
    get out); the half-width is the stroke's, just before its end."""
    from .fill import _Line                 # here, to avoid a circular import
    ln = _Line(pts)
    probe = [ln.at(ln.total - d) for d in np.linspace(0.0, min(ln.total, 3.0), 13)]
    body = max(grid.radius(p) for p in probe)
    tx, ty = ln.tangent(ln.total, min(0.8, ln.total / 3))
    tip = ln.at(ln.total)
    reach = float(grid.exits([tip], [(tx, ty)], [SATIN_MAX_MM])[0])
    reach -= min(0.12, reach / 2)          # the last rung just inside the end, at full width
    if reach <= grid.px / 2:
        return None, body
    return (tip[0] + tx * reach, tip[1] + ty * reach), body


def _stations(ln, grid: _Grid, spacing: float) -> list[float]:
    """Where rungs go along a centre line: `spacing` apart on straight stretches,
    closer where the line bends, so the drops along the outside of the bend stay
    `spacing` apart instead of fanning out (the inside gets short stitches)."""
    total = ln.total
    out, s = [0.0], 0.0
    while s < total:
        c = ln.at(s)
        r = grid.radius(c)
        d = min(max(0.15, r / 2), 0.6)
        t0, t1 = ln.tangent(s - d, d / 2), ln.tangent(s + d, d / 2)
        turn = math.acos(max(-1.0, min(1.0, t0[0] * t1[0] + t0[1] * t1[1])))
        bend = turn / (2 * d)                       # radians per mm
        s += spacing / min(4.0, 1.0 + bend * r)
        out.append(min(s, total))
    if len(out) > 2 and out[-1] - out[-2] < spacing / 4:
        out.pop(-2)                                 # no sliver of a step at the end
    return out


class _Holes:
    """The needle drops made so far, to keep new ones out of the same holes: a drop
    within HOLE_MM of an earlier one goes down nearly in the same hole, which piles up
    thread there (a hard lump) and wears it through."""

    def __init__(self):
        self.cells: dict[tuple[int, int], list[Point]] = {}

    def _key(self, p):
        return int(math.floor(p[0] / HOLE_MM)), int(math.floor(p[1] / HOLE_MM))

    def near(self, p) -> bool:
        kx, ky = self._key(p)
        return any(math.dist(p, q) < HOLE_MM for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                   for q in self.cells.get((kx + dx, ky + dy), ()))

    def add(self, pts):
        for p in pts:
            self.cells.setdefault(self._key(p), []).append(p)


def _satin(rungs, pull: float, spacing: float, holes: _Holes,
           min_width: float = SATIN_MIN_MM) -> list[Point]:
    """Needle drops going to the two ends of successive rungs in turn. A drop that
    would land in an earlier hole (the inside of a tight bend, a join) is moved a
    little along the edge, or else in from it, until it is clear, or that rung is left
    out; where drops crowd on the inside of a bend, every other stitch stops short
    (SHORT_FRACTION across); a stitch longer than SATIN_SPLIT_MM gets a drop midway."""
    out: list[Point] = []
    last: list = [None, None]               # per side: the last drop, and was it short
    for c, nrm, tp, tm, edge_p, edge_m, end in rungs:
        side = len(out) % 2 if not out else (0 if _side(out[-1], c, nrm) < 0 else 1)
        tp, tm = tp + (pull if edge_p else 0.0), tm + (pull if edge_m else 0.0)
        if not end and tp + tm < min_width:      # a hairline: sewn a little bolder
            grow = (min_width - tp - tm) / 2
            tp, tm = tp + grow, tm + grow
        full = tp if side == 0 else -tm
        # the inside of a bend: drops crowd on that edge; every other one stops short
        edge_pt = (c[0] + nrm[0] * full, c[1] + nrm[1] * full)
        short = False
        if last[side] is not None:
            prev, was_short = last[side]
            short = not was_short and math.dist(edge_pt, prev) < 1.2 * spacing
        if short:
            full *= SHORT_FRACTION
        # where the drop would go down in an earlier hole: a little along the edge
        # instead (still on the edge), else a little in from it, else not at all
        tx, ty = nrm[1], -nrm[0]
        p = None
        for shift, f in ((0.0, 1.0), (0.15, 1.0), (-0.15, 1.0), (0.3, 1.0), (-0.3, 1.0),
                         (0.0, 0.75), (0.0, 0.55)):
            q = (c[0] + nrm[0] * full * f + tx * shift, c[1] + nrm[1] * full * f + ty * shift)
            if not holes.near(q):
                p = q
                break
        if p is None:
            continue
        last[side] = (edge_pt, short)
        if out and math.dist(out[-1], p) > SATIN_SPLIT_MM:
            q = out[-1]
            mid = ((q[0] + p[0]) / 2, (q[1] + p[1]) / 2)
            out.append(mid)
            holes.add([mid])
        out.append(p)
        holes.add([p])
    return out


def _side(p: Point, c: Point, nrm: Point) -> float:
    """Which side of a rung's centre p lies: + along its normal, - against it."""
    return (p[0] - c[0]) * nrm[0] + (p[1] - c[1]) * nrm[1]


def _blob_column(grid: _Grid, cells, angle: float):
    """A straight centre line across a dot or square-ish shape, at right angles to the
    way it is narrowest (the given angle when it is about as narrow every way)."""
    pts = np.asarray([grid.mm(c) for c in cells], dtype=float)
    centre = pts.mean(axis=0)
    best = None
    for deg in range(0, 180, 15):
        a = math.radians(deg)
        u = np.array([math.cos(a), math.sin(a)])
        ext = float((pts @ u).max() - (pts @ u).min())
        if best is None or ext < best[0] - 1e-9:
            best = (ext, deg)
    a = math.radians(angle)
    u = np.array([math.cos(a), math.sin(a)])
    if float((pts @ u).max() - (pts @ u).min()) <= best[0] * 1.05:
        stitch = angle                          # about as narrow that way: keep the angle
    else:
        stitch = best[1]
    s = math.radians(stitch)
    axis = (-math.sin(s), math.cos(s))          # the column runs across the stitches
    c = (float(centre[0]), float(centre[1]))
    far = grid.exits([c, c], [axis, (-axis[0], -axis[1])], [100.0, 100.0])
    far = [f - min(0.12, f / 2) for f in far]   # end rungs just inside the edge, full width
    p0 = (c[0] - axis[0] * far[1], c[1] - axis[1] * far[1])
    p1 = (c[0] + axis[0] * far[0], c[1] + axis[1] * far[0])
    return [p0, c, p1]


def _sew_piece(grid: _Grid, cells, spec, min_len: float, here: Point | None,
               prefer=None, min_width: float = SATIN_MIN_MM) -> list[Point]:
    """The path for one narrow piece of the shape (see the module's notes). It starts
    and ends at a free end of its centre line: one where prefer(point) is true if there
    is one (where a thin stroke joins a letter's thick part), the nearest to `here`."""
    from .fill import _Line                 # here, to avoid a circular import
    width = 2 * max(grid.radius(grid.mm(c)) for c in cells)
    skel = thin(grid.inside)
    nodes, edges = skeleton_graph(skel)
    radius = [max(float(grid.dist[r, c]) for r, c in cells_) / grid.px for cells_ in nodes]
    edges = prune(nodes, edges, radius)
    deg = [0] * len(nodes)
    for a, b, _ in edges:
        deg[a] += 1
        deg[b] += 1
    length = sum(_chain_length(ch) for _, _, ch in edges) * grid.px
    if not edges or length < BLOB_RATIO * width:
        # a dot or a square-ish blob: one straight column across its narrow way
        line = _blob_column(grid, cells, spec.angle)
        deg = [1, 1]
        cols = [_Column(0, 1, line, line)]
        ln = _Line(line)
        n = max(1, math.ceil(ln.total / spec.spacing))
        cs = [ln.at(ln.total * i / n) for i in range(n + 1)]
        tx, ty = ln.tangent(ln.total / 2, ln.total)
        nrm = (-ty, tx)
        m = len(cs)
        reach = grid.exits(cs * 2, [nrm] * m + [(-nrm[0], -nrm[1])] * m, [SATIN_SPLIT_MM] * (2 * m))
        cols[0].rungs = [(cs[i], nrm, float(reach[i]), float(reach[m + i]), True, True, True)
                         for i in range(m)]
    else:
        cols, deg = _columns(grid, edges, deg, spec.spacing)
    pull = spec.pull_comp / 2

    # the walk out and the satin back, branch inside branch, from a free end near `here`
    at: dict[int, list[int]] = {}
    for i, col in enumerate(cols):
        at.setdefault(col.a, []).append(i)
        if col.b != col.a:
            at.setdefault(col.b, []).append(i)
    for v, idx in at.items():               # at a join, the branches before the through stroke,
        idx.sort(key=lambda i: 0 if v in cols[i].branch_at else 1)   # whose satin covers the walks
    ends = [v for v in at if deg[v] == 1] or list(at)

    def node_pos(v):
        return _node_pos(cols[at[v][0]], v)

    ref = here if here is not None else min((node_pos(v) for v in ends), key=lambda p: (p[0], p[1]))
    root = min(ends, key=lambda v: (0 if prefer is not None and prefer(node_pos(v)) else 1,
                                    math.dist(node_pos(v), ref)))
    path: list[Point] = [node_pos(root)]
    holes = _Holes()                        # every drop so far, to keep satin out of them
    holes.add(path)
    done: set[int] = set()
    seen = {root}
    stack = [(root, None)]
    while stack:
        v, back = stack[-1]
        nxt = next((i for i in at.get(v, []) if i not in done), None)
        if nxt is None:
            stack.pop()
            if back is not None:                       # satin back from v to its parent
                col = cols[back]
                rungs = col.rungs[::-1] if col.b == v else col.rungs
                path += _satin(rungs, pull, spec.spacing, holes, min_width)
                # and on from there: back to the junction's centre every time, the needle
                # would go down in the same hole again and again (a lump; worn thread)
            continue
        done.add(nxt)
        col = cols[nxt]
        forward = col.a == v
        walk = col.walk if forward else col.walk[::-1]
        if len(walk) >= 2:
            steps = resample(np.asarray(walk), WALK_MM, 35.0, min_len)[1:]
            path += steps
            holes.add(steps)
        u = col.b if forward else col.a
        if u in seen:                                  # a ring closes here: satin straight back
            rungs = col.rungs[::-1] if forward else col.rungs
            path += _satin(rungs, pull, spec.spacing, holes, min_width)
        else:
            seen.add(u)
            stack.append((u, nxt))
    path = _patch_gaps(grid, path, spec.spacing, holes)
    # a short walk back into the column to tie off on
    first = cols[at[root][0]]
    walk = first.walk if first.a == root else first.walk[::-1]
    ln = _Line(walk)
    if ln.total > 0:                # not from the very start, where the needle already went
        reach = min(LOCK_RUN_MM, ln.total)
        k = max(1, math.ceil(reach / 0.6))
        path += [ln.at(reach * i / k) for i in range(1, k + 1)]
    return drop_close(path, min_len)


def _patch_gaps(grid: _Grid, path: list[Point], spacing: float, holes: _Holes) -> list[Point]:
    """Fill what the stitches miss. Where columns meet at odd angles, or a corner's
    point lies between them, a sliver of the shape can stay bare; a bare patch over
    GAP_MM across gets a small zigzag across it, reaching a little onto the stitches
    round it, sewn from the nearest point the path passes."""
    if len(path) < 2:
        return path
    px = grid.px
    im = Image.new("1", (grid.w, grid.h), 0)
    d = ImageDraw.Draw(im)
    tw = max(1, round(THREAD_MM / px))
    pts = [((x - grid.x0) / px, (y - grid.y0) / px) for x, y in path]
    d.line(pts, fill=1, width=tw)
    for cx, cy in pts:
        d.ellipse([cx - tw / 2, cy - tw / 2, cx + tw / 2, cy + tw / 2], fill=1)
    bare = grid.inside & ~np.array(im, dtype=bool)
    if not bare.any():
        return path
    deep = distance(bare, px, int(GAP_MM / px) + 3)
    labels, n = label(bare)
    patches = []
    for k in range(1, n + 1):
        cells = labels == k
        if float(deep[cells].max()) < GAP_MM / 2 + px / 2:
            continue                              # a hairline sliver: the thread covers it
        rr, cc = np.nonzero(cells)
        xy = np.stack([grid.x0 + cc * px, grid.y0 + rr * px], axis=1)
        centre = xy.mean(axis=0)
        cov = np.cov((xy - centre).T) if len(xy) > 2 else np.eye(2)
        w, v = np.linalg.eigh(cov)
        along = v[:, 1]                           # the patch's long way: stitches go across
        acrossv = np.array([-along[1], along[0]])
        s_al = (xy - centre) @ along
        s_ac = (xy - centre) @ acrossv
        drops = []
        steps = np.arange(s_al.min(), s_al.max() + 1e-9, spacing) if s_al.max() > s_al.min() else [0.0]
        for i, t in enumerate(steps):
            near = np.abs(s_al - t) <= spacing
            if not near.any():
                continue
            lo, hi = s_ac[near].min() - GAP_REACH_MM, s_ac[near].max() + GAP_REACH_MM
            end = hi if i % 2 == 0 else lo
            q = centre + along * t + acrossv * end
            q = (float(q[0]), float(q[1]))
            if not holes.near(q):
                drops.append(q)
        if len(drops) >= 2:
            patches.append(((float(centre[0]), float(centre[1])), drops))
    if not patches:
        return path
    out = list(path)
    for centre, drops in patches:                # each from the nearest point of the path
        j = min(range(len(out)), key=lambda i: math.dist(out[i], centre))
        out = out[:j + 1] + drops + out[j + 1:]
        holes.add(drops)
    return out


def _node_pos(col: _Column, v: int) -> Point:
    """Where a column's centre walk meets node v."""
    return col.walk[0] if col.a == v else col.walk[-1]


# --------------------------------------------------------------------- public
SLIVER_MM = 1.5        # thin bits reaching less than this past a thick part are its corners
WEDGE_MM = 3.0         # a "thin" part this wide anywhere is the point of a thick stroke: rows
ROWS_INTO_SATIN_MM = 0.3   # rows (sewn last) run this far onto a thin part's satin
SATIN_INTO_ROWS_MM = 0.6   # and a thin part's satin starts this far inside the rows
JOIN_MM = 25.0         # pieces of one letter this close are joined by a run inside it


def _sub_grid(cells_mask: np.ndarray, x0: float, y0: float, px: float):
    """A piece of the shape (a boolean array on the shape's grid) on a grid of its own,
    cropped to it with an empty border: (_Grid, its cells), or None if empty."""
    rr, cc = np.nonzero(cells_mask)
    if len(rr) == 0:
        return None
    r0, r1, c0, c1 = rr.min() - 1, rr.max() + 2, cc.min() - 1, cc.max() + 2
    r0, c0 = max(r0, 0), max(c0, 0)
    sub = cells_mask[r0:r1, c0:c1]
    sub = np.pad(sub, 1) if (r0 == 0 or c0 == 0) else sub
    if r0 == 0 or c0 == 0:                         # padded: the origin moves one cell out
        x0, y0 = x0 - px, y0 - px
    cap = int(math.ceil(SATIN_MAX_MM / 2 / px)) + 2
    g = _Grid(sub, distance(sub, px, cap), x0 + c0 * px, y0 + r0 * px, px)
    rs, cs = np.nonzero(sub)
    return g, list(zip(rs.tolist(), cs.tolist()))


def satin_fill(rings, spec, rule: str = "nonzero", min_len: float = 0.4,
               here: Point | None = None, rows=None):
    """Sew the shape the rings enclose, piece by piece (nearest first, from `here`):
    parts up to SATIN_MAX_MM wide as satin, wider parts as rows. A letter with thick
    stems (STEM_MM or more) and thin strokes (Broadway, Bodoni, any serif font set large)
    gets rows in its thick parts and satin in its thin ones, overlapping where they meet. Its satin is
    sewn first, with the runs between its parts going through the thick parts, and the
    rows last, over those runs, so the letter needs no jumps and hides its travel.
    rows(rings, clip, travel, hidden): needle paths sewing the rings' area as rows, kept
    to the grid cells clip marks (None: everywhere; see fill._clip), travelling along the
    `travel` rings (None: the rings themselves), with hidden overriding whether a border
    will hide travel along the edge (None: as the caller has it). Default: fill.py's rows.
    Returns (paths, border): the paths in sewing order, and the outlines a border goes
    along, as (points, closed): the rings of the pieces sewn all in rows."""
    if rows is None:
        from dataclasses import replace

        from .fill import _fill_rows                # here, to avoid a circular import
        rows_spec = replace(spec, pattern="rows")

        def rows(part_rings, clip=None, travel=None, hidden=None):
            return _fill_rows(part_rings, rows_spec, min_len, None,
                              True if hidden is None else hidden, rule, clip, travel)
    if not rings:
        return [], []
    px = GRID_MM
    inside, x0, y0 = raster(rings, rule, px)
    if not inside.any():
        return [], []
    cap = int(math.ceil(SATIN_MAX_MM / 2 / px)) + 2
    dist = distance(inside, px, cap)
    labels, count = label(inside)
    h, w = labels.shape

    def cell(p):
        return int(round((p[1] - y0) / px)), int(round((p[0] - x0) / px))

    # each ring belongs to the piece most of its points touch
    ring_piece = []
    for ring in rings:
        votes: dict[int, int] = {}
        for p in ring[:: max(1, len(ring) // 24)]:
            r, c = cell(p)
            win = labels[max(r - 1, 0):r + 2, max(c - 1, 0):c + 2]
            for v in win[win > 0].tolist():
                votes[v] = votes.get(v, 0) + 1
        ring_piece.append(max(votes, key=votes.get) if votes else 0)

    margin = int(math.ceil((SATIN_MAX_MM / 2 + ROWS_INTO_SATIN_MM + spec.pull_comp) / px)) + 3
    jobs = []                       # (box for ordering, kind, data)
    for lab in range(1, count + 1):
        rr, cc = np.nonzero(labels == lab)
        widest = 2 * (float(dist[rr, cc].max()) - px / 2)
        if widest <= STEM_MM:
            jobs.append(("satin", lab, (rr, cc)))
            continue
        # wide somewhere: what a disc SATIN_MAX_MM across (STEM_MM if none fits) can reach is
        # thick (rows); the rest is thin (satin), apart from corners a round disc can't reach
        fits_satin = widest <= SATIN_MAX_MM
        radius = (STEM_MM if fits_satin else SATIN_MAX_MM) / 2
        r0, r1 = max(rr.min() - margin, 0), min(rr.max() + margin + 1, h)
        c0, c1 = max(cc.min() - margin, 0), min(cc.max() + margin + 1, w)
        comp = labels[r0:r1, c0:c1] == lab
        core = comp & (dist[r0:r1, c0:c1] > radius + px / 2)
        thick = comp & (distance(~core, px, int(radius / px) + 3) <= radius + 1e-9)
        thin_labels, n_thin = label(comp & ~thick)
        to_thick = distance(~thick, px, int(SLIVER_MM / px) + 3)
        strokes, broadest = [], 0.0
        for t in range(1, n_thin + 1):
            part = thin_labels == t
            width = 2 * (float(dist[r0:r1, c0:c1][part].max()) - px / 2)
            if float(to_thick[part].max()) < SLIVER_MM or width >= WEDGE_MM:
                thick |= part              # a corner, or the point of a thick stroke
            else:
                strokes.append(part)
                broadest = max(broadest, width)
        if fits_satin and not 0 < broadest <= THIN_RATIO * widest:
            jobs.append(("satin", lab, (rr, cc)))      # strokes much of a width: all satin
            continue
        mine = [rg for rg, lb in zip(rings, ring_piece) if lb == lab]
        ox, oy = x0 + c0 * px, y0 + r0 * px
        if not strokes:
            jobs.append(("rows", lab, (mine, None, [(rg, True) for rg in mine], None)))
            continue
        near = distance(~thick, px, int((ROWS_INTO_SATIN_MM + spec.pull_comp) / px) + 3)
        clip = (near <= ROWS_INTO_SATIN_MM + spec.pull_comp + 1e-9, ox, oy, px)
        # no border: commercial lettering mixing rows and satin has none, and one along
        # the thick parts only would come in pieces, each a jump to snip
        border: list = []
        satin_parts = []
        for part in strokes:                        # each thin part, reaching into the rows
            grown = comp & (distance(~part, px, int(SATIN_INTO_ROWS_MM / px) + 3)
                            <= SATIN_INTO_ROWS_MM + 1e-9)
            satin_parts.append(_sub_grid(grown, ox, oy, px))
        # runs between the thin parts go through the thick parts, which the rows cover
        # (reaching the thin parts' starts, just inside the rows)
        under = comp & (distance(~thick, px, int((SATIN_INTO_ROWS_MM + 0.3) / px) + 3)
                        <= SATIN_INTO_ROWS_MM + 0.2 + 1e-9)
        jobs.append(("mixed", lab, (mine, clip, border, _mask_rings(thick, ox, oy, px),
                                    [s for s in satin_parts if s],
                                    [(under, ox, oy), (comp, ox, oy)])))

    def box_of(job):
        kind, lab, data = job
        if kind == "satin":
            rr, cc = data
            return (x0 + cc.min() * px, y0 + rr.min() * px, x0 + cc.max() * px, y0 + rr.max() * px)
        pts = [p for rg in data[0] for p in rg]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))

    def sew_satin(g_cells, pos, prefer=None, min_width=SATIN_MIN_MM):
        g, cells = g_cells
        path = _sew_piece(g, cells, spec, min_len, pos, prefer, min_width)
        return [path] if len(path) >= 2 else []

    paths: list[list[Point]] = []
    borders: list[tuple[list[Point], bool]] = []
    todo = list(range(len(jobs)))
    boxes = [box_of(j) for j in jobs]
    pos = here
    while todo:
        if pos is None:
            k = min(todo, key=lambda i: boxes[i][0])
        else:
            k = min(todo, key=lambda i: _box_gap(boxes[i], pos))
        todo.remove(k)
        kind, lab, data = jobs[k]
        if kind == "satin":
            g_cells = _sub_grid(labels == lab, x0, y0, px)
            new = sew_satin(g_cells, pos) if g_cells else []
        else:
            mine, clip, border, travel = data[0], data[1], data[2], data[3]
            borders += border
            new = []
            masks = [(labels == lab, x0, y0)]
            if kind == "mixed":
                parts = list(data[4])
                masks = data[5]
                here_now = pos
                while parts:                        # the thin parts, nearest first
                    j = min(range(len(parts)),
                            key=lambda i: _gap(parts[i][0], here_now) if here_now else 0.0)
                    sewn = sew_satin(parts.pop(j), here_now, _marked(*masks[0], px),
                                     THIN_MIN_MM)
                    new += sewn
                    if sewn:
                        here_now = sewn[-1][-1]
            # rows last, over the runs; a mixed letter has no border to hide travel along
            # its edge, so that keeps a little inside
            hidden = None if kind == "rows" else False
            new += [p for p in rows(mine, clip, travel, hidden) if len(p) >= 2]
            new = _join_inside(new, masks, px, min_len)
        paths += new
        if new:
            pos = new[-1][-1]
    return paths, borders


def _join_inside(paths, masks, px, min_len):
    """Join paths one after another with a run of stitches inside the shape, where
    one can be found: a letter sewn in pieces then needs no jumps (each one a thread to
    snip, or a stop to cut it). masks: (cells, x of column 0, y of row 0)
    grids the run may cross, tried in order (the parts still to be covered first)."""
    out: list[list[Point]] = []
    for p in paths:
        run = None
        if out and math.dist(out[-1][-1], p[0]) <= JOIN_MM:
            for mask, ox, oy in masks:
                run = _travel(out[-1][-1], p[0], mask, ox, oy, px, min_len)
                if run is not None:
                    break
        if run is not None:
            out[-1] = drop_close(out[-1] + run[1:-1] + list(p), min_len)
        else:
            out.append(list(p))
    return out


def _mask_rings(mask, ox, oy, px) -> list[list[Point]]:
    """The edges of the marked cells, as closed rings in mm (holes included)."""
    from .contour import _iso_rings
    from .geometry import simplify
    field = np.pad(mask.astype(float), 1)
    rings = []
    for ring in _iso_rings(field, 0.5):
        pts = simplify([(ox + (c - 1) * px, oy + (r - 1) * px) for c, r in ring], px / 2)
        if len(pts) >= 4:
            rings.append(pts)
    return rings


def _marked(mask, ox, oy, px):
    """p -> is p on (or right beside) a marked cell of the grid?"""
    h, w = mask.shape

    def test(p):
        r, c = int(round((p[1] - oy) / px)), int(round((p[0] - ox) / px))
        win = mask[max(r - 2, 0):min(r + 3, h), max(c - 2, 0):min(c + 3, w)]
        return bool(win.any())
    return test


def _inside_line(a, b, mask, ox, oy, px) -> bool:
    """Does the straight stitch a-b stay on the marked cells (or right beside them)?"""
    h, w = mask.shape
    n = max(2, int(math.ceil(math.dist(a, b) / (px / 2))) + 1)
    t = np.linspace(0.0, 1.0, n)
    c = np.rint((a[0] + (b[0] - a[0]) * t - ox) / px).astype(np.int64)
    r = np.rint((a[1] + (b[1] - a[1]) * t - oy) / px).astype(np.int64)
    if (r < 1).any() or (r >= h - 1).any() or (c < 1).any() or (c >= w - 1).any():
        return False
    near = mask[r, c] | mask[r - 1, c] | mask[r + 1, c] | mask[r, c - 1] | mask[r, c + 1]
    return bool(near.all())


def _travel(a, b, mask, ox, oy, px, min_len):
    """Run stitches from a to b over the marked cells: straight if it can, else along
    the shortest way round found on the grid. None if there is none."""
    if _inside_line(a, b, mask, ox, oy, px):
        return resample(np.asarray([a, b]), WALK_MM, 35.0, min_len)
    route = _route(a, b, mask, ox, oy, px) or _route(a, b, mask, ox, oy, px, whole=True)
    if route is None:
        return None
    from .geometry import simplify, subdivide
    for tol in (0.15, 0.05):              # along the route's own straight stretches, so the
        line = simplify(route, tol)       # stitches don't cut its corners out of the shape
        if not all(_inside_line(p, q, mask, ox, oy, px) for p, q in zip(line, line[1:])):
            continue
        # corners closer together than a stitch: skipped where the shortcut stays inside
        keep = [line[0]]
        for i in range(1, len(line)):
            q = line[i]
            if i < len(line) - 1 and math.dist(keep[-1], q) < min_len and \
                    _inside_line(keep[-1], line[i + 1], mask, ox, oy, px):
                continue
            keep.append(q)
        pts = [keep[0]]
        for p, q in zip(keep, keep[1:]):
            pts += subdivide(p, q, WALK_MM)
        if all(_inside_line(p, q, mask, ox, oy, px) for p, q in zip(pts, pts[1:])):
            return drop_close(pts, min_len)
    return None


def _route(a, b, mask, ox, oy, px, whole: bool = False):
    """The shortest way from a to b over the marked cells (8 directions), as points in
    mm from a to b, looked for near the two ends (or, with whole, anywhere on the grid,
    up to twice JOIN_MM long); None if there is none."""
    h, w = mask.shape
    ra, ca = int(round((a[1] - oy) / px)), int(round((a[0] - ox) / px))
    rb, cb = int(round((b[1] - oy) / px)), int(round((b[0] - ox) / px))
    m = int(3.0 / px)
    if whole:
        r0, r1, c0, c1 = 0, h, 0, w
    else:
        r0, r1 = max(min(ra, rb) - m, 0), min(max(ra, rb) + m + 1, h)
        c0, c1 = max(min(ca, cb) - m, 0), min(max(ca, cb) + m + 1, w)
    if r0 >= r1 or c0 >= c1:
        return None
    sub = mask[r0:r1, c0:c1]

    def snap(r, c):                       # an end on the edge: the nearest marked cell
        best = None
        for dr in range(-3, 4):
            for dc in range(-3, 4):
                rr, cc = r - r0 + dr, c - c0 + dc
                if 0 <= rr < sub.shape[0] and 0 <= cc < sub.shape[1] and sub[rr, cc]:
                    if best is None or dr * dr + dc * dc < best[0]:
                        best = (dr * dr + dc * dc, rr, cc)
        return None if best is None else best[1:]

    s, t = snap(ra, ca), snap(rb, cb)
    if s is None or t is None:
        return None
    steps = np.full(sub.shape, -1, dtype=np.int32)
    steps[s] = 0
    front = np.zeros(sub.shape, dtype=bool)
    front[s] = True
    n = 0
    while steps[t] < 0:                   # spread out one cell at a time
        n += 1
        if n > 2 * JOIN_MM / px:
            return None
        grow = np.zeros_like(front)
        grow[1:, :] |= front[:-1, :]
        grow[:-1, :] |= front[1:, :]
        grow[:, 1:] |= front[:, :-1]
        grow[:, :-1] |= front[:, 1:]
        grow[1:, 1:] |= front[:-1, :-1]
        grow[:-1, :-1] |= front[1:, 1:]
        grow[1:, :-1] |= front[:-1, 1:]
        grow[:-1, 1:] |= front[1:, :-1]
        grow &= sub & (steps < 0)
        if not grow.any():
            return None
        steps[grow] = n
        front = grow
    cells = [t]
    r, c = t
    while steps[r, c] > 0:                # and back along falling step counts
        k = steps[r, c] - 1
        for dr, dc in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            rr, cc = r + dr, c + dc
            if 0 <= rr < sub.shape[0] and 0 <= cc < sub.shape[1] and steps[rr, cc] == k:
                r, c = rr, cc
                break
        cells.append((r, c))
    cells.reverse()
    return [a] + [(ox + (c0 + cc) * px, oy + (r0 + rr) * px) for rr, cc in cells] + [b]


def _box_gap(box, p: Point) -> float:
    """Distance from p to a box (x0, y0, x1, y1)."""
    dx = max(box[0] - p[0], 0.0, p[0] - box[2])
    dy = max(box[1] - p[1], 0.0, p[1] - box[3])
    return math.hypot(dx, dy)


def _gap(g: _Grid, p: Point) -> float:
    """Distance from p to a piece's box."""
    x1, y1 = g.x0 + g.w * g.px, g.y0 + g.h * g.px
    dx = max(g.x0 - p[0], 0.0, p[0] - x1)
    dy = max(g.y0 - p[1], 0.0, p[1] - y1)
    return math.hypot(dx, dy)
