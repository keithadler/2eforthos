#!/usr/bin/env python3
"""Run the console tests.

Each test types Forth at the prompt and then asserts against machine state --
the data stack, a variable's cell, a stretch of the graphics screen.  Checking
state rather than the screen is what makes these worth having: a screenshot
tells you something changed, the stack tells you what the system believes.

    python3 tools/contest.py            run everything
    python3 tools/contest.py arith      run named tests
    python3 tools/contest.py -j 4       four independent machines
    python3 tools/contest.py --list

Each shot-* case loads an example, runs it and
snapshots the screen, for the images in docs/.  They are excluded from a
full run.  To regenerate one:

    python3 tools/contest.py shot-stack
    # MAME appends the next numbered PNG in shots/apple2ee/
"""

import argparse
import binascii
from concurrent.futures import ThreadPoolExecutor
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
LBL  = ROOT / "build" / "forth.lbl"
ZP   = ROOT / "src" / "zp.inc"

def stroke(*points):
    """One button gesture, from a single click to a freehand stroke."""
    commands = [f"point {x} {y}" for x, y in points]
    commands.insert(1, "press")
    return "\n".join(commands + ["release"])


def keys(text):
    return "key " + " ".join(str(ord(ch)) for ch in text)


# Raster row 96 of the hi-res screen, which is where the line tests draw:
# $2000 + $400*(96 mod 8) + $80*((96/8) mod 8) + $28*(96/64)
ROW96 = 0x2228

# Scratch for the memory tests.  $0D00-$0FFF is the only RAM the system
# leaves alone: the sector buffers end at $0CFF and the catalog starts at
# $1000.  Anything above the kernel is dictionary and moves as the system
# grows -- which is how these tests broke the first time.

