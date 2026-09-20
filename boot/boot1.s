; ---------------------------------------------------------------------------
; boot1.s -- the boot loader, in place of DOS
;
; The Disk II controller's PROM turns the motor on, recalibrates the head to
; track 0, reads track 0 sector 0 to $0800, and jumps to $0801.  It also does
; something more useful, which this depends on: after each sector it advances
; the buffer a page, advances the sector number, and loops while that number
; is below the byte at $0800.  So the first byte of this sector is a count,
; and the PROM loads that many sectors of track 0 for us before it jumps.
;
;       $C6F1  CMP $0800
;       $C6F6  BCC (read another)
;       $C6F8  JMP $0801
;
; That buys enough room at $0800 for the whole driver, which then reads the
; kernel off the tracks after it and jumps there.  DOS is never involved: it
; is not on the disk at all, and its ten and a half kilobytes belong to the
; dictionary now.
;
; The kernel is not a file.  It lives at fixed sectors from track 1, and the
; VTOC marks those tracks in use so the catalog cannot allocate over them --
; the same arrangement DOS used for itself on tracks 0 to 2.
; ---------------------------------------------------------------------------

.include "kernsecs.inc"         ; KERNSECS, from the linked kernel's size
BOOTLOADER = 1                  ; d2core.inc leaves its write side out

BOOTSECS  = 4                   ; sectors of track 0 the PROM loads for us.
                                ; The PROM reads them one revolution apiece,
                                ; so this is kept to what the loader needs;
                                ; the assert at the end catches it growing.
KERNTRK   = 1                   ; the kernel starts here
KERNADDR  = $4000

; The driver's buffers go above what the PROM loads, since that is us.
D2NIBM  = $1000
D2NIBA  = $1100
D2NIBDEC = $1200                ; the kernel keeps its own copy elsewhere;
                                ; all three are scratch the kernel reuses

; The driver's working bytes, at this loader's own addresses.  The kernel
; houses the same names above the catalog (kernel.inc); here they live in
; the page after the decode table, and the kernel reuses all of it once
; it is up.  Same driver, two universes, no bytes carried in either image.
D2TRK    = $1300
D2SEC    = $1301
D2CURH   = $1302
D2DSTH   = $1303
D2GOTTRK = $1304
D2BUDGET = $1305                ; 2
D2CNT    = $1307
D2DLY    = $1308
D2PHIDX  = $1309
D2CHK    = $130A
D2T44    = $130B
D2TMP    = $130C
D2IDX    = $130D
D2VOL    = $130E
D2NIBC   = $130F
D2TBASE  = $1310                ; the track reader's
D2TSEC   = $1311
D2TRIES  = $1312
D2NEED   = $1313                ; 2

; The driver expects these in zero page.  The kernel gets them from zp.inc;
; here they are declared directly, since none of the rest of that map applies.
XSAV    = $F8
D2PTR   = $FA

; Scratch, in the region the kernel will later use for its own buffers.
LTRK    = $F0
LCNT    = $F2                   ; 2, sectors still to load
LDEST   = $F4                   ; 2
LCHUNK  = $F6                   ; sectors wanted from this track

        .segment "STARTUP"

; $0800 is the count the PROM reads.  Execution starts at $0801.
        .byte   BOOTSECS
Start:
        cld
        ldx     #$FF
        txs
        jsr     D2BuildTable            ; invert the 6-and-2 table

        lda     #<KERNADDR              ; where the kernel goes
        sta     LDEST
        lda     #>KERNADDR
        sta     LDEST+1
        lda     #KERNTRK
        sta     LTRK

        lda     #<KERNSECS              ; how many sectors to move
        sta     LCNT
        lda     #>KERNSECS
        sta     LCNT+1

        ; Establish the head position rather than inheriting the PROM's.
        ; It does recalibrate before reading, but it also leaves the phase
        ; magnets in a state of its own choosing, and the driver's stepping
        ; assumes it knows which one is energised.
        lda     #1
        sta     D2MOTRUN                ; the motor is already running
        jsr     D2Recal
        lda     #1
        sta     D2READY

        ; A track at a time, the sectors taken in whatever order they pass
        ; under the head -- see D2ReadTrack.  It used to read one sector at
        ; a time, stepping by an interleave chosen so that decoding one
        ; finished before the next arrived, and still cost five revolutions
        ; a track.  Decoding in the read loop and asking for the whole track
        ; costs about two, and the order the kernel was laid in no longer
        ; matters.  The last track is asked for only the sectors it holds.
@track: lda     LTRK
        sta     D2TRK
        lda     LDEST+1
        sta     D2PTR+1
        lda     #0
        sta     D2PTR
        lda     LCNT+1                  ; wanted from this track: min(left, 16)
        bne     @full
        lda     LCNT
        cmp     #16
        bcc     @part
@full:  lda     #16
@part:  sta     LCHUNK
        jsr     D2Mask
        jsr     D2ReadTrack
        cmp     #0
        bne     Failed

        lda     LDEST+1                 ; a track is sixteen pages
        clc
        adc     #16
        sta     LDEST+1
        inc     LTRK
        sec
        lda     LCNT
        sbc     LCHUNK
        sta     LCNT
        lda     LCNT+1
        sbc     #0
        sta     LCNT+1
        ora     LCNT
        bne     @track

        ; Hand the kernel what this loader already paid for.  Its copy of
        ; the driver starts out believing nothing: it would recalibrate the
        ; head (a second) and wait for the motor to come up to speed
        ; (another) before reading its first sector.  Both have been done.
        ; The kernel's three state bytes are in its image, at addresses the
        ; Makefile read out of its label file into kernsecs.inc.
        lda     D2CURH
        sta     KD2CURH
        lda     #1
        sta     KD2READY
        sta     KD2MOTRUN
        jmp     KERNADDR

; Nothing to report to and nowhere to go: sit on the drive light so the
; failure is at least visible.
Failed:
        jmp     Failed

.include "d2core.inc"
.assert * - $0800 <= BOOTSECS * 256, error, "the boot loader has outgrown BOOTSECS"
