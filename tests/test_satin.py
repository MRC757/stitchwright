"""Tests: satin fill (narrow shapes sewn as satin that follows the shape), the borders
filled shapes get, lettering's defaults, and reading thread colours from PES files."""
import math

import numpy as np
import pytest
from PIL import Image, ImageDraw

from conftest import SAMPLE, any_font, hole, square
from stitchwright.fill import (BORDER, TEXT_BORDER, FillSpec, SatinSpec, STYLE_DEFAULTS,
                               closed_rings, fill_paths)
from stitchwright.satin_fill import label, raster, satin_fill
from stitchwright.svg_import import DesignObject, Polyline


def circle(cx, cy, r, n=120, reverse=False):
    pts = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
           for i in range(n)]
    pts = pts[::-1] if reverse else pts
    return Polyline(pts + [pts[0]], True)


def widest_gap(rings, paths, px=0.05, thread=0.4):
    """How wide (mm) the widest bare patch left between the stitches is: thread spreads
    over narrower ones on the fabric."""
    from stitchwright.satin_fill import distance
    inside, x0, y0 = raster(rings, "nonzero", px)
    h, w = inside.shape
    im = Image.new("1", (w, h), 0)
    d = ImageDraw.Draw(im)
    tw = max(1, round(thread / px))
    for p in paths:
        q = [((x - x0) / px, (y - y0) / px) for x, y in p]
        d.line(q, fill=1, width=tw)
        for cx, cy in q:
            d.ellipse([cx - tw / 2, cy - tw / 2, cx + tw / 2, cy + tw / 2], fill=1)
    bare = inside & ~np.array(im)
    return 2 * float(distance(bare, px, 40).max()) if bare.any() else 0.0


def coverage(rings, paths, px=0.05, thread=0.4):
    """(share of the shape's area under 0.4 mm thread, largest bare patch in mm2)."""
    inside, x0, y0 = raster(rings, "nonzero", px)
    h, w = inside.shape
    im = Image.new("1", (w, h), 0)
    d = ImageDraw.Draw(im)
    tw = max(1, round(thread / px))
    for p in paths:
        q = [((x - x0) / px, (y - y0) / px) for x, y in p]
        d.line(q, fill=1, width=tw)
        for cx, cy in q:
            d.ellipse([cx - tw / 2, cy - tw / 2, cx + tw / 2, cy + tw / 2], fill=1)
    bare = inside & ~np.array(im)
    lab, n = label(bare)
    biggest = int(np.bincount(lab.ravel())[1:].max()) if n else 0
    return 1 - bare.sum() / inside.sum(), biggest * px * px


def short_runs(path, under=0.5):
    """The longest run of consecutive stitches shorter than `under` mm."""
    best = run = 0
    for a, b in zip(path, path[1:]):
        run = run + 1 if math.dist(a, b) < under else 0
        best = max(best, run)
    return best


# --- satin fill -------------------------------------------------------------------


def test_a_bar_is_sewn_as_satin_from_edge_to_edge():
    bar = square(0, -1, 20, 1)                       # 20 x 2 mm
    paths, wide = satin_fill(closed_rings([bar]), FillSpec())
    assert len(paths) == 1 and not wide              # one piece, nothing left for rows
    pts = paths[0]
    edge = [p for p in pts if abs(p[1]) > 0.9]       # drops on the two long edges
    assert len(edge) > 0.8 * len(pts)
    top = sorted(p[0] for p in edge if p[1] > 0 and 1 < p[0] < 19)
    gaps = np.diff(top)
    assert np.median(gaps) == pytest.approx(2 * FillSpec().spacing, abs=0.05)   # 0.4 mm apart
    # the column is as wide as the bar, plus half the pull compensation each side
    assert max(abs(p[1]) for p in pts) == pytest.approx(1 + FillSpec().pull_comp / 2, abs=0.08)
    assert coverage(closed_rings([bar]), paths)[0] > 0.98