TESTS = {

"boot": """
    files 0
    depth 0
    type $1EAD C@ 0>
    stack -1
""",

"recall": """
    keypress CTRL-R
    key 13
    depth 0
    type 42
    keypress CTRL-R
    key 13
    stack 42 42
    keypress CTRL-R
    key 8 51 13
    stack 43 42 42
    key 57 57 27 55 13
    stack 7 43 42 42
    key 53
    keypress UP
    key 13
    stack 5 7 43 42 42
    key 13
    keypress UP
    key 13
    stack 5 5 7 43 42 42
    clear
    type ASKLN
    keypress UP
    key 65 13
    type NIP
    stack 1
    clear
    type 1{gap}22
    stack 22 1
    keypress UP
    wait 100
    key 57 13
    stack 22 1 22 1
""".format(gap=" " * 197),  # recall 200 characters, reject a 201st

"arith": """
    type 2 3 +
    stack 5
    type 7 *
    stack 35
    type 100 SWAP -
    stack 65
    type DUP DUP + SWAP -
    stack 65
""",

# Division is unsigned and comes as a pair, so both halves get checked.
"division": """
    type 17 5 /MOD
    stack 3 2
    type 2DROP 1000 7 /
    stack 142
    type DROP 1000 7 MOD
    stack 6
""",

"stack-words": """
    type 1 2 3
    stack 3 2 1
    type ROT
    stack 1 3 2
    type NIP
    stack 1 2
    type OVER
    stack 2 1 2
    type DEPTH
    stack 3 2 1 2
""",

"compare": """
    type 3 4 <
    stack -1
    type DROP 4 3 <
    stack 0
    type DROP 5 5 =
    stack -1
    type DROP -7 ABS
    stack 7
    type DROP 3 9 MIN 4 2 MAX
    stack 4 3
""",

# A definition made at the prompt has to survive and run.
"colon": """
    type : SQ DUP * ;
    type 12 SQ
    stack 144
    type : CUBE DUP SQ * ;
    type 5 CUBE
    stack 125 144
""",

"loops": """
    type : SUMN 0 SWAP 0 DO I + LOOP ;
    type 10 SUMN
    stack 45
    type : CNT 0 BEGIN 1+ DUP 7 < 0= UNTIL ;
    type CNT
    stack 7 45
""",

"variables": """
    type VARIABLE FOO 42 FOO !
    type FOO @
    stack 42
    type DROP 8 FOO +! FOO @
    stack 50
    check FOO 50
""",

# The catalog is read from the disk at boot, not compiled in.
"catalog": """
    files 0
    files 0
    clear
    type FREE
    wait 240
    depth 1
""",

# The graphics screen is a thing the language turns on, and comes back from.
"graphics": """
    type HGR
    mem 2228 0
    type HCLS
    mem 2228 0
    type 3 HCOLOR 0 559 96 HLINE
    nonzero 2228 40
    type TEXT
    type 6 7 *
    stack 42
    shot
""",

# Drawing the same shape twice in XOR mode has to leave the screen alone.
"xor": """
    type HGR HCLS
    mem 2228 0
    type 3 HCOLOR -1 HXOR
    type 100 200 96 HLINE
    nonzero 2228 40
    type 100 200 96 HLINE
    mem 2228 0
    type 0 HXOR TEXT
""",

"shapes": """
    type HGR HCLS 3 HCOLOR
    type 40 200 40 120 HFRAME
    nonzero 2228 40
    type HCLS 280 96 60 HCIRCLE
    nonzero 2228 40
    type HCLS 280 96 60 HDISC
    nonzero 2228 40
    type 280 66 HPOINT 280 126 HPOINT
    stack -1 -1
    type TEXT
""",

# A line that pops more than it pushes must be caught, not left to run wild.
"underflow": """
    type 1 2 3
    stack 3 2 1
    type DROP DROP DROP DROP DROP
    depth 0
    type 9 9 +
    stack 18
""",

# The console commands have to leave nothing on the stack behind them.
"commands": """
    type CAT
    wait 600
    depth 0
    shot
    type HELP
    wait 600
    depth 0
    shot
    type 99 LOCK
    wait 240
    depth 0
""",

# ud is two cells, low pushed first, so the high cell is the one on top.
"um-star": """
    type 10 20 UM*
    stack 0 200
    type 2DROP 65535 65535 UM*
    stack -2 1
    type 2DROP 1000 1000 UM*
    stack 15 16960
""",

"um-slash-mod": """
    type 200 0 20 UM/MOD
    stack 10 0
    type 2DROP 16960 15 1000 UM/MOD
    stack 1000 0
    type 2DROP 7 0 2 UM/MOD
    stack 3 1
""",

"shifts": """
    type 1 4 LSHIFT
    stack 16
    type DROP -1 1 RSHIFT
    stack 32767
    type DROP 1 16 LSHIFT
    stack 0
    type DROP -32768 15 RSHIFT
    stack 1
""",

"double-cells": """
    type 1 0 2 0 D+
    stack 0 3
    type 2DROP 1 0 DNEGATE
    stack -1 -1
    type 2DROP 65535 0 1 0 D+
    stack 1 0
""",

"pick-roll": """
    type 11 22 33 0 PICK
    stack 33 33 22 11
    type DROP 2 PICK
    stack 11 33 22 11
    type DROP 2 ROLL
    stack 11 33 22
""",

"fill-move": """
    type $0D00 16 65 FILL
    type $0D00 C@ $0D0F C@
    stack 65 65
    type 2DROP $0D00 $0D80 16 MOVE
    type $0D80 C@ $0D8F C@
    stack 65 65
    type 2DROP $0D00 $0D02 8 MOVE
    type $0D02 C@ $0D09 C@
    stack 65 65
""",

# CREATE ... DOES> is the thing a Forth is not a Forth without.
"does": """
    type : KONST CREATE , DOES> @ ;
    type 42 KONST ANSWER
    type ANSWER
    stack 42
    type DROP : TBL CREATE 0 DO I , LOOP DOES> SWAP 2 * + @ ;
    type 5 TBL SQUARES
    type 3 SQUARES
    stack 3
    type DROP 0 SQUARES
    stack 0
""",

"loops-plus": """
    type : T1 0 10 0 DO 1+ LOOP ;
    type T1
    stack 10
    type DROP : T2 0 10 0 DO 1+ 2 +LOOP ;
    type T2
    stack 5
    type DROP : T3 0 0 10 DO 1+ -1 +LOOP ;
    type T3
    stack 11
""",

"loops-question": """
    type : T4 0 5 0 ?DO 1+ LOOP ;
    type T4
    stack 5
    type DROP : T5 0 0 0 ?DO 1+ LOOP ;
    type T5
    stack 0
""",

"leave": """
    type : T6 0 100 0 DO 1+ DUP 7 = IF LEAVE THEN LOOP ;
    type T6
    stack 7
    type DROP : T7 0 10 0 DO 10 0 DO 1+ LOOP LOOP ;
    type T7
    stack 100
""",

"nested-j": """
    type : T8 0 3 0 DO 3 0 DO J + LOOP LOOP ;
    type T8
    stack 9
""",

"strings": """
    type : GS S" HELLO" ;
    type GS
    depth 2
    type DROP C@
    stack 72
    type DROP : GC C" HI" ;
    type GC COUNT NIP
    stack 2
    clear
    type 1 2 ( this is a comment ) 3
    stack 3 2 1
    clear
    type S" ABC" NIP
    stack 3
""",

"compile-time": """
    type : SIX [ 2 3 * ] LITERAL ;
    type SIX
    stack 6
    type DROP : GETXT ['] DUP ;
    type GETXT 5 SWAP EXECUTE
    stack 5 5
    type 2DROP : GA [CHAR] A ;
    type GA
    stack 65
    type DROP CHAR Z
    stack 90
""",

"recurse": """
    type : FACT DUP 1 > IF DUP 1- RECURSE * THEN ;
    type 5 FACT
    stack 120
    type DROP 7 FACT
    stack 5040
""",

"signed-division": """
    type -10 3 /MOD
    stack -4 2
    type 2DROP 10 -3 /MOD
    stack -4 -2
    type 2DROP -10 -3 /MOD
    stack 3 -1
    type 2DROP -7 2 /
    stack -4
    type DROP -7 2 MOD
    stack 1
""",

"scaling": """
    type 1000 1000 100 */
    stack 10000
    type DROP 32767 3 4 */
    stack 24575
    type DROP -1000 7 10 */
    stack -700
    type DROP 7 8 M*
    stack 0 56
""",

"base-input": """
    type HEX FF 10 -A #10 %1010 DECIMAL
    stack 10 10 -10 16 255
    clear
    type BINARY 1011 $FF $-A -%11 #-25 DECIMAL
    stack -25 -3 -10 255 11
    clear
    type 36 BASE ! Z 10 DECIMAL BASE @
    stack 10 36 35
    clear
    type HEX : MASK FF AND ; DECIMAL 1234 MASK
    stack 210
    clear
    type HEX FF 0 <# #S #> SWAP C@ DECIMAL
    stack 70 2
    clear
    type 123 1 .R -1 SPACES 42
    stack 42
""",

"find-words": """
    type HERE C" DUP" FIND SWAP ' DUP = ROT HERE =
    stack -1 -1 -1
    clear
    type C" IF" FIND SWAP ' IF =
    stack -1 1
    clear
    type C" MISSING" DUP FIND ROT ROT = SWAP
    stack 0 -1
    clear
    type C" " FIND NIP
    stack 0
    clear
    type : NAMED C" SWAP" FIND DROP EXECUTE ;
    type 11 22 NAMED
    stack 11 22
    clear
    type [DEFINED] DUP [UNDEFINED] QQQQ [DEFINED] QQQQ [UNDEFINED] IF
    stack 0 0 -1 -1
    clear
    type : FEATURE [DEFINED] TRUE LITERAL ;
    type FEATURE
    stack -1
""",

"compile-extra": """
    type : PAIR [ 17 29 ] 2LITERAL ;
    type PAIR
    stack 29 17
    clear
    type : SKIPIT 11 AHEAD 99 THEN 22 ;
    type SKIPIT
    stack 22 11
    clear
    type : TWICE [COMPILE] DUP ;
    type 8 TWICE
    stack 8 8
    clear
    type : TESTFLAG [UNDEFINED] MISSING LITERAL ;
    type TESTFLAG
    stack -1
""",

"buffers-extra": """
    type TRUE FALSE BL
    stack 32 0 -1
    clear
    type VARIABLE SWITCH SWITCH ON SWITCH @ SWITCH OFF SWITCH @
    stack 0 -1
    clear
    type 7 BUFFER: BUF HERE BUF - BUF 7 77 FILL BUF 6 + C@
    stack 77 7
    clear
    type SOURCE NIP
    stack 10
    clear
    type SOURCE DROP C@ SOURCE DROP C@
    stack 83 83
    clear
    type 42 0 <# #S S" USD" HOLDS #> SWAP DUP C@ SWAP 2 + C@
    stack 68 85 5
    clear
    type PICBUF 1- C@ 0 0 <# BUF 7 HOLDS BUF 7 HOLDS BUF 7 HOLDS
    type BUF 7 HOLDS BUF 7 HOLDS BUF 7 HOLDS #> NIP SWAP PICBUF 1- C@ =
    stack -1 36
    clear
    type BUF 4 ACCEPT
    type ABCDEFG
    wait 120
    stack 4
    type DROP BUF C@ BUF 3 + C@ BUF 4 + C@
    stack 77 68 65
""",

"pictured": """
    type 12345 0 <# #S #> NIP
    stack 5
    type DROP 255 0 <# #S #> DROP C@
    stack 50
    type DROP 16 BASE ! FF 0 <# #S #> NIP
    stack 2
    type DROP DECIMAL
    depth 0
""",

"case": """
    type : NAME CASE 1 OF 111 ENDOF 2 OF 222 ENDOF 999 SWAP ENDCASE ;
    type 1 NAME
    stack 111
    type DROP 2 NAME
    stack 222
    type DROP 7 NAME
    stack 999
""",

"return-stack": """
    type : RT 1 2 2>R 9 2R> ;
    type RT
    stack 2 1 9
    type : RA 5 6 2>R 2R@ 2R> ;
    type 2DROP DROP RA
    stack 6 5 6 5
""",

"forget": """
    type : ZZZ 1 ;
    type : YYY 2 ;
    type YYY ZZZ
    stack 1 2
    type 2DROP FORGET ZZZ
    type ZZZ
    depth 0
    type 3 4 +
    stack 7
""",

# SYSTEM.FTH is on the disk as text; loading it recompiles the whole system
# over itself, which is the strongest test of LOAD there is.
# TEST.FTH is on the disk as text: definitions, a variable, and a
# CREATE ... DOES> array, all of which have to survive being read off a
# floppy a sector at a time.
"load": """
    drive 2
    wait 600
    load TEST.FTH
    wait 600
    clear
    check LOADED -1
    type 7 TRIPLE
    stack 21
    clear
    type 100 SUMTO
    stack 5050
    clear
    type 5 SQ
    stack 25
    clear
    type 2 3 +
    stack 5
""",

"sector-guards": """
    type $0D00 256 90 FILL
    type 17 16 $0D00 DREAD 17 256 $0D00 DREAD 35 0 $0D00 DREAD
    stack 4 4 4
    mem 0D00 90
    clear
    type 34 16 $0D00 DWRITE 256 1 $0D00 DWRITE 17 0 $BF01 DREAD
    stack 4 4 4
    clear
    type 17 TCACHE 17 0 $BF00 DREAD $BF01 C@
    wait 600
    stack 17 0
    clear
    type 273 TCACHE 17 0 $0D00 DREAD
    wait 600
    stack 0
    mem 0D01 17
""",

"dictionary-edges": """
    type VARIABLE ORIG HERE ORIG !
    type HERE NEGATE ALLOT
    type HERE ORIG @ =
    stack -1
    clear
    type UNUSED 1+ ALLOT
    type HERE ORIG @ =
    stack -1
    clear
    type HERE $200 + 256 77 FILL UNUSED 1- ALLOT
    type 123 ,
    type UNUSED
    stack 1
    clear
    type VARIABLE NOFIT
    type UNUSED
    stack 1
    clear
    type 90 C, UNUSED $BFFF C@
    stack 90 0
    clear
    type 17 TCACHE ORIG @ $200 + C@
    wait 600
    stack 77
    clear
    type 12 C,
    type UNUSED $BFFF C@
    stack 90 0
    clear
    type -512 ALLOT 21 2 *
    stack 42
""",

"full-disk": """
    drive 2
    wait 900
    rebase
    type VARIABLE WAS NFREE @ WAS !
    type $2000 WAS @ 256 * SAVE
    type NOFIT
    wait 3000
    files 0
    type FREE WAS @ =
    stack -1
    clear
    type $2000 WAS @ 1- 256 * SAVE
    type FIT
    wait 3000
    files 1
    type FREE
    stack 0
    clear
    loadwith FIT DEL
    wait 1500
    files 0
    type FREE WAS @ =
    stack -1
""",

"binary-edges": """
    type $BF04 253 BSAVE
    type OVERRUN
    wait 600
    files 0
    type $2000 253 90 FILL $2000 253 BSAVE
    type EDGE
    wait 1500
    files 1
    type 55 $BFFF C! NFILE @ 1- $BF04 BLOAD $BFFF C@
    wait 900
    stack 55 0
    clear
    type NFILE @ 1- $BF03 BLOAD
    wait 900
    stack 253
    mem BF03 90
    mem BFFF 90
    clear
    type 42 $0EFD C! NFILE @ 1- $0E00 BLOAD
    wait 900
    stack 253
    mem 0EFC 90
    mem 0EFD 42
""",

"load-boundary": """
    type INIT
    wait 4800
    filesabs 0
    type VARIABLE BEFORE $4000 C@ BEFORE !
    type $2000 8192 32 FILL S" 789 " $2000 SWAP MOVE
    type $2000 8192 SAVE
    type BIG
    wait 4800
    filesabs 1
    type 0 LOAD
    wait 4800
    depth 0
    type $4000 C@ BEFORE @ = 2 3 +
    stack 5 -1
    clear
    type : BREAKS 63 0 DO 13 I 128 * $207F + C! LOOP ;
    type BREAKS $2000 8191 SAVE
    type JUSTFIT
    wait 4800
    filesabs 2
    type 1 LOAD
    wait 4800
    type $4000 C@ BEFORE @ =
    stack -1 789
""",

# With an 8-bit counter a wrapped line used to run the trailing 999.
"source-line": """
    type $2000 256 32 FILL S" 999" $2100 SWAP MOVE
    type $2000 259 SAVE
    type LONG
    wait 1500
    type NFILE @ 1- LOAD
    wait 1200
    depth 0
    type 6 7 *
    stack 42
""",

"multi-list": """
    type RAMDISK
    wait 4800
    type 3 DRIVE
    wait 2400
    type : COUNTSEC 0 BEGIN FONEXT WHILE 1+ REPEAT ;
    type $2000 31233 BSAVE
    type MULTI
    wait 9000
    filesabs 1
    type FREE
    stack 403
    clear
    type 0 FOPEN DROP COUNTSEC FCLOSE
    wait 6000
    stack 123
    clear
    type 0 DEL
    wait 3000
    filesabs 0
    type FREE
    stack 528
""",

"catalog-cycle": """
    type 17 15 SECBUF RD DROP 17 SECBUF 1+ C! 15 SECBUF 2 + C!
    type 17 15 SECBUF WR DROP DSETTLE CATLOAD
    wait 1800
    filesabs 0
    type CAT 6 7 *
    stack 42
""",

"cache-write": """
    type 2 DRVSEL 23 TCACHE
    wait 600
    type $0D00 256 165 FILL 23 9 $0D00 DWRITE
    wait 600
    stack 0
    clear
    type 0 DSEEK 23 9 $0E00 DREAD
    wait 600
    stack 0
    mem 0E00 165
    mem 0EFF 165
""",

"list-cycle": """
    type S" ONE" SAVE
    type LOOP
    wait 1500
    files 1
    type VARIABLE WAS FREE WAS !
    type NFILE @ 1- FOPEN DROP FOT @ TSBUF 1+ C! FOS @ TSBUF 2 + C!
    type FOT @ FOS @ TSBUF WR DROP FCLOSE
    wait 900
    type NFILE @ 1- DEL
    wait 1800
    files 1
    type FREE WAS @ = DERR @
    stack 0 -1
    clear
    type : WALK BEGIN FONEXT WHILE REPEAT ;
    type NFILE @ 1- FOPEN DROP WALK FOOK @
    wait 1800
    stack 0
""",

# A sector that is neither 0 nor 15, so the DOS-to-physical translation has
# to be right in both directions.  The tests run on a scratch copy of the
# image, so writing to it is safe.
"sector-io": """
    type $0D00 256 65 FILL
    clear
    type 34 7 $0D00 DWRITE
    wait 240
    stack 0
    clear
    type $0E00 256 0 FILL
    clear
    type 34 7 $0E00 DREAD
    wait 240
    stack 0
    mem 0E00 65
    mem 0EFF 65
""",

# A box drawn in white, then flooded from a point inside it: the inside
# fills and the outside must not.
"flood": """
    type HGR HCLS 3 HCOLOR
    type 100 300 40 120 HFRAME
    type 200 80 HFILL
    wait 2400
    type 200 80 HPOINT
    stack -1
    clear
    type 50 80 HPOINT
    stack 0
    clear
    type 101 41 HPOINT
    stack -1
    clear
    type TEXT
    depth 0
""",

# Eight pixels a byte, bit 0 leftmost: $FF is a solid row, $81 is its ends.
"blit": """
    type CREATE BM $FF C, $81 C, $81 C, $FF C,
    type HGR HCLS 3 HCOLOR
    type BM 8 4 100 50 BLIT
    wait 120
    type 100 50 HPOINT
    stack -1
    clear
    type 107 50 HPOINT
    stack -1
    clear
    type 101 51 HPOINT
    stack 0
    clear
    type 100 51 HPOINT
    stack -1
    clear
    type TEXT
    depth 0
""",

# Drawing a bitmap twice in XOR mode has to leave the screen as it was.
"blit-xor": """
    type CREATE BX $FF C, $FF C,
    type HGR HCLS 3 HCOLOR
    type BX 8 2 200 60 BLIT
    type 200 60 HPOINT
    stack -1
    clear
    type -1 HXOR BX 8 2 200 60 BLIT BX 8 2 200 60 BLIT 0 HXOR
    type 200 60 HPOINT
    stack -1
    clear
    type TEXT
    depth 0
""",

"sound-timing": """
    type CLICK
    depth 0
    type 90 40 TONE
    depth 0
    type 20 MS
    depth 0
    type VBL VBL
    depth 0
""",

# Write a file, then read it back through the catalog as source.
# Write a file from the console, then read it back through the catalog and
# run what it defined.  SAVE asks for the name, so the line after it is the
# answer rather than more Forth.
"save-load": """
    type S" : NEWWORD 4242 ;" SAVE
    type SAVED.FTH
    wait 900
    files 1
    clear
    load SAVED.FTH
    wait 900
    clear
    type NEWWORD
    stack 4242
""",

# A binary save keeps DOS's four-byte header, so BLOAD can put it back and
# say how long it was.
"bsave-bload": """
    type $0D00 16 90 FILL
    clear
    type $0D00 16 BSAVE
    type BLOB
    wait 900
    files 1
    clear
    type $0E00 16 0 FILL
    clear
    type NFILE @ 1- $0E00 BLOAD
    wait 600
    stack 16
    mem 0E00 90
    mem 0E0F 90
""",

# HCIRCLE takes the centre then the radius, and leaves the middle empty.
"circle": """
    type HGR HCLS 3 HCOLOR 280 96 60 HCIRCLE
    wait 120
    type 220 96 HPOINT
    stack -1
    clear
    type 340 96 HPOINT
    stack -1
    clear
    type 280 36 HPOINT
    stack -1
    clear
    type 280 96 HPOINT
    stack 0
    clear
    type TEXT
""",

# A tall box has to fill all the way to its corners, which is what the seed
# stack has to be big enough for.
"flood-big": """
    type HGR HCLS 3 HCOLOR 40 260 30 120 HFRAME
    type 150 76 HFILL
    wait 2400
    type 41 31 HPOINT
    stack -1
    clear
    type 259 119 HPOINT
    stack -1
    clear
    type 150 76 HPOINT
    stack -1
    clear
    type 20 76 HPOINT
    stack 0
    clear
    type TEXT
""",

# A quoted string has to say something at the prompt too, not only from
# inside a definition.
"dot-quote": """
    type : SAYS ." IN A DEFINITION" CR ;
    type SAYS
    depth 0
    type ." AT THE PROMPT"
    depth 0
    type HGR HCLS 3 HCOLOR 4 10 TAT T." ON THE GRAPHICS SCREEN"
    wait 120
    nonzero 2000 8000
    type TEXT
    depth 0
""",

# Each demo has to load inside the dictionary that is left and run without
# leaving anything on the stack.  They are listed here in catalog order.
"demo-gfx": """
    drive 2
    wait 600
    load GFX.FTH
    wait 1200
    clear
    type GFX
    wait 3600
    nonzero 2000 8000
    type TEXT
    depth 0
""",

"demo-moire": """
    drive 2
    wait 600
    load MOIRE.FTH
    wait 1200
    clear
    type BANDS
    wait 900
    nonzero 2000 8000
    type MOIRE
    wait 3600
    nonzero 2000 8000
    type TEXT
    depth 0
""",

"demo-bounce": """
    drive 2
    wait 600
    load BOUNCE.FTH
    wait 1200
    clear
    type 0 BX ! 0 BY ! 7 DX ! 3 DY ! STEP
    depth 0
    type BX @ BY @
    stack 3 7
    clear
    type TEXT
    depth 0
""",

"demo-primes": """
    drive 2
    wait 600
    load PRIMES.FTH
    wait 1200
    clear
    type 97 PRIME?
    stack -1
    clear
    type 91 PRIME?
    stack 0
    clear
    type 2 PRIME? 9 PRIME?
    stack 0 -1
    clear
    type PRIMES
    wait 1200
    depth 0
""",

"demo-lang": """
    drive 2
    wait 600
    load LANG.FTH
    wait 1200
    clear
    type FILLSQ 7 SQUARES @
    stack 49
    clear
    type DEMO
    wait 600
    depth 0
""",

"demo-sound": """
    drive 2
    wait 600
    load SOUND.FTH
    wait 1200
    clear
    type 120 NOTE
    depth 0
    type CHIRP
    wait 900
    depth 0
""",

# Both comment forms have to survive being read off the disk, including one
# that runs to the end of a line of code.
"comments": """
    drive 2
    wait 600
    load COMMENTS.FTH
    wait 1200
    clear
    type 7 SIXFOLD
    stack 42
    clear
    type 1 2 ( a bracket comment ) 3
    stack 3 2 1
    clear
    type 4 DOUBLE 4 TREBLE
    stack 12 8
""",

# How much dictionary a fresh boot leaves.  The whole point of streaming the
# source off the disk rather than carrying it in the image.
#
# This is a floor, not a target: it is here to catch a collapse -- something
# large accidentally compiled into the image rather than left on the disk --
# and not to hold the figure at whatever it happened to be on a good day.
# The system leaves 16458 bytes as this is written, and the threshold sits
# under that.  Raise it when the number rises; do not lower it without
# knowing what was spent.
"headroom": """
    type $C000 HERE - 15000 >
    stack -1
""",

# A precompiled overlay: define words, save the dictionary image, and read it
# back in a later session with the words simply there.  It has to land at the
# address it came from, and it has to refuse if it cannot.
"overlay": """
    type MARK
    type : ALPHA 111 ; : BETA ALPHA 2 * ; VARIABLE GAMMA 7 GAMMA !
    type BETA GAMMA @
    stack 7 222
    clear
    files 0
    clear
    type SAVEDICT
    type OVL.BIN
    wait 1800
    clear
    type FORGET ALPHA
    type BETA
    depth 0
""",

# Saved, thrown away, and read back at the address it came from -- the words
# are simply there, with nothing compiled.
"overlay-load": """
    type MARK
    type : ALPHA 111 ; : BETA ALPHA 2 * ; VARIABLE GAMMA 7 GAMMA !
    type SAVEDICT
    type OVL.BIN
    wait 900
    clear
    type UNMARK
    type BETA
    depth 0
    loadwith OVL.BIN LOADDICT
    wait 600
    clear
    type BETA
    stack 222
    clear
    type GAMMA @
    stack 7
""",

# The system's own dictionary is compiled into the language card and the
# pointer comes back to main, so the whole of main above the kernel is the
# user's.  LATEST is a system word, so it must be in the card; HERE must not.
"language-card": """
    type LATEST @ $D000 U<
    stack 0
    clear
    type HERE $C000 U<
    stack -1
    clear
    type $C000 HERE - 15000 >
    stack -1
""",

# The file count has to be right after a write, not one or four too many.
# CATLOAD used to ignore the error from DREAD, so a failed read counted the
# sector before it a second time.
"catalog-count": """
    files 0
    clear
    type CATLOAD
    wait 1800
    files 0
    clear
    type S" : X 1 ;" SAVE
    type COUNTED.FTH
    wait 1800
    files 1
    clear
    type CATLOAD
    wait 1800
    files 1
""",

# POINTER.FTH -- one test per word.  The game port is driven from the
# harness, so PTR-XY and the event queue can be exercised for real.
"ptr-sources": """
    drive 2
    wait 600
    load POINTER.FTH
    wait 2400
    clear
    point 200 100
    type JOY? 
    stack -1
    clear
    type JOY-XY
    depth 2
    clear
    type JOY-BTN0 JOY-BTN1
    stack 0 0
    clear
    type PTR-SRC@
    stack 2
    clear
    type 1 PTR-SRC! PTR-SRC@ 2 PTR-SRC!
    stack 1
""",

"ptr-position": """
    drive 2
    wait 600
    load POINTER.FTH
    wait 2400
    clear
    point 200 100
    type PTR-XY
    depth 2
    clear
    type PTR-XY DROP 200 - ABS 8 <
    stack -1
    clear
    type PTR-XY SWAP DROP 100 - ABS 6 <
    stack -1
    clear
    type 1 PTR-SRC! 300 150 PTR-POS! PTR-XY 2 PTR-SRC!
    stack 150 300
    clear
    type PTR-BTN
    stack 0
""",

"ptr-coords": """
    drive 2
    wait 600
    load POINTER.FTH
    wait 2400
    clear
    type 70 80 >CELL
    stack 10 10
    clear
    type 10 10 CELL>
    stack 80 70
    clear
    type 0 0 >CELL
    stack 0 0
    clear
    type 50 50 5 5 4 3 CLICK-IN?
    stack -1
    clear
    type 10 50 5 5 4 3 CLICK-IN?
    stack 0
    clear
    type 100 20 5 5 4 3 CLICK-IN?
    stack 0
""",

"ptr-events": """
    drive 2
    wait 600
    load POINTER.FTH
    wait 2400
    clear
    type EV-FLUSH EVENT?
    stack 0
    clear
    type 2 100 50 0 EV-PUT EVENT?
    stack -1
    clear
    type EV-GET DUP EV-TYPE SWAP DUP EV-XY ROT EV-KEY
    stack 0 50 100 2
    clear
    type EVENT?
    stack 0
    clear
    type 1 0 0 65 EV-PUT EV-GET EV-KEY
    stack 65
    clear
    type 3 1 2 0 EV-PUT EV-GET EV-PUSH EVENT?
    stack -1
""",

"ptr-hotspots": """
    drive 2
    wait 600
    load POINTER.FTH
    wait 2400
    clear
    type : HIT1 111 ; : HIT2 222 ;
    type HOT-CLEAR
    type 2 2 4 2 ' HIT1 HOT-ADD
    type 20 10 4 2 ' HIT2 HOT-ADD
    clear
    type 20 20 HOT-FIND NIP
    stack -1
    clear
    type 20 20 HOT-FIND DROP EXECUTE
    stack 111
    clear
    type 145 85 HOT-FIND DROP EXECUTE
    stack 222
    clear
    type 500 180 HOT-FIND
    stack 0 0
    clear
    type HOT-CLEAR 20 20 HOT-FIND
    stack 0 0
""",

# The button, and the events it generates, driven through the game port.
"ptr-button": """
    drive 2
    wait 600
    load POINTER.FTH
    wait 2400
    clear
    point 300 100
    type PTR-BTN
    stack 0
    clear
    press
    type JOY-BTN0
    stack -1
    clear
    type PTR-BTN
    stack -1
    clear
    release
    type PTR-BTN
    stack 0
""",

# EV-GEN turns a change in the pointer into a queued event.
"ptr-event-gen": """
    drive 2
    wait 600
    load POINTER.FTH
    wait 2400
    clear
    point 300 100
    type EV-FLUSH EVENT-POLL DROP EV-FLUSH
    press
    type EVENT-POLL DUP EV-TYPE SWAP DROP
    stack 2
    clear
    release
    type EVENT-POLL DUP EV-TYPE SWAP DROP
    stack 3
    clear
    type EV-FLUSH KBD-PTR
    stack 0
""",

# --- coverage: words that had neither a test nor an example ---------------
"cov-stack": """
    type 1 2 3 4 2SWAP
    stack 2 1 4 3
    clear
    type 1 2 3 4 2OVER
    stack 2 1 4 3 2 1
    clear
    type 1 2 3 -ROT
    stack 2 1 3
    clear
    type 5 3 U> 3 5 U> 4 0> -4 0>
    stack 0 -1 0 -1
    clear
    type 5 1 10 WITHIN 15 1 10 WITHIN 1 1 10 WITHIN
    stack -1 0 -1
""",

"cov-rstack": """
    type : RT1 >R 5 R> ;
    type 9 RT1
    stack 9 5
    clear
    type : RT2 >R R@ R> + ;
    type 6 RT2
    stack 12
""",

"cov-memory": """
    type $0E00 111 SWAP ! $0E02 222 SWAP !
    type $0E00 2@
    stack 111 222
    clear
    type 333 444 $0E00 2! $0E00 @ $0E02 @
    stack 333 444
    clear
    type $0E10 8 65 FILL $0E10 4 ERASE $0E10 C@ $0E14 C@
    stack 65 0
    clear
    type $0E20 4 BLANK $0E20 C@
    stack 32
    clear
    type $0E30 77 SWAP C! $0E30 C@
    stack 77
    clear
    type 2 CELLS 3 CELL+ 3 CHAR+ 5 ALIGN 6 ALIGNED
    stack 6 5 4 5 4
""",

"cov-numbers": """
    type 1000 2 U/MOD
    stack 500 0
    clear
    type 5 INVERT 8 2/
    stack 4 -6
    clear
    type -6 S>D DABS
    stack 0 6
    clear
    type 5 0 3 0 D-
    stack 0 2
    clear
    type 100 3 7 */MOD
    stack 42 6
    clear
    type 100 0 7 FM/MOD
    stack 14 2
""",

"cov-output": """
    type 42 U. 42 . 7 .R
    depth 0
    clear
    type $0E40 111 SWAP ! $0E40 ?
    depth 0
    clear
    type 5 SPACES SPACE
    depth 0
    clear
    type -1234 0 D.
    depth 0
    clear
    type 1234 6 U.R
    depth 0
    clear
    type S" ABC   " -TRAILING NIP
    stack 3
    clear
    type 255 0 <# #S #> TYPE
    depth 0
""",

"cov-compile": """
    type : CV1 5 ; IMMEDIATE
    type : CV2 CV1 ;
    type CV2
    stack 5
    clear
    type : CV3 0 BEGIN 1+ DUP 3 > IF EXIT THEN AGAIN ;
    type CV3
    stack 4
    clear
    type : CV4 ' DUP COMPILE, ; 
    depth 0
    clear
    type STATE @ DP @ HERE =
    stack -1 0
""",

# Lunar lander: the physics stepped by hand, with the knowns asserted --
# three steps of gravity, one step of burn, the ground under a spot, and
# the touchdown test both ways.  LANDER itself is interactive and is not
# run here; every piece it is made of is.
"orbit": """
    wait 300
    type ORBIT
    wait 4800
    type ORBIT
    await O-READY 1
    key 32
    await O-SAVED 1
    key 87
    await O-LANE 0
    key 80
    await O-READY 4
    key 32
    await O-PASS 2
    await O-SAVED 2
    key 83
    await O-LANE 1
    key 27
    wait 180
    depth 0
    type O-HULL @
    stack 3
    clear
    type O-RESET O-CONTACT O-CONTACT O-SAVED @ O-HULL @
    stack 2 1
    clear
    type 5 O-PASS ! O-CONTACT O-SECTOR O-DONE
    stack 0 2
    clear
    type 18 O-PASS ! 8 O-SAVED ! O-DONE O-WIN 9 O-SAVED ! O-WIN
    stack -1 0 -1
    clear
    type 0 O-HULL ! O-WIN O-RESET O-SECTOR O-HULL @ O-SAVED @
    stack 0 3 1 0
""",

"lander": """
    wait 300
    drive 2
    wait 600
    type 1 RND-SEED!
    load LANDER.FTH
    wait 3000
    clear
    type MAKE-MOON PAD# @ 2 > PAD# @ 33 < AND
    stack -1
    clear
    type 0 VY ! 0 THR ! 0 SIDE ! 900 FUEL ! PHYS PHYS PHYS VY @
    stack 6
    clear
    type 1 THR ! PHYS VY @
    stack 2
    clear
    type 100 64 * SX ! 180 64 * SY ! PY DOWN?
    stack -1 180
    clear
    type 20 64 * SY ! DOWN?
    stack 0
    clear
    type 520 64 * SX ! PX
    stack 520
    clear
    type 6 64 * SX ! -512 VX ! 14 64 * SY ! -256 VY ! PHYS PX PY VX @ VY @
    stack 0 0 14 6
    clear
    type 553 64 * SX ! 100 VX ! PHYS PX VX @
    stack 0 553
    clear
    type 1 THR ! 1 FUEL ! 0 VY ! PHYS VY @ FUEL @ FLAME @
    stack 0 1 2
    clear
    type 2 FUEL ! PHYS VY @ FUEL @ FLAME @
    stack -1 0 -2
    clear
    type 10 PAD# ! 165 64 * SX ! ONPAD? 166 64 * SX ! ONPAD? 187 64 * SX ! ONPAD?
    stack 0 -1 0
    clear
    type LANDER
    wait 240
    key 27
    wait 120
    type LQUIT @
    stack -1
""",

# Breakout: build the wall, knock a brick out of it, bounce off a side
# wall, and check the bat answers the paddle.  The paddle idles at 128,
# which is the middle of the travel, so the bat should sit mid-screen.
"breakout": """
    wait 300
    drive 2
    wait 600
    type 1 RND-SEED!
    load BREAKOUT.FTH
    wait 3000
    clear
    type HGR 3 HCOLOR -1 HXOR 0 SCORE ! WALL NLEFT @
    wait 2400
    stack 84
    clear
    type 1 0 BRICK C@  50 20 HPOINT
    stack -1 1
    clear
    type 100 X ! 20 Y ! HITS 0<>
    stack -1
    clear
    type HITS KILL NLEFT @ SCORE @
    stack 10 83
    clear
    type HITS
    stack 0
    clear
    type 1 X ! -3 DX ! 100 Y ! BOUNCE DX @
    stack 3
    clear
    type BAT-AT 240 > BAT-AT 260 < AND
    stack -1
    type TEXT
    clear
    type HGR 3 HCOLOR -1 HXOR BAT-START SERVE X @ BATX @ - BATX @ OLDBAT @ =
    stack -1 30
    clear
    type 100 BATX ! 164 X ! 184 Y ! 3 DX ! 2 DY ! BOUNCE DX @ DY @
    stack -2 3
    clear
    type 100 X ! 2 DY ! BOUNCE DX @ DY @
    stack -2 -3
    clear
    type 90 BAT-KEY 1 BATX ! BAT-NEXT 120 BAT-KEY 490 BATX ! BAT-NEXT
    stack 495 0
    clear
    type 32 BAT-KEY BAT-NEXT 80 BAT-KEY KBAT @ 0 HXOR TEXT
    stack 0 490
    clear
    type BREAKOUT
    wait 240
    key 90
    wait 45
    key 32
    wait 45
    key 27
    wait 180
    type BQUIT @ KBAT @ BDIR @ BATX @ 240 <
    stack -1 0 -1 -1
""",

# The hat: the altitude function at its calm centre and on a slope, and
# one full row through the middle, which must land a pixel dead centre.
# The whole HAT takes two minutes and is for looking at, not asserting.
"hat": """
    wait 300
    drive 2
    wait 600
    load HAT.FTH
    wait 2400
    clear
    type 0 0 ALT
    stack 30
    clear
    type 30 0 ALT DUP -31 > SWAP 31 < AND
    stack -1
    clear
    type HGR HCLS 3 HCOLOR HCLR 0 HATROW
    wait 2400
    type 280 80 HPOINT
    stack -1
    type TEXT
""",

# MORE pages a file; a short file ends without paging, which is the part
# a test can hold still.  MKEY and the Q exit need a hand on the keyboard.
"more": """
    wait 300
    loadwith MORE.FTH LOAD
    wait 1500
    clear
    loadwith KEYS MORE
    wait 1500
    depth 0
    type 999 MORE
    wait 600
    depth 0
""",

# MENU folds 2 DRIVE CAT n LOAD into a question.  Answering with a number
# past the catalog exercises the whole path without depending on which
# file is which number; MNUM is asserted directly both ways.
"menu": """
    wait 300
    loadwith MENU.FTH LOAD
    wait 1500
    clear
    type S" 123" MNUM
    stack -1 123
    clear
    type S" 12X" MNUM NIP
    stack 0
    clear
    type S" " DROP 0 MNUM NIP
    stack 0
    clear
    type MENU
    wait 900
    type 99
    wait 900
    depth 0
""",

# The RAM disk: LIB RAMDISK.FTH probes the RamWorks card MAME carries in
# the aux slot, and drive 3 becomes a 560-sector volume in banks 1-3 --
# auto-formatted on first use, instant, volatile.  The guard before the
# LIB proves the resident system refuses drive 3 until the library is in.
"ramdisk": """
    wait 300
    type 3 DRIVE
    wait 600
    depth 0
    type RAMDISK
    wait 4800
    clear
    type NBK @ 15 >
    stack -1
    clear
    type 3 DRIVE
    wait 2400
    filesabs 0
    type S" : RWORD 777 ;" SAVE
    type RAM.FTH
    wait 1500
    filesabs 1
    clear
    loadwith RAM.FTH LOAD
    wait 900
    type RWORD
    stack 777
    clear
    type FREE
    wait 600
    stack 526
    clear
    type 1 DRIVE
    wait 900
    type NFILE @ 0>
    stack -1
""",


# The string words, loaded by naming them.  A string here is an address
# and a length -- what S" leaves and TYPE takes.
"strings-lib": """
    type STR
    wait 6000
    clear
    type S" HELLO WORLD" 6 5 SUB S" WORLD" S=
    stack -1
    clear
    type S" HELLO" 3 LEFT NIP
    stack 3
    clear
    type S" HELLO" 2 RIGHT NIP
    stack 2
    clear
    type S" ABCDE" 67 SCAN
    stack 2
    clear
    type S" ABCDE" 90 SCAN
    stack -1
    clear
    type S" A,BC" 44 SPLIT 2DROP NIP
    stack 1
    clear
    type S" -42" S>N
    stack -1 -42
    clear
    type S" 4Q" S>N
    stack 0 0
    clear
    type 42 N>S S" 42" S=
    stack -1
    clear
    type S" hi" 2DUP UPPER S" HI" S=
    stack -1
    clear
    type S" HELLO" 0 SBUF SCOPY 2DROP 0 SBUF C@
    stack 72
    clear
    type S" AB" 0 SBUF SCOPY S" CD" 1 SBUF SCAT NIP
    stack 4
    clear
    type 1 SBUF 4 S" ABCD" S=
    stack -1
    clear
    type S"   PAD   " TRIM NIP
    stack 3
""",


"autoload": """
    wait 300
    type 2 DRIVE
    wait 900
    type 13 MORE
    wait 4800
    clear
    type 13 MORE
    wait 2400
    type Q
    wait 900
    depth 0
    type XYZZY 1 2 +
    wait 900
    depth 0
    clear
    type 1 DRIVE
    wait 900
    type MENU
    wait 4800
    clear
    type S" 12" MNUM
    stack -1 12
""",

# ForthPaint: the tools driven by hand -- pen segment, the two-click
# state machine, and a disc -- with the crosshair loop left out of it.
# Drive the actual UI through the game port and reopen the files on disk.
"studio-switch": """
    wait 300
    type 2 DRIVE DESK
    wait 3900
    key 80
    wait 5200
    key 81
    wait 180
    depth 0
    type DESK
    wait 780
    point 390 95
    press
    release
    wait 6800
    key 84 69 83 84
    wait 200
    key 27
    wait 240
    depth 0
    type WLINES @ WBUF C@ WBUF 2 + C@
    stack 69 4 1
""",

# Releasing a drag commits the block. A fast eraser stroke should clear
# the middle of its path, even when there was no sample at that point.
"studio-drag": f"""
    wait 300
    type 2 DRIVE DESK
    wait 3900
    {stroke((148, 96))}
    wait 6500
    {stroke((41, 102))}
    {stroke((170, 61), (337, 125))}
    point 467 130
    {stroke((35, 136))}
    {stroke((150, 90), (370, 90))}
    wait 300
    {stroke((245, 5))}
    wait 300
    depth 0
    type ANCH @ 260 94 HPOINT 260 89 HPOINT 260 105 HPOINT 390 110 HPOINT
    stack -1 0 -1 0 0
""",

"studio-paper": f"""
    wait 300
    type 2 DRIVE DESK
    wait 3900
    {stroke((390, 96))}
    wait 6500
    {keys('FIELD NOTES')}
    wait 180
    {stroke((240, 12))}
    wait 180
    {stroke((62, 78))}
    {keys('The lake at sunrise.')}
    wait 180
    {stroke((506, 12))}
    wait 300
    depth 0
    type WLINES @ WBUF C@ 1 WLINE C@ 3 WLINE C@ 4 WLINE C@
    stack 20 0 0 34 5
""",

"studio-paint": """
    wait 300
    type 2 DRIVE DESK
    wait 3900
    point 148 96
    press
    release
    wait 5200
    point 160 80
    press
    point 260 80
    release
    point 36 102
    press
    release
    point 310 90
    press
    release
    point 390 125
    press
    release
    point 120 5
    press
    release
    wait 300
    type MAINPIC
    wait 2250
    type AUXPIC
    wait 2250
    filesabs 5
    depth 0
    type TOOL @ 200 79 HPOINT 350 100 HPOINT 420 100 HPOINT
    stack -1 0 0 6
    clear
    type S" MAINPIC" FINDF S" AUXPIC" FINDF RESUME
    wait 4600
    key 81
    wait 300
    depth 0
    type 350 100 HPOINT 357 100 HPOINT 420 100 HPOINT
    stack -1 0 0
""",

"studio-write": """
    wait 300
    type 2 DRIVE DESK
    wait 5500
    point 390 96
    press
    release
    wait 7400
    key 65 67
    point 64 45
    press
    release
    key 66
    wait 180
    point 100 12
    press
    release
    point 170 12
    press
    release
    wait 480
    point 440 12
    press
    release
    wait 360
    type LETTER
    wait 2400
    filesabs 4
    depth 0
    type WLINES @ WBUF C@ WBUF 2 + C@ 1 WLINE 2 + C@
    stack 66 66 3 2
    clear
    type 0 WLINES ! S" LETTER" FINDF WLOAD
    wait 1200
    type WLINES @ 1 WLINE 3 + C@
    stack 67 2
    clear
    type 0 WROW# ! 1 WP ! WSPLIT WLINES @ WLEN@ WDEL WLINES @ WLEN@
    stack 3 2 2 3
    clear
    type WCUT WLINES @ WPASTE WLINES @ WLEN@
    stack 3 2 1
""",

"paint": """
    wait 300
    type PAINT
    wait 4200
    clear
    type HGR HCLS 3 INK ! 1 TOOL ! 100 CX ! 50 CY ! 90 PX2 ! 50 PY2 !
    wait 600
    type PRESS 95 50 HPOINT
    wait 600
    stack -1
    clear
    type 5 TOOL ! 0 ANCH ! 2CLICK?
    stack 0
    clear
    type 2CLICK? ANCH @
    stack 0 -1
    clear
    type 300 CX ! 100 CY ! 4 TOOL ! 0 ANCH ! PRESS 320 CX ! PRESS
    wait 900
    type 310 100 HPOINT 300 90 HPOINT 300 110 HPOINT
    wait 300
    stack -1 -1 -1
    type TEXT
""",

# ForthWrite: the wrap machinery -- a word straddling the margin is
# carried whole onto the next line, and the document flattens for SAVE.
"forthwrite": """
    wait 300
    type WRITE
    wait 4200
    clear
    type 0 WLINES ! WOPEN 72 WPUT 73 WPUT WCOL @
    stack 2
    clear
    type WFLUSH WLINES @ WCOL @
    stack 0 1
    clear
    type 0 WLINES ! WOPEN
    type : TFILL 0 DO 65 WPUT LOOP 32 WPUT ;
    type 55 TFILL 87 WPUT 88 WPUT 89 WPUT WCOL @
    stack 59
    clear
    type WWRAP WLINES @ WCOL @
    stack 3 1
    clear
    type WCUR 1+ C@ WCUR 2 + C@ WCUR 3 + C@
    stack 89 88 87
""",

# The checkbook: exact cents in doubles, a running balance, and the whole
# flow arriving by autoload from drive 2 -- LEDGER is typed, not loaded.
"ledger": """
    wait 300
    type LEDGER
    wait 4200
    type LEDGER
    wait 1200
    type 12 50 IN SALARY
    wait 900
    type 3 15 OUT COFFEE
    wait 900
    clear
    type BLO @ BHI @
    stack 0 935
    clear
    type 1250 00 IN PAYDAY BLO @ BHI @
    wait 900
    stack 1 -5137
    clear
    type LN @
    stack 3
    clear
    type 0 LENT 2@ D. 1 LENT 2@ D.
    wait 600
    depth 0
    clear
    type 1 100 IN BAD
    type 1 -1 OUT BAD
    type -1 99 IN BAD
    type LN @ BLO @ BHI @
    stack 1 -5137 3
""",

# HELP with a name reads the entry out of HELPTEXT on the system disk;
# plain HELP is the entry named HELP.  A word with no entry says so.
"help": """
    wait 300
    type HELP HGR
    wait 2400
    depth 0
    type HELP XYZZY
    wait 3600
    depth 0
    clear
    type S" HELPTEXT" FINDF 0 <
    stack 0
    clear
    type S" NOSUCH.XYZ" FINDF
    stack -1
    clear
    type PARSE-NAME FOO NIP
    stack 3
""",

# Life: the glider is the proof -- four generations move it one cell down
# and one right, or the rules are wrong.  The paging CAT is exercised by
# the MENU flows against the Programs catalog.
"life": """
    wait 300
    type LIFE
    wait 4800
    clear
    type GLIDER GEN GEN GEN GEN
    wait 4200
    type CUR @ WA =
    wait 600
    stack -1
    clear
    type 7 6 CUR @ CELL C@  8 8 CUR @ CELL C@  6 5 CUR @ CELL C@
    stack 0 1 1
    clear
    type 1 1 RULE 1 2 RULE 1 3 RULE 1 4 RULE 0 3 RULE 0 2 RULE
    stack 0 1 0 1 1 0
""",

# The DREAD comes with the head deliberately left BETWEEN tracks by DHALF,
# and recovering from that costs the driver a couple of seconds of address
# fields that match no track.  The wait is for that: sampling early catches
# the read mid-flight, with its track argument still on the stack.
"cov-disk": """
    type DRECAL
    depth 0
    clear
    type 22 DSEEK
    depth 0
    clear
    type 17 0 $0E80 DREAD
    wait 600
    stack 0
""",

"cov-banks": """
    type MAINBANK $0E90 123 SWAP ! $0E90 @
    stack 123
    clear
    type AUXBANK MAINBANK $0E90 @
    stack 123
""",

"cov-graphics2": """
    type HGR HCLS 3 HCOLOR
    type 107 40 160 HVLINE
    nonzero 2228 40
    type 0 0 TAT -1 TINV
    type 65 TEMIT 0 TINV
    type TEXT
    depth 0
""",

"cov-files": """
    files 0
    type S" : ZZ 5 ;" SAVE
    type COVTMP.FTH
    wait 1800
    files 1
    clear
    loadwith COVTMP.FTH CATENT
    type C@
    stack 0
    clear
    loadwith COVTMP.FTH LOCK
    wait 1800
    clear
    loadwith COVTMP.FTH CATENT
    type C@
    stack 128
    clear
    loadwith COVTMP.FTH LOCK
    wait 1800
    clear
    loadwith COVTMP.FTH CATENT
    type C@
    stack 0
    clear
    loadwith COVTMP.FTH DEL
    wait 2400
    files 0
""",

# The last of the uncovered words.  BYE is not run -- it halts the machine --
# but it is looked up, which proves it is there and spelled right.
"cov-rest": """
    type 1 2 3 ABORT
    depth 0
    clear
    type : AB1 ABORT" GONE" ;
    type 0 AB1
    depth 0
    clear
    type 99 ' AB1 DROP
    stack 99
    clear
    type ' BYE 0<>
    stack -1
    clear
    type PAGE
    depth 0
""",

"cov-rest2": """
    type CREATE CB1 7 , ' CB1 >BODY @
    stack 7
    clear
    type $0EA0 4 65 FILL $0EA0 $0EB0 4 CMOVE $0EB0 C@
    stack 65
    clear
    type REINDEX 3 4 +
    stack 7
    clear
    type NFREE @ 0 U>
    stack -1
    clear
    type CATBUF VTOCBUF TSBUF
    stack 2560 2304 4096
""",

# ASKLN reads a line; REN renames using one.  Both go through the same path
# SAVE does, so the answer is typed as the following line.
"cov-askln": """
    type S" : QQ 1 ;" SAVE
    type COVREN.FTH
    wait 1800
    clear
    loadwith COVREN.FTH REN
    type COVGONE.FTH
    wait 2400
    clear
    files 1
    clear
    loadwith COVGONE.FTH DEL
    wait 2400
    files 0
""",

"shot-moire": """
    drive 2
    wait 600
    load MOIRE.FTH
    wait 2400
    clear
    type MOIRE
    wait 4800
    shot
""",

"shot-float": """
    drive 2
    wait 600
    load FLOAT.FTH
    wait 2400
    clear
    type CONSTANTS
    wait 900
    type ROOTS
    wait 1200
    type TRIG
    wait 1800
    shot
""",

"shot-chart": """
    drive 2
    wait 600
    load CHART.FTH
    wait 2400
    clear
    type BARS
    wait 2400
    shot
""",

"shot-arc": """
    type LIB GFXLIB.FTH
    wait 2400
    clear
    type HGR HCLS 3 HCOLOR
    type 140 96 70 0 360 HARC
    wait 2400
    type 380 96 70 0 90 HPIE
    wait 1200
    type 380 96 50 100 200 HPIE
    wait 1200
    shot
""",

"shot-inspect": """
    type SEE
    wait 3000
    clear
    type : CUBE DUP DUP * * ;
    type : GREET 42 CUBE DROP ;
    type SEE CUBE
    wait 900
    type SEE GREET
    wait 900
    type PAD 24 DUMP
    wait 600
    shot
""",

# --- screenshots for the documentation ------------------------------------
# Not assertions: each loads an example, runs it, and snapshots what it put
# on the screen.  MAME appends numbered PNGs in shots/apple2ee/.
"shot-stack": """
    drive 2
    wait 600
    load STACK.FTH
    wait 2400
    clear
    type ALL
    wait 600
    shot
""",

"shot-conds": """
    drive 2
    wait 600
    load CONDS.FTH
    wait 2400
    clear
    type -5 SIGNOF 0 SIGNOF 7 SIGNOF
    type 95 GRADE 85 GRADE 65 GRADE
    type 1 NAMEOF 2 NAMEOF 3 NAMEOF 9 NAMEOF
    wait 600
    shot
""",

"shot-defining": """
    drive 2
    wait 600
    load DEFINING.FTH
    wait 2400
    clear
    type SHOWARR
    type SHOWCOL
    wait 600
    shot
""",

"shot-sound": """
    drive 2
    wait 600
    load SOUND.FTH
    wait 2400
    clear
    type CHIRP
    wait 900
    type SCALE
    wait 900
    shot
""",

"shot-diskio": """
    drive 2
    wait 600
    load DISKIO.FTH
    wait 2400
    clear
    type SHOWVTOC
    wait 1800
    shot
""",

"shot-paddle": """
    drive 2
    wait 600
    load PADDLE.FTH
    wait 2400
    clear
    point 300 120
    type SHOWPDL
    wait 900
    shot
""",

"shot-pointer": """
    drive 2
    wait 600
    load POINTER.FTH
    wait 2400
    clear
    type EV-FLUSH
    point 200 80
    press
    type EVENT-POLL DUP EV-TYPE . EV-XY SWAP . . CR
    release
    point 420 150
    press
    type EVENT-POLL DUP EV-TYPE . EV-XY SWAP . . CR
    release
    type 2 2 4 2 ' PTR-DEMO HOT-ADD  20 20 HOT-FIND NIP . CR
    wait 300
    shot
""",

# The primitives have to mean exactly what the colon definitions did.
"fast-words": """
    type 3 4 > 4 3 > 5 5 >
    stack 0 -1 0
    clear
    type 3 4 <> 5 5 <> 0 0<> 7 0<>
    stack -1 0 0 -1
    clear
    type 5 0> -5 0> 0 0>
    stack 0 0 -1
    clear
    type 9 3 U> 3 9 U>
    stack 0 -1
    clear
    type -7 ABS 7 ABS 0 ABS
    stack 0 7 7
    clear
    type 3 9 MIN 3 9 MAX -4 2 MIN -4 2 MAX
    stack 2 -4 9 3
    clear
    type 1 2 3 -ROT
    stack 2 1 3
    clear
    type 1 2 TUCK
    stack 2 1 2
    clear
    type 1 2 2DUP
    stack 2 1 2 1
    clear
    type 1 2 3 4 2DROP
    stack 2 1
""",

# A size budget, which this did not have until the kernel had grown by a
# third in a day and broken PICSAVE without anything noticing.
#
# Two thresholds matter.  15000 is the working floor: below it there is not
# enough room to load a demo and define anything.  8192 is what PICSAVE
# needs -- it stages one bank of the screen at a time now, where it used to
# stage both and need 16384.  That change is why the kernel has thousands of
# bytes of room to grow rather than thirteen, and why the decimal reader
# could be written in assembly at all; both numbers are asserted so neither
# can quietly go away.
"unused": """
    type UNUSED 15000 >
    stack -1
    clear
    type UNUSED 8192 < 0=
    stack -1
    clear
    type UNUSED $C000 HERE - =
    stack -1
    clear
    type UNUSED
    show-only
""",

"stack-pointers": """
    type SP@ SP@ -
    stack 2
    clear
    type RP@ $0100 U> RP@ $0200 U<
    stack -1 -1
    clear
    type 5 6 +
    stack 11
""",

# A word can try something and recover, instead of the line going down.
# Note: ' not ['] -- ['] is compile-only and pushes nothing at the prompt,
# which is what made this look broken the first time it was written.
"catch-throw": """
    type : BOOM 42 THROW ;
    type : SAFE 99 ;
    type ' SAFE CATCH
    stack 0 99
    clear
    type ' BOOM CATCH
    stack 42
    clear
    type : DEEP BOOM 1 2 3 ;
    type ' DEEP CATCH
    stack 42
    clear
    type 7 8 +
    stack 15
""",

# Writing into $C000 is not a crash, it is soft switches: it would bank the
# language card out from under the dictionary.  The guard has to catch it,
# say so, and leave the machine usable.
"dict-full": """
    type $BFF0 DP !
    depth 0
    clear
    type 1 , 1 , 1 , 1 , 1 , 1 , 1 , 1 ,
    depth 0
    clear
    type 3 4 +
    stack 7
""",

# The screen is 16K -- $2000-$3FFF in *both* banks -- so BSAVE of 8K saves
# half a picture.  PICSAVE stages both halves into one contiguous block,
# which needs 16K free.  For a while the kernel had grown past leaving that
# much and this test asserted the polite refusal; the uninitialized buffers
# then moved out of the image to the block above the catalog, and the room
# came back.  UNUSED PICLEN < is the assertion that keeps it: if this fails,
# the kernel has grown past 16K free again and PICSAVE is dead again.
"picture": """
    type HGR HCLS 3 HCOLOR 0 559 96 HLINE
    wait 300
    type MAINBANK $2228 C@ AUXBANK $2228 C@ MAINBANK
    stack 127 127
    clear
    type UNUSED PICLEN <
    stack 0
    clear
    type TEXT 6 7 *
    stack 42
""",

# The whole journey: format, draw, save the screen, wipe it, load it back.
# On the stock disk a picture does not fit -- 65 sectors against 23 free --
# so the test INITs first, which is also the only regular exercise INIT and
# the write-then-read settling get: sixteen writes and then a read of what
# was just written is exactly the sequence that used to come back with the
# catalog it had erased.
# Decimals: the kernel scans, a Forth word does the arithmetic.
"decimals": """
    type 3.14159 F>S
    stack 3
    clear
    type 2.5 2.5 F* F>S
    stack 6
    clear
    type -0.75 F>S
    stack -1
    clear
    type .5 2.0 F* F>S
    stack 1
    clear
    type 12.34.5
    depth 0
    clear
    type 1.5 2.5 F+ F>S
    stack 4
""",

# Arrays with bounds, INPUT, and an error that says which line.
"arrays": """
    wait 300
    type ARRAY
    wait 4800
    clear
    type 20 ARRAY SCORES 99 3 SCORES ! 3 SCORES @
    wait 600
    stack 99
    clear
    type 25 SCORES @
    wait 600
    depth 0
    clear
    type 4 5 2ARRAY GRID 7 2 3 GRID ! 2 3 GRID @
    wait 900
    stack 7
    clear
    type 4 0 GRID @
    wait 600
    depth 0
    clear
    type 0 5 GRID @
    wait 600
    depth 0
    clear
    type 10 CARRAY BY 65 2 BY C! 2 BY C@
    wait 600
    stack 65
""",

"input-words": """
    wait 300
    type INPUT
    wait 6000
    clear
    type S" N? " ASK#
    type 42
    wait 900
    stack -1 42
    clear
    type S" N? " ASK#
    type WHAT
    wait 900
    stack 0 0
    clear
    type S" Y? " ASKY?
    type YES
    wait 900
    stack -1
    clear
    type S" Y? " ASKY?
    type NO
    wait 900
    stack 0
""",

# The error message that names the line, proved on a file the editor
# wrote -- three lines, the third of them wrong.
"error-line": r"""
    wait 300
    type 2 DRIVE
    wait 900
    type EDIT
    wait 4800
    clear
    type NEW
    type +L
    type : EL1 1 ;
    type : EL2 2 ;
    type ZZZQQ
    type .
    wait 600
    type EWRITE
    type ELINE.FTH
    wait 3000
    clear
    loadwith ELINE.FTH LOAD
    wait 2400
    \ four, not three: the error printed IN LINE 3 and then the
    \ interpreter read on, so the variable is where it has reached
    type LINE# @
    wait 300
    stack 4
    clear
    type EL2
    stack 2
""",

# The menu bar: draw it, move it with the arrows, choose with Return.
# Ctrl-J and Ctrl-K are the down and up arrows -- same codes.
"menus": r"""
    wait 300
    type 2 DRIVE
    wait 900
    type MENUS
    wait 4800
    clear
    type S" HI" 0 20 CTYPE
    depth 0
    clear
    type 0 CATNAME NIP
    stack 9
    clear
    \ MMOVE is what the arrow keys call, and it is where the clamping
    \ lives -- the keyboard itself is checked by eye, since MAME's
    \ post_coded does not reach a //e arrow key.
    type ' CATNAME 'MI ! 5 MN ! 2 MTOP ! 0 MSEL ! 3 MMOVE MSEL @
    wait 600
    stack 3
    clear
    type 99 MMOVE MSEL @
    wait 600
    stack 4
    clear
    type -5 MMOVE MSEL @
    wait 600
    stack 0
    clear
    type 0 2 MENU-PICK
    wait 900
    stack -1
    clear
    \ scrolling: the window is twenty rows and the disk has more files
    \ than that, so the last of them can only be reached by the list
    \ moving under the bar.
    type ' CATNAME 'MI ! NFILE @ MN ! 2 MTOP ! 20 MVIS ! 0 MSEL ! 0 MFIRST !
    wait 600
    depth 0
    clear
    type 19 MMOVE MFIRST @
    wait 600
    stack 0
    clear
    type 20 MMOVE MFIRST @ MSEL @
    wait 900
    stack 20 1
    clear
    type NFILE @ 1- MMOVE MSEL @ NFILE @ 1- =
    wait 900
    stack -1
    clear
    type 0 MMOVE MFIRST @ MSEL @
    wait 900
    stack 0 0
""",

# The spreadsheet: addressing, sums both ways, and the grand total.
"calc": """
    wait 300
    type 2 DRIVE
    wait 900
    type CALC
    wait 6000
    clear
    type 5 3 CADR CDATA -
    stack 46
    clear
    type CCLR 100 0 0 CSET 250 0 1 CSET 30 1 0 CSET
    wait 600
    type 0 CSUMC 1 CSUMC 0 CSUMR
    wait 900
    stack 130 30 350
    clear
    type -5 2 2 CSET 2 CSUMC
    wait 600
    stack -5
    clear
    type CCLR 0 CSUMC 0 CSUMR
    wait 600
    stack 0 0
    clear
    type S" -42" E>N
    stack -1 -42
    clear
    type S" 4X" E>N
    stack 0 0
    clear
    type S" 32767" E>N S" -32768" E>N
    stack -1 -32768 -1 32767
    clear
    type S" 32768" E>N S" -32769" E>N S" 9999999999" E>N
    stack 0 0 0 0 0 0
    clear
    type 20000 0 0 CSET 20000 0 1 CSET 0 CSUMC-D
    stack 0 -25536
    clear
    type -30000 1 2 CSET -30000 2 2 CSET 2 CSUMR-D CTOTAL-D
    stack -1 -20000 -1 5536
    clear
    type : CFULL 72 0 DO -32768 CDATA I CELLS + ! LOOP ;
    type CFULL CTOTAL-D
    stack -36 0
""",

# The card file: record addressing, padded fields, and the delete that
# has to walk upward so the copy does not eat its own tail.
"cards": """
    wait 300
    type 2 DRIVE
    wait 900
    type CARDS
    wait 7200
    clear
    type CCLR NCARD 1 RNAME CBASE -
    wait 900
    stack 58 0
    clear
    type S" WOZ" 0 RNAME NLEN FPUT S" JOBS" 1 RNAME NLEN FPUT
    type S" RASKIN" 2 RNAME NLEN FPUT 3 NCARD!
    wait 900
    type 0 RNAME NLEN FLEN 2 RNAME NLEN FLEN
    wait 600
    stack 6 3
    clear
    type 0 SEL ! CDEL NCARD
    wait 1200
    stack 2
    clear
    type 0 RNAME NLEN FLEN 1 RNAME NLEN FLEN
    wait 600
    stack 6 4
    clear
    type S" 42" F>N
    stack -1 42
""",

"picture-roundtrip": """
    wait 300
    type INIT
    wait 1500
    filesabs 0
    type HGR HCLS 3 HCOLOR 100 40 HPLOT 200 96 50 HCIRCLE
    wait 600
    type PICSAVE
    type PICM
    wait 3000
    type PICA
    wait 3000
    filesabs 2
    type HCLS
    wait 600
    type 100 40 HPOINT 200 146 HPOINT
    wait 300
    stack 0 0
    clear
    type 0 1 PICLOAD
    wait 4200
    type 100 40 HPOINT 200 146 HPOINT
    wait 300
    stack -1 -1
    clear
    type TEXT
    depth 0
""",

# Portraits of the games, for docs/images and the README.
# Seed 9 puts the pad within reach of the initial drift. Use the game
# port to brake on the way down, without writing to the ship's state.
# Fly all three sectors with keyboard input, then retry to check the record.
"shot-orbit": """
    wait 300
    type ORBIT
    wait 4800
    type 1 RND-SEED!
    type ORBIT
    await O-READY 1
    shot
    key 32
    await O-PASS 1
    key 87
    await O-PASS 3
    key 83
    key 83
    await O-PASS 5
    key 87
    await O-PASS 7
    key 87
    await O-PASS 8
    key 83
    key 83
    await O-PASS 10
    key 87
    await O-PASS 11
    key 83
    await O-PASS 14
    key 87
    key 87
    await O-PASS 16
    await O-READY 3
    shot
    key 32
    await O-READY 1
    key 27
    wait 240
    depth 0
    type O-BEST @ O-HULL @ O-SAVED @
    stack 0 3 12
""",

"shot-lander": """
    drive 2
    wait 600
    type 9 RND-SEED!
    load LANDER.FTH
    wait 3000
    clear
    type LANDER
    await VY 154
    press
    wait 360
    shot
    release
    key 13
    wait 120
    type ONPAD? SOFT? AND DOWN? AND
    stack -1
""",

"shot-breakout": """
    drive 2
    wait 600
    type 1 RND-SEED!
    load BREAKOUT.FTH
    wait 3000
    clear
    type BREAKOUT
    await SCORE 20
    wait 40
    shot
    key 27
    wait 120
    type SCORE @ 19 >
    stack -1
""",

# The full hat, which is the point.  Two emulated minutes of ROM
# floating point; the PAUSE at the end holds the picture for the shot.
"shot-hat": """
    wait 300
    drive 2
    wait 600
    load HAT.FTH
    wait 2400
    clear
    type HAT
    wait 11400
    shot
    type Q
""",

"shot-paint": f"""
    wait 300
    type 2 DRIVE DESK
    wait 3900
    point 148 96
    shot
    press
    release
    wait 6600
    {stroke((34, 56))}
    point 120 31
    press
    point 501 159
    shot
    release
    point 463 46
    wait 120
    shot
    {stroke((34, 24))}
    {stroke((223, 113), (256, 132), (368, 132), (405, 113), (223, 113))}
    {stroke((308, 113), (308, 49), (241, 103), (308, 103))}
    {stroke((320, 59), (376, 103), (320, 103), (320, 59))}
    point 333 67
    wait 120
    shot
    {stroke((34, 88))}
    {stroke((293, 121))}
    wait 300
    {stroke((339, 92))}
    wait 300
    {stroke((34, 72))}
    {stroke((419, 64), (445, 64))}
    point 470 61
    wait 120
    shot
    {stroke((196, 187))}
    {stroke((34, 104))}
    {stroke((141, 136), (479, 139))}
    {stroke((188, 146), (396, 148))}
    point 411 148
    wait 120
    shot
    {stroke((34, 24))}
    {stroke((149, 187))}
    {stroke((161, 68), (176, 64), (189, 69), (201, 63), (214, 66))}
    {stroke((180, 82), (190, 79), (201, 82), (209, 78), (216, 80))}
    point 455 89
    wait 120
    shot
    {stroke((245, 5))}
    wait 300
    depth 0
    type ANCH @
    stack 0
""",

"shot-ledger": """
    wait 300
    type LEDGER
    wait 4200
    type LEDGER
    wait 1200
    type 1250 00 IN SALARY
    wait 900
    type 42 50 OUT GROCERIES
    wait 900
    type 18 99 OUT RECORDS
    wait 900
    type 600 00 IN CONSULTING
    wait 900
    type ENTRIES
    wait 1200
    shot
""",

# The tools and the language features that had no picture.  Each is a
# console session a person could have typed.
"shot-write": f"""
    wait 300
    type 2 DRIVE DESK
    wait 3900
    point 389 96
    shot
    press
    release
    wait 6600
    {keys('LOGBOOK   /   LAKE WIND')}
    wait 160
    point 233 12
    wait 120
    shot
    {stroke((233, 12))}
    point 146 67
    wait 120
    shot
    {stroke((59, 69))}
    {keys('A bright morning on the lake.')}
    wait 160
    point 73 70
    wait 120
    shot
    {stroke((57, 84))}
    {keys('One boat, two birds and just enough wind.')}
    wait 160
    {stroke((100, 12))}
    point 171 12
    wait 120
    shot
    {stroke((171, 12))}
    wait 360
    point 211 100
    wait 120
    shot
    {stroke((30, 12))}
    wait 360
    {stroke((58, 109))}
    {keys('BACK AT THE DOCK   /   08.45')}
    wait 160
    point 445 133
    wait 120
    shot
    {stroke((506, 12))}
    wait 300
    depth 0
    type WLIST
    screen
""",

"shot-edit": """
    wait 300
    type 2 DRIVE
    wait 900
    type EDIT
    wait 4800
    clear
    type PAGE NEW
    type +L
    type : SQUARE DUP * ;
    type : CUBE DUP SQUARE * ;
    type : SHOW 5 CUBE . ;
    type .
    wait 600
    type LIST
    wait 1200
    shot
""",

"shot-cards": """
    wait 300
    type 2 DRIVE
    wait 900
    type CARDS
    wait 7200
    clear
    type : KFILL CCLR S" WOZNIAK, STEVE" 0 RNAME NLEN FPUT S" 555-0100" 0 RPHONE PLEN FPUT S" BUILT THE THING" 0 RNOTE TLEN FPUT ;
    type KFILL
    type : KF2 S" JOBS, STEVE" 1 RNAME NLEN FPUT S" 555-0101" 1 RPHONE PLEN FPUT S" SOLD THE THING" 1 RNOTE TLEN FPUT ;
    type KF2
    type : KF3 S" RASKIN, JEF" 2 RNAME NLEN FPUT S" 555-0102" 2 RPHONE PLEN FPUT S" NAMED THE THING" 2 RNOTE TLEN FPUT 3 NCARD! ;
    type KF3
    wait 900
    type : KSHOW 1 SEL ! 0 FIRST ! CLIST BEGIN KEY? UNTIL ;
    type KSHOW
    wait 3600
    shot
""",

"shot-calc": """
    wait 300
    type 2 DRIVE
    wait 900
    type CALC
    wait 6000
    clear
    type : CFILL 1200 0 0 CSET 980 0 1 CSET 1450 0 2 CSET 640 1 0 CSET 720 1 1 CSET 515 1 2 CSET 300 2 0 CSET 260 2 1 CSET 410 2 2 CSET 20000 3 0 CSET 20000 3 1 CSET ;
    type CFILL
    wait 900
    type : CSHOW 2 CX ! 1 CY ! CDRAW BEGIN KEY? UNTIL ;
    type CSHOW
    wait 3600
    shot
""",

"shot-pick": """
    wait 300
    type 2 DRIVE
    wait 900
    type MENUS
    wait 4800
    clear
    type : MSET ['] CATNAME 'MI ! NFILE @ MN ! 2 MTOP ! 20 MVIS ! 0 MSEL ! 0 MFIRST ! ;
    type : MEND PAGE S" CHOOSE A PROGRAM   ARROWS  RETURN  ESC" 2 0 CTYPE MSET NFILE @ 1- MMOVE BEGIN KEY? UNTIL ;
    wait 900
    type MEND
    wait 3000
    shot
""",

"shot-menu": """
    wait 300
    type MENU
    wait 6000
    type MENU
    wait 4200
    shot
""",

"shot-help": """
    wait 300
    type HELP HXOR
    wait 4800
    type HELP SUB
    wait 2400
    shot
""",

"shot-strings": """
    wait 300
    type STR
    wait 6000
    clear
    type S" HELLO WORLD" 6 5 SUB TYPE
    type S" hello there" 2DUP UPPER TYPE
    type S" A,B,C" 44 SPLIT TYPE SPACE TYPE
    type S" 42" S>N . .
    type S" 4Q" S>N . .
    type S"    PADDED   " TRIM TYPE
    wait 1200
    shot
""",

"shot-drives": """
    wait 300
    type RAMDISK
    wait 6000
    type 3 DRIVE
    wait 6000
    type S" : FAST 99 ;" SAVE
    type Q.FTH
    wait 3000
    type CAT
    wait 2400
    shot
""",

"shot-life": """
    wait 300
    drive 2
    wait 600
    load LIFE.FTH
    wait 3000
    clear
    type 7 RND-SEED!
    type LIFE
    wait 14400
    shot
""",

"gfxlib": """
    type LIB GFXLIB.FTH
    wait 2400
    clear
    type HGR HCLS 3 HCOLOR
    type 280 96 60 40 HELLIPSE
    wait 1200
    nonzero 2228 40
    clear
    type HCLS 3 HCOLOR 100 40 HPLOT
    wait 300
    type 100 40 HPOINT
    stack -1
    clear
    type HERE 100 40 4 4 BLK-SAVE
    wait 300
    type HERE C@
    stack 1
    clear
    type HCLS HERE 200 40 4 4 BLK-REST
    wait 300
    type 200 40 HPOINT
    stack -1
    clear
    type TEXT
    depth 0
""",

# Floating point by calling Applesoft's, which is several kilobytes of
# debugged code sitting in the ROM.  The machine has to bank the ROM back in
# around every call, because the language card holds the dictionary.
"float": """
    type 144 S>F FSQRT F>S
    stack 12
    clear
    type FDEPTH
    stack 0
    clear
    type 3 S>F 4 S>F F+ F>S
    stack 7
    clear
    type 6 S>F 7 S>F F* F>S
    stack 42
    clear
    type 100 S>F 4 S>F F/ F>S
    stack 25
    clear
    type 10 S>F 3 S>F F- F>S
    stack 7
    clear
    type 2 S>F FSQRT 2 S>F FSQRT F* F>S
    stack 2
    clear
    type FDEPTH
    stack 0
""",

# The whole point of the exercise: transcendentals nobody had to write.
"float-transcendental": """
    type 0 S>F FCOS 1000 S>F F* F>S
    stack 999
    clear
    type 0 S>F FSIN F>S
    stack 0
    clear
    type 1 S>F FEXP 1000 S>F F* F>S
    stack 2718
    clear
    type 1 S>F FATN 4000 S>F F* F>S
    stack 3141
    clear
    type 20 S>F FLN 1000 S>F F* F>S
    stack 2995
    clear
    type FDEPTH
    stack 0
""",

# And that the interpreter is unharmed by all the banking and zero page
# saving that goes on underneath.
"float-safety": """
    type 1 2 3 144 S>F FSQRT F>S
    stack 12 3 2 1
    clear
    type : SQ DUP * ; 12 SQ
    stack 144
    clear
    type 7 S>F F.
    depth 0
    clear
    type 22 S>F 7 S>F F/ F.
    depth 0
    clear
    type -10 3 /MOD
    stack -4 2
""",

# The file commands read a sector, change a few bytes and write it back.  A
# read whose error is ignored writes the *previous* sector's contents back
# in its place.  These check the whole round trip survives, and that RD and
# WR report rather than corrupt.
"file-roundtrip": """
    type S" : RT 1 ;" SAVE
    type RTRIP.FTH
    wait 900
    files 1
    clear
    loadwith RTRIP.FTH LOCK
    wait 900
    clear
    loadwith RTRIP.FTH CATENT
    type C@
    stack 128
    clear
    loadwith RTRIP.FTH REN
    type RTRIP2.FTH
    wait 900
    files 1
    clear
    loadwith RTRIP2.FTH CATENT
    type C@
    stack 128
    clear
    loadwith RTRIP2.FTH DEL
    wait 900
    files 1
    clear
    loadwith RTRIP2.FTH LOCK
    wait 900
    clear
    loadwith RTRIP2.FTH DEL
    wait 900
    files 0
""",

# Reading a file a byte at a time, without swallowing it whole.  TEST.FTH
# starts with a backslash comment, stored high-bit set the way DOS does.
"file-read": """
    drive 2
    wait 600
    loadwith TEST.FTH FOPEN
    wait 1200
    stack -1
    clear
    type FGETC
    stack 220
    clear
    type FGETC FGETC
    stack 212 160
    clear
    type PAD 16 FREAD
    stack 16
    clear
    type PAD C@ PAD 1+ C@
    stack 211 197
    clear
    type FCLOSE FGETC
    stack -1
""",

# CALL runs a subroutine; ROMCALL switches the ROM back first, which is what
# anything at $D000-$FFFF needs now the card holds the dictionary.  $FC58 is
# the monitor's HOME.  $FBE4 is BELL, which returns harmlessly.
"call": """
    type $FBE4 ROMCALL
    depth 0
    clear
    type 3 4 + $FBE4 ROMCALL
    stack 7
    clear
    type $FC58 ROMCALL 5 6 *
    stack 30
""",

# A sixteen-bit xorshift: same value from the same seed, different values in
# sequence, and everything lands inside the range asked for.
"random": """
    type 1 RND-SEED! RND 0<>
    stack -1
    clear
    type 1 RND-SEED! RND 1 RND-SEED! RND =
    stack -1
    clear
    type 1 RND-SEED! RND RND =
    stack 0
    clear
    type 7 RND-SEED! 0 10 RND-RANGE 0 10 RND-RANGE 0 10 RND-RANGE
    depth 3
    clear
    type 7 RND-SEED! 0 10 RND-RANGE 11 U<
    stack -1
    clear
    type 5 5 RND-RANGE
    stack 5
""",

# A line at a time, which is what interchanging a text file with anything
# else needs.  TEST.FTH's first line is a backslash comment.
"file-lines": """
    drive 2
    wait 600
    loadwith TEST.FTH FOPEN
    wait 1200
    clear
    type PAD 80 DFGETS
    stack 0 62
    clear
    type PAD C@ PAD 1+ C@
    stack 32 92
    clear
    type PAD 80 DFGETS DROP 0>
    stack -1
    clear
    type FCLOSE
    depth 0
""",

# Lo-res is the text page seen differently: two blocks a byte, low nibble
# above the high one.  Row 0 is $0400, row 2 is $0480 -- the text screen's
# own scrambled order, not consecutive.
"lores": """
    type GR 0 GCLS
    wait 300
    mem 0400 0
    clear
    type 15 GCOLOR! 0 0 GPLOT
    wait 300
    mem 0400 15
    clear
    type 0 1 GPLOT
    wait 300
    mem 0400 255
    clear
    type 12 GCOLOR! 0 1 GPLOT
    wait 300
    mem 0400 207
    clear
    type 0 0 GSCRN 0 1 GSCRN
    stack 12 15
    clear
    type 0 GCLS 3 GCOLOR! 0 39 0 GHLIN
    wait 600
    mem 0400 3
    mem 0427 3
    type 0 0 GSCRN 39 0 GSCRN 20 0 GSCRN
    stack 3 3 3
    clear
    type 0 39 10 GVLIN
    wait 900
    type 10 0 GSCRN
    stack 3
    clear
    type 10 39 GSCRN
    stack 3
    clear
    type 5 GCOLOR! 20 10 8 GBAR
    wait 600
    type 20 10 GSCRN 20 17 GSCRN 20 18 GSCRN
    stack 0 5 5
    clear
    type DATA: 11 +VAL 22 +VAL 33 +VAL ;DATA DATA#
    stack 3
    clear
    type READ-VAL READ-VAL RESTORE-DATA READ-VAL
    stack 11 22 11
    clear
    type 45 45 GSCRN 39 48 GSCRN
    stack 0 0
    clear
    type TEXT
    depth 0
""",

# Applesoft's DATA and READ: values in the dictionary, walked in order.
"data-read": """
    type DATA: 10 +VAL 20 +VAL 30 +VAL ;DATA
    type DATA#
    stack 3
    clear
    type READ-VAL READ-VAL READ-VAL
    stack 30 20 10
    clear
    type READ-VAL
    stack 0
    clear
    type RESTORE-DATA READ-VAL
    stack 10
""",

"ipow": """
    type 2 10 IPOW
    stack 1024
    clear
    type 3 0 IPOW 7 1 IPOW -2 3 IPOW
    stack -8 7 1
""",

# FDUP FSWAP FOVER: without them a formula cannot reach its operands twice.
"float-stack": """
    type 7 S>F FDUP F* F>S
    stack 49
    clear
    type FDEPTH
    stack 0
    clear
    type 10 S>F 3 S>F FSWAP F- F>S
    stack -7
    clear
    type 2 S>F 5 S>F FOVER F* F>S FDROP FDROP
    stack 10
    clear
    type FDEPTH
    stack 0
""",

"shuffle-wait": """
    type CREATE SHT 1 C, 2 C, 3 C, 4 C, 5 C, 6 C, 7 C, 8 C,
    type : SUM8 0 8 0 ?DO SHT I + C@ + LOOP ;
    type SUM8
    stack 36
    clear
    type 9 RND-SEED! SHT 8 1 SHUFFLE
    wait 600
    type SUM8
    stack 36
    clear
    type SHT C@ 1 = SHT 1+ C@ 2 = AND
    stack 0
    clear
    type $0E00 170 SWAP C! $0E00 255 170 WAIT-BIT 5 6 *
    stack 30
""",

"finance": """
    drive 2
    wait 600
    load FINANCE.FTH
    wait 2400
    clear
    type 2 S>F 10 S>F F** F>S
    stack 1024
    clear
    type FDEPTH
    stack 0
    clear
    type 10000 500 30 PMT F>S
    stack 650
    clear
    type 10000 500 30 COMPOUND F>S
    stack 32767
    clear
    type 10000 500 30 COMPOUND F.
    depth 0
    clear
    type 1000 500 10 PV F>S
    stack 7721
    clear
    type 1000 500 10 FV F>S
    stack 12577
    clear
    type 9000 1000 5 SLN F>S
    stack 1600
    clear
    type FDEPTH
    stack 0
""",

# The debugging tax your friend named: an interactive interpreter is not the
# same as being able to stop and ask what a thing is.
"inspect": """
    type SEE
    wait 3000
    clear
    type $0E00 65 SWAP C! $0E01 66 SWAP C!
    type $0E00 8 DUMP
    depth 0
    clear
    type ' DUP >NAME NIP
    stack 3
    clear
    type ' DUP >NAME DROP C@
    stack 68
    clear
    type : SQ DUP * ;
    type SEE SQ
    wait 600
    depth 0
    clear
    type SEE DUP
    depth 0
    clear
    type SEE NOSUCHWORD
    depth 0
""",

# MARKER makes a word that forgets everything after it, itself included.
"marker": """
    type SEE
    wait 3000
    clear
    type MARKER -WORK
    type : W1 111 ; : W2 222 ;
    type W1 W2
    stack 222 111
    clear
    type -WORK
    wait 300
    type W1
    depth 0
    clear
    type 3 4 +
    stack 7
    clear
    type MARKER -AGAIN : W3 5 ; W3
    stack 5
""",

# An arc, now that FSIN and FCOS exist.  At zero degrees the point is due
# right of the centre; at ninety it is directly below, y growing downward.
"arc": """
    type LIB GFXLIB.FTH
    wait 2400
    clear
    type HGR HCLS 3 HCOLOR
    type 280 96 60 0 90 HARC
    wait 1800
    type 340 96 HPOINT
    stack -1
    clear
    type 280 156 HPOINT
    stack -1
    clear
    type 220 96 HPOINT
    stack 0
    clear
    type TEXT
    depth 0
""",

"eg-float": """
    drive 2
    wait 600
    load FLOAT.FTH
    wait 2400
    clear
    type PI 1000 S>F F* F>S
    stack 3141
    clear
    type E 1000 S>F F* F>S
    stack 2718
    clear
    type 90 S>F DEG>RAD FSIN 1000 S>F F* F>S
    stack 999
    clear
    type ROOTS
    wait 900
    depth 0
    clear
    type FDEPTH
    stack 0
""",

"eg-chart": """
    drive 2
    wait 600
    load CHART.FTH
    wait 2400
    clear
    type DATA#
    stack 7
    clear
    type BARS
    wait 1800
    type 3 39 GSCRN
    stack 15
    clear
    type TEXT 2 3 +
    stack 5
""",

# A line editor, so code can be written on the machine instead of on the
# host.  Type lines in, list them, edit one, write it out, load it back --
# which is the whole loop this system did not have.
"editor": """
    drive 2
    wait 600
    rebase
    load EDIT.FTH
    wait 3000
    clear
    type NEW ELINES @
    stack 0
    clear
    type +L
    type : ETEST 111 ;
    type : ETEST2 ETEST 2 * ;
    type .
    wait 300
    type ELINES @
    stack 2
    clear
    type 0 ELINE COUNT NIP
    stack 13
    clear
    type 1 SET
    type : ETEST2 ETEST 3 * ;
    wait 300
    type ELINES @
    stack 2
    clear
    type EWRITE
    wait 300
    type EDTMP.FTH
    wait 2400
    files 1
    clear
    loadwith EDTMP.FTH LOAD
    wait 2400
    clear
    type ETEST2
    stack 333
    clear
    type NEW ELINES @
    stack 0
    clear
    loadwith EDTMP.FTH EREAD
    wait 2400
    type ELINES @
    stack 2
    clear
    type 0 ELINE COUNT NIP
    stack 13
""",

"raw-sectors": """
    type 17 0 2048 DREAD
    stack 0
    type DROP 2049 C@
    stack 17
""",

# INIT is the one word that can make a disk unbootable, and it did: it
# marked a fixed eleven tracks used, the source grew to reach track 12, and
# a formatted disk would then hand tracks 11 and 12 to the next file written
# and put it straight over the source.
#
# The free count is what pins it.  Thirty-five tracks, less tracks 0 to
# SRCEND and the catalog at 17: with the source ending at track 12 that is
# fourteen tracks used and 21*16 = 336 sectors free.  Reserving only 0-10
# would leave 368, so this number knows the difference.
"init": """
    type SRCEND
    stack 12
    clear
    type INIT
    wait 1800
    type CATLOAD
    wait 900
    filesabs 0
    clear
    type FREE
    stack 336
    clear
    type 12 0 $0D00 RD
    stack -1
""",

# --- the libraries on the Programs disk that the autoload hook fetches ---
# Each of these types the trigger word on a line of its own first: the hook
# abandons the rest of the line while the file streams in and announces
# itself, so the word only exists from the next line on.

"value-to": """
    drive 2
    type VALUE
    wait 600
    type 5 VALUE FOO
    type FOO
    stack 5
    clear
    type 7 TO FOO FOO
    stack 7
    clear
    type : BUMP 1 +TO FOO ; BUMP BUMP FOO
    stack 9
    clear
    type : SET 3 TO FOO ; SET FOO
    stack 3
""",

"defer-is": """
    drive 2
    type DEFER
    wait 600
    type DEFER HELLO
    type : A 1 ; : B 2 ;
    type ' A IS HELLO HELLO
    stack 1
    clear
    type ' B IS HELLO HELLO
    stack 2
    clear
    type : C ACTION-OF HELLO EXECUTE ; C
    stack 2
    clear
    type : D ['] A IS HELLO ; D HELLO
    stack 1
""",

"double-words": """
    drive 2
    type DMAX
    wait 600
    type 1 0 2 0 DMAX
    stack 0 2
    clear
    type 1 0 2 0 DMIN
    stack 0 1
    clear
    type -1 -1 1 0 D<
    stack -1
    clear
    type 1 0 -1 -1 D<
    stack 0
    clear
    type -1 -1 1 0 DU<
    stack 0
    clear
    type 5 0 5 0 D=
    stack -1
    clear
    type 3 0 D2*
    stack 0 6
    clear
    type 6 0 D2/
    stack 0 3
    clear
    type 1 0 5 M+
    stack 0 6
    clear
    type 5 7 2CONSTANT FIVE7 FIVE7
    stack 7 5
    clear
    type 2VARIABLE TWO 5 7 TWO 2! TWO 2@
    stack 7 5
    clear
    type 1 2 3 4 5 6 2ROT
    stack 2 1 6 5 4 3
""",

"compare-search": """
    drive 2
    type COMPARE
    wait 600
    type S" ABC" $0D00 SWAP CMOVE S" ABD" $0D10 SWAP CMOVE S" AB" $0D20 SWAP CMOVE
    type $0D00 3 $0D00 3 COMPARE
    stack 0
    clear
    type $0D00 3 $0D10 3 COMPARE
    stack -1
    clear
    type $0D10 3 $0D00 3 COMPARE
    stack 1
    clear
    type $0D20 2 $0D00 3 COMPARE
    stack -1
    clear
    type S" HELLO WORLD" $0D30 SWAP CMOVE S" WORLD" $0D40 SWAP CMOVE S" MARS" $0D50 SWAP CMOVE
    type $0D30 11 $0D40 5 SEARCH
    stack -1 5 3382
    clear
    type $0D30 11 $0D50 4 SEARCH
    stack 0 11 3376
    clear
    type $0D30 11 2 /STRING
    stack 9 3378
    clear
    type $0D00 16 65 FILL 66 $0D00 C! $0D00 $0D01 8 CMOVE> $0D08 C@ $0D01 C@
    stack 66 65
""",

# --- the catalog track cache ---
# A cached sector reads back as the disk has it, the cache serves only the
# track it holds, and a write to that track drops it.
"catalog-cache": """
    type 17 TCACHE 17 0 2048 DREAD
    stack 0
    clear
    type 2049 C@
    stack 17
    clear
    type 17 15 2048 DREAD 2048 C@ 2049 C@ 2050 C@
    stack 14 17 0 0
    clear
    type TCDROP 17 0 2048 DREAD 2049 C@
    stack 17 0
""",


# --- the graphics libraries on the Programs disk ---
# Each loads by name, draws, and is checked by what landed in memory: a
# hi-res row that must be lit and one that must not, or the text page for
# the lo-res screen.  Row 96 of the hi-res screen starts at $2228; row 24
# at $2C00 and row 175 at $2FD0 -- $2000 + $400*(y mod 8) + $80*((y/8) mod 8)
# + $28*(y/64).
"shapes-lib": """
    drive 2
    type SHAPES
    wait 900
    type HGR HCLS 3 HCOLOR 100 20 200 20 150 120 HTRIF
    wait 120
    nonzero 2228 40
    type 400 150 480 20 540 150 24 HCURVE
    wait 120
    nonzero 23A8 80
    type STAR
    wait 600
    nonzero 3380 40
    nonzero 3ED0 40
    type TEXT 140 60 HPOINT 0 100 HPOINT
    stack 0 -1
""",

"turtle-lib": """
    drive 2
    type TURTLE
    wait 900
    type 90 SIN1024 0 COS1024 180 SIN1024 270 SIN1024
    stack -1024 0 1024 1024
    clear
    type TURTLE 50 FD TX TY
    stack 46 280
    clear
    type 90 RT 30 FD TX TY HEADING
    stack 90 46 310
    clear
    type 45 LT 45 LT 45 LT HEADING
    stack 315
    clear
    type TURTLE PU 280 96 SETXY PD 0 SETH 300 FD TX TY
    stack -204 280
    clear
    type TEXT 280 191 HPOINT 280 50 HPOINT
    stack -1 0
    clear
    type TREE
    wait 2400
    nonzero 3ED0 40
    type TEXT 280 150 HPOINT
    stack -1
""",

"gline-lib": """
    drive 2
    type GLINE
    wait 900
    type GR-FULL GCLS 15 GCOLOR! 0 0 39 47 GLINE 19 23 10 GCIRCLE
    wait 120
    nonzero 0400 40
    type 5 GCOLOR! 10 10 20 20 GBOX
    wait 120
    type KALEIDO
    wait 1200
    nonzero 0480 40
    type TEXT 50 0 GDOT 0 50 GDOT DEPTH
    stack 0
""",


"shot-star": """
    drive 2
    wait 600
    type SHAPES
    wait 900
    type STAR
    wait 1800
    nonzero 2350 80
    shot
""",
"shot-tree": """
    drive 2
    wait 600
    type TURTLE
    wait 900
    type TURTLE PU 280 96 SETXY PD 0 SETH 300 FD TX TY
    stack -204 280
    clear
    type TEXT 280 191 HPOINT 280 50 HPOINT
    stack -1 0
    clear
    type TREE
    wait 2400
    shot
""",
"shot-koch": """
    drive 2
    wait 600
    type TURTLE
    wait 900
    type KOCH
    wait 3000
    shot
""",
"shot-kaleido": """
    drive 2
    wait 600
    type GLINE
    wait 900
    type KALEIDO
    wait 1500
    shot
""",


"shapes-thick": """
    drive 2
    type SHAPES
    wait 900
    type HGR HCLS 3 HCOLOR 20 20 20 160 3 HTHICK 100 50 300 50 5 HTHICK
    wait 120
    type TEXT 21 100 HPOINT 19 100 HPOINT 200 52 HPOINT 200 48 HPOINT 200 45 HPOINT
    stack 0 -1 -1 -1 -1
    clear
    type HGR HCLS 3 HCOLOR 3 22 TAT T." X" TEXT
    wait 120
    nonzero 2F50 80
""",

}


