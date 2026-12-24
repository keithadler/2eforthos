; ---------------------------------------------------------------------------
; diskii.inc -- the Disk II driver as Forth words
;
; forth.s places the buffers and includes d2core.inc ahead of the
; interpreter. This file wraps the driver for the dictionary.
; ---------------------------------------------------------------------------

; ---------------------------------------------------------------------------
; Forth words, for checking this against RWTS before anything depends on it.
; ---------------------------------------------------------------------------

; DBYTES, DSTEP, DHALF and DADDR -- the head diagnostics -- were retired
; to pay for the autoload hook: nearly two hundred bytes of main memory
; that existed for one test.  The harness's pcs step is the hang-finder
; now, and git remembers the code should the head ever need questioning
; again.

; DRVSEL -- choose which drive the controller talks to.  1 or 2; anything
; else is treated as 1, because a wrong drive number must not become a
; wrong latch address.  Switching forgets the motor and the head position:
; the other drive's platter is not up to speed and its head is wherever
; the last session on it left it, so the next operation pays one spin-up
; and one recalibration.  DRIVE in system.fth wraps this and reloads the
; catalog, which is almost always what switching is for.
        prim    "DRVSEL", W_DRVSEL, 0   ; n --
        lda     1,x
        bne     @first
        lda     0,x
        cmp     #2
        beq     @valid
@first: lda     #1
@valid: inx
        inx
        sec
        sbc     #1
        cmp     D2DRVN
        beq     @same                   ; reselecting costs nothing
        sta     D2DRVN
        lda     #0
        sta     D2MOTRUN
        sta     D2READY
@same:  NEXT

; DRECAL -- recalibrate to track 0 and say so.  Split out from DSEEK so the
; two halves of the positioning can be blamed separately.
        prim    "DRECAL", W_DRECAL, 0
        stx     XSAV
        jsr     D2Recal
        lda     #1
        sta     D2READY
        ldx     XSAV
        NEXT

; DSEEK -- move to a track without reading anything.
        prim    "DSEEK", W_DSEEK, 0     ; track --
        lda     0,x
        cmp     #35
        bcs     @skip
        ldy     1,x
        bne     @skip
        sta     D2TRK
        inx
        inx
        stx     XSAV
        jsr     D2MotorOn
        jsr     D2Seek
        ldx     XSAV
        NEXT
@skip:  inx
        inx
        NEXT


; Reject the whole cell, before narrowing it or touching the drive.
; A successful request transfers 256 bytes in main RAM or the language card.
SectorArgs:
        lda     5,x
        ora     3,x
        bne     @bad
        lda     4,x
        cmp     #35
        bcs     @bad
        lda     2,x
        cmp     #16
        bcs     @bad
        lda     0,x
        cmp     #1
        lda     1,x
        adc     #0                      ; high byte of addr + 255
        bcs     @bad
        cmp     #$C0
        bcc     @valid
        ldy     1,x                     ; FOBUF lives on the language card
        cpy     #$D0
        bcc     @bad
        cmp     #$FF
        bcs     @bad
@valid: lda     0,x
        sta     D2PTR
        lda     1,x
        sta     D2PTR+1
        lda     2,x
        tay
        lda     LOG2PHYS,y
        sta     D2SEC
        lda     4,x
        sta     D2TRK
        inx
        inx
        inx
        inx
        stx     XSAV
        clc
        rts
@bad:   inx
        inx
        inx
        inx
        lda     #4
        sta     0,x
        lda     #0
        sta     1,x
        sec
        rts

        prim    "DWRITE", W_DWRITE, 0   ; track sector addr -- err
        jsr     SectorArgs
        bcc     :+
        NEXT
:
        lda     D2TRK                   ; the cache must not outlive a write
        cmp     TCTRK                   ; to the track it holds
        bne     :+
        lda     #$FF
        sta     TCTRK
:       jsr     D2WriteSector
        ldx     XSAV
        sta     0,x
        lda     #0
        sta     1,x
        NEXT

; DOS numbers sectors in a different order from the one they are laid down
; in: physical sector P of a track holds DOS sector 0,7,14,6,13,5,12,4,11,3,
; 10,2,9,1,8,15 respectively.  Everything above this layer -- the VTOC, the
; catalog, a file's track/sector list -- speaks DOS numbers, so they are
; translated here and D2ReadSector keeps speaking physical ones, which is
; what the boot loader needs.
;
; 0 and 15 are the two fixed points of that permutation, and for a long time
; they were the only sectors this system ever asked for: the VTOC is sector 0
; and the first catalog sector is 15.  Everything worked until the first file
; was read.
LOG2PHYS:
        .byte   0, 13, 11, 9, 7, 5, 3, 1, 14, 12, 10, 8, 6, 4, 2, 15

