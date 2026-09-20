\ VALUE.FTH -- values and deferred words, the way most Forths spell them.
\
\ A VALUE is a variable you do not have to fetch: name it and the number
\ is on the stack.  A DEFER is a word whose action is chosen later, which
\ is how a program lets a library call back into it, and how a word can be
\ replaced without recompiling everything that names it.
\
\ Type VALUE, TO, DEFER or IS and this loads itself.  The words:
\
\   n VALUE NAME       ( -- n )      a variable that yields its value
\   n TO NAME          ( n -- )      store into one -- inside a definition too
\   n +TO NAME         ( n -- )      add to one
\   DEFER NAME         ( -- )        a word whose action is chosen later
\   ' WORD IS NAME     ( xt -- )     choose it -- inside a definition too
\   ACTION-OF NAME     ( -- xt )     the action currently chosen
\
\ TO, +TO, IS and ACTION-OF are immediate: at the prompt they act at once,
\ and inside a definition they compile the address and the store, so that
\ : BUMP 1 +TO COUNT ; does what it says.  A DEFER nobody has set aborts
\ with a message rather than jumping into the weeds.

: VALUE ( n "name" -- ) CREATE , DOES> @ ;
: (TO) ( "name" -- addr ) ' >BODY ;
: TO ( n "name" -- )
  (TO) STATE @ IF POSTPONE LITERAL POSTPONE ! ELSE ! THEN ; IMMEDIATE
: +TO ( n "name" -- )
  (TO) STATE @ IF POSTPONE LITERAL POSTPONE +! ELSE +! THEN ; IMMEDIATE

: (UNSET) -1 ABORT" DEFER NOT SET" ;
: DEFER ( "name" -- ) CREATE ['] (UNSET) , DOES> @ EXECUTE ;
: IS ( xt "name" -- )
  (TO) STATE @ IF POSTPONE LITERAL POSTPONE ! ELSE ! THEN ; IMMEDIATE
: ACTION-OF ( "name" -- xt )
  (TO) STATE @ IF POSTPONE LITERAL POSTPONE @ ELSE @ THEN ; IMMEDIATE

." VALUE TO +TO DEFER IS ACTION-OF" CR