# Destructive media exercise. Never run on a mounted user image. Each
# batch gets a private drive 2 copy and covers seven complete tracks.
# Read in reverse logical order after a seek, and compare every byte.
def sector_sweep(first):
    return f"""
    wait 300
    type 2 DRVSEL
    type VARIABLE ERRORS VARIABLE SEED VARIABLE CHECKED
    type : FAIL? IF 1 ERRORS +! THEN ;
    type : PATTERN SEED @ + DUP 3 RSHIFT XOR 255 AND ;
    type : PREP 256 0 DO I PATTERN $0D00 I + C! LOOP ;
    type : CHECKDATA 256 0 DO $0E00 I + C@ I PATTERN <> FAIL? LOOP 1 CHECKED +! ;
    type : START-T 16 * + SEED ! ;
    type : PUT-T 16 0 DO I OVER START-T PREP DUP I $0D00 DWRITE FAIL? LOOP DROP ;
    type : GET-T 16 0 DO 15 I - OVER START-T DUP 15 I - $0E00 DREAD FAIL? CHECKDATA LOOP DROP ;
    type : SWEEP {first+7} {first} DO I PUT-T LOOP {first+7} {first} DO {first*2+6} I - GET-T LOOP ;
    type SWEEP
    wait 18200
    depth 0
    type ERRORS @ CHECKED @
    stack 112 0
    """