def test_parts_wider_than_satin_are_sewn_as_rows():
    big = square(0, 0, 20, 20)
    ring = closed_rings([big])[0]
    paths, border = satin_fill([ring], FillSpec(angle=0))
    assert paths and border == [(ring, True)]                # all rows, bordered all round
    ys = sorted({round(p[1], 3) for path in paths for p in path if 1 < p[0] < 19})
    assert np.median(np.diff(ys)) == pytest.approx(FillSpec().spacing, abs=0.01)   # rows
    info = {}
    assert fill_paths([big], FillSpec(), info=info) and info["border"] == [(ring, True)]


def test_a_letter_with_a_thick_stem_and_thin_arms_mixes_rows_and_satin():
    """Like Broadway's E: rows in the 10 mm stem, satin in the 1.2 mm arms, overlapping
    where they meet; one path (the runs between parts go under the rows, sewn last);
    and no border, as commercial lettering mixing the two has none."""
    e = Polyline([(0, 0), (20, 0), (20, 1.2), (10, 1.2), (10, 9.4), (17, 9.4), (17, 10.6),
                  (10, 10.6), (10, 18.8), (20, 18.8), (20, 20), (0, 20), (0, 0)], True)
    rings = closed_rings([e])
    paths, border = satin_fill(rings, FillSpec(angle=0))
    assert len(paths) == 1                                   # no jumps inside the letter
    path = paths[0]
    covered, bare = coverage(rings, paths)
    assert covered > 0.99 and bare < 0.3
    # the arms: satin, from edge to edge of the 1.2 mm arm (stitches across it)
    arm = [(a, b) for a, b in zip(path, path[1:])
           if 12 < a[0] < 19 and 12 < b[0] < 19 and 9 < a[1] < 11 and 9 < b[1] < 11]
    assert arm and sum(abs(b[1] - a[1]) > 0.8 for a, b in arm) > 0.7 * len(arm)
    # the stem: rows, 0.2 mm apart
    ys = sorted({round(p[1], 3) for p in path if 2 < p[0] < 8 and 2 < p[1] < 8})
    assert np.median(np.diff(ys)) == pytest.approx(FillSpec().spacing, abs=0.01)
    assert border == []
    # rows last: the stem's rows (pull compensation included) are the end of the path
    assert -0.5 <= path[-1][0] <= 10.5


def _stitches_over(rings, paths, px=0.05, thread=0.4):
    """How many stitches lie over each cell of the shape (thread `thread` mm wide)."""
    inside, x0, y0 = raster(rings, "nonzero", px)
    h, w = inside.shape
    count = np.zeros((h, w), dtype=np.int32)
    for p in paths:
        for a, b in zip(p, p[1:]):
            im = Image.new("1", (w, h), 0)
            ImageDraw.Draw(im).line([((a[0] - x0) / px, (a[1] - y0) / px),
                                     ((b[0] - x0) / px, (b[1] - y0) / px)],
                                    fill=1, width=round(thread / px))
            count += np.array(im, dtype=np.int32)
    return count, inside, x0, y0


def test_a_small_thick_and_thin_letter_sews_its_thin_strokes_first():
    """A 5 mm stem would fit satin, but sewn between a thin stroke's walk and its satin it
    pulled the fabric in and the satin missed the walk (Broadway R, 11 mm, PE540D)."""
    from stitchwright.fill import FillSpec
    from stitchwright.satin_fill import THIN_MIN_MM, satin_fill
    letter = [(0, 0), (12, 0), (12, .7), (5, .7), (5, 11), (0, 11), (0, 0)]
    paths, border = satin_fill([letter], FillSpec())
    assert len(paths) == 1 and not border
    pts = paths[0]
    arm = [i for i, (x, _) in enumerate(pts) if x > 6]
    low = [i for i, (x, y) in enumerate(pts) if x < 5 and y > 3]
    assert max(arm) < min(low)                              # the arm is finished first
    ys = [y for x, y in pts if 7 < x < 11]
    assert THIN_MIN_MM - 0.1 <= max(ys) - min(ys) <= THIN_MIN_MM + 0.2


