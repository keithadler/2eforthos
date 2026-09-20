\ COMPARE.FTH -- comparing and searching strings, and moving memory the
\ other way.
\
\ STR.FTH has S= for "the same text?"; this answers "which comes first?"
\ and "where is it?", which is what sorting and parsing want.  A string is
\ an address and a length, as everywhere else.
\
\ Type COMPARE, SEARCH, /STRING or CMOVE> and this loads itself.  The words:
\
\   COMPARE  ( a1 l1 a2 l2 -- n )    -1, 0 or 1: is the first before,
\                                    the same as, or after the second
\   SEARCH   ( a1 l1 a2 l2 -- a3 l3 f )  find the second in the first:
\                                    the tail from the match and true, or
\                                    the first string back and false
\   /STRING  ( a l n -- a+n l-n )    drop the first n characters
\   CMOVE>   ( src dst n -- )        copy from the end, so a region can
\                                    be moved up over itself
\
\ COMPARE orders by character value, then by length: a shorter string
\ that matches the start of a longer one comes first, which is the order
\ a dictionary uses.

: (CMP) ( c1 c2 -- n ) 2DUP = IF 2DROP 0 ELSE < IF -1 ELSE 1 THEN THEN ;
: COMPARE ( a1 l1 a2 l2 -- n )
  ROT 2DUP MIN >R                       ( a1 a2 l2 l1 )
  R> 0 ?DO
    3 PICK I + C@  3 PICK I + C@  (CMP)
    ?DUP IF >R 2DROP 2DROP R> UNLOOP EXIT THEN
  LOOP
  SWAP (CMP) NIP NIP ;

VARIABLE SRA VARIABLE SRL VARIABLE SRPA VARIABLE SRPL
: SEARCH ( a1 l1 a2 l2 -- a3 l3 f )
  SRPL ! SRPA ! SRL ! SRA !
  SRPL @ 0= IF SRA @ SRL @ -1 EXIT THEN
  SRL @ SRPL @ < IF SRA @ SRL @ 0 EXIT THEN
  SRL @ SRPL @ - 1+ 0 ?DO
    SRA @ I + SRPL @ SRPA @ SRPL @ COMPARE 0= IF
      SRA @ I + SRL @ I - -1 UNLOOP EXIT THEN
  LOOP
  SRA @ SRL @ 0 ;

: /STRING ( a l n -- a+n l-n ) TUCK - >R + R> ;
: CMOVE> ( src dst n -- )
  DUP 0= IF DROP 2DROP EXIT THEN
  0 SWAP 1- DO OVER I + C@ OVER I + C! -1 +LOOP 2DROP ;

." COMPARE SEARCH /STRING CMOVE>" CR