for first_track in range(0, 35, 7):
    TESTS[f"sweep-{first_track:02d}"] = sector_sweep(first_track)


# Intercept the RAM disk vector before or after a real bank transfer.
# HIT proves that each targeted write actually happened. The sentinel
# must still load even when the failed operation shares its catalog sector.
FAULT_SETUP = """
    type RAMDISK
    wait 4800
    type 3 DRIVE
    wait 2400
    type VARIABLE CUT VARIABLE AFTER VARIABLE HIT
    type : FAULT HIT @ IF AWR EXIT THEN -1 CUT +! CUT @ IF AWR EXIT THEN
    type AFTER @ IF AWR DROP ELSE 2DROP DROP THEN -1 HIT ! 0 ;
    type S" 456" SAVE
    type KEEP
    wait 900
    filesabs 1
"""


def fault_cases(after, deleting):
    script = FAULT_SETUP + f"    type {int(after)} AFTER !\n"
    for cut in range(1, 4 if deleting else 6):
        if deleting:
            script += """
    type S" 123" SAVE
    type TEST
    wait 900
    filesabs 2
"""
        operation = '1 DEL' if deleting else 'S" 123" SAVE\n    type TEST'
        published = cut > (2 if deleting else 4) or (after and cut == (2 if deleting else 4))
        present = published != deleting
        script += f"""
    type {cut} CUT ! 0 HIT ! ' FAULT 'AWR !
    type {operation}
    wait 1000
    type ' AWR 'AWR ! NFREE @ HIT @
    stack -1 {524 if present else 526}
    filesabs {2 if present else 1}
    clear
    type CATLOAD FREE JSTATE
    wait 300
    stack 0 {524 if present else 526}
    clear
    type 0 LOAD
    wait 300
    stack 456
    clear
"""
        if present:
            script += """
    type 1 LOAD
    wait 300
    stack 123
    clear
    type 1 DEL
    wait 900
"""
        script += """
    filesabs 1
    type FREE
    stack 526
    clear
"""
    return script