def test_strokes_of_similar_widths_stay_satin():
    from stitchwright.fill import FillSpec
    from stitchwright.satin_fill import satin_fill
    letter = [(0, 0), (14, 0), (14, 2.4), (5, 2.4), (5, 14), (0, 14), (0, 0)]
    pts = satin_fill([letter], FillSpec())[0][0]
    stem = [math.dist(a, b) for a, b in zip(pts, pts[1:]) if a[1] > 5 and b[1] > 5]
    assert sum(d > 4.8 for d in stem) > 0.5 * len(stem)     # edge to edge across the stem


def test_where_strokes_cross_the_crossing_is_sewn_once():
    """A plus sign: the crossing is covered by one bar going through, not by both
    (a doubled-up lump), and no needle hole is used three times over."""
    plus = Polyline([(-10, -1), (-1, -1), (-1, -10), (1, -10), (1, -1), (10, -1), (10, 1),
                     (1, 1), (1, 10), (-1, 10), (-1, 1), (-10, 1), (-10, -1)], True)
    rings = closed_rings([plus])
    paths, _ = satin_fill(rings, FillSpec())
    assert len(paths) == 1
    covered, bare = coverage(rings, paths)
    assert covered > 0.98 and bare < 0.3 and widest_gap(rings, paths) <= 0.3
    count, inside, x0, y0 = _stitches_over(rings, paths)
    px = 0.05

    def region(xa, xb, ya, yb):
        c0, c1 = int((xa - x0) / px), int((xb - x0) / px)
        r0, r1 = int((ya - y0) / px), int((yb - y0) / px)
        return count[r0:r1, c0:c1][inside[r0:r1, c0:c1]]

    arm = region(4, 8, -0.8, 0.8)
    middle = region(-0.8, 0.8, -0.8, 0.8)
    assert np.percentile(middle, 90) <= np.percentile(arm, 90) + 2
    drops = [q for p in paths for q in p]
    crowded = [i for i, q in enumerate(drops)
               if sum(1 for j, r in enumerate(drops) if abs(i - j) > 1 and math.dist(q, r) < 0.15) >= 2]
    assert not crowded


def test_lettering_doesnt_reuse_needle_holes():
    """Joins and tight curves: no needle drop goes down in the same hole as earlier
    ones (piled-up thread, worn thread)."""
    from stitchwright.text import TextSpec, text_polylines
    name, path, idx = any_font()
    polys, _ = text_polylines(TextSpec("Ree", path, name, idx, 16))
    paths, _ = satin_fill(closed_rings(polys), FillSpec())
    drops = [q for p in paths for q in p]
    near = sum(1 for i, q in enumerate(drops)
               if any(abs(i - j) > 1 and math.dist(q, r) < 0.15 for j, r in enumerate(drops)))
    assert near <= 0.02 * len(drops)


def test_travel_never_leaves_a_hairline_shape():
    """Without an outline, travel runs a little inside the fill; where the shape is
    thinner than that (a hairline), it stays on the edge, not outside it."""
    from stitchwright.fill import _inside_fill
    hair = Polyline([(0, 0), (12, 0), (12, 0.4), (6.2, 0.4), (6.2, 8), (5.8, 8), (5.8, 0.4),
                     (0, 0.4), (0, 0)], True)
    rings = closed_rings([hair])
    paths = fill_paths([hair], FillSpec(pattern="rows", angle=45, underlay=False), hidden=False)
    pts = [p for path in paths for p in path]
    assert pts
    outside = [p for p in pts if not _inside_fill(p, rings) and
               min(abs(p[1]), abs(p[1] - 0.4), abs(p[0] - 5.8), abs(p[0] - 6.2)) > 0.25]
    assert not outside


def test_dots_rings_and_triangles_are_covered():
    shapes = [[circle(0, 0, 2)], [circle(10, 0, 3), circle(10, 0, 1.6, reverse=True)],
              [Polyline([(20, 2), (23, -2), (26, 2), (20, 2)], True)], [square(30, -2, 34, 2)]]
    for polys in shapes:
        rings = closed_rings(polys)
        paths, wide = satin_fill(rings, FillSpec())
        assert len(paths) == 1 and not wide
        covered, bare = coverage(rings, paths)
        assert covered > 0.97 and bare < 0.5
        assert min(math.dist(a, b) for a, b in zip(paths[0], paths[0][1:])) >= 0.4 - 1e-9


