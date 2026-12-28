"""Tests: automatic thread cuts at long jumps within a colour (Settings.cut_dist).

The PE540D cuts the thread where a colour ends, and nowhere else. A test sew-out
(2026-12-28) showed it cutting where a PES ends a colour and starts the same one again,
and not at an ordinary jump, so that is how a cut is written.
"""
import math

import pyembroidery
import pytest

from conftest import RED, write_svg
from stitchwright.cli import main
from stitchwright.convert import (CUT_MIN, ConversionError, build_pattern, estimate_minutes,
                                  plan_design, write_machine_file)
from stitchwright.document import Document
from stitchwright.pes_import import load_stitches
from stitchwright.project import load_project, save_project
from stitchwright.stitching import ColorBlock, Run, Settings
from stitchwright.svg_import import Design, DesignObject, Polyline

BLACK = (0, 0, 0)


def line(i, x, y=0.0, color=BLACK, length=5.0):
    return DesignObject(i, f"line{i}", "Path", color,
                        [Polyline([(x, y), (x + length, y)], False)], color=color)


def design():
    """Black lines with gaps of 5 and 20 mm between them, then a red one."""
    return Design([line(1, 0), line(2, 10), line(3, 35), line(4, 35, 30, RED)], [])


def plan(cut=0.0, d=None):
    return plan_design(d or design(), placed=True, settings=Settings(cut_dist=cut))


def commands(pattern):
    return [c & 0xFF for _, _, c in pattern.stitches if (c & 0xFF) != pyembroidery.STITCH]


def needle_points(pattern):
    return [(x, y) for x, y, c in pattern.stitches if (c & 0xFF) == pyembroidery.STITCH]


def pec_colours(path):
    data = open(path, "rb").read()
    pec = int.from_bytes(data[8:12], "little")
    return list(data[pec + 49:pec + 50 + data[pec + 48]])


def test_no_cuts_unless_asked_for():
    rep = plan().report
    assert Settings().cut_dist == 0
    assert (rep.cut_count, rep.loose_count, rep.color_blocks) == (0, 2, 2)


@pytest.mark.parametrize("version", [1, 6])
def test_a_long_jump_ends_the_colour_and_starts_it_again(tmp_path, version):
    p = plan(10)
    assert (p.report.cut_count, p.report.loose_count) == (1, 1)     # the 20 mm gap, not the 5
    out = str(tmp_path / "o.pes")
    write_machine_file(p, out, version)
    black, again, red = pec_colours(out)
    assert black == again != red
    assert commands(pyembroidery.read_pes(out)).count(pyembroidery.STOP) == 1


def test_cuts_change_no_needle_point_and_add_no_thread():
    off, on = plan(), plan(10)
    assert needle_points(on.pattern) == needle_points(off.pattern)
    assert on.report.color_blocks == off.report.color_blocks == len(on.report.thread_map) == 2
    assert [t.stitches for t in on.report.thread_map] == [t.stitches for t in off.report.thread_map]
    assert len(on.pattern.threadlist) == 2


def test_a_jump_of_exactly_the_length_is_not_cut():
    d = Design([line(1, 0), line(2, 15)], [])             # 10 mm apart
    assert plan(10, d).report.cut_count == 0
    assert plan(9.9, d).report.cut_count == 1


def test_a_cut_is_a_short_stop_not_a_thread_change():
    assert estimate_minutes(0, 0, 2, 650, cuts=3)[1] == pytest.approx(2 + 3 * CUT_MIN)
    assert plan(10).report.change_minutes == pytest.approx(1 + CUT_MIN)


def test_other_formats_get_a_trim_instead_of_a_stop(tmp_path):
    out = str(tmp_path / "o.dst")
    write_machine_file(plan(10), out)
    back = commands(pyembroidery.read_dst(out))
    assert back.count(pyembroidery.COLOR_CHANGE) == 1 and back.count(pyembroidery.TRIM) == 1


def test_no_trim_at_a_colour_change():
    cmds = commands(plan().pattern)
    i = cmds.index(pyembroidery.COLOR_CHANGE)
    assert pyembroidery.TRIM not in (cmds[i - 1], cmds[i + 1])
    assert plan().report.trim_count == 1


