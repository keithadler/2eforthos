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
