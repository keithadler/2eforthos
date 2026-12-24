# The demos

Every example lives on the **Programs disk in drive 2** — the system disk
in drive 1 carries the OS and its documentation, and nearly the whole of
drive 2 is free for what you build. So the first command is:

```
2 DRIVE
```

after which `CAT` lists the programs with the number `LOAD` wants. (One
drive only? Swap the Programs disk into it and type `1 DRIVE` to reread —
the machine never needs the system disk again until you name a tool.)

![the catalog](images/console-cat.png)

Load one, run it, and give the space back before loading the next:

```
CAT             find the number
10 LOAD         load it
GFX             what the demo said to type
TEXT            back to the console, for the graphics ones
FORGET GFX--    reclaim the dictionary
```

The numbers move as files are added to the disk, so `CAT` first rather than
trusting one written down here.

Each demo defines a marker as its first word for exactly that. There is only
about 16K of dictionary free on a fresh boot — room for a demo and your own
work on top of it, though `FORGET` between demos is still tidier.

**Loading uses the graphics screen as its buffer.** That is why the graphics
demos define words and print an instruction rather than drawing something
immediately: turning the screen on while the file is still being read would
overwrite what was left of it.

---

## Tools and libraries on the system disk

Drive 1 carries the loadable tools and libraries alongside the OS —
things you reach for whatever you are building. You don't load them:
**naming one is enough** — an unknown word is looked up as a file on the
system disk and fetches itself, from either drive.

- **MORE.FTH** — `n MORE` pages through any text file twenty-two lines at
  a time; any key turns the page, `Q` stops. `HELPTEXT` and your own
  saved programs are exactly the files it is for.
- **MENU.FTH** — `MENU` switches to the Programs disk, lists it, and asks
  which number to load: the whole of `2 DRIVE CAT n LOAD` folded into a
  question.
- **RAMDISK.FTH** — a RamWorks memory card as drive 3: a whole disk at
  memory speed, formatted on first use, volatile. `LIB RAMDISK.FTH`,
  then `3 DRIVE`.
- **GFXLIB.FTH** — arcs, ellipses, pie slices and block save/restore.
  `LIB GFXLIB.FTH` loads it by name from either drive and puts your
  drive back, so a program on drive 2 can ask for it in one line.

Three more live on the Programs disk, because the system disk is nearly
full, and the hook finds them there just the same:

- **VALUE.FTH** — `VALUE`, `TO`, `+TO`, `DEFER`, `IS` and `ACTION-OF`: a
  variable you name to read, and a word whose action is chosen later.
  Naming `VALUE` or `DEFER` fetches it.
- **DOUBLE.FTH** — the rest of the double-cell set: `2CONSTANT`,
  `2VARIABLE`, `2ROT`, `D<`, `D=`, `DU<`, `DMAX`, `DMIN`, `D2*`, `D2/`,
  `M+`, `D.R` and the others. Naming `DMAX` fetches it.
- **COMPARE.FTH** — `COMPARE`, `SEARCH`, `/STRING` and `CMOVE>`: which
  string comes first, where one appears in another, and a copy that runs
  from the end. Naming `COMPARE` or `SEARCH` fetches it.

---

## LIFE

`examples/LIFE.FTH` — type `LIFE`; it fetches itself. Conway's Game of
Life on the lo-res screen: a random soup runs until you press a key, and
`GLIDER LIFE` launches the five-cell ship across an empty world. The
whole ruleset is one line of Forth — `RULE` — and the test suite proves
it by flying the glider four generations and checking where it landed.

![Life, a random soup a dozen generations in](images/demo-life.png)

## Studio

![Click an editor to launch it](images/studio.png)

Run `make studio SCALE=2` or double-click **Launch Studio.command** on a
Mac. MAME maps mouse motion to both joystick axes and left click to button
one. On hardware, use the two paddles and button. No AppleMouse card is
required. For other emulators, boot the system disk with a writable copy of
`dist/studio.dsk` in drive 2 and enter `2 DRIVE DESK`.

The desktop loads one editor at a time. Click its icon or press P or W.
Allow time for the floppy to load. Esc takes you to Forth. Closing an
editor also returns to Forth. Type `DESK` to choose again. Opening an
editor replaces the previous editor and any later Forth definitions.
Save first. With the ordinary Programs disk you can still load either
editor by typing its name twice, but there is very little space to save.

The Studio launcher keeps your working disk in `artwork/studio-v2.dsk`.
The applications live on the working disk alongside your files. This
release uses a new filename so the previous disk stays intact. To reopen
old work with the previous editors, close MAME and run
`make studio STUDIO_WORK=artwork/studio.dsk` if that disk exists.

The new disk starts with 469 free sectors. Back up that file with the emulator
closed. To start a new disk, rename the working copy and launch again.
The master in `dist/` is for fresh copies. Rebuilding the project and
running `make clean` leave your working disk alone.

## PAINT — ForthPaint

![A sailboat drawn with the mouse](images/app-paint.png)

Pick a numbered tool or press 1–8. Drag the pen or eraser. For lines,
frames and solid blocks, drag from one end to the other and release.
For a disc or ring, drag from the center out. You can also click once
to anchor and again to finish. Esc cancels a preview.
Fill flips a connected area between black and white. Click a swatch below
the canvas for black, two grays or white. E and W select black and white.
X switches to XOR drawing. Repeat the same mark to undo it in that mode.
Click Clear twice to clear the sheet, or Q to leave.

Save or S closes the canvas and asks for two filenames. Choose distinct
names such as `LAKE.M` and `LAKE.A`. With Paint loaded, use `CAT` to
find their numbers and enter `n1 n2 RESUME` in main, auxiliary order.
For example, the first drawing on a fresh Studio disk is `3 4 RESUME`.
A picture needs 68 sectors. Both halves include the screen layout.

