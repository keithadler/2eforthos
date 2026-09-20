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
\ star, a letter C, anything -- concave shapes and holes alike.  Sixteen
\ points at most.

\ --- polygons, any shape ---------------------------------------------------
\ The scanline method: for each row, where every edge crosses it, sorted,
\ and a span between each pair of crossings.  The edges are worked out
\ once, top end first and flat ones dropped, and each then walks down the
\ rows the way Bresenham does -- a whole-pixel step and a remainder carried
\ forward -- so the row loop has no division in it.  The first version
\ divided twice per crossing and once more per edge, and division is a
\ Forth word here rather than an instruction: a star took half a minute,
\ and takes five seconds this way -- STAR, which fills three shapes,
\ about fifteen.
VARIABLE PGA VARIABLE PGN VARIABLE PGY VARIABLE PGMIN VARIABLE PGMAX
CREATE PGE 16 7 * CELLS ALLOT  VARIABLE PGNE      \ x ya yb step rem err dy
CREATE PGX 16 CELLS ALLOT  VARIABLE PGC           \ the crossings on one row
: PG@ ( i -- x ) CELLS PGX + @ ;
: PG! ( x i -- ) CELLS PGX + ! ;
: PGPT ( i -- x y ) 2* CELLS PGA @ + 2@ SWAP ;
: PGEDGE ( i -- addr ) 7 * CELLS PGE + ;
VARIABLE EXA VARIABLE EYA VARIABLE EXB VARIABLE EYB
\ An edge includes its top end and excludes its bottom, so a corner shared
\ by two edges counts once -- twice would leave a gap at every corner that
\ points up or down.  Flat edges cross no row at all.
: PGADD ( xa ya xb yb -- )
  EYB ! EXB ! EYA ! EXA !
  EYA @ EYB @ = IF EXIT THEN
  EYA @ EYB @ > IF EXA @ EXB @ EXA ! EXB !  EYA @ EYB @ EYA ! EYB ! THEN
  PGNE @ PGEDGE >R
  EXA @ R@ !  EYA @ R@ CELL+ !  EYB @ R@ 2 CELLS + !
  EXB @ EXA @ -  EYB @ EYA @ -  /MOD  ( rem step )
  R@ 3 CELLS + !  R@ 4 CELLS + !
  0 R@ 5 CELLS + !  EYB @ EYA @ - R> 6 CELLS + !
  1 PGNE +! ;
: PGEDGES ( -- )
  0 PGNE !  200 PGMIN !  -1 PGMAX !
  PGN @ 0 ?DO
    I PGPT  DUP PGMIN @ MIN PGMIN !  DUP PGMAX @ MAX PGMAX !
    I 1+ DUP PGN @ = IF DROP 0 THEN PGPT  PGADD
  LOOP ;
\ One edge on the current row: note where it crosses, then walk it down a
\ row for the next time.  The remainder accumulates and carries a pixel
\ when it reaches the edge's height, which is exactly floor division.
: PGCROSS ( i -- )
  PGEDGE >R
  PGY @ R@ CELL+ @ < IF R> DROP EXIT THEN            \ above its top
  PGY @ R@ 2 CELLS + @ < 0= IF R> DROP EXIT THEN     \ on or past its bottom
  R@ @ PGC @ PG!  1 PGC +!
  R@ 3 CELLS + @ R@ +!                               \ x += step
  R@ 4 CELLS + @ R@ 5 CELLS + +!                     \ err += rem
  R@ 5 CELLS + @ R@ 6 CELLS + @ < 0= IF              \ err >= dy: carry
    R@ 6 CELLS + @ NEGATE R@ 5 CELLS + +!  1 R@ +! THEN
  R> DROP ;
\ Insertion sort of the crossings: sixteen at most, usually two.
: PGSORT
  PGC @ 1 ?DO
    I BEGIN DUP 0> IF DUP 1- PG@ OVER PG@ > ELSE 0 THEN WHILE
      DUP PG@ OVER 1- PG@  2 PICK PG!  OVER 1- PG!  1-
    REPEAT DROP
  LOOP ;
: PGROW ( -- )
  0 PGC !
  PGNE @ 0 ?DO I PGCROSS LOOP
  PGC @ 2 < IF EXIT THEN                \ nothing to fill on this row
  PGSORT
  PGC @ 1- 0 ?DO I PG@ I 1+ PG@ PGY @ HLINE 2 +LOOP ;
\ The bottom row is never filled: every edge excludes its bottom end, so
\ no edge crosses it, and the row above has already drawn to its lowest
\ corner.
: HPOLYF ( addr n -- )
  16 MIN PGN ! PGA !  PGEDGES
  PGMAX @ PGMIN @ ?DO I PGY ! PGROW LOOP ;

\ --- triangles -------------------------------------------------------------
VARIABLE TX1 VARIABLE TY1 VARIABLE TX2 VARIABLE TY2 VARIABLE TX3 VARIABLE TY3
: HTRI ( x1 y1 x2 y2 x3 y3 -- )
  TY3 ! TX3 ! TY2 ! TX2 ! TY1 ! TX1 !
  TX1 @ TY1 @ TX2 @ TY2 @ HLINE2
  TX2 @ TY2 @ TX3 @ TY3 @ HLINE2
  TX3 @ TY3 @ TX1 @ TY1 @ HLINE2 ;
\ A filled triangle is a three-cornered polygon.
CREATE TRIPTS 6 CELLS ALLOT
: HTRIF ( x1 y1 x2 y2 x3 y3 -- )
  TRIPTS 5 CELLS + !  TRIPTS 4 CELLS + !  TRIPTS 3 CELLS + !
  TRIPTS 2 CELLS + !  TRIPTS CELL+ !  TRIPTS !
  TRIPTS 3 HPOLYF ;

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