for deleting in (False, True):
    for after in (False, True):
        action = "delete" if deleting else "write"
        suffix = "-late" if after else ""
        TESTS[f"{action}-faults{suffix}"] = fault_cases(after, deleting)


# A controller can acknowledge a write that never landed. Never publish
# against a missing allocation map, or trust a dropped cleanup write.
TESTS["dropped-faults"] = FAULT_SETUP + """
    type : LOST HIT @ IF AWR EXIT THEN -1 CUT +! CUT @ IF AWR EXIT THEN
    type 2DROP DROP -1 HIT ! -1 ;
    type 2 CUT ! ' LOST 'AWR ! S" 123" SAVE
    type LOSTLIST
    wait 1200
    check HIT -1
    filesabs 1
    check NFREE 526
    type 3 CUT ! 0 HIT ! S" 123" SAVE
    type LOSTMAP
    wait 1200
    check HIT -1
    filesabs 1
    check NFREE 526
    type 4 CUT ! 0 HIT ! S" 123" SAVE
    type LOSTCAT
    wait 1200
    check HIT -1
    filesabs 1
    check NFREE 526
    type 5 CUT ! 0 HIT ! S" 123" SAVE
    type RETRY
    wait 1200
    check HIT -1
    filesabs 2
    type FREE JSTATE
    stack 0 524
    clear
    type 1 CUT ! 0 HIT ! 1 DEL
    wait 1200
    check HIT -1
    filesabs 2
    check NFREE 524
    type 1 LOAD
    wait 300
    stack 123
    clear
    type 2 CUT ! 0 HIT ! 1 DEL
    wait 1200
    check HIT -1
    filesabs 2
    check NFREE 524
    type 3 CUT ! 0 HIT ! 1 DEL
    wait 1200
    check HIT -1
    filesabs 1
    type FREE JSTATE
    stack 0 526
    clear
    type 0 LOAD
    wait 300
    stack 456
"""