## WRITE — ForthWrite

![A lakeside logbook in ForthWrite](images/app-write.png)

Click to place the insertion point. Click a blank row below the last line
to leave the rows between them empty. Return splits the line. Delete
removes a character or joins the previous line if it fits. Up and down
arrows change lines. Ctrl-B moves left and right arrow moves right.
The toolbar operates on the current line. Paste inserts a copy below it.
Center adjusts leading spaces, which persist in the text file. Up and
Down on the toolbar move sixteen lines. The document holds 60 lines
of up to 63 characters. New text wraps at 58 when space is available.

Save closes the editor and asks for a filename. Esc or Close returns to
Forth with the document still in memory. Use `WEDIT` to continue,
`WLIST` to list it, or `WSAVE` to save. With Write loaded, enter
`CAT` to find a document, then `n WLOAD WEDIT` with its file number.
`WRITE` starts a new document.

## LEDGER

`examples/LEDGER.FTH` — the business case, because somebody always asks.
Amounts are exact cents in double cells — floating point is for curves,
not money — and each entry is a word: `1250 00 IN SALARY`, `3 15 OUT
COFFEE`, `ENTRIES` for the book with a running balance, `LSAVE` to keep
it as a text file a spreadsheet could read off a null modem.

---

## ORBIT

![Orbit Rescue launch screen](images/game-orbit.png)

At a fresh prompt, enter `ORBIT` to load [ORBIT.FTH](../examples/ORBIT.FTH)
and `ORBIT` again to play. Press Space to launch. Each tap of W or S
moves one lane up or down. The arrow keys work too. P pauses, Space
resumes and Escape returns to the console.

Stay in the middle for the first pod, then move up to clear the mine and
catch the next pod. The remaining lanes vary. Each sector brings six
encounters at a faster pace. Finish all three with at least nine pods and
one hull point left. A mine costs one of your three hull points.

Space at the result screen prepares another flight. BEST tracks the most
pods recovered in a finished run while the game is loaded. To replay the
screenshot route, enter `1 RND-SEED!` just before the second `ORBIT`,
or run `make test T=shot-orbit` to let MAME handle the keys.

![All twelve pods rescued with the hull intact](images/game-rescued.png)

## LANDER

`examples/LANDER.FTH` — `CAT` for its number, then `n LOAD`, then `LANDER`.

![lunar lander](images/game-lander.png)

Lunar lander on the hi-res screen: a jagged moon with one flat pad, a
ship drawn in XOR so it flies over the terrain without eating it, and
fixed-point physics in 64ths of a pixel so gravity can be gentler than
one pixel per frame. `A` or the game button burns, `Z` and `X` steer.
PAD DX is the signed distance to the center of the landing pad in pixels.
Positive means steer right. ALT measures clearance below the feet. Keep
both feet on the pad with absolute VX below 50 and absolute VY below 75,
in 64ths of a pixel per step. Escape leaves a flight. To try the terrain
shown above, load the file, type `9 RND-SEED!`, then run `LANDER`.

Every piece has a name — `PHYS` is one step of physics, `GROUND` the
terrain under the ship, `DOWN?` the touchdown test — which is how the
test suite plays it without hands.

## BREAKOUT

![breakout](images/game-breakout.png)

`examples/BREAKOUT.FTH` — the game Woz built the hardware for, so it
had to be here. Fourteen columns and six rows of bricks, the paddle
knob for the bat, and a keyboard option. Tap Z to travel left or X to
travel right. Space stops the bat. P switches back to the paddle and
Escape returns to Forth. The ball starts above the bat. The outer thirds
send the ball left and right, and the middle keeps its incoming direction.

## HAT

![the hat](images/game-hat.png)

`examples/HAT.FTH` — the sine-ripple surface every Apple II drew
sooner or later, in three-quarter view with hidden lines removed one
byte per column. The arithmetic is Applesoft's own five-byte floating
point called in the ROM — exactly what drew it in 1978, with different
words in front of it. `HAT` takes about two minutes, and it took
longer in BASIC.

---

## GFX

`examples/GFX.FTH` — `CAT` for its number, then `n LOAD`, then `GFX`.

Everything the drawing words do, on one screen: an outlined box flooded
from a point inside it, four concentric circles, eight filled bars, a
sprite, and a line of text on the graphics screen.

The flood is the slow part — it fills by scanlines, but the scanning either
side of each run is per pixel, so a region this size takes a few seconds.

![GFX](images/demo-gfx.png)

<details>
<summary>GFX.FTH</summary>

```forth
\ GFX.FTH -- shapes, flood fill and a sprite.
\
\ Type GFX to draw it, TEXT to come back to the console, and
\ FORGET GFX-- to give the dictionary space back.
: GFX-- ;
CREATE STAR $18 C, $3C C, $7E C, $FF C, $7E C, $3C C, $18 C,
: RINGS 4 0 DO 280 96 20 I 20 * + HCIRCLE LOOP ;
: BARS 8 0 DO I 60 * 20 + DUP 40 + 165 180 HBOX LOOP ;
: GFX HGR HCLS 3 HCOLOR
  40 200 20 80 HFRAME
  120 50 HFILL
  RINGS BARS
  STAR 8 7 500 20 BLIT
  2 1 TAT T." 2E FORTH OS  GRAPHICS" ;
." LOADED.  TYPE GFX" CR
```

</details>

---

## MOIRE

`examples/MOIRE.FTH` — `CAT` for its number, then `n LOAD`, then `MOIRE`.

Two fans of lines drawn in XOR mode. Where a line from one centre crosses
a line from the other the two cancel, so what is left is the pattern the
crossings make rather than the lines themselves. This is the sort of thing
560 by 192 with one bit per pixel is actually good at.

![MOIRE](images/demo-moire.png)

<details>
<summary>MOIRE.FTH</summary>

