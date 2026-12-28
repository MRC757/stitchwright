# Stitchwright

Turn artwork into Brother **.PES** embroidery files, with a desktop window for arranging the
design, choosing threads, filling shapes, lettering and previewing the stitches.

Built for the **Brother PE540D** (100 × 100 mm / 4" × 4" hoop). It reads SVG artwork,
pictures (PNG/JPEG) and existing embroidery files. It sews outlines (run, bean, satin, zigzag
or blanket stitch) and filled areas: satin that follows the shape for lettering and other
narrow parts, as commercial designs sew them, and rows, contour, diamond, wave or criss-cross
fill, with underlay, for wider ones. Designs can also be exported for other makes of
machine: DST (Tajima, read by most machines), EXP (Melco, Bernina), JEF (Janome), VP3
(Pfaff, Husqvarna Viking) and XXX (Singer).

Stitchwright was called *svg2pes* before version 0.2.1.

![The Stitchwright window: a butterfly with filled wings and "Spring" lettering filled in Pumpkin with a Black outline, ready to save as a PES file](docs/screenshot.png)

## Features

**Artwork in**
- SVG shapes (rect, circle, ellipse, polygon, polyline, path) with transforms and viewBox
  units, at their real size in millimetres. SVG `<text>` is stitched with the matching
  installed font.
- Pictures (PNG, JPEG, BMP, GIF), reduced to a few thread colours and traced into shapes.
- Existing embroidery files (PES, DST, JEF, EXP, VP3), to view, simulate, move and recolour.
  Files that carry no colours (DST, EXP) get distinct placeholder threads. PES files from
  Brother's own software (PE-Design, the Artspira app) come in with their real thread
  colours.
- Illustrator's 72 dpi SVG exports are recognised and can be scaled to their intended size.

**Threads**
- Brother's 61-colour thread chart (the *Color Thread Conversion Chart* in the machine
  manual). The machine shows the right colour name and thread number on screen.
- Colours that come out as the same thread are sewn together, so the machine never stops
  twice for the same spool.

**Stitches**
- Run-stitch outlines with tie-in and tie-off stitches, shorter stitches on tight curves (so
  small circles sew round, not as polygons), and no stitch shorter than 0.4 mm. A tie is
  three stitches along the line (1.0 mm out, 0.6 mm back, 1.0 mm on) so that no two needle
  drops share a hole.
- Satin columns for borders, of any width from 0.5 to 8 mm, with a centre-walk underlay.
  Needle drops are 0.4 mm apart along each edge, as in commercial designs.
- More outline styles: **bean** (each stitch sewn three times, a bold line), **zigzag** (an
  open zigzag) and **blanket** (an E-stitch with prongs pointing into the shape, for appliqué
  edges).
