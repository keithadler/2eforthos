\ DOUBLE.FTH -- the rest of the double-cell set.
\
\ The kernel has D+ D- DNEGATE DABS D. and the mixed-precision words; this
\ is what was missing for doing arithmetic in 32 bits without dropping to
\ pairs of 16-bit tricks: comparison, min and max, shifts, and the defining
\ words.  A double is two cells with the high one on top, as everywhere
\ else in the system.
\
\ Type DMAX, DMIN, D2* or 2VARIABLE and this loads itself.  The words:
\
\   d 2CONSTANT NAME   ( -- d )      2VARIABLE NAME  ( -- addr )
\   2ROT 2NIP 2TUCK    the stack words, two cells at a time
\   D0=  D0<  D=  D<   ( d -- f ) and ( d1 d2 -- f )
\   DU<                ( ud1 ud2 -- f )   unsigned
\   DMAX  DMIN         ( d1 d2 -- d )
\   D2*  D2/           ( d -- d )    shift left and right, sign kept
\   M+                 ( d n -- d )  add a single to a double
\   D>S                ( d -- n )    the low cell
\   UD.                ( ud -- )     print unsigned
\   D.R                ( d n -- )    print right-aligned in n columns
\
\ D< and DU< compare the high cells first and fall back to the low ones
\ only when those are equal -- subtracting and looking at the sign would
\ be shorter and wrong for values far apart, because the difference can
\ overflow.

: 2CONSTANT ( d "name" -- ) CREATE , , DOES> 2@ ;
: 2VARIABLE ( "name" -- ) CREATE 0 , 0 , ;
: 2ROT ( d1 d2 d3 -- d2 d3 d1 ) 5 ROLL 5 ROLL ;
: 2NIP ( d1 d2 -- d2 ) 2SWAP 2DROP ;
: 2TUCK ( d1 d2 -- d2 d1 d2 ) 2SWAP 2OVER ;

: D0= ( d -- f ) OR 0= ;
: D0< ( d -- f ) NIP 0< ;
: D= ( d1 d2 -- f ) D- D0= ;
: D< ( d1 d2 -- f ) ROT 2DUP = IF 2DROP U< ELSE > NIP NIP THEN ;
: DU< ( ud1 ud2 -- f ) ROT 2DUP = IF 2DROP U< ELSE U> NIP NIP THEN ;
: DMAX ( d1 d2 -- d ) 2OVER 2OVER D< IF 2SWAP THEN 2DROP ;
: DMIN ( d1 d2 -- d ) 2OVER 2OVER D< 0= IF 2SWAP THEN 2DROP ;

: D2* ( d -- d ) 2DUP D+ ;
: D2/ ( d -- d )
  DUP 1 AND >R 2/ SWAP 1 RSHIFT R> IF $8000 OR THEN SWAP ;
: M+ ( d n -- d ) S>D D+ ;
: D>S ( d -- n ) DROP ;

: UD. ( ud -- ) <# #S #> TYPE SPACE ;
: D.R ( d n -- ) >R TUCK DABS <# #S ROT SIGN #> R> OVER - SPACES TYPE ;

." 2CONSTANT 2VARIABLE 2ROT 2NIP 2TUCK D0= D0< D= D< DU< DMAX DMIN D2* D2/ M+ D>S UD. D.R" CR