```forth
\ MOIRE.FTH -- interference patterns, and the dither colours.
\
\ Two fans of lines drawn in XOR mode: where a line from one centre crosses
\ a line from the other, the two cancel, and what is left is the pattern the
\ crossings make rather than the lines themselves.
\
\ Type MOIRE or BANDS.  FORGET MOI-- to reclaim the space.
: MOI-- ;
: FAN ( cx cy -- )
  560 0 DO 2DUP I 0 HLINE2  2DUP I 191 HLINE2  12 +LOOP 2DROP ;
: MOIRE HGR HCLS 3 HCOLOR -1 HXOR
  180 96 FAN  380 96 FAN
  0 HXOR ;
: BANDS HGR HCLS
  8 0 DO I HCOLOR  I 70 * DUP 66 +  0 191 HBOX LOOP
  3 HCOLOR 0 24 TAT ;
." LOADED.  TYPE MOIRE OR BANDS" CR
```

</details>

---

## BANDS

`examples/MOIRE.FTH` — `CAT` for its number, then `n LOAD`, then `BANDS`.

The same file's other word: the eight values `HCOLOR` takes, side by side.
0 is black and 3 is white; the six between them are dither patterns, and
the dither alternates along both axes — otherwise a 50% pattern comes out
as vertical stripes instead of grey.

![BANDS](images/demo-bands.png)

---

## BOUNCE

`examples/BOUNCE.FTH` — `CAT` for its number, then `n LOAD`, then `BOUNCE`.

A sprite bouncing around the screen, caught mid-flight. In XOR mode a
shape drawn twice in the same place leaves the screen as it was found, so
nothing needs saving and no rectangle needs clearing — the loop is draw,
move, draw. `VBL` paces it off the video counter. Any key stops it.

![BOUNCE](images/demo-bounce.png)

<details>
<summary>BOUNCE.FTH</summary>

```forth
\ BOUNCE.FTH -- an animated sprite, erased by drawing it again.
\
\ In XOR mode a shape drawn twice in the same place leaves the screen as it
\ was found, so no background needs saving and no rectangle needs clearing.
\ VBL waits for the video counter, which paces the whole thing off the same
\ crystal that drives the display.
\
\ Type BOUNCE.  Any key stops it.  FORGET BNC-- to reclaim the space.
: BNC-- ;
CREATE BALL
  $3C C, $7E C, $FF C, $FF C, $FF C, $FF C, $7E C, $3C C,
VARIABLE BX VARIABLE BY VARIABLE DX VARIABLE DY
: SHOW BALL 8 8 BX @ BY @ BLIT ;
: STEP
  BX @ DX @ + BX !  BY @ DY @ + BY !
  BX @ 0< IF 0 BX ! DX @ NEGATE DX ! THEN
  BX @ 551 > IF 551 BX ! DX @ NEGATE DX ! THEN
  BY @ 0< IF 0 BY ! DY @ NEGATE DY ! THEN
  BY @ 183 > IF 183 BY ! DY @ NEGATE DY ! THEN ;
: BOUNCE HGR HCLS 3 HCOLOR -1 HXOR
  0 BX ! 0 BY ! 7 DX ! 3 DY !
  SHOW
  2000 0 DO SHOW STEP SHOW VBL KEY? IF LEAVE THEN LOOP
  0 HXOR KEY? IF KEYC DROP THEN ;
." LOADED.  TYPE BOUNCE" CR
```

</details>

---

## PRIMES

`examples/PRIMES.FTH` — `CAT` for its number, then `n LOAD`, then `PRIMES`.

Trial division by odd numbers only, stopping once the divisor squared
passes the candidate, printed in columns with `.R`. Loops, early `EXIT`
from inside a `BEGIN`, and right-justified output.

![PRIMES](images/console-primes.png)

<details>
<summary>PRIMES.FTH</summary>

```forth
\ PRIMES.FTH -- loops, and numbers in columns.
\
\ Trial division by odd numbers only, stopping once the divisor squared
\ passes the candidate.  Type PRIMES.  FORGET PRM-- to reclaim the space.
: PRM-- ;
: PRIME? ( n -- flag )
  DUP 2 < IF DROP 0 EXIT THEN
  DUP 2 = IF DROP -1 EXIT THEN
  DUP 1 AND 0= IF DROP 0 EXIT THEN
  3
  BEGIN 2DUP DUP * 1- > WHILE
    2DUP MOD 0= IF 2DROP 0 EXIT THEN
    2 +
  REPEAT
  2DROP -1 ;
: PRIMES 0 200 2 DO
    I PRIME? IF I 5 .R 1+ DUP 12 MOD 0= IF CR THEN THEN
  LOOP DROP CR ;
." LOADED.  TYPE PRIMES" CR
```

</details>

---

## DEMO

`examples/LANG.FTH` — `CAT` for its number, then `n LOAD`, then `DEMO`.

`ARRAY` is a word that makes words — `CREATE` lays down the space and
`DOES>` says what the words it made should do when they run. Then `CASE`,
which is itself built out of `POSTPONE` and the `IF`/`ELSE`/`THEN` the
compiler already had.

![DEMO](images/console-lang.png)

<details>
<summary>LANG.FTH</summary>

```forth
\ LANG.FTH -- making new defining words, and CASE.
\
\ ARRAY is a word that makes words: CREATE lays down the space and DOES>
\ says what the words it made should do when they run.
\
\ Type DEMO.  FORGET LNG-- to reclaim the space.
: LNG-- ;
: ARRAY CREATE CELLS ALLOT DOES> SWAP CELLS + ;
10 ARRAY SQUARES
: FILLSQ 10 0 DO I DUP * I SQUARES ! LOOP ;
: SHOWSQ 10 0 DO I SQUARES @ 5 .R LOOP CR ;
: NAME ( n -- ) CASE
    1 OF ." ONE" ENDOF
    2 OF ." TWO" ENDOF
    3 OF ." THREE" ENDOF
    ." MANY"
  ENDCASE CR ;
: DEMO FILLSQ SHOWSQ 1 NAME 2 NAME 3 NAME 9 NAME ;
." LOADED.  TYPE DEMO" CR
```