def test_runs_that_meet_are_sewn_without_a_jump_of_no_length():
    a = Run([(0, 0), (10, 0)], False, "a")
    b = Run([(10, 0), (20, 0)], False, "b")
    p = build_pattern([ColorBlock(BLACK, [a, b])], Settings(cut_dist=5))
    assert commands(p) == [pyembroidery.JUMP, pyembroidery.END]
    pts = needle_points(p)
    assert all(math.dist(p, q) > 0 for p, q in zip(pts, pts[1:]))


def test_reopened_pes_keeps_its_cuts(tmp_path):
    out = str(tmp_path / "o.pes")
    first = plan(10)
    write_machine_file(first, out)
    d = load_stitches(out)
    assert len(d.objects) == 2                              # still one object per thread
    assert [pl.cut_before for pl in d.objects[0].polylines] == [False, False, True]
    again = plan(0, d)                                      # kept with the setting off, too
    assert again.report.cut_count == 1
    assert again.report.stitch_count == first.report.stitch_count


def test_cuts_survive_the_window_document_and_projects(tmp_path):
    out = str(tmp_path / "o.pes")
    write_machine_file(plan(10), out)
    doc = Document()
    doc.add_objects(load_stitches(out).objects, True)
    assert doc.plan(Settings()).plan.report.cut_count == 1
    path = str(tmp_path / "p.stitchwright")
    save_project(path, doc.to_project({}))
    other = Document()
    other.load_project(load_project(path), path)
    assert other.plan(Settings()).plan.report.cut_count == 1


def test_too_many_cuts_for_a_pes(tmp_path):
    a = [Run([(i % 2 * 30, i * 0.3), (i % 2 * 30 + 5, i * 0.3)], False, "a") for i in range(300)]
    d = Design([DesignObject(1, "a", "Stitches", BLACK,
                             [Polyline(r.points, False) for r in a], color=BLACK,
                             stitches=True)], [])
    p = plan(10, d)
    assert p.report.cut_count == 299
    assert any("more than a PES file can hold" in w for w in p.report.warnings)
    out = tmp_path / "o.pes"
    with pytest.raises(ConversionError, match="cut only at longer jumps"):
        write_machine_file(p, str(out))
    assert not out.exists()
    write_machine_file(p, str(tmp_path / "o.dst"))          # trims have no such limit


@pytest.mark.parametrize("bad", [-1, math.nan, math.inf])
def test_a_bad_jump_length_is_refused(bad):
    with pytest.raises(ConversionError, match="jump length"):
        plan(bad)


def test_command_line_option(tmp_path, capsys):
    svg = write_svg(tmp_path, '<path d="M5 5H15M40 5H50" stroke="#000" fill="none"/>')
    out = str(tmp_path / "o.pes")
    assert main(["convert", svg, "-o", out]) == 0
    assert "0 automatic cuts within a colour, 1 jumps to snip" in capsys.readouterr().out
    assert main(["convert", svg, "-o", out, "--cut-jumps", "10"]) == 0
    assert "1 automatic cuts within a colour, 0 jumps to snip" in capsys.readouterr().out
    assert len(set(pec_colours(out))) == 1 and len(pec_colours(out)) == 2


def test_window_setting(window, tmp_path):
    from stitchwright.gui import App
    app = App(window)
    app.add_objects(design().objects, keep_place=True)
    app.refresh()
    assert app.plan.report.cut_count == 0                   # off by default
    app.v_cut.set(True)
    app.refresh()
    assert app.plan.report.cut_count == 1 and "1 cut(s)" in app.l_time.cget("text")
    app.v_cut_mm.set("nonsense")
    app.refresh()
    assert app.plan is None and "jump" in app.plan_error
    app.v_cut_mm.set("25")
    app.refresh()
    assert app.plan.report.cut_count == 0
    saved = str(tmp_path / "p.stitchwright")
    save_project(saved, app.doc.to_project(app._settings_dict()))
    old = str(tmp_path / "old.stitchwright")
    save_project(old, app.doc.to_project({}))               # saved before the setting existed
    app.open_project(old)
    assert app.v_cut.get() is False and app.v_cut_mm.get() == "10"
    app.open_project(saved)
    assert app.v_cut.get() is True and app.v_cut_mm.get() == "25"