def test_letters_are_sewn_as_satin_without_jumps_or_runs_of_short_stitches():
    from stitchwright.text import TextSpec, text_polylines
    name, path, idx = any_font()
    polys, _ = text_polylines(TextSpec("Sew 8", path, name, idx, 14))
    rings = closed_rings(polys)
    paths, wide = satin_fill(rings, FillSpec())
    assert not wide and len(paths) == 4               # one path per letter: no jumps inside
    covered, bare = coverage(rings, paths)
    assert covered > 0.96 and bare < 0.6 and widest_gap(rings, paths) <= 0.45
    for p in paths:
        steps = [math.dist(a, b) for a, b in zip(p, p[1:])]
        assert min(steps) >= 0.4 - 1e-9
        assert max(steps) <= 7.0 + 1e-6               # satin stitches are split past 7 mm
        assert short_runs(p) <= 2                     # no runs of short stitches (thread wear)


def test_satin_fill_follows_the_fill_rule():
    """A hole stays empty whichever way the fill rule counts it."""
    rings = closed_rings([square(0, 0, 4, 10), hole(1.5, 3, 2.5, 7)])
    for rule in ("nonzero", "evenodd"):
        paths, _ = satin_fill(rings, FillSpec(), rule)
        assert paths
        inside_hole = [p for path in paths for p in path if 1.7 < p[0] < 2.3 and 3.3 < p[1] < 6.7]
        assert not inside_hole


def test_border_is_sewn_only_around_the_parts_filled_with_rows():
    from stitchwright.stitching import Settings, plan_blocks
    o = DesignObject(1, "o", "Path", (0, 0, 0), [square(0, 0, 20, 20), square(30, 0, 32, 20)],
                     color=(0, 0, 0), fill=FillSpec(), satin=BORDER)
    blocks = plan_blocks([o], Settings())
    border = [p for b in blocks for r in b.runs if r.kind == "satin" for p in r.points]
    assert border and all(p[0] < 22 for p in border)            # the wide square only
    fill = [p for b in blocks for r in b.runs if r.fill for p in r.points]
    assert any(p[0] > 29 for p in fill)                          # the bar: satin fill


# --- defaults ---------------------------------------------------------------------


def test_defaults_are_what_commercial_designs_use():
    from stitchwright.fill import KNOCKOUT_OVERLAP_MM
    spec = FillSpec()
    assert spec.pattern == "satin" and spec.stitch_len == 4.0 and spec.spacing == 0.2
    assert SatinSpec().spacing == 0.2 and STYLE_DEFAULTS["satin"][1] == 0.2
    assert KNOCKOUT_OVERLAP_MM == 1.0


def test_new_text_is_satin_lettering_and_single_line_text_a_run():
    from stitchwright.document import Document
    from stitchwright.stitching import Settings
    from stitchwright.text import TextSpec
    name, path, idx = any_font()
    doc = Document()
    oid, _ = doc.add_text(TextSpec("Hi", path, name, idx, 12))
    assert doc.fills[oid].pattern == "satin" and doc.satins[oid] == TEXT_BORDER
    assert oid not in doc.no_outline
    plan = doc.plan(Settings()).plan
    assert [tu.object_ids for tu in plan.report.thread_map] == [[f"{oid} fill"]]  # no border
    # switching to a single-line font sews a run stitch; and back to satin again
    doc.edit_text(oid, TextSpec("Hi", "hershey:futural", "Single-line Sans", 0, 12))
    assert oid not in doc.fills and oid not in doc.satins
    doc.edit_text(oid, TextSpec("Hi", path, name, idx, 12))
    assert doc.fills[oid].pattern == "satin"
    # starting over keeps lettering in satin
    doc.reset_all()
    assert doc.fills[oid].pattern == "satin" and doc.satins[oid] == TEXT_BORDER


def test_svg_text_comes_in_as_satin_lettering(tmp_path):
    from conftest import write_svg
    from stitchwright.svg_import import load_svg
    any_font()
    d = load_svg(write_svg(tmp_path, '<text x="5" y="20" font-family="Arial" '
                                     'font-size="12">Ab</text>'))
    text = d.objects[0]
    assert text.fill.pattern == "satin" and text.satin == TEXT_BORDER