# Keep failing across retries, then lose reads as well. Until storage
# returns, a second save must not consume or overwrite the pending map.
TESTS["persistent-faults"] = FAULT_SETUP + """
    type : OFFLINE 2DROP DROP 0 ;
    type : STUCK HIT @ IF OFFLINE ELSE FAULT THEN ;
    type 4 CUT ! ' STUCK 'AWR ! S" 123" SAVE
    type LOST
    wait 1500
    check HIT -1
    check NFREE -1
    filesabs 0
    type 17 0 VTOCBUF ARD DROP JSTATE
    stack 15
    clear
    type S" 999" SAVE
    type BLOCKED
    wait 900
    check NFREE -1
    type ' OFFLINE 'ARD ! ' AWR 'AWR ! CATLOAD
    wait 600
    filesabs 0
    check NFREE -1
    type ' ARD 'ARD ! CATLOAD
    wait 900
    filesabs 1
    type FREE JSTATE
    stack 0 526
    clear
    type S" 123" SAVE
    type REUSED
    wait 1200
    filesabs 2
    type 0 LOAD
    wait 300
    stack 456
    clear
    type 1 LOAD
    wait 300
    stack 123
"""

# Cross the 122-sector list boundary. Stop before publication, then
# simulate a lost acknowledgment at the same point on the next try.
TESTS["multi-list-faults"] = FAULT_SETUP + """
    type 127 CUT ! ' FAULT 'AWR ! $2000 31233 BSAVE
    type BIG
    wait 9000
    check HIT -1
    filesabs 1
    type FREE JSTATE
    stack 0 526
    clear
    type 127 CUT ! -1 AFTER ! 0 HIT ! $2000 31233 BSAVE
    type BIG
    wait 9000
    check HIT -1
    filesabs 2
    type FREE JSTATE
    stack 0 401
    clear
    type : WALK 0 BEGIN FONEXT WHILE 1+ REPEAT ;
    type 1 FOPEN DROP WALK FCLOSE
    wait 6000
    stack 123
    clear
    type 2 CUT ! 0 HIT ! 1 DEL
    wait 3000
    check HIT -1
    filesabs 1
    type FREE JSTATE
    stack 0 526
    clear
    type 0 LOAD
    wait 300
    stack 456
"""