</details>

---

## STAR

`examples/SHAPES.FTH` — type `SHAPES` and it fetches itself from the
Programs disk; then `STAR` — or just type `STAR` after `SHAPES`.

A five-pointed star filled in one call, a triangle with a triangular hole
cut out of it, three curves sharing their ends, and two thick rules. The
star is the point: it is concave, and `HPOLYF` fills it by scanline rather
than by flood, so it does not care.

![STAR](images/demo-star.png)

<details>
<summary>SHAPES.FTH</summary>

```forth
\ SHAPES.FTH -- filled triangles and polygons, curves, and thick lines.
\
\ GFXLIB draws outlines; this fills them.  A filled shape is a run of
\ horizontal spans, one per row, and HLINE in the kernel draws a span in
\ whole bytes, so filling is fast even from Forth: the work per row is a
\ few divisions, not a pixel loop.
\
\ Type SHAPES and this loads itself.  Type STAR to see all of it.
\
\   HTRI     ( x1 y1 x2 y2 x3 y3 -- )   a triangle, outlined
\   HTRIF    ( x1 y1 x2 y2 x3 y3 -- )   filled
\   HPOLYF   ( addr n -- )              a filled polygon, any shape: the
\                                       points are x y pairs in memory, as
\                                       GFXLIB's HPOLY takes them
\   HCURVE   ( x0 y0 cx cy x1 y1 n -- ) a quadratic curve from x0 y0 to
\                                       x1 y1, pulled toward cx cy, drawn
\                                       as n straight pieces (16 is plenty)
\   HTHICK   ( x1 y1 x2 y2 t -- )       a line t pixels wide
\   STAR     ( -- )                     the demonstration
\
\ HPOLYF is the scanline method: for each row, where every edge crosses
\ it, sorted, and a span between each pair of crossings.  That handles a
\ star, a letter C, anything -- concave shapes and holes alike.  The only
\ limit is sixteen crossings on one row, which a polygon of sixteen points
\ cannot exceed.

\ Where the edge from (xa,ya) to (xb,yb) crosses row y.  Not for flat edges.
VARIABLE EXA VARIABLE EYA VARIABLE EXB VARIABLE EYB
: EDGEX ( xa ya xb yb y -- x )
  >R EYB ! EXB ! EYA ! EXA !
  R> EYA @ -  EXB @ EXA @ -  EYB @ EYA @ -  */  EXA @ + ;

\ --- triangles -------------------------------------------------------------
VARIABLE TX1 VARIABLE TY1 VARIABLE TX2 VARIABLE TY2 VARIABLE TX3 VARIABLE TY3
VARIABLE TRY
: HTRI ( x1 y1 x2 y2 x3 y3 -- )
  TY3 ! TX3 ! TY2 ! TX2 ! TY1 ! TX1 !
  TX1 @ TY1 @ TX2 @ TY2 @ HLINE2
  TX2 @ TY2 @ TX3 @ TY3 @ HLINE2
  TX3 @ TY3 @ TX1 @ TY1 @ HLINE2 ;
\ The corners sorted by y, so 1 is the top and 3 the bottom.
: TSWAP12 TX1 @ TX2 @ TX1 ! TX2 !  TY1 @ TY2 @ TY1 ! TY2 ! ;
: TSWAP23 TX2 @ TX3 @ TX2 ! TX3 !  TY2 @ TY3 @ TY2 ! TY3 ! ;
: TSORT
  TY1 @ TY2 @ > IF TSWAP12 THEN
  TY2 @ TY3 @ > IF TSWAP23 THEN
  TY1 @ TY2 @ > IF TSWAP12 THEN ;
\ One row: the long edge from 1 to 3 on one side, and on the other the
\ edge from 1 to 2 above the middle corner or from 2 to 3 below it.
: TROW ( y -- )
  TRY !
  TY1 @ TY3 @ = IF TX1 @ TX3 @ TRY @ HLINE EXIT THEN
  TX1 @ TY1 @ TX3 @ TY3 @ TRY @ EDGEX
  TRY @ TY2 @ < IF
    TY1 @ TY2 @ = IF TX2 @ ELSE TX1 @ TY1 @ TX2 @ TY2 @ TRY @ EDGEX THEN
  ELSE
    TY2 @ TY3 @ = IF TX2 @ ELSE TX2 @ TY2 @ TX3 @ TY3 @ TRY @ EDGEX THEN
  THEN
  TRY @ HLINE ;
: HTRIF ( x1 y1 x2 y2 x3 y3 -- )
  TY3 ! TX3 ! TY2 ! TX2 ! TY1 ! TX1 !  TSORT
  TY3 @ 1+ TY1 @ ?DO I TROW LOOP ;

\ --- polygons, any shape ---------------------------------------------------
VARIABLE PGA VARIABLE PGN VARIABLE PGY VARIABLE PGMIN VARIABLE PGMAX
CREATE PGX 16 CELLS ALLOT  VARIABLE PGC       \ the crossings on one row
: PG@ ( i -- x ) CELLS PGX + @ ;
: PG! ( x i -- ) CELLS PGX + ! ;
: PGPT ( i -- x y ) PGN @ MOD 2* CELLS PGA @ + 2@ SWAP ;
\ Does the edge from point i to i+1 cross row PGY, and where?  An edge
\ includes its top end and excludes its bottom, so a corner shared by two
\ edges counts once -- twice would leave a gap at every corner that points
\ up or down.
: PGCROSS ( i -- )
  DUP PGPT EYA ! EXA !  1+ PGPT EYB ! EXB !
  EYA @ EYB @ = IF EXIT THEN
  EYA @ EYB @ > IF EXA @ EXB @ EXA ! EXB !  EYA @ EYB @ EYA ! EYB ! THEN
  PGY @ EYA @ < 0=  PGY @ EYB @ <  AND IF
    EXA @ EYA @ EXB @ EYB @ PGY @ EDGEX  PGC @ PG!  1 PGC +!
  THEN ;
\ Insertion sort of the crossings: sixteen at most, usually two.
: PGSORT
  PGC @ 1 ?DO
    I BEGIN DUP 0> IF DUP 1- PG@ OVER PG@ > ELSE 0 THEN WHILE
      DUP PG@ OVER 1- PG@  2 PICK PG!  OVER 1- PG!  1-
    REPEAT DROP
  LOOP ;
: PGROW ( -- )
  0 PGC !
  PGN @ 0 ?DO I PGCROSS LOOP
  PGC @ 2 < IF EXIT THEN                \ nothing to fill on this row
  PGSORT
  PGC @ 1- 0 ?DO I PG@ I 1+ PG@ PGY @ HLINE 2 +LOOP ;
\ The bottom row is never filled: every edge excludes its bottom end, so
\ no edge crosses it, and the row above it has already drawn to its
\ lowest corner.
: HPOLYF ( addr n -- )
  PGN ! PGA !  200 PGMIN !  -1 PGMAX !
  PGN @ 0 ?DO I PGPT NIP DUP PGMIN @ MIN PGMIN ! PGMAX @ MAX PGMAX ! LOOP
  PGMAX @ PGMIN @ ?DO I PGY ! PGROW LOOP ;

\ --- curves ----------------------------------------------------------------
\ A quadratic Bezier: at t the point is (1-t)^2 P0 + 2t(1-t) C + t^2 P1.
\ With t = i/n the weights are whole numbers over n*n, and */ keeps each
\ product in 32 bits, so there is no floating point in it.  n stays under
\ 64 so that (n-i)^2 fits a cell.
VARIABLE BX0 VARIABLE BY0 VARIABLE BCX VARIABLE BCY VARIABLE BX1 VARIABLE BY1
VARIABLE BN VARIABLE BNN VARIABLE BI VARIABLE BK VARIABLE BPX VARIABLE BPY
VARIABLE BP0 VARIABLE BC VARIABLE BP1
: BW ( p0 c p1 -- v )                   \ one coordinate at step BI
  BP1 ! BC ! BP0 !  BN @ BI @ - BK !
  BP0 @ BK @ DUP * BNN @ */
  BC @ BI @ BK @ * 2* BNN @ */ +
  BP1 @ BI @ DUP * BNN @ */ + ;
: HCURVE ( x0 y0 cx cy x1 y1 n -- )
  64 MIN 1 MAX BN !  BN @ DUP * BNN !
  BY1 ! BX1 ! BCY ! BCX ! BY0 ! BX0 !
  BX0 @ BPX !  BY0 @ BPY !
  BN @ 1+ 1 ?DO
    I BI !
    BX0 @ BCX @ BX1 @ BW  BY0 @ BCY @ BY1 @ BW
    2DUP BPX @ BPY @ 2SWAP HLINE2
    BPY ! BPX !
  LOOP ;

\ --- thick lines -----------------------------------------------------------
\ t lines side by side, stepped across the line's narrower axis, which is
\ good enough at this resolution and costs nothing the kernel does not
\ already do fast.
VARIABLE HKX1 VARIABLE HKY1 VARIABLE HKX2 VARIABLE HKY2 VARIABLE HKT VARIABLE HKF
: HTHICK ( x1 y1 x2 y2 t -- )
  1 MAX HKT ! HKY2 ! HKX2 ! HKY1 ! HKX1 !
  HKX2 @ HKX1 @ - ABS  HKY2 @ HKY1 @ - ABS  < 0= HKF !   \ wider than tall?
  HKT @ 0 ?DO
    I HKT @ 2/ -                        ( off )
    HKF @ IF HKX1 @ HKY1 @ 2 PICK + HKX2 @ HKY2 @ 4 PICK +
    ELSE HKX1 @ OVER + HKY1 @ HKX2 @ 3 PICK + HKY2 @ THEN
    HLINE2 DROP
  LOOP ;

\ --- a demonstration -------------------------------------------------------
CREATE STARPTS 140 , 24 , 158 , 72 , 208 , 74 , 169 , 105 , 182 , 154 ,
               140 , 126 , 98 , 154 , 111 , 105 , 72 , 74 , 122 , 72 ,
: STAR
  HGR HCLS 3 HCOLOR
  STARPTS 10 HPOLYF                     \ a star, concave and filled in one go
  260 150 330 40 400 150 HTRIF          \ a filled triangle
  0 HCOLOR 300 130 330 90 360 130 HTRIF \ with a hole cut out of it
  3 HCOLOR
  420 150 480 20 540 150 24 HCURVE      \ three curves sharing an end
  420 150 500 100 540 150 24 HCURVE
  420 150 460 60 540 150 24 HCURVE
  20 175 540 175 5 HTHICK               \ a thick rule
  20 20 20 160 3 HTHICK
  3 22 TAT T." SHAPES: HPOLYF HTRIF HCURVE HTHICK" ;
." HTRI HTRIF HPOLYF HCURVE HTHICK -- TYPE STAR" CR
```