- **Satin fill** (the default): parts of a shape up to 6 mm wide, such as lettering,
  dashes and small details, are sewn as satin columns whose stitches go from edge to edge
  and turn with the shape; wider parts are filled with rows. Each stroke is sewn out and
  back (a centre-walk underlay out, the satin back over it), so a letter in one piece sews
  without jumps. Joins between strokes are sewn once, and a letter with thick stems and
  thin strokes gets rows in its stems and satin in its strokes. What each kind of font
  needs, and what Stitchwright does about it: [Fonts and lettering](#fonts-and-lettering).
- Other fill patterns: **rows** (tatami), **contour** (rings that follow the outline,
  spiralling inwards; good for round shapes and curls), **diamonds** and **waves** (rows
  whose needle drops line up into the pattern, so it shows in the fill's texture) and
  **criss-cross** (two layers of rows at right angles).
- Fill (tatami) for closed shapes:
  - you choose the angle, density and stitch length (0.2 mm rows and 4 mm stitches by
    default, as commercial designs use)
  - underlay and pull compensation help it lie flat
  - a filled shape gets a 2 mm satin border by default, and the fill runs under it (to its
    middle and a little beyond), so fabric pulled in by the stitches doesn't open a gap
    between fill and border. Commercial designs do the same. Parts sewn in satin need no
    border, and a letter mixing satin and rows gets none.
  - fill hidden under shapes stacked on top is cut out (the fill below still runs 1 mm
    under the shape on top, so no fabric shows between them; under details narrower than
    2 mm it isn't cut at all)
  - separate pieces are joined by travel stitches instead of jumps (sewn like a run stitch
    along the edge, under the outline). After each piece the nearest piece that can be
    reached along the edge is sewn next, so a winding shape such as script lettering needs
    only a few jumps (each one a thread to snip by hand, or an
    automatic cut: see *Cutting the thread at jumps*)
  - overlapping parts of one shape are filled as drawn (SVG's `nonzero` rule, which fonts use
    too); a shape marked `fill-rule="evenodd"` gets holes where its parts overlap. Holes
    such as the middle of an "o" stay empty either way.
- Fills are sewn before outlines. You can reorder the colour stops yourself.
- A sewing-time estimate for the whole design and for each colour stop.

**Designing**
- Move, resize, rotate, flip, align and space objects, by dragging in the preview or by
  typing numbers.
- Copy, paste, duplicate, delete, group and ungroup, with undo and redo for everything.
- Text in any installed font, sewn as satin lettering, or in built-in single-line fonts
  that stay clean at small sizes. Text can be bent along an arc or laid out as a
  three-letter monogram.
- Project files (`.stitchwright`) save the whole layout so you can come back to it.
- Hoop presets and a millimetres/inches switch.

**Checking**
- A zoomable stitch preview showing each stitch and needle point, and a sew-out simulation
  that stitches the design in machine order and stops at each colour change.
- Checks that everything fits inside the hoop and its margin, and checks each saved file
  (PES or another machine's format) by reading it back.

There is a desktop window and a command line, for **Windows** (a single `.exe`) and
**Ubuntu Linux** (a `.deb` package). Both use the same conversion code, and both write exactly
the same embroidery files. See [Future features](#future-features) for what's planned next.

## Download and install

Download from the [latest release](https://github.com/MRC757/stitchwright/releases/latest).
Neither needs Python.

### Windows

Download `stitchwright.exe`. It is a single file: double-click it, or drag a design onto it to
open it straight away. The first launch takes a few seconds while it unpacks. Unsigned apps
like this one sometimes trigger a Windows SmartScreen or antivirus warning. If so, choose
*More info → Run anyway*.

### Ubuntu (22.04 or later)

Download `stitchwright_<version>_amd64.deb`, then double-click it to install it with the App
Center, or run this in a terminal (this always works, whichever Ubuntu version you have):

    sudo apt install ./Downloads/stitchwright_<version>_amd64.deb

Stitchwright then appears in the app menu. Double-clicking a `.pes` or `.stitchwright` file
opens it (for an SVG, right-click it and choose *Open With → Stitchwright*). The package also
adds the command line, `stitchwright`. To remove it: `sudo apt remove stitchwright`.

**Fonts:** Windows fonts such as Arial and Times New Roman aren't on Linux. Stitchwright uses a
font with the same letter widths in their place (Liberation Sans for Arial, Liberation Serif
for Times New Roman, and so on), so text from an SVG or from a project made on Windows keeps its
size, and the window says which font it used. Projects made on Linux get Arial back when opened
on Windows. To have the Microsoft fonts themselves:
`sudo apt install ttf-mscorefonts-installer`.

**Big screens:** if the window looks small on a high-resolution screen, start it with a scale,
for example `STITCHWRIGHT_SCALE=1.5 stitchwright-gui`. It also follows `GDK_SCALE`.

### Building the apps yourself

- **Windows:** in PowerShell, from the project folder (close the app first):
  `.\build_exe.ps1`. It creates its own build environment (`.venv-build`), runs the tests,
  and writes `dist\stitchwright.exe`. If PowerShell blocks scripts, run
  `powershell -ExecutionPolicy Bypass -File .\build_exe.ps1`.
- **Ubuntu:** `sudo apt install python3-venv python3-tk xvfb`, then from the project folder
  `./build_deb.sh`. It needs Python 3.12 or later (Ubuntu 24.04 has it; on 22.04 give another
  with `PYTHON=/path/to/python3.12 ./build_deb.sh`). It creates its own build environment
  (`.venv-build-linux`), runs the tests, and writes `dist/stitchwright_<version>_amd64.deb`.

Both builds use the exact library versions in `requirements.txt`, so every build of a release
is the same.

## Install from source

Needs Python 3.10 or newer. Tkinter, which the window uses, comes with Python on Windows and
macOS.

    git clone https://github.com/MRC757/stitchwright.git
    cd stitchwright
    pip install .
    stitchwright-gui                 # the window (or double-click stitchwright.pyw)
    stitchwright --help              # the command line

On Ubuntu, install Tkinter first, and install Stitchwright in its own environment (Ubuntu's
own Python doesn't let `pip` install into it):

    sudo apt install python3-tk python3-venv fonts-liberation
    git clone https://github.com/MRC757/stitchwright.git
    cd stitchwright
    python3 -m venv .venv
    .venv/bin/pip install .
    .venv/bin/stitchwright-gui

or, without cloning: `sudo apt install pipx python3-tk`, then
`pipx install git+https://github.com/MRC757/stitchwright.git`.

For working on the code, install it editable with the test tools:
`pip install -e ".[dev]"`; that gets the newest supported versions of the libraries it uses.
Running from the folder without installing also works: `pip install -r requirements.txt`,
then `python -m stitchwright gui`. `requirements.txt` holds the exact library versions the
Windows and Ubuntu apps are built with, which need Python 3.12 or later; on Python 3.10 or
3.11, use `pip install -e .` instead.

## Using the window

### Getting artwork in
- **File → Open…** (Ctrl+O) starts a new design from an SVG, a project (`.stitchwright`), an
  embroidery file (PES, DST, JEF, EXP, VP3) or a picture. The design is centred in the hoop
  and shrunk if it is too big.
- **File → Import into this design…** (Ctrl+I) adds another file's objects to the current
  design. **File → Import picture…** traces a picture (phone photos are turned the right way
  up first): choose the number of thread colours,
  the width, whether to leave out the background, and the detail level. A preview shows the
  result and names the threads. Simple, flat-coloured pictures (logos, clip art) work best.
- **Add text…** (Ctrl+T): type the text, choose a font and the letter height (the height of
  the capitals).
  - The font list shows each font's name written in that font. Type in *Search* to narrow it
    (for example "script"). Point at a font to see your text in it in the preview below,
    before choosing it; click it, or use the arrow keys, to choose it. Symbol fonts such as
    Wingdings show their pictures with the name beside them.
  - The **Single-line** fonts at the top of the list sew each letter as one clean line, which
    is best for small lettering.
  - *Arc* bends the text: 90 arches it up, -90 curves it down.
  - *Monogram* lays out three letters with the middle one larger.
  - Double-click text to edit it.

### Threads, fills and outlines
Each object is listed with two swatches: its colour in the artwork and the Brother thread it
will be sewn in.

- **Choose thread…** (or double-click an object) picks one of the 61 threads. Tick *Also use
  it for…* to recolour every object that had the same artwork colour.
- **Fill / outline…** (or double-click the **Fill** column) sets the stitches for the
  selected objects:
  - **Fill:** on or off; the thread (the outline's, or another); the row angle (it turns
    with the object); row spacing (0.2 mm by default, which covers the fabric solidly;
    larger is lighter); stitch length; pull compensation; underlay; and the **pattern**:
    satin (the default: satin where the shape is up to 6 mm wide, rows where it is wider;
    the row spacing sets the satin's density too), rows, contour, diamonds, waves or
    criss-cross. Diamonds and waves have a pattern size and are drawn across the rows, so
    choosing one sets the angle to 0° (upright diamonds) if it was 45°.
  - **Outline:** on or off; run stitch, bean (triple run), satin column, zigzag or blanket.
    A shape filled for the first time is offered a 2 mm satin border. On a satin-pattern
    fill the outline is sewn only around pieces filled all in rows (satin ends on the edge
    by itself, and a letter mixing satin and rows has no border, as in commercial
    lettering). Width is the column
    width (satin, zigzag) or the prong length (blanket); spacing is the distance between
    needle points (satin, zigzag), between prongs (blanket) or the stitch length (bean).
    Choosing a style fills in its usual settings.
  - New text starts as satin lettering (with a 1.5 mm satin border for any letter too
    bold for satin anywhere); text in a single-line font is sewn as a run stitch.
  - **Set to defaults** fills in the default stitches for that kind of object: satin
    lettering for text, a filled shape with a 2 mm satin border, a traced picture's shape
    filled without an outline, a run stitch for lines and single-line text. Nothing changes
    until you press OK. Use it to bring objects from older projects up to the new defaults.
  - Only closed shapes can be filled.
- **Sew / skip** (Space) leaves objects out without deleting them.

### Arranging
Select objects by dragging a box around them in the preview (Shift adds to the selection), by
clicking an outline or the inside of a shape, or in the list. **Select all** is Ctrl+A, and
Esc selects nothing. Then:

- drag the selection to move it, a corner handle to resize, or the round handle to rotate
  (Shift: 15° steps). Arrow keys nudge 1 mm (Shift: 0.1 mm).
- in the **Arrange** tab, type an exact size, position or angle. The tab also has ⟲/⟳ 90°,
  Centre in hoop, Fit to hoop, Reset, Flip ↔/↕, Align (edges, centres, space evenly), Group
  and Ungroup. With nothing selected it acts on the whole design.
- **Edit** menu: Copy (Ctrl+C), Paste (Ctrl+V), Duplicate (Ctrl+D) and Delete (Del). Group
  is Ctrl+G and Ungroup Ctrl+Shift+G; clicking one member of a group selects the whole
  group.

Anything outside the sewing area is outlined in red, and Save stays off until it is moved back
in. Where the design sits in the hoop is for arranging only: the PES file starts at the
design's top-left corner, as Brother's own software writes it, and the machine places the
design itself (centred; move it on the machine's screen if you need to). Keep the hoop set to
4 × 4 in for the PE540D so the size check matches the machine. **View → Inches** shows sizes
in inches. Undo and Redo (Ctrl+Z / Ctrl+Y) cover every
change.

### Settings and sewing order
- **Stitching** tab:
  - hoop (pick a preset or type a size), margin and run-stitch length. For the PE540D keep
    it on **4 × 4 in (100 × 100 mm): PE540D**: a larger hoop lets you lay out a design the
    machine can't sew
  - *Keep drawing order*: sew in the artwork's order (usually means more colour changes)
  - *Cut fills out under filled shapes stacked on top*
  - machine speed, used for the time estimate
  - PES version
  - *Cut thread at jumps longer than*: have the machine cut the thread at long jumps (off by
    default; see *Cutting the thread at jumps*)
- **Sewing order** tab: one row per thread change, with its stitches and time. Select a stop
  and press **▲ Earlier** / **▼ Later** to change the order. Fills always stay before
  outlines. **Automatic order** goes back to the fewest colour changes. The estimated total
  time is shown here and under the preview, with the number of threads left to snip by hand.

### Looking at the stitches
The preview is drawn from the stitches that will be saved, not from the artwork.

- **Zoom:** scroll over the preview, or use **−** / **+** (keys `-` / `+`). Right-drag or
  middle-drag pans, and **Fit** (key `0`) shows the whole hoop. Zoomed in, stitches are drawn
  about as thick as real thread, with a dot at each needle point (**Needle points**). Thin
  pink lines are jumps (**Show jumps**).
- **Sew-out:** **▶ Sew** stitches the design in machine order, with a red needle marker and
  the unsewn part shown faintly.
  - Choose the speed, or drag the slider to any point.
  - **⏮** goes back to the start, and **⏭** shows the finished design.
  - *Stop at colour changes* pauses at each thread change and names the next thread.

### Saving
- **Save project** (Ctrl+Shift+S) saves everything to a `.stitchwright` file: outlines,
  positions, threads, fills, text, groups, sewing order and settings. Open it again with
  File → Open. A dot before the name in the title bar means there are unsaved changes, and
  the window asks before closing or opening over them. Projects saved by svg2pes
  (`.svg2pes` files) open too.
- **Save PES…** (Ctrl+S) writes the file for the machine and suggests a short name without
  spaces for the USB stick. If it can't save yet (nothing open, or a setting the planner
  refuses), the status bar says why.
- **Export for another machine…** (Ctrl+E, File menu) saves as DST, EXP, JEF, VP3 or XXX
  instead, for machines that don't read PES. Pick the format in the dialog's file-type list.
  DST and EXP files don't store thread colours, only the colour stops: the machine asks for
  each thread, and the status bar says how many changes there are. JEF files hold the
  nearest Janome thread to each colour. Only PES has been sewn so far.
- Keyboard shortcuts work the same with Caps Lock on.

### Cutting the thread at jumps
The PE540D has a thread cutter, but it cuts only where a colour ends, not at a jump within a
colour. Tick **Cut thread at jumps longer than** (Stitching tab) and, at each jump longer than
that, the PES ends the colour and starts the same one again. The machine then cuts there too.

1. **Turn on the machine's automatic thread cutting.** With the design selected, press the key
   with zigzag stitches and scissors, then the scissors key: a dark scissors key means on
   (PE540D manual, pages 52 and 65). With it off, the machine still stops at each cut, and the
   thread cutter button cuts the thread.
2. **Press start after each cut.** The machine stops as it does at a colour change, but there
   is no thread to change. It lists each part as a separate colour, so the same colour appears
   more than once.

Every cut is a stop, so a longer distance means fewer stops and more threads to snip by hand.
10 mm is a good start. A PES holds up to 255 colours and cuts together. DST and the other
formats have a trim command: they get a trim there instead, and no stop.

## Using the command line

    python -m stitchwright list design.svg     # objects, ids, colours and nearest threads
    python -m stitchwright palette             # the 61 Brother threads
    python -m stitchwright convert design.svg -o design.pes --preview design.png \
        --set sun=brother:205 --fill wing1 --fill wing2=Yellow --satin border=2.5

| Option | Meaning |
| --- | --- |
| `--set OBJECT=COLOUR` | colour of one object, by SVG id or by its number from `list` |
| `--map OLD=NEW` | recolour every object that uses one SVG colour |
| `--skip OBJECT` | leave an object out |
| `--fill OBJECT[=COLOUR]` | fill a closed shape, in COLOUR or else its own thread, with a 2 mm satin border unless `--outline` or `--no-outline` says otherwise |
| `--no-outline OBJECT` | don't sew the outline (for a fill without a border) |
| `--satin OBJECT[=WIDTH]` | sew the outline as a satin column, WIDTH mm (default 2) |
| `--outline OBJECT=STYLE[:WIDTH]` | sew the outline as `run`, `bean`, `satin`, `zigzag` or `blanket` (WIDTH: column width or prong length) |
| `--fill-pattern NAME` | `satin` (default: satin up to 6 mm wide, rows where wider), `rows`, `contour`, `diamond`, `wave` or `crosshatch` |
| `--pattern-size MM` | size of the diamonds or waves (default 5) |
| `--fill-angle DEG` | direction of the fill rows (default 45; 0 for diamond and wave) |
| `--fill-spacing MM` | distance between fill rows; smaller is denser (default 0.2) |
| `--fill-stitch MM` | fill stitch length (default 4) |
| `--pull-comp MM` | added to each end of a fill row (default 0.2) |
| `--no-underlay` | fills without underlay |
| `--no-cutout` | don't cut fills out under filled shapes stacked above |
| `--width MM` | scale the design to this width |
| `--fit` | shrink the design to fit the hoop if it is too big |
| `--hoop WxH` | hoop size in mm (default `100x100`) |
| `--margin MM` | space kept clear inside the hoop (default 2) |
| `--stitch-len MM` | run-stitch length, 0.5–12 (default 2.5) |
| `--keep-order` | keep the SVG drawing order (usually means more colour changes) |
| `--cut-jumps MM` | cut the thread at jumps within a colour longer than this, e.g. 10 (default: off) |
| `--svg-dpi DPI` | the SVG's own units per inch, e.g. 72 for Illustrator exports |
| `--speed SPM` | machine speed for the time estimate (default 650 stitches/min) |
| `--pes-version 1\|6` | PES format version (default 1, tested on the PE540D) |
| `-o FILE` | the output file; its extension picks the format: `.pes`, `.dst`, `.exp`, `.jef`, `.vp3` or `.xxx` |
| `--no-snap` | keep the exact SVG colours instead of Brother threads |

COLOUR can be any of these:
- `#rrggbb`
- a colour name from the chart, such as `Red` or `Sky Blue`
- `brother:<thread number>`, the Embroidery number on the spool (`brother:900` is Black)
- `chart:<row>`, the row number (1–61) in the chart

The command line prints the stitch count, size, estimated sewing time and the thread for each
colour stop.

## Trying it on the machine

1. In the window, check the hoop is set to 4 × 4 in (100 × 100 mm) before saving your own
   designs. Copy `samples/sample.pes` to a FAT32 USB stick. Use a short file name without
   spaces.
2. Check that it loads, the size reads about 56 × 36 mm, and 5 colour stops appear.
   `samples/sample.pes` has been checked on a PE540D. `samples/sample_v2.pes` is the same design
   made with version 0.2.0 (the sun in 214 Deep Gold, and shorter stitches on its curve).
3. Sew a test on scrap fabric with stabiliser. If a file will not load, try PES version 6.

**On Ubuntu:** the USB stick appears in Files, and in the save dialog under
`/media/<your user name>/`. Save the PES there, then choose *Eject* (or *Safely Remove*) in
Files before unplugging it, or the file may not be fully written. The PE540D reads FAT32
sticks; to format one, use the *Disks* app (*Format Partition → For use with all systems
and devices (FAT)*).

**What has been checked on the machine so far:** a PES v1 file with run-stitch outlines
(`samples/sample.pes`) loads and is read by the PE540D; filled script lettering (a TrueType
font, fill with underlay and run-stitch outline, the 0.2.3 tie and travel stitches) sews
cleanly; and filled shapes with lettering, saved by 0.2.4 with the file starting at the
design's top-left corner, are placed correctly and sew whole; and a winding filled monogram
sewn with 0.2.6's fill order needs only a few jumps to snip. Satin lettering as 0.4.0 sews
it, in Broadway (rows in the stems, satin in the hairlines) and in Brush Script (joins sewn
once), sews well; the two sew-outs before it found the problems described under
[Fonts and lettering](#fonts-and-lettering). Small Broadway (11 mm capitals) sews well with the
fix in 0.5.0, and the machine cuts the thread by itself at jumps with *Cut thread at jumps*
turned on. The 0.2 mm fill spacing (new in 0.2.4), satin
borders, the 1 mm overlap under stacked shapes, imported pictures and the DST, EXP, JEF, VP3
and XXX exports are tested in code and in the preview, but have not been sewn yet. Sew a test
piece before using them on a real project.

## Fonts and lettering

Outline fonts (the TrueType and OpenType fonts on the computer) are drawn for print, not for
thread: their strokes join and cross, thin down to hairlines and end in points. Below is what
went wrong when such lettering was sewn, much of it found by sewing test words on a PE540D,
and what Stitchwright does about it now. None of it needs a setting changed.

New text, and text in an SVG, gets all of it. Text in a project saved before 0.4.0 keeps the
stitches it was saved with: select it, choose *Fill / outline…*, press **Set to defaults**,
then OK. The satin lettering below came out of two test sew-outs, in Broadway and in Brush
Script, and a third with all of it in place sewed well on the PE540D. Other fonts haven't been
sewn yet, so sew a test word on scrap fabric before a real project.

### Satin lettering (0.4.0)

- **Fabric showing between the fill and the outline.** Up to 0.3.0, filled text was sewn as
  rows inside a run-stitch outline. The fill did reach the outline, but stitches pull the
  fabric in as they are sewn, and a run stitch overlaps the fill by only about 0.35 mm, so a
  gap opened between them. Text is now sewn as satin lettering: each stroke is a satin column
  whose stitches go from one edge of the letter to the other and turn with it, so there is no
  separate outline to pull away from. A letter whose strokes are all wider than 6 mm (too
  wide for satin) is filled with rows and gets a 1.5 mm satin border, and the rows run under
  the border to its middle and beyond, as in commercial designs.
- **Thick-and-thin fonts (Broadway, Bodoni, any serif font set large).** Satin stitches much
  longer than 6 mm lie loose and snag, so thick stems need rows, but rows can't cover a
  hairline. In a Broadway test word 20 mm tall the stems were about 9 mm wide, so each whole
  letter was filled with rows: its hairlines came out as hollow ladders, and the travel
  between the row pieces came out beside them as stray threads. Now such a letter gets rows
  in its thick stems and satin in its thin strokes, overlapping where they meet (the satin
  starts 0.6 mm inside the rows, and the rows run 0.3 mm onto the satin). The pointed end of
  a thick stroke, such as the top of an M, is sewn in rows with its stem, not as a fan of
  satin. The satin is sewn first and the rows last, so the runs from one part of the letter
  to the next go through the stems and the rows cover them, and the letter needs no jumps.
  It gets no border, as in commercial lettering: a border would come in pieces, each a jump
  to snip. And in any fill without a border, travel runs 0.3 mm inside the fill, out of
  sight; where the shape is thinner than that, it now stays on the edge instead of coming
  out beside it.
- **Two thin lines instead of a stroke (small Broadway; fixed in 0.5.0).** In a test word with
  11 mm capitals the stems were 5 mm wide, narrow enough for satin, so the whole letter was
  satin. The R's stem was sewn between the thin curve's underlay and its satin. It pulled the
  fabric in, and the 0.8 mm satin came down about 2 mm beside the underlay. Now stems of 4 mm
  or more, in a letter whose thin strokes are no more than a third as wide, are sewn in rows
  after the thin strokes, and those strokes are at least 1.3 mm wide. Of four versions of the
  R sewn side by side, this was the best, and the whole word then sewed well. Below about 9 mm capitals, Broadway's stems are under
  4 mm and the letters are still all satin, so sew a test first. Tight hooping and stabiliser
  matter most with lettering like this.
- **Lumps where strokes join (script fonts such as Brush Script and Edwardian Script).** In a
  Brush Script test word, each stroke's satin ran right through the joins, so a three-way
  join was sewn three times over, sharp corners overlapped completely, and the needle went
  down in the same few holes up to 8 times: thick, hard lumps. Now the stroke that carries on
  through a join is sewn whole and the others stop 0.4 mm inside its edge, just enough
  overlap to leave no gap; corners join the same way. A needle drop that would reuse a hole
  moves a little along the edge, and on the inside of tight curves every other stitch stops
  short. Any spot left bare between strokes that is wider than 0.3 mm gets a few stitches of
  its own. In that test word the most stitches over one spot fell from 33 to 13, and the
  needle holes used more than once from 128 to 6.
- **Hairlines.** Satin stitches much shorter than 0.8 mm come in runs that wear the thread, so
  strokes thinner than that are sewn 0.8 mm wide (1.3 mm in thick-and-thin letters). Very fine hairlines come out a little
  bolder than drawn.
- **Curves, corners, stroke ends and dots.** On curves the stitches are closer together, so
  the outside of the curve stays covered. A stroke that turns a sharp corner is split there
  into two columns that overlap like a mitre. At a stroke's free end the stitches keep their
  direction right to the edge, so the end is covered square (or round, if it is drawn round)
  instead of fanning out. Dots, such as those on i and j, are sewn straight across.

### Earlier fixes

- **Thread shredding at the start of filled lettering** (0.2.3; sewn on the PE540D, and it
  sews cleanly). The travel stitches between a fill's pieces followed the font's outline
  point for point, a point every 0.2 mm or so, and each tie went back and forth in the same
  two holes. Travel is now stitched like a run stitch (2.5 mm, shorter on curves, never under
  0.4 mm), and a tie is 1.0 mm out, 0.6 mm back and 1.0 mm on, so no two needle drops share a
  hole. A PES file made by 0.2.2 or earlier still has the tiny stitches: make it again from
  the artwork or the project (an opened PES keeps its stitches as they are).
- **Many jumps in script lettering** (0.2.6; sewn on the PE540D). The PE540D doesn't
  cut the thread at a jump, so each one is a thread to snip by hand. A script fill is cut into many pieces,
  which used to be sewn top to bottom with a jump between most of them. Now the nearest
  piece that can be reached along the edge is sewn next: a script "MB" in Edwardian Script
  went from 64 jumps to 10. Satin lettering goes further: each stroke is sewn out (a centre
  walk, which is also the underlay) and back (the satin over it), so a letter in one piece
  needs no jumps. The threads between letters that don't touch are still there to snip.
- **Holes where a letter's parts overlap** (0.2.3). Some fonts, such as Bahnschrift, draw a
  letter as overlapping pieces, and the overlaps were left unsewn. They are filled now, as
  the font means them; real holes, such as the middle of an "o", stay empty.
- **A font that isn't installed** (0.3.0). When a project or an SVG names a font this
  computer doesn't have (Windows fonts on Ubuntu, for example), Stitchwright uses one with
  the same letter widths, such as Liberation Sans for Arial, or else a close look-alike, so
  the text keeps its size, and the window says which font it used (see *Fonts* under
  [Ubuntu](#ubuntu-2204-or-later)). Fonts are listed by their real names ("DejaVu Sans Bold",
  not the file name), including each font in a font collection and one chosen with
  *Font file…*.

### Choosing a font and size

Fonts whose strokes are all under 6 mm wide at the size you sew them come out entirely in
satin; wider strokes are filled with rows. Below about 8 mm (the height of the capitals),
outline-font letters crowd together: use the **Single-line** fonts at the top of the font
list, which sew each letter as one clean run-stitch line. Zoom into the preview to see how
each letter will be sewn.

## Limitations

- **Satin outlines** (a column of one width along a line) work best at 1.5 mm or wider on
  gentle curves. On very tight curves (smaller than the column is wide) they fan out. The
  satin fill copes with tight curves and corners itself.
- **Satin fill:** a shape is sewn as satin only where it is at most 6 mm wide; wider parts
  get rows, and so do stems over 4 mm in a letter with thin strokes. Hairlines come out at
  least 0.8 mm wide (1.3 mm in such a letter). Each letter ends with a small
  tie-off on top of its satin. In rows with no
  border on top (a letter mixing rows and satin, or a fill with its outline off), the
  travel between the rows' pieces can show as a fine line in the rows.
- **Fills:** a **contour fill** suits round shapes, curls and thick strokes. On script with
  hairline strokes (such as Edwardian Script) its rings break up into many separate pieces, so
  it needs several times as many jumps as rows; use satin or rows there. There is no radial
  fill.
- **Textured fills** (diamonds, waves) show their pattern only in the texture of the needle
  holes, so it is subtle; it shows more at wider row spacing.
- **Overlapping fills:** the area under an upper fill is cut out of the fill below it (less a
  1 mm overlap), but shapes that are only outlined don't cut anything out.
- **Imported stitches** (from PES, DST and other embroidery files) are sewn point for point.
  Resizing them changes how far apart the stitches are, not how many there are; you get a
  warning beyond 80–120%, and for any stitch longer than 12 mm.
- **Text:**
  - Outline-font text gets crowded below about 8 mm.
  - Kerning is not applied.
  - The single-line fonts cover basic Latin letters only.
  - Editing text that came from an SVG drops any rotation it had in the SVG.
- **Pictures:** photos and soft gradients don't trace into good embroidery. Use simple
  flat-coloured artwork.
- **Imported embroidery files** are sewn exactly as they are. They can be moved, rotated,
  recoloured and skipped, but not refilled. Resizing them changes their stitch density.
- **SVG features ignored:** gradients, opacity, clipping masks and pictures embedded inside an
  SVG.
- **Thread cutting:** the PE540D cuts the thread only where a colour ends, so a jump within a
  colour leaves a thread to snip by hand, unless you turn on *Cutting the thread at jumps*
  (one stop per cut). Jumps remain between separate objects of one colour (see
  *Travel stitches between objects* below) and between parts of a fill that don't touch,
  such as two letters that don't overlap.
- **Time estimate:** it assumes the machine averages 85% of the speed you set, plus a minute
  per thread change. Real times vary.

## If something goes wrong

The window writes a log of the files opened and saved, and the details of any unexpected
error, which is also shown in a dialog. **Help → Open log folder** opens its folder; include the
log when reporting a problem. It is in:

- Windows: `%LOCALAPPDATA%\stitchwright\stitchwright.log`
- Linux: `~/.local/state/stitchwright/stitchwright.log`
- macOS: `~/.stitchwright/stitchwright.log`

**Ubuntu: the window looks small, or its text is tiny.** Start it with a scale:
`STITCHWRIGHT_SCALE=1.5 stitchwright-gui` (see [Ubuntu](#ubuntu-2204-or-later)).

**Ubuntu: text is in a different font from the SVG or the project.** That font isn't installed.
The window names the font it used instead; see *Fonts* under [Ubuntu](#ubuntu-2204-or-later).

**Lettering sews badly: fabric shows between the fill and the outline, hairlines barely show,
or the thread shreds in the first stitches.** Text in a project saved before 0.4.0 keeps the
stitches it was saved with: select it, choose *Fill / outline…*, press **Set to defaults**,
then OK, and save the PES again from the project or the artwork (an opened PES keeps its
stitches as they are). [Fonts and lettering](#fonts-and-lettering) explains what goes wrong
with each kind of font and what Stitchwright does about it.

**Part of the design sews squashed into a line at one side.** The design reached past the
machine's sewing area. Check the hoop setting on the Stitching tab is 4 × 4 in (100 × 100 mm)
for the PE540D. With the 5 × 7 in setting the window accepts designs up to 126 × 176 mm, and
the PE540D runs out of room. Files saved by versions up to 0.2.3 also kept the design's
position on the canvas, so a design placed off-centre could hit the edge even though it was
small enough; save it again with a later version.

## Future features

Finished items are ticked.

### Better sewing quality
- [x] **Fill underlay:** sparse rows at right angles, kept in from the edge, so the fill lies
      flat.
- [x] **Pull compensation:** fill rows are lengthened slightly at the shape's edge.
- [x] **Satin stitch:** zig-zag columns of a set width for borders, with centre-walk underlay.
- [x] **Cut out overlaps:** fill under filled shapes stacked on top is left out.
- [x] **Travel stitches instead of jumps** between the pieces of a fill.
- [x] **Smarter sewing order:** move colour stops earlier or later, or use the automatic
      order with the fewest colour changes.
- [x] **Fill angle follows rotation.**
- [x] **Satin lettering:** satin columns that follow the shape of outline-font letters (and
      of any narrow shape).
- [x] **Contour fills** that follow a shape's outline, and **diamond, wave and criss-cross**
  textured fills.
- [x] **Bean, zigzag and blanket** outlines.
- [ ] **Edge-run underlay.**
- [ ] **Travel stitches between objects** of the same colour, not only within a fill.

### Designing and editing
- [x] **Project files** (`.stitchwright`).
- [x] **Open PES files** (and DST, JEF, EXP, VP3) to view, simulate or recolour them.
- [x] **Copy, paste and duplicate**, **mirror/flip**, **align and distribute**,
      **group/ungroup**.
- [x] **Text from the SVG**, stitched with the matching installed font.
- [x] **Single-line fonts and monograms.**
- [x] **Text on a curve.**
- [x] **Image import:** PNG/JPEG reduced to thread colours and traced into shapes.
- [x] **Hoop presets** and an **inches/mm** switch.
- [x] **Spot the 72 dpi problem** in Illustrator exports.
- [ ] **Edit points:** drag individual points of a shape.
- [ ] **Remember the hoop and settings** between sessions (they are saved in projects now).
- [ ] **Text along any path**, not only a circular arc.
- [ ] **Picture tracing with smoothing controls** and the option to merge similar colours.

### Machine and output
- [x] **Sewing-time estimates** for the whole design and each colour stop.
- [x] **Other formats:** DST, EXP, JEF, VP3 and XXX output for other machines (File → Export
      for another machine…).
- [ ] **Thread estimates:** thread used per colour.
- [ ] **Printable worksheet:** a page with the design, its size, the colour sequence and the
      thread numbers to have ready at the machine.
- [ ] **Other thread brands:** pick by Madeira, Sulky or Robison-Anton number, using the
      matching columns of the Brother conversion chart.
- [ ] **Basting box:** an optional outline around the design that holds the fabric and
      stabiliser together while sewing.

### Project and packaging
- [x] **Automatic tests and builds:** GitHub Actions runs the tests on Windows and Ubuntu on
      every push, builds the `.exe` and the `.deb` (and installs the `.deb` on Ubuntu 22.04 and
      24.04 to try it), and publishes both on version tags.
- [x] **Tests for editing** (arranging, groups, copy/paste, undo), through the `Document`
      model with no window.
- [x] **Installable package:** `pip install .` gives `stitchwright` and `stitchwright-gui` commands.
- [ ] **Tests for mouse interaction** in the window (dragging, handles, box selection).
- [ ] **Installer and code signing** for the Windows app, so SmartScreen doesn't warn.
- [x] **Ubuntu build:** a `.deb` package with a menu entry and file types.
- [ ] **Snap Store** package for Ubuntu, so it installs from the App Center and updates
      itself.
- [ ] **macOS build.**

## Project layout

| Path | What it does |
| --- | --- |
| `stitchwright/svg_import.py` | reads SVG into objects made of polylines, in mm (shapes and text) |
| `stitchwright/image_import.py` | traces pictures into thread-colour shapes |
| `stitchwright/pes_import.py` | reads existing embroidery files as objects of exact stitches (and PES thread colours, whichever way they are stored) |
| `stitchwright/palette.py` | the 61 Brother threads and colour parsing |
| `stitchwright/fill.py` | fill (rows, diamond, wave and criss-cross patterns, underlay, pull compensation, cut-outs, travel) and outline styles (satin, bean, zigzag, blanket) |
| `stitchwright/contour.py` | contour fill: rings that follow a shape's outline |
| `stitchwright/satin_fill.py` | satin fill: narrow shapes and lettering as satin columns that follow the shape |
| `stitchwright/stitching.py` | run stitches, tie stitches, colour blocks and sewing order |
| `stitchwright/convert.py` | sizing, colour choices, stitch planning, time estimate, writing PES and other machines' files |
| `stitchwright/text.py` | text with installed and single-line fonts, arcs, monograms |
| `stitchwright/fontpreview.py` | each font's name drawn in that font, for the font list |
| `stitchwright/geometry.py` | transforms and shared polyline helpers (simplify, smooth, ...) |
| `stitchwright/project.py` | `.stitchwright` project files |
| `stitchwright/preview.py` | the stitch preview (whole hoop or zoomed) and the sew-out |
| `stitchwright/document.py` | the design being edited and every operation on it (no window) |
| `stitchwright/gui.py` | the Tkinter window: draws the design and turns clicks into `Document` calls |
| `stitchwright/dialogs.py` | the window's dialogs (threads, text, fill and outline, pictures) |
| `stitchwright/log.py` | the log file |
| `stitchwright/cli.py` | the command line |
| `stitchwright/assets/` | app icon |
| `pyproject.toml` | package metadata and dependencies |
| `stitchwright.spec` | PyInstaller build for both systems |
| `build_exe.ps1`, `version_info.txt` | Windows .exe build |
| `build_deb.sh`, `packaging/linux/` | Ubuntu .deb build: launcher, menu entry, file types, package description |
| `packaging/release_notes.py` | the GitHub Release notes |
| `.github/workflows/ci.yml` | tests on Windows and Ubuntu, both builds on every push, the release on version tags |
| `tests/reference/` | embroidery files the output must match byte for byte on every system |
| `CHANGELOG.md` | what changed in each version |

## Tests

    pip install -e ".[dev]"
    python -m pytest

The tests include a pyflakes check (no unused imports or undefined names). A few open a
small window, so run them in a desktop session, or on Linux without a screen under
`xvfb-run -a python -m pytest`.

`tests/test_reference_output.py` checks that the PES and DST files for a few fixed designs are
byte for byte the same as the ones in `tests/reference/`, on Windows and on Linux. When the
stitching is changed on purpose, write new reference files with
`STITCHWRIGHT_UPDATE_REFERENCE=1 python -m pytest tests/test_reference_output.py`, check the
change in the preview, and commit them.

## Built with

[pyembroidery](https://github.com/EmbroidePy/pyembroidery) (embroidery files),
[svgelements](https://github.com/meerk40t/svgelements) (SVG parsing),
[fontTools](https://github.com/fonttools/fonttools) (fonts),
[Hershey-Fonts](https://github.com/apshu/HersheyFonts) (single-line fonts), Pillow and NumPy.
Brother and PE540D are trademarks of Brother Industries, Ltd. This project is not affiliated
with Brother.

## License

MIT, see [LICENSE](LICENSE).
