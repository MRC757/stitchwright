"""Read an existing embroidery file (PES, and others pyembroidery reads) as objects.

Each colour block becomes one object whose polylines are its exact needle
points (split where the machine jumps, trims or stops). Such objects are sewn exactly
as they are: they can be moved, turned, recoloured and skipped, but not refilled. Where the file has the same colour twice in
a row, the machine stops and can cut the thread: that is kept (Polyline.cut_before).

PES files are read here rather than by pyembroidery alone, for their thread
colours: Brother's newer software (PE-Design, the Artspira app) writes the
header's thread names as UTF-16 text, which pyembroidery reads as 8-bit text, so
it loses its place in the thread table and gets every colour wrong. The header is
parsed here with either kind of text; if it still can't be read, the colours come
from the PEC section's thread numbers instead, which every PES file has and which
are what the machine itself shows.
"""
from __future__ import annotations

import io
import os
import string

import pyembroidery

from .palette import parse_color
from .svg_import import Design, DesignObject, Polyline

READ_EXTENSIONS = (".pes", ".pec", ".dst", ".jef", ".exp", ".vp3", ".xxx", ".u01", ".hus")
# chart threads that are easy to tell apart, for files with no colours (DST, EXP)
PLACEHOLDER_THREADS = ("Black", "Red", "Blue", "Deep Gold", "Leaf Green", "Violet",
                       "Pumpkin", "Pewter")

# PES header layout before the thread table, by version: bytes skipped and strings
# read, after the 4 bytes that follow the PEC offset and the 5 description strings
# (name, category, author, keywords, comments). As pyembroidery reads them.
_PES_LAYOUTS = {
    b"#PES0050": (("skip", 24), ("str",), ("skip", 24)),
    b"#PES0055": (("skip", 24), ("str",), ("skip", 24)),
    b"#PES0056": (("skip", 24), ("str",), ("skip", 24)),
    b"#PES0060": (("skip", 36), ("str",), ("skip", 24)),
    b"#PES0070": (("skip", 36), ("str",), ("skip", 24)),
    b"#PES0080": (("skip", 38), ("str",), ("skip", 26)),
    b"#PES0090": (("skip", 14), ("str",), ("skip", 30), ("str",), ("skip", 34)),
    b"#PES0100": (("skip", 14), ("str",), ("skip", 38), ("str",), ("skip", 34)),
}
_PRINTABLE = set(string.printable) - set("\x0b\x0c")


class _Bad(ValueError):
    """The PES header isn't laid out as expected."""


def _pes_string(data: bytes, pos: int) -> tuple[str, int]:
    """The string at pos in a PES header and the position after it. Strings are
    stored the way Windows' MFC library writes them: a length, then 8-bit text; or,
    as newer Brother software writes them, FF FE FF, a length, then UTF-16 text. A
    length of FF means the real length follows in the next 2 bytes."""
    def length(p):
        if p >= len(data):
            raise _Bad("string runs past the end")
        n = data[p]
        if n != 0xFF:
            return n, p + 1
        n = int.from_bytes(data[p + 1:p + 3], "little")
        if n == 0xFFFF:
            return int.from_bytes(data[p + 3:p + 7], "little"), p + 7
        return n, p + 3

    if data[pos:pos + 3] == b"\xff\xfe\xff":                    # UTF-16 text
        n, pos = length(pos + 3)
        raw = data[pos:pos + 2 * n]
        if len(raw) < 2 * n:
            raise _Bad("string runs past the end")
        text = raw.decode("utf-16-le", errors="strict")
        end = pos + 2 * n
    else:
        n, pos = length(pos)
        raw = data[pos:pos + n]
        if len(raw) < n:
            raise _Bad("string runs past the end")
        text = raw.decode("latin-1")
        end = pos + n
    if any(c not in _PRINTABLE and ord(c) < 0xA0 for c in text):
        raise _Bad("string holds control characters")         # lost our place
    return text, end