</details>

---

## TREE, KOCH and SPIRAL

`examples/TURTLE.FTH` — type `TURTLE` and it fetches itself from the
Programs disk; then `TREE`, `KOCH` or `SPIRAL`.

Turtle graphics. `TREE` is a trunk and two smaller trees leaning off the
top of it, a word that calls itself until the branches are too short to
matter; `KOCH` is the snowflake, each side four sides a third the size;
`SPIRAL` turns a degree more than a right angle each step.

![TREE, KOCH and SPIRAL](images/demo-tree.png)

<details>
<summary>TURTLE.FTH</summary>

```forth
\ TURTLE.FTH -- turtle graphics, the way Logo taught a generation to draw.
\
\ A turtle has a position, a heading and a pen.  You tell it to go forward
\ and to turn, and if the pen is down it leaves a line behind.  Curves
\ come out of many short steps, and the interesting pictures come out of
\ words that call themselves.
\
\ Type TURTLE and this loads itself.  Then TREE, KOCH or SPIRAL.
\
\   TURTLE   ( -- )      graphics on, cleared; the turtle home, pen down
\   FD  BK   ( n -- )    forward or back n pixels
\   RT  LT   ( deg -- )  turn right or left, in degrees
\   PU  PD   ( -- )      pen up, pen down
\   HOME     ( -- )      to the centre, facing up
\   SETXY    ( x y -- )  go there (drawing, if the pen is down)
\   SETH     ( deg -- )  face that way: 0 is up, 90 is right
\   TX TY HEADING ( -- n ) where it is and which way it faces
\   TREE KOCH SPIRAL  the demonstrations
\
\ Headings are whole degrees and positions are kept to a sixteenth of a
\ pixel, so a hundred small turns do not drift the way rounding to whole
\ pixels would.  Sines come from a table of ninety-one values built when
\ this loads, using the ROM's FSIN once each; after that every move is
\ integer arithmetic.  The screen edge is the kernel's business: a turtle
\ that walks off it draws along the edge and comes back when told to.

\ --- the sine table --------------------------------------------------------
CREATE SINT 91 CELLS ALLOT
: TPI ( -- ) 1 S>F FATN 4 S>F F* ;
: TDEG>RAD ( -- ) TPI F* 180 S>F F/ ;
: TF>S+ ( -- n ) 1 S>F 2 S>F F/ F+ F>S ;
: TSINE-TABLE
  91 0 DO I S>F TDEG>RAD FSIN 1024 S>F F* TF>S+ I CELLS SINT + ! LOOP ;
TSINE-TABLE
: SIN1024 ( deg -- n )                 \ sin, times 1024
  360 MOD DUP 90 > IF
    DUP 180 > IF
      DUP 270 > IF 360 SWAP - CELLS SINT + @ NEGATE
      ELSE 180 - CELLS SINT + @ NEGATE THEN
    ELSE 180 SWAP - CELLS SINT + @ THEN
  ELSE CELLS SINT + @ THEN ;
: COS1024 ( deg -- n ) 90 + SIN1024 ;

\ --- the turtle ------------------------------------------------------------
VARIABLE TXF VARIABLE TYF VARIABLE THEAD VARIABLE TPEN
: TX ( -- x ) TXF @ 8 + 16 / ;
: TY ( -- y ) TYF @ 8 + 16 / ;
: HEADING ( -- deg ) THEAD @ ;
: PU 0 TPEN ! ;
: PD -1 TPEN ! ;
: SETH ( deg -- ) 360 MOD THEAD ! ;
: RT ( deg -- ) THEAD @ + SETH ;
: LT ( deg -- ) NEGATE RT ;
\ Move to a new position in sixteenths, drawing the way if the pen is down.
: TMOVE ( xf yf -- )
  TX TY 2SWAP TYF ! TXF !
  TPEN @ IF TX TY HLINE2 ELSE 2DROP THEN ;
: FD ( n -- )
  DUP THEAD @ SIN1024 64 */ TXF @ +
  SWAP THEAD @ COS1024 64 */ NEGATE TYF @ +
  TMOVE ;
: BK ( n -- ) NEGATE FD ;
: SETXY ( x y -- ) 16 * SWAP 16 * SWAP TMOVE ;
: HOME PU 280 96 SETXY 0 SETH PD ;
: TURTLE HGR HCLS 3 HCOLOR HOME ;

\ --- demonstrations --------------------------------------------------------
\ A tree: a trunk, then two smaller trees leaning off the top of it.  The
\ word calls itself until the branches are too short to matter.
: BRANCH ( n -- )
  DUP 5 < IF DROP EXIT THEN
  DUP FD
  25 LT DUP 2 3 */ RECURSE
  50 RT DUP 2 3 */ RECURSE
  25 LT BK ;
: TREE TURTLE PU 280 191 SETXY PD 0 SETH 62 BRANCH ;

\ The Koch snowflake: each side is four sides a third the size with a bump
\ in the middle, and each of those is four more, as deep as you like.
: KSIDE ( n depth -- )
  ?DUP 0= IF FD EXIT THEN
  1- SWAP 3 / SWAP
  2DUP RECURSE 60 LT 2DUP RECURSE 120 RT 2DUP RECURSE 60 LT RECURSE ;
: KOCH TURTLE PU 190 60 SETXY PD 90 SETH 3 0 DO 180 3 KSIDE 120 RT LOOP ;

\ A square spiral: a little further each step, and a degree more than a
\ right angle, so it turns as it grows.
: SPIRAL TURTLE 95 0 DO I 2* FD 91 RT LOOP ;
." TURTLE FD BK RT LT PU PD HOME SETXY SETH -- TYPE TREE, KOCH OR SPIRAL" CR
```