TESTS["catalog-limit"] = """
    type RAMDISK
    wait 4800
    type 3 DRIVE
    wait 2400
""" + "".join(f"""
    type S" 1" SAVE
    type F{i}
    wait 120
""" for i in range(61)) + """
    wait 900
    filesabs 60
    type FREE S" F60" FINDF
    stack -1 408
    clear
    type 31 DEL
    wait 600
    filesabs 59
    type S" 987" SAVE
    type REUSED
    wait 900
    filesabs 60
    type FREE S" REUSED" FINDF LOAD
    wait 600
    stack 987 408
"""


# The checker is an on-demand tool. All modifications here are confined
# to the emulator's RAM disk, including the deliberately invalid metadata.
DC_RAM = """
    type RAMDISK
    wait 4800
    type 3 DRIVE
    wait 2400
    type DISKCHECK
    wait 4800
    check DC-ERROR 0
    check DC-LOST 0
    type : GETMAP 17 0 VTOCBUF RD DROP ;
    type : LEAK GETMAP 1 0 STAKE 34 15 STAKE VWRITE DROP ;
"""

TESTS["diskcheck-full"] = DC_RAM + """
    type GETMAP VTOCBUF 56 + 140 0 FILL VWRITE DROP
    type DISKCHECK
    wait 1000
    check DC-LOST 528
    type FREE
    stack 0
    clear
    type REPAIR
    wait 1800
    check DC-ERROR 0
    check DC-LOST 0
    check NFREE 528
    type S" 456" SAVE
    type REUSED
    wait 900
    type 0 LOAD
    wait 600
    stack 456
    clear
    type DISKCHECK
    wait 900
    check DC-LOST 0
    check DC-FILES 1
    check NFREE 526
    depth 0
"""