def test_filled_shapes_get_a_satin_border_unless_told_otherwise(tmp_path):
    from stitchwright.cli import main
    from stitchwright.convert import Choices, plan_design
    from stitchwright.svg_import import load_svg

    def labels(**kw):
        plan = plan_design(load_svg(SAMPLE), Choices(**kw), placed=True)
        return [i for tu in plan.report.thread_map for i in tu.object_ids]

    assert "sun satin" in labels(fills={"sun": None})
    assert "sun" in labels(fills={"sun": None}, satins={"sun": "run"})
    assert main(["convert", SAMPLE, "-o", str(tmp_path / "o.pes"), "--fill", "sun",
                 "--outline", "sun=run"]) == 0


def test_default_stitches_depend_on_the_kind_of_object():
    from stitchwright.document import Document
    from stitchwright.text import TextSpec
    name, path, idx = any_font()
    doc = Document()
    doc.add_objects([
        DesignObject(1, "shape", "Rect", (0, 0, 0), [square(0, 0, 10, 10)], color=(0, 0, 0)),
        DesignObject(2, "line", "Polyline", (0, 0, 0), [Polyline([(0, 0), (10, 5)], False)],
                     color=(0, 0, 0)),
        DesignObject(3, "picture3", "Picture", (0, 0, 0), [square(0, 0, 10, 10)],
                     color=(0, 0, 0))])
    assert doc.default_stitches("shape") == (FillSpec(), True, BORDER)
    assert doc.default_stitches("line") == (None, True, None)
    assert doc.default_stitches("picture3") == (FillSpec(), False, None)    # traced: no outline
    text, _ = doc.add_text(TextSpec("Hi", path, name, idx, 12))
    assert doc.default_stitches(text) == (FillSpec(), True, TEXT_BORDER)
    single, _ = doc.add_text(TextSpec("Hi", "hershey:futural", "Single-line Sans", 0, 12))
    assert doc.default_stitches(single) == (None, True, None)


def _buttons(widget):
    from tkinter import ttk
    out = []
    for child in widget.winfo_children():
        if isinstance(child, ttk.Button):
            out.append(child.cget("text"))
        out += _buttons(child)
    return out


def test_set_to_defaults_fills_in_the_default_stitches(window):
    from stitchwright.dialogs import FillDialog
    old = FillSpec(angle=30, spacing=0.4, stitch_len=3.5, underlay=False, pattern="rows")
    dlg = FillDialog(window, 1.0, "t", old, True, (0, 0, 0), None,
                     defaults=(FillSpec(), True, TEXT_BORDER))
    assert "Set to defaults" in _buttons(dlg)
    assert dlg.v_style.get() == "run" and dlg._pattern() == "rows"
    dlg._set_defaults()
    assert dlg._pattern() == "satin" and dlg.v_len.get() == "4" and dlg.v_width.get() == "1.5"
    dlg._ok()
    assert dlg.result == {"fill": FillSpec(), "outline": True, "satin": TEXT_BORDER}
    # a traced picture's default: filled, no outline
    pic = FillDialog(window, 1.0, "t", old, True, (0, 0, 0), BORDER,
                     defaults=(FillSpec(), False, None))
    pic._set_defaults()
    pic._ok()
    assert pic.result == {"fill": FillSpec(), "outline": False, "satin": None}
    # no defaults given: no button
    plain = FillDialog(window, 1.0, "t", None, True, (0, 0, 0), None)
    assert "Set to defaults" not in _buttons(plain)
    plain.destroy()


def test_fill_dialog_offers_a_satin_border_for_a_new_fill(window):
    from stitchwright.dialogs import FillDialog
    fresh = FillDialog(window, 1.0, "t", None, True, (0, 0, 0), None)
    assert fresh.v_style.get() == "satin" and fresh.v_ospacing.get() == "0.2"
    assert fresh._pattern() == "satin"
    fresh.destroy()
    # a shape already filled with a run outline keeps it
    kept = FillDialog(window, 1.0, "t", FillSpec(pattern="rows"), True, (0, 0, 0), None)
    assert kept.v_style.get() == "run" and kept._pattern() == "rows"
    kept.destroy()