</details>

---

## KALEIDO

`examples/GLINE.FTH` — type `GLINE` and it fetches itself from the
Programs disk; then `KALEIDO`.

The lo-res screen, forty by forty-eight in sixteen colours: lines from
the corners to a point that wanders, mirrored four ways, then circles and
a frame in the colours left over.

The picture is the one in this gallery taken on the colour monitor
setting: every other shot here is black and white, because 560 pixels of
double hi-res only read as pixels that way, but sixteen colours on the
black-and-white monitor come out as sixteen stripe patterns.

![KALEIDO](images/demo-kaleido.png)

<details>
<summary>GLINE.FTH</summary>

```forth
\ GLINE.FTH -- lines, boxes and circles on the lo-res screen.
\
\ The lo-res screen is forty by forty-eight blocks in sixteen colours, and
\ the kernel draws it a block, a row or a column at a time.  This adds the
\ shapes: any slope, a filled or outlined box, and a circle.  Everything
\ goes through GPLOT, so GCOLOR! chooses the colour as usual.
\
\ Type GLINE and this loads itself.  Type KALEIDO to see it.
\
\   GLINE    ( x1 y1 x2 y2 -- )   a line of any slope
\   GBOX     ( x1 y1 x2 y2 -- )   filled
\   GFRAME   ( x1 y1 x2 y2 -- )   outlined
\   GCIRCLE  ( x y r -- )         outlined
\   GDOT     ( x y -- )           GPLOT, but nothing happens off the screen
\   KALEIDO  ( -- )               the demonstration

: GDOT ( x y -- )
  DUP 0< OVER 47 > OR 2 PICK 0< OR 2 PICK 39 > OR IF 2DROP ELSE GPLOT THEN ;

\ Bresenham, with the error term kept in the open: step the long axis one
\ block at a time and the short axis whenever the error says so.
VARIABLE LNX VARIABLE LNY VARIABLE LNX2 VARIABLE LNY2
VARIABLE LNDX VARIABLE LNDY VARIABLE LNSX VARIABLE LNSY VARIABLE LNE
: GLINE ( x1 y1 x2 y2 -- )
  LNY2 ! LNX2 ! LNY ! LNX !
  LNX2 @ LNX @ - ABS LNDX !  LNY2 @ LNY @ - ABS NEGATE LNDY !
  LNX @ LNX2 @ < IF 1 ELSE -1 THEN LNSX !
  LNY @ LNY2 @ < IF 1 ELSE -1 THEN LNSY !
  LNDX @ LNDY @ + LNE !
  BEGIN
    LNX @ LNY @ GDOT
    LNX @ LNX2 @ = LNY @ LNY2 @ = AND 0=
  WHILE
    LNE @ 2*                            ( e2 )
    DUP LNDY @ < 0= IF LNDY @ LNE +! LNSX @ LNX +! THEN   \ e2 >= dy: step x
    LNDX @ > 0= IF LNDX @ LNE +! LNSY @ LNY +! THEN       \ e2 <= dx: step y
  REPEAT ;

VARIABLE GFX1 VARIABLE GFY1 VARIABLE GFX2 VARIABLE GFY2
: GBOX ( x1 y1 x2 y2 -- )
  GFY2 ! GFX2 ! GFY1 ! GFX1 !
  GFY1 @ GFY2 @ MAX 1+ GFY1 @ GFY2 @ MIN ?DO
    GFX1 @ GFX2 @ 2DUP > IF SWAP THEN I GHLIN
  LOOP ;
: GFRAME ( x1 y1 x2 y2 -- )
  GFY2 ! GFX2 ! GFY1 ! GFX1 !
  GFX1 @ GFY1 @ GFX2 @ GFY1 @ GLINE
  GFX2 @ GFY1 @ GFX2 @ GFY2 @ GLINE
  GFX2 @ GFY2 @ GFX1 @ GFY2 @ GLINE
  GFX1 @ GFY2 @ GFX1 @ GFY1 @ GLINE ;

\ The midpoint circle: eight symmetric blocks per step, deciding at each
\ whether the next block is straight on or a step in.
VARIABLE GCX VARIABLE GCY VARIABLE GDX VARIABLE GDY
VARIABLE GMX VARIABLE GMY VARIABLE GMD
: GC8 ( dx dy -- )
  GDY ! GDX !
  GCX @ GDX @ + GCY @ GDY @ + GDOT   GCX @ GDX @ + GCY @ GDY @ - GDOT
  GCX @ GDX @ - GCY @ GDY @ + GDOT   GCX @ GDX @ - GCY @ GDY @ - GDOT
  GCX @ GDY @ + GCY @ GDX @ + GDOT   GCX @ GDY @ + GCY @ GDX @ - GDOT
  GCX @ GDY @ - GCY @ GDX @ + GDOT   GCX @ GDY @ - GCY @ GDX @ - GDOT ;
: GCIRCLE ( x y r -- )
  DUP GMY ! 1 SWAP - GMD !  GCY ! GCX !  0 GMX !
  BEGIN GMX @ GMY @ > 0= WHILE
    GMX @ GMY @ GC8
    GMD @ 0< IF GMX @ 2* 3 + GMD +!
    ELSE GMX @ GMY @ - 2* 5 + GMD +!  -1 GMY +! THEN
    1 GMX +!
  REPEAT ;

\ --- a demonstration -------------------------------------------------------
\ Lines from the corners to a point that wanders, mirrored four ways so it
\ comes out symmetrical, then circles and a frame in the colours left over.
VARIABLE KX VARIABLE KY
: KALEIDO
  GR-FULL GCLS 7 RND-SEED!
  20 0 DO
    I 14 AND 1+ GCOLOR!
    0 19 RND-RANGE KX !  0 23 RND-RANGE KY !
    0 0 KX @ KY @ GLINE          39 0 39 KX @ - KY @ GLINE
    0 47 KX @ 47 KY @ - GLINE    39 47 39 KX @ - 47 KY @ - GLINE
  LOOP
  15 GCOLOR! 19 23 8 GCIRCLE  13 GCOLOR! 19 23 16 GCIRCLE
  9 GCOLOR! 1 1 38 46 GFRAME ;
." GLINE GBOX GFRAME GCIRCLE GDOT -- TYPE KALEIDO" CR
```