TESTS["diskcheck-changed"] = DC_RAM + """
    type LEAK DISKCHECK
    wait 900
    check DC-LOST 2
    type GETMAP 11 9 STAKE VWRITE DROP REPAIR
    wait 900
    check DC-ERROR 7
    type FREE
    stack 525
    clear
    type DISKCHECK
    wait 900
    check DC-LOST 3
    type 1 DRIVE REPAIR
    wait 1200
    check DC-DRIVE 3
    type 3 DRIVE REPAIR
    wait 2400
    check NFREE 528
    check DC-LOST 0
    depth 0
"""

TESTS["diskcheck-io"] = DC_RAM + """
    type S" 987" SAVE
    type KEEP
    wait 900
    type LEAK
    type : NOREAD 2 PICK 17 = IF ARD ELSE 2DROP DROP 0 THEN ;
    type : NOWRITE 2DROP DROP 0 ;
    type : LATE AWR DROP 0 ;
    type ' NOREAD 'ARD ! DISKCHECK
    wait 900
    check DC-ERROR 1
    check DC-DRIVE 0
    type ' ARD 'ARD ! REPAIR FREE
    stack 524
    clear
    type DISKCHECK
    wait 900
    check DC-LOST 2
    type ' NOWRITE 'AWR ! REPAIR
    wait 1500
    check DC-ERROR 8
    type FREE
    stack 524
    clear
    type DISKCHECK
    wait 900
    type ' LATE 'AWR ! REPAIR
    wait 1500
    check DC-ERROR 8
    type ' AWR 'AWR ! CATLOAD DISKCHECK
    wait 1200
    check DC-LOST 0
    check DC-ERROR 0
    check NFREE 526
    type 0 LOAD
    wait 300
    stack 987
"""

TESTS["diskcheck-corrupt"] = DC_RAM + """
    type S" 123" SAVE
    type LIVE
    wait 900
    type LEAK
    type 0 FOPEN DROP FCLOSE
    type FOT @ TSBUF 12 + C! FOS @ TSBUF 13 + C!
    type FOT @ FOS @ TSBUF WR DROP DISKCHECK
    wait 900
    check DC-ERROR 5
    check DC-DRIVE 0
    type REPAIR FREE
    stack 524
    clear
    type 17 15 SECBUF RD DROP 15 SECBUF 2 + C! 17 15 SECBUF WR DROP
    type DISKCHECK
    wait 900
    check DC-ERROR 2
    check DC-DRIVE 0
    type GETMAP 1 VTOCBUF 196 + C! VWRITE DROP DISKCHECK
    wait 900
    check DC-ERROR 3
    check DC-DRIVE 0
    depth 0
"""


# A real floppy save, followed by fresh MAME processes with the two
# possible catalog states at power loss. Build the record independently
# from the pre/post disk images so boot cannot rely on surviving RAM.
COLD_CASES = ("save-before", "save-after", "delete-before", "delete-after",
              "bad-map", "bad-catalog")
for stage in COLD_CASES:
    TESTS["reboot-" + stage] = """
    type S" 321" SAVE
    type RESUME
    wait 1800
    files 1
"""


def reboot_check(stage, work, shots, original):
    disk = work / "forth.dsk"
    saved = disk.read_bytes()
    vt = 17 * 4096
    before_map = original[vt:vt + 256]
    allocated = saved[vt:vt + 256]
    base_count = sum(original[vt + s*256 + i] not in (0, 255)
                     for s in range(1, 16) for i in range(11, 256, 35))
    changed = [s for s in range(1, 16) if
               original[vt+s*256:vt+(s+1)*256] != saved[vt+s*256:vt+(s+1)*256]]
    if len(changed) != 1 or allocated == before_map:
        print("  FAIL expected one changed catalog sector and a new bitmap")
        return 0, 1
    sector = changed[0]
    start = vt + sector * 256
    live = saved[start:start + 256]
    empty = bytearray(original[start:start + 256])
    deleting = stage.startswith("delete")
    if deleting:
        slot = next(i for i in range(11, 256, 35) if live[i] != empty[i])
        empty[:] = live
        empty[slot + 32], empty[slot] = live[slot], 255
    old, new = (live, empty) if deleting else (empty, live)
    present = deleting != stage.endswith("after")
    expected = bytearray(saved)
    expected[start:start + 256] = live if present else empty
    expected[vt:vt + 256] = allocated if present else before_map

    def crc(data):
        return binascii.crc_hqx(data, 0xffff).to_bytes(2, "little")

    pending = bytearray(allocated)
    for i in range(56, 196, 4):
        pending[i+2:i+4] = before_map[i:i+2]
    pending[196:206] = b"2EJ1" + bytes([sector, 255 if deleting else 0]) + crc(old) + crc(new)
    pending[206:208] = crc(pending[:206] + pending[208:])
    interrupted = expected.copy()
    interrupted[vt:vt + 256] = pending
    if stage.startswith("bad-"):
        interrupted[vt + 56 if stage == "bad-map" else start + 10] ^= 1
        expected = interrupted
        check = """
        filesabs 0
        check NFREE -1
        type S" 123" SAVE
        type BLOCKED
        wait 1200
        filesabs 0
        """
    else:
        free = sum(b.bit_count() for b in expected[vt+56:vt+196])
        check = f"""
        filesabs {base_count + int(present)}
        check NFREE {free}
        type FREE JSTATE
        stack 0 {free}
        clear
        type S" RESUME" FINDF
        stack {base_count if present else -1}
        """
        if present:
            check += "    type LOAD\n    wait 900\n    stack 321\n"
    disk.write_bytes(interrupted)
    total = 0
    for boot in (1, 2):
        passed, failed = run_machine(f"{stage} boot {boot}", check, work, shots)
        total += passed
        if disk.read_bytes() != expected:
            print(f"  FAIL {stage} unexpected disk contents after boot {boot}")
            failed += 1
        else:
            print(f"  PASS {stage} entire disk after boot {boot}")
            total += 1
        if failed:
            return total, failed
    return total, 0


def run(name, script, keep_shots=False):
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        work = pathlib.Path(tmp)
        for disk in ("forth.dsk", "programs.dsk"):
            studio = name.startswith("studio-") or name in ("shot-paint", "shot-write")
            source = "studio.dsk" if disk == "programs.dsk" and studio else disk
            shutil.copyfile(ROOT / "build" / source, work / disk)
        cfg = ROOT / "cfg" / "apple2ee.cfg"
        if cfg.exists():
            (work / "cfg").mkdir()
            shutil.copyfile(cfg, work / "cfg" / cfg.name)
        shots = work / "shots"
        if keep_shots or name.startswith("shot-"):
            shots = ROOT / "shots"
        passed, failed = run_machine(name, script, work, shots)
        if name.startswith("reboot-") and not failed:
            p, f = reboot_check(name[7:], work, shots, (ROOT / "build/forth.dsk").read_bytes())
            return passed + p, failed + f
        if name.startswith("sweep-") and not failed:
            # Check the flushed DOS-order image independently. Matching
            # mistakes in DWRITE and DREAD could pass an in-guest round trip.
            first = int(name.split("-")[1]) * 16
            expected = bytearray((ROOT / "build/programs.dsk").read_bytes())
            for sector in range(first, first + 7 * 16):
                start = sector * 256
                expected[start:start + 256] = bytes(
                    (n ^ (n >> 3)) & 255 for n in range(sector, sector + 256)
                )
            actual = (work / "programs.dsk").read_bytes()
            if actual != expected:
                offset = next((i for i, (a, b) in enumerate(zip(actual, expected))
                               if a != b), min(len(actual), len(expected)))
                track, sector = divmod(offset // 256, 16)
                print(f"  FAIL {name} disk image at track {track}, sector {sector}, byte {offset % 256}")
                failed += 1
            else:
                print(f"  PASS {name} DOS-order image and untouched tracks")
                passed += 1
        return passed, failed


def run_machine(name, script, work, shots):
    syms = {}
    for line in LBL.read_text().splitlines():
        m = re.match(r"al\s+([0-9A-Fa-f]+)\s+\.?(\w+)$", line.strip())
        if m:
            syms[m.group(2)] = int(m.group(1), 16)
    if "LATESTV" not in syms:
        sys.exit("LATESTV not in build/forth.lbl -- build first")
    # The stack pointer and its bounds are assembly-time equates, so they are
    # in the source rather than the label file.
    for line in ZP.read_text().splitlines():
        m = re.match(r"(\w+)\s*=\s*\$([0-9A-Fa-f]+)", line.strip())
        if m:
            syms.setdefault(m.group(1), int(m.group(2), 16))
    wanted = ("XSAV", "DSTACK_TOP", "DSTACK_BOT", "ReadLine")
    missing = [n for n in wanted if n not in syms]
    if missing:
        sys.exit(f"cannot find {', '.join(missing)}")
    symarg = ",".join(f"{n}={syms[n]}" for n in wanted)

    # -video none is not enough on macOS: SDL still opens a window, which
    # takes over a Space and blacks the screen.  A dummy SDL driver is what
    # actually keeps it off the display.
    env = dict(os.environ, TEST=script, LATESTV=str(syms["LATESTV"]),
               SYMS=symarg, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    cmd = [
        "mame", "apple2ee", "-rompath", str(ROOT / "roms"), "-sl4", "",
        "-aux", "rw3",
        "-gameio", "joy", "-cfg_directory", str(work / "cfg"),
        "-flop1", str(work / "forth.dsk"), "-flop2", str(work / "programs.dsk"), "-skip_gameinfo",
        # No window and no sound: the tests read memory, not the screen, and
        # a window stealing focus every forty seconds makes the machine
        # unusable while a suite runs.
        "-video", "none", "-sound", "none",
        # SNAPSIZE=1680x1152 for captures meant to be looked at rather than
        # asserted on; the native 560x384 goes soft the moment anything
        # scales it up.
        *(["-snapsize", os.environ["SNAPSIZE"], "-snapview", "internal"]
          if os.environ.get("SNAPSIZE") else []),
        # Fault matrices and the 61-save catalog test need several mounts.
        "-nothrottle", "-seconds_to_run", "1200" if name == "catalog-limit" or "-faults" in name or name.startswith("diskcheck-") else "480",
        "-autoboot_delay", "0",
        "-autoboot_script", str(ROOT / "tools" / "contest.lua"),
        "-snapshot_directory", str(shots),
    ]
    # MAME's Lua print goes to stderr, so both streams have to be read.
    proc = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True)
    out = proc.stdout + proc.stderr

    lines = [line for line in out.splitlines()
             if line.startswith(("PASS ", "FAIL ", "     ")) and not line.lstrip().startswith("FOUND: CRC(")]
    passed = sum(line.startswith("PASS ") for line in lines)
    failed = sum(line.startswith("FAIL ") for line in lines)
    expected = f"RESULT {passed} passed, {failed} failed"
    if proc.returncode or expected not in out.splitlines():
        lines.append(f"Incomplete run (MAME exit {proc.returncode}, expected {expected})")
        lines.extend(out.splitlines()[-8:])
        failed += 1
    print(f"\n=== {name} ===\n  " + "\n  ".join(lines), flush=True)
    return passed, failed


def main(argv):
    parser = argparse.ArgumentParser(description="Run Apple //e console tests in MAME.")
    parser.add_argument("--list", action="store_true", help="list cases and exit")
    parser.add_argument("-j", "--jobs", type=int, default=1, help="concurrent emulators")
    parser.add_argument("cases", nargs="*", help="case names (default: all except shot-*)")
    args = parser.parse_args(argv[1:])
    if args.list:
        print("\n".join(TESTS))
        return 0
    names = args.cases or [n for n in TESTS if not n.startswith("shot-")]
    if args.jobs < 1:
        parser.error("jobs must be positive")
    for name in names:
        if name not in TESTS:
            parser.error(f"no such test: {name}")
    if args.jobs > 1 and any(n.startswith("shot-") for n in names):
        parser.error("run screenshot cases with -j 1 to preserve image order")
    for path in (LBL, ROOT / "build/forth.dsk", ROOT / "build/programs.dsk"):
        if not path.exists():
            parser.error(f"{path.name} missing, run make disk first")
    total_p = total_f = 0
    # Which cases failed, not just how many assertions did.  A full run is
    # thousands of lines and the count at the bottom does not say where to
    # look; this is the line worth reading.
    broken = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = pool.map(run, names, (TESTS[name] for name in names))
        for name, (p, f) in zip(names, results):
            total_p += p
            total_f += f
            if f:
                broken.append(f"{name}({f})")
    print(f"\n{'=' * 40}\n{total_p} passed, {total_f} failed")
    if broken:
        print("failing cases: " + " ".join(broken))
    return 1 if total_f else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