; ---------------------------------------------------------------------------
; The catalog track cache.
;
; Reading the catalog is fifteen single-sector reads of the same track, and
; each one missed: the Forth that parses a sector takes longer than the gap
; to the next, so every sector cost a revolution to wait for -- five
; seconds of the boot, and the same again on every DRIVE, DEL and SAVE.
; TCACHE reads a whole track once, into the free memory above the
; dictionary, and DREAD hands out sectors from it while it is there.
;
; It is deliberately short-lived.  Nothing owns the memory above HERE, so
; anything that stages data there -- PICSAVE does -- would leave the cache
; lying about the disk; and a cache the VTOC read might silently hit is how
; a filesystem gets corrupted.  So CATLOAD takes it and drops it, and no
; read outside that bracket can ever be served from it.  A write to the
; cached track drops it too.  If there is no room above HERE, TCACHE does
; nothing and every read goes to the disk as before.
; ---------------------------------------------------------------------------
        prim    "TCACHE", W_TCACHE, 0   ; track --
        lda     0,x
        sta     D2TRK
        ldy     1,x
        inx
        inx
        stx     XSAV
        lda     #$FF
        sta     TCTRK                   ; none, until it is all in
        lda     D2TRK
        cmp     #35
        bcs     @nope
        cpy     #0
        bne     @nope
        ; The buffer is the first free page above the dictionary -- or above
        ; the kernel while the system is still compiling itself into the
        ; language card, when everything above the kernel is free.
        lda     #>KERNEL_END
        ldy     DPSWTCH
        beq     :+
        lda     DPV+1
:       clc
        adc     #1
        cmp     #$B0                    ; 4K below the I/O page, or nothing
        bcs     @nope
        sta     TCBASE
        sta     D2PTR+1
        lda     #0
        sta     D2PTR
        lda     #$FF
        sta     D2NEED
        sta     D2NEED+1
        jsr     D2ReadTrack
        ; whatever arrived is what there is; D2NEED keeps the bits that did not
        lda     D2NEED
        eor     #$FF
        sta     TCHAVE
        lda     D2NEED+1
        eor     #$FF
        sta     TCHAVE+1
        lda     DPV
        sta     TCDP
        lda     DPV+1
        sta     TCDP+1
        lda     D2DRVN
        sta     TCDRV
        lda     D2TRK
        sta     TCTRK
@nope:  ldx     XSAV
        NEXT

        prim    "TCDROP", W_TCDROP, 0   ; --
        lda     #$FF
        sta     TCTRK
        NEXT

; Is D2TRK/D2SEC (physical) in the cache?  Carry set if it is.
TCached:
        lda     TCTRK
        cmp     D2TRK
        bne     @no
        lda     TCDRV
        cmp     D2DRVN
        bne     @no
        lda     TCDP                    ; the dictionary has not grown over it
        cmp     DPV
        bne     @no
        lda     TCDP+1
        cmp     DPV+1
        bne     @no
        lda     D2SEC
        sta     D2TSEC
        jsr     D2NeedBit
        and     TCHAVE,y
        beq     @no
        sec
        rts
@no:    clc
        rts

        prim    "DREAD", W_DREAD, 0     ; track sector addr -- err
        jsr     SectorArgs
        bcc     :+
        NEXT
:
        jsr     TCached
        bcc     @disk
        lda     D2SEC                   ; from the cache: page TCBASE + sector
        clc
        adc     TCBASE
        sta     UTMP+1
        lda     #0
        sta     UTMP
        tay
@copy:  lda     (UTMP),y
        sta     (D2PTR),y
        iny
        bne     @copy
        lda     #0
        beq     @done
@disk:  jsr     D2ReadSector
@done:  ldx     XSAV
        sta     0,x
        lda     #0
        sta     1,x
        NEXT