</details>

---

## The rest of the examples

`examples/` also holds a tutorial set, walked through in
[TUTORIAL.md](TUTORIAL.md), each heavily commented:

| file | |
|---|---|
| `HELLO.FTH` | printing, a first definition, both comment forms |
| `STACK.FTH` | the stack words, each shown with `.S` |
| `MATH.FTH` | floored division, and why `*/` exists |
| `LOOPS.FTH` | `DO` `?DO` `+LOOP` `LEAVE` `J`, and the loop that always runs once |
| `CONDS.FTH` | `IF`/`ELSE`/`THEN`, and `CASE` as library code |
| `DEFINING.FTH` | `CREATE ... DOES>` — words that make words |
| `STRINGS.FTH` | `S"` `COUNT` `TYPE`, and pictured numeric output |
| `COMMENTS.FTH` | what the two comment forms will and will not swallow |
| `PADDLE.FTH` | the game port, and plotting what it says |
| `DISKIO.FTH` | raw sectors, and writing a file |
| `EDIT.FTH` | **a line editor** — write code on the machine instead of the host |
| `FINANCE.FTH` | compound interest and loan payments on the ROM's floats |
| `GFXLIB.FTH` | polygons, ellipses, arcs, and saving what is under a sprite — on the **system disk**, `LIB GFXLIB.FTH` loads it |