def pes_header_threads(data: bytes) -> list:
    """The threads listed in a PES file's header (pyembroidery EmbThreads, in the
    order the file lists them), or [] when the header has none or can't be read."""
    layout = _PES_LAYOUTS.get(data[:8])
    if layout is None:                       # PES 1-4 list no threads; unknown versions
        return []
    pec = int.from_bytes(data[8:12], "little")
    try:
        pos = 16                             # 8-byte version, PEC offset, 4 bytes
        for _ in range(5):                   # name, category, author, keywords, comments
            _, pos = _pes_string(data, pos)
        for step in layout:
            if step[0] == "skip":
                pos += step[1]
            else:
                _, pos = _pes_string(data, pos)
        counts = [int.from_bytes(data[pos + 2 * i:pos + 2 * i + 2], "little") for i in range(4)]
        pos += 8
        if any(counts[:3]):                  # programmable fills, motifs or feathers come
            return []                        # first; like pyembroidery, don't read past them
        threads = []
        for _ in range(counts[3]):
            catalog, pos = _pes_string(data, pos)
            rgb = int.from_bytes(data[pos:pos + 3], "big")
            pos += 3 + 5
            description, pos = _pes_string(data, pos)
            brand, pos = _pes_string(data, pos)
            chart, pos = _pes_string(data, pos)
            if pos > pec:
                raise _Bad("thread table runs into the stitches")
            t = pyembroidery.EmbThread()
            t.color = 0xFF000000 | rgb
            t.catalog_number = catalog or None
            t.description = description or None
            t.brand = brand or None
            t.chart = chart or None
            threads.append(t)
        return threads
    except (_Bad, UnicodeDecodeError):
        return []


def read_pes(path: str):
    """A PES file as a pyembroidery pattern, with its threads read correctly (see
    the module's notes). Falls back to pyembroidery's own reader for anything else."""
    with open(path, "rb") as f:
        data = f.read()
    if not data.startswith(b"#PES") or len(data) < 12:
        return pyembroidery.read(path)
    try:
        from pyembroidery.PecReader import read_pec
    except ImportError:                      # a pyembroidery without it: its own reader
        return pyembroidery.read(path)
    pattern = pyembroidery.EmbPattern()
    stream = io.BytesIO(data)
    stream.seek(int.from_bytes(data[8:12], "little"))
    # read_pec gives each colour block the next header thread for each new PEC thread
    # number, or the PEC thread itself when the header lists none
    read_pec(stream, pattern, pes_header_threads(data))
    pattern.interpolate_duplicate_color_as_stop()
    return pattern


def load_stitches(path: str) -> Design:
    ext = os.path.splitext(path)[1].lower()
    if ext not in READ_EXTENSIONS:
        raise ValueError(f"Can't read {ext or 'this kind of'} embroidery file")
    try:
        pattern = read_pes(path) if ext == ".pes" else pyembroidery.read(path)
    except Exception as e:  # pyembroidery raises many types for damaged files
        raise ValueError(f"Could not read {os.path.basename(path)}: {e}") from e
    if pattern is None or not pattern.stitches:
        raise ValueError(f"{os.path.basename(path)} has no stitches")

    threads = pattern.threadlist or []
    placeholders = not threads          # DST / EXP carry no colours
    objects: list[DesignObject] = []
    runs: list[Polyline] = []
    current: list[tuple[float, float]] = []
    block = 0
    cut = False                         # the machine stopped since the last run kept

    def finish_run():
        nonlocal current, cut
        if len(current) >= 2:           # a jump's landing point alone is not a stitch
            runs.append(Polyline(current, False, cut_before=cut and bool(runs)))
            cut = False
        current = []

    def finish_block():
        nonlocal runs, cut
        finish_run()
        cut = False
        if runs:
            t = threads[block] if block < len(threads) else None
            if t is not None:
                rgb = ((t.color >> 16) & 255, (t.color >> 8) & 255, t.color & 255)
            else:                       # no colour in the file: a distinct placeholder thread
                rgb = parse_color(PLACEHOLDER_THREADS[len(objects) % len(PLACEHOLDER_THREADS)])
            n = len(objects) + 1
            objects.append(DesignObject(n, f"stitches{n}", "Stitches", rgb,
                                        runs, color=rgb, stitches=True))
        runs = []

    for x, y, cmd in pattern.stitches:
        c = cmd & 0xFF
        p = (x / 10.0, y / 10.0)
        if c == pyembroidery.STITCH:
            if not current or current[-1] != p:
                current.append(p)
        elif c in (pyembroidery.JUMP, pyembroidery.TRIM):
            finish_run()
            current = [p] if c == pyembroidery.JUMP else []
        elif c == pyembroidery.STOP:
            finish_run()
            cut = True
        elif c == pyembroidery.COLOR_CHANGE:
            finish_block()
            block += 1
        elif c == pyembroidery.END:
            break
    finish_block()
    warnings = []
    if not objects:
        warnings.append("No stitches found")
    elif placeholders:
        warnings.append(f"{os.path.splitext(path)[1].upper()[1:]} files carry no colours; "
                        f"placeholder threads were assigned (choose the real ones with "
                        f"Choose thread)")
    return Design(objects, warnings)
