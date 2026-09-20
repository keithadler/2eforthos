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
\ integer arithmetic.  A turtle that walks off the screen draws along its
\ edge, and comes back when told to.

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
\ The position itself is never clipped -- a turtle can wander off and come
\ back -- but the line is: the kernel takes a negative coordinate as a
\ large one and clamps it to the far edge, so a turtle above the screen
\ would draw from the bottom of it.
: TCLIP ( x y -- x y ) 0 MAX 191 MIN SWAP 0 MAX 559 MIN SWAP ;
: TMOVE ( xf yf -- )
  TX TY 2SWAP TYF ! TXF !
  TPEN @ IF TCLIP TX TY TCLIP HLINE2 ELSE 2DROP THEN ;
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
: KOCH TURTLE PU 200 50 SETXY PD 90 SETH 3 0 DO 160 3 KSIDE 120 RT LOOP ;

\ A square spiral: a little further each step, and a degree more than a
\ right angle, so it turns as it grows.
: SPIRAL TURTLE 95 0 DO I 2* FD 91 RT LOOP ;
." TURTLE FD BK RT LT PU PD HOME SETXY SETH -- TYPE TREE, KOCH OR SPIRAL" CR