**Writing code on the machine.** `EDIT.FTH` is a line editor, and it closes
the loop this system did not have: until it, source lived on the host and
every change meant rebuilding the disk and rebooting.

```
28 LOAD          load the editor
EHELP            what it does
NEW  +L          empty the buffer, then type lines
: SQUARE DUP * ;
.                a lone full stop ends the typing
LIST             show it with numbers
1 SET            retype line 1
EWRITE           write it out, asking for a name
```

Then `CAT` for its number and `n LOAD` compiles it, exactly like any other
file. `n EREAD` reads one back into the buffer to change it again.

A line editor rather than a screen one, deliberately: a screen editor wants
the cursor moved about, the display redrawn under it and the 80-column
firmware fought with. This wants `ASKLN` and a buffer, which is the shape
`ed` had.

**Charts on the lo-res screen.** `CHART.FTH` — `BARS` and `STACKED`, built
on `GBAR` and the `DATA`/`READ` table. Lo-res is the text page seen
differently, two blocks to a byte, which is why a chart belongs here rather
than in 560 pixels.

![a bar chart](images/ex-chart.png)

The stripes are the emulator, not the code: `make monitor` configures a
monochrome screen, so sixteen colours come out as sixteen dither patterns.
`make MONITOR=1 monitor` for colour.

**Floating point.** `FLOAT.FTH` — `CONSTANTS`, `TRIG` and `ROOTS`, computed
by Applesoft's own routines. π is four times the arctangent of one.

**Arcs and pie slices.** `HARC` and `HPIE` in `GFXLIB.FTH`, written the
parametric way now that `FSIN` and `FCOS` exist — pi is four times the
arctangent of one, which is exact rather than a constant somebody typed in.

![arcs and pie slices](images/ex-arc.png)

**Looking at things.** `SEE` decompiles a word back to something you can read,
and prints inline literals as numbers rather than mistaking them for whatever
word happens to live at that address. `DUMP` shows memory. `MARKER` makes a
word that forgets everything defined after it, itself included.

![SEE and DUMP](images/ex-inspect.png)

Every one of them, on the machine:

**`STACK.FTH`** — `ALL` shows what each stack word does to `1 2 3`, printed by
`.S`, which is the word to reach for first when something is not doing what
you expected.

![the stack words](images/ex-stack.png)

**`CONDS.FTH`** — `IF`/`ELSE`/`THEN` nested three deep, then the same thing
written with `CASE`. `CASE` is not built in: it is four lines of Forth in
`SYSTEM.FTH`, made out of `IF` and `ELSE` and `POSTPONE`.

![conditionals](images/ex-conds.png)

**`DEFINING.FTH`** — `ARRAY` is a word that makes array words, and `COLOUR`
makes `WHITE` and `BLACK` into words that set the drawing colour. This is the
part of Forth with no equivalent in most languages.

![defining words](images/ex-defining.png)

**`SOUND.FTH`** — nothing to see but the prompt coming back, which is the
point: `TONE` sits in a delay loop for the whole note, because there is no
timer to hand it off to.

![the speaker](images/ex-sound.png)

**`DISKIO.FTH`** — `SHOWVTOC` reads track 17 sector 0 and reports what the
volume table of contents says about the disk it is running from.

![raw sectors](images/ex-diskio.png)

**`PADDLE.FTH`** — the game port, scaled to screen coordinates with `*/`
because 17 × 255 does not fit in a cell.

![the game port](images/ex-paddle.png)

**`POINTER.FTH`** — the loadable framework: a press becomes an `EV-DOWN` at
the right coordinates, a move becomes an `EV-MOVE`, and `HOT-FIND` returns the
execution token for whatever region the point falls in.

![events and hit testing](images/ex-pointer.png)

![floored division](images/ex-math.png)

## Writing your own

Type it, save it, load it back:

```forth
S" : HELLO 1234 ;" SAVE
```

A quoted string ends at the first `"`, so a one-liner typed this way cannot
itself contain one — which is the other reason to write anything real as a
file on the host.

`SAVE` asks for a name. `CAT` will show it, and `n LOAD` reads it back and
defines `HELLO`. For anything longer than one line, write the file on the
host and put it in `disk/` — `make disk` picks up everything there.

A demo file should:

- define a marker first, so `FORGET` can reclaim the whole thing;
- define words and *print* what to type, rather than running graphics at
  load time, because loading is using the graphics screen as its buffer;
- stay under about a kilobyte of dictionary.