; ---------------------------------------------------------------------------
; DOS 3.3, 35 tracks of 16 sectors. $0900 = VTOCBUF, $0800 = SECBUF.
; The first two bytes of each four-byte row hold the active free bits.
VMap    = $0938
JTag    = $09C4                 ; first byte after the 35 rows
JSec    = JTag+4
JDel    = JTag+5
JBefore = JTag+6
JAfter  = JTag+8
JCheck  = JTag+10

; CRC-16/CCITT over Y's page (skip the journal CRC itself on page 9).
; UTMP is the pointer, TMP2 the running CRC. Preserve the Forth stack.
JCRC:   sty     UTMP+1
        ldy     #0
        sty     UTMP
        dey
        sty     TMP2
        sty     TMP2+1
        iny
@byte:  lda     (UTMP),y
        eor     TMP2+1
        sta     TMP2+1
        lda     #8
        sta     YSAV
@bit:   asl     TMP2
        rol     TMP2+1
        bcc     :+
        lda     TMP2
        eor     #$21
        sta     TMP2
        lda     TMP2+1
        eor     #$10
        sta     TMP2+1
:       dec     YSAV
        bne     @bit
        iny
        beq     @done
        cpy     #<JCheck
        bne     @byte
        lda     UTMP+1
        cmp     #9
        bne     @byte
        iny
        iny
        bne     @byte
@done:  lda     TMP2
        ldy     TMP2+1
        rts

JMagic: .byte "2EJ1"
JSwap:  ldy     #0
@row:   lda     VMap,y
        pha
        lda     VMap+2,y
        sta     VMap,y
        pla
        sta     VMap+2,y
        iny
        tya
        and     #3
        cmp     #2
        bne     @row
        iny
        iny
        cpy     #140
        bne     @row
        rts

; JSTATE returns 0 (clean), a catalog sector (pending), or -1 (damaged).
        prim    "JSTATE", W_JSTATE, 0
        ldy     #11
        lda     #0
@empty: ora     JTag,y
        dey
        bpl     @empty
        cmp     #0
        beq     @clean
        ldy     #3
@tag:   lda     JTag,y
        cmp     JMagic,y
        bne     JMinusOne
        dey
        bpl     @tag
        ldy     #9
        jsr     JCRC
        cmp     JCheck
        bne     JMinusOne
        cpy     JCheck+1
        bne     JMinusOne
        lda     JSec
        beq     JMinusOne
        cmp     #16
        bcs     JMinusOne
@clean: ldy     #0
        beq     JPush
JMinusOne:   lda     #$FF
        tay
JPush:  dex
        dex
        sta     0,x
        sty     1,x
        NEXT

JFalse: lda     #0
        tay
        beq     JPush

        prim    "JOLD", W_JOLD, 0
        ldy     #8
        jsr     JCRC
        sta     JBefore
        sty     JBefore+1
        NEXT

; (catalog-sector deleting -- ok). Keep the more conservative allocation
; active until the catalog is durable: new for saves, old for deletes.
        prim    "JARM", W_JARM, 0
        lda     2,x
        sta     JSec
        lda     0,x
        sta     JDel
        inx
        inx
        inx
        inx
        cmp     #0
        beq     :+
        jsr     JSwap
:       ldy     #8
        jsr     JCRC
        sta     JAfter
        sty     JAfter+1
        cmp     JBefore
        bne     :+
        cpy     JBefore+1
        beq     JFalse                 ; ambiguous, do not start
:       ldy     #3
@tag:   lda     JMagic,y
        sta     JTag,y
        dey
        bpl     @tag
        ldy     #9
        jsr     JCRC
        sta     JCheck
        sty     JCheck+1
        jmp     JMinusOne

; Resolve only a validated record against a freshly read catalog sector.
; The caller persists both the chosen map and the cleared tag in one write.
        prim    "JRESOLVE", W_JRESOLVE, 0
        ldy     #8
        jsr     JCRC
        cmp     JBefore
        bne     @after
        cpy     JBefore+1
        bne     @after
        lda     JDel
        beq     @swap
        bne     @clear
@after: cmp     JAfter
        bne     @bad
        cpy     JAfter+1
        bne     @bad
        lda     JDel
        beq     @clear
@swap:  jsr     JSwap
@clear: lda     #0
        ldy     #11
@tag:   sta     JTag,y
        dey
        bpl     @tag
        iny
@row:   sta     VMap+2,y
        sta     VMap+3,y
        iny
        iny
        iny
        iny
        cpy     #140
        bne     @row
        jmp     JMinusOne
@bad:   jmp     JFalse