# --- PES thread colours -----------------------------------------------------------


def _mfc_utf16(text: str) -> bytes:
    """A string as Brother's newer software writes it into a PES header."""
    return b"\xff\xfe\xff" + bytes([len(text)]) + text.encode("utf-16-le")


def _pec_of(tmp_path, colours):
    """The PEC section of a PES that pyembroidery writes for stitches in these colours."""
    import pyembroidery
    p = pyembroidery.EmbPattern()
    for i, c in enumerate(colours):
        p.add_thread(pyembroidery.EmbThread(c))
        for k in range(6):
            p.add_stitch_absolute(pyembroidery.STITCH, 10 * k + 100 * i, 20 * (k % 2))
        p.add_command(pyembroidery.COLOR_CHANGE if i < len(colours) - 1 else pyembroidery.END)
    out = tmp_path / "v1.pes"
    pyembroidery.write_pes(p, str(out), {"version": 1})
    data = out.read_bytes()
    return data[int.from_bytes(data[8:12], "little"):]


def _pes_v8(pec: bytes, threads: list[bytes]) -> bytes:
    head = (b"#PES0080" + b"\0" * 4 + b"\x01\x00\x30\x31" + b"\0" * 5 + b"\0" * 38 + b"\0"
            + b"\0" * 26 + b"\0\0" * 3 + len(threads).to_bytes(2, "little") + b"".join(threads))
    head = head[:8] + len(head).to_bytes(4, "little") + head[12:]
    return head + pec


def _thread(catalog, rgb, name, brand, text=_mfc_utf16):
    return text(catalog) + bytes(rgb) + b"\x00\x01\x00\x00\x00" + text(name) + text(brand) + text("")


def test_pes_threads_written_as_utf16_are_read(tmp_path):
    """PE-Design and Artspira write the thread table in UTF-16; pyembroidery reads it as
    8-bit text and gets every colour wrong."""
    from stitchwright.pes_import import load_stitches
    pec = _pec_of(tmp_path, ["#000000", "#ffffff"])
    path = tmp_path / "v8.pes"
    path.write_bytes(_pes_v8(pec, [_thread("0020", (0, 0, 0), "Black", "Isacord 40"),
                                   _thread("1165", (0xE0, 0xE0, 0xE0), "N/A", "Marathon 120d/2")]))
    d = load_stitches(str(path))
    assert [o.color for o in d.objects] == [(0, 0, 0), (0xE0, 0xE0, 0xE0)]


def test_pes_threads_written_as_8_bit_text_are_read(tmp_path):
    from stitchwright.pes_import import load_stitches

    def text8(s):
        return bytes([len(s)]) + s.encode("latin-1")

    pec = _pec_of(tmp_path, ["#ff0000", "#0000ff"])
    path = tmp_path / "v8.pes"
    path.write_bytes(_pes_v8(pec, [_thread("800", (0xED, 0x17, 0x1F), "Red", "Brother", text8),
                                   _thread("405", (0x0A, 0x55, 0xA3), "Blue", "Brother", text8)]))
    assert [o.color for o in load_stitches(str(path)).objects] == [(0xED, 0x17, 0x1F),
                                                                  (0x0A, 0x55, 0xA3)]


def test_an_unreadable_thread_table_falls_back_to_the_machine_colours(tmp_path):
    import pyembroidery
    from stitchwright.pes_import import load_stitches
    pec = _pec_of(tmp_path, ["#000000", "#ffffff"])
    path = tmp_path / "v8.pes"
    path.write_bytes(_pes_v8(pec, [_thread("0020", (1, 2, 3), "Bl\x01ck", "?"),
                                   _thread("1165", (4, 5, 6), "N/A", "?")]))
    machine = [o.color for o in load_stitches(str(tmp_path / "v1.pes")).objects]
    assert [o.color for o in load_stitches(str(path)).objects] == machine
    assert machine[0] != (1, 2, 3)
    assert pyembroidery.read(str(path)) is not None
