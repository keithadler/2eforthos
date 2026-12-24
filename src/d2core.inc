; ---------------------------------------------------------------------------
; d2core.inc -- the Disk II driver: motor, head, read, write, 6-and-2
;
; Shared by the kernel and by the boot loader, which is why it stops short of
; defining any Forth words or fixing where its buffers live.  The includer
; must define D2NIBM and D2NIBA first, both page aligned -- LDA abs,Y costs
; five cycles instead of four when the index carries into the next page, and
; the write loop has a 32-cycle budget with nothing to spare.  The boot loader
; puts them above itself; the kernel puts them below the graphics screen.
;
; DOS 3.3's own boot is about 24 of the 30 seconds this system takes to come
; up, so the way out is not to boot DOS at all.  That means doing what RWTS
; does: stepping the head, finding a sector by its address field, and undoing
; the 6-and-2 encoding the drive stores data in.
;
; The controller is all soft switches at $C080 + slot*16 -- $C0E0 for slot 6.
; Reading one is what does the work; the value read is mostly irrelevant
; except at $C0EC, which hands over the byte currently under the head once
; its high bit is set.
;
; Data on disk is 6-and-2 encoded: a sector's 256 bytes become 342 disk bytes
; carrying six bits each, split into 86 "auxiliary" bytes holding the low two
; bits of three data bytes apiece, then 256 holding the high six bits.  Each
; is exclusive-ored with the one before, so a single misread corrupts the
; checksum at the end and the sector is rejected rather than silently wrong.
;
; The nibbles are decoded as they arrive, the way RWTS does it: each one is
; looked up in a 256-byte table and exclusive-ored into the running value
; inside the read loop, which comes to about twenty cycles of the thirty-two
; between disk bytes.  Only the final join -- putting the two low bits from
; the auxiliary bytes back under the six from the main ones -- waits until
; the sector has gone by.  It used to read the nibbles raw and decode them
; afterwards, which was easier to be sure of and cost a whole revolution per
; sector: by the time the decode finished, the next sector had passed.
; ---------------------------------------------------------------------------

D2BASE  = $C0E0                 ; slot 6
D2PH0OFF = D2BASE+0
D2PH0ON  = D2BASE+1
D2MOTOFF = D2BASE+8
D2MOTON  = D2BASE+9
D2DRV1   = D2BASE+10
D2DRV2   = D2BASE+11
D2Q6L    = D2BASE+12            ; read a disk byte here
D2Q6H    = D2BASE+13
D2Q7L    = D2BASE+14            ; read mode
D2Q7H    = D2BASE+15            ; write mode

; ---------------------------------------------------------------------------
; Motor control.  The drive needs about a second to come up to speed from
; cold; once running it is left running, because spinning it up per sector
; would cost far more than it saves.
; ---------------------------------------------------------------------------
; The drive spins down on its own when nothing has touched it for a while, so
; a caller returning after a pause finds it stopped and reading returns noise.
; That is handled by validating address fields and letting the search budget
; run, not by waiting: a fixed delay here is charged to every sector, and the
; loader reads seventy-four of them back to back.  Fifty milliseconds of it
; was longer than the gap to the next sector, so every read missed and cost a
; whole revolution instead.
; The controller routes one motor line to whichever drive the select latch
; names, so the drive is chosen here, on the way into every operation.
; D2DRVN is 0 for drive 1 and 1 for drive 2; DRVSEL clears D2MOTRUN and
; D2READY when it changes, because the other drive's platter is not
; spinning and its head is wherever it was left.
D2MotorOn:
        ldy     D2DRVN
        lda     D2DRV1,y
        lda     D2MOTON
        lda     D2MOTRUN
        bne     @running
        lda     #1
        sta     D2MOTRUN
        ldy     #200                    ; ~1s, from cold only
@wait:  jsr     D2Delay
        dey
        bne     @wait
@running:
        rts

D2MotorOff:
        lda     D2MOTOFF
        lda     #0
        sta     D2MOTRUN
        rts

; About 5ms.
D2Delay:
        ldx     #$00
@outer: nop
        nop
@inner: dex
        bne     @inner
        rts

; ---------------------------------------------------------------------------
; Head positioning.  A phase is energised, held long enough for the head to
; arrive, then released; stepping one track at a time is slower than RWTS's
; accelerating seek but is a great deal easier to be sure of.
; ---------------------------------------------------------------------------

; The head moves half a track per phase, so positions are counted in half
; tracks throughout: one whole track is two energisations, and stepping once
; per track would leave the head at half the distance asked for.
;
; Step outward further than the disk is wide; the head stops at track 0 and
; the remaining steps simply knock against it.
D2Recal:
        jsr     D2MotorOn
        lda     #80
        sta     D2CNT
        lda     #80
        sta     D2CURH
@out:   dec     D2CURH
        jsr     D2StepPhase
        dec     D2CNT
        bne     @out
        lda     #0
        sta     D2CURH
        rts

; Energise the phase for the half track D2CURH now names, then release it.
;
; The index is kept in memory, not in X: D2Delay counts down in X, so holding
; the phase there meant switching on the right magnet and switching off phase
; zero, leaving magnets latched and the head parked between tracks.  Reads at
; the position the head happened to start in worked, which is what made this
; look like a seek problem rather than a register problem.
D2StepPhase:
        lda     D2CURH
        and     #$03
        asl     a
        sta     D2PHIDX
        tax
        lda     D2PH0ON,x
        jsr     D2StepDelay
        ldx     D2PHIDX
        lda     D2PH0OFF,x
        jsr     D2StepDelay
        rts

; About 13ms per half track, comfortably longer than the head needs.
D2StepDelay:
        lda     #5
        sta     D2DLY
@l:     jsr     D2Delay
        dec     D2DLY
        bne     @l
        rts

; Seek to D2TRK.
D2Seek:
        lda     D2TRK
        asl     a
        sta     D2DSTH
@loop:  lda     D2CURH
        cmp     D2DSTH
        beq     @done
        bcc     @inward
        dec     D2CURH
        jmp     @step
@inward:
        inc     D2CURH
@step:  jsr     D2StepPhase
        jmp     @loop
@done:  rts

; ---------------------------------------------------------------------------
; Reading
; ---------------------------------------------------------------------------

; Wait for the next disk byte.
D2Read1:
        lda     D2Q6L
        bpl     D2Read1
        rts

; Two disk bytes in 4-and-4 form carry one value: odd bits in the first with
; ones between them, even bits in the second.
;
; The waits are inlined.  A new disk byte arrives every 32 cycles and there is
; no waiting for it, so a JSR/RTS pair per byte -- twelve cycles of the
; thirty-two -- is enough to miss one and land in the gap after the field.
; Buffering the nibbles removed the pressure to *decode* in time; it did not
; remove the deadline to *sample* in time.
D2Read44:
@w1:    lda     D2Q6L
        bpl     @w1
        sec
        rol     a
        sta     D2T44
@w2:    lda     D2Q6L
        bpl     @w2
        and     D2T44
        rts

; D2Prepare -- the motor, the head, and the track: what every read starts
; with.  The head is recalibrated once, the first time anything is read,
; because it is wherever whatever ran before us left it.
D2Prepare:
        jsr     D2MotorOn
        lda     D2READY
        bne     :+
        jsr     D2Recal
        lda     #1
        sta     D2READY
:       lda     D2CURH                  ; did the head move?  If it did, let
        lsr     a                       ; it settle before believing a data
        cmp     D2TRK                   ; field: the first sector after a
        php                             ; seek was reading badly and costing
        jsr     D2Seek                  ; a revolution to come round again --
        plp                             ; ten milliseconds is cheaper.
        beq     :+
        jsr     D2Delay
        jsr     D2Delay
:       rts

; D2FindAddr -- the next address field on the track the head is over.
; Returns carry clear with the sector number in A, or carry set once a few
; revolutions' worth of bytes have gone by without one: counting *retries*
; rather than bytes would give up in a fraction of a track, since most
; bytes are not a prologue.  A field from the wrong track means the head is
; not where it was believed to be, so the disk is believed instead and the
; search starts again from a fresh seek.
; Keep the common miss path short. Testing both bytes of the budget on
; every nibble cost enough cycles that a page-crossing branch could make
; us miss the same address field on every revolution. 32000 is exactly
; 125 * 256, so the high byte only needs attention once per 256 misses.
D2FindAddr:
        lda     D2Q7L                   ; make sure we are in read mode
        lda     D2Q6L
        lda     #<32000
        sta     D2BUDGET
        lda     #>32000
        sta     D2BUDGET+1
@find:                                  ; address field prologue D5 AA 96
@f1:    lda     D2Q6L
        bpl     @f1
        cmp     #$D5
        bne     @spent
@f2:    lda     D2Q6L
        bpl     @f2
        cmp     #$AA
        bne     @spent
@f3:    lda     D2Q6L
        bpl     @f3
        cmp     #$96
        bne     @spent
        jsr     D2Read44                ; volume, ignored
        jsr     D2Read44
        sta     D2GOTTRK
        jsr     D2Read44
        cmp     #16                     ; a sector is 0..15 and a track 0..34.
        bcs     @spent                  ; Anything else means the drive is not
        pha                             ; yet at speed and we are reading
        lda     D2GOTTRK                ; noise -- believing it once sent the
        cmp     #35                     ; head off the end of the disk, because
        bcs     @nope                   ; @wrongtrack trusted the track number.
        cmp     D2TRK
        bne     @wrongtrack
        pla
        clc
        rts
@nope:  pla
@spent: dec     D2BUDGET                ; 125 groups of 256 bytes
        bne     @find
        dec     D2BUDGET+1
        bne     @find
        sec                             ; not found
        rts
@wrongtrack:
        pla
        lda     D2GOTTRK                ; the head is not where we thought;
        asl     a                       ; believe the disk and seek again
        sta     D2CURH
        jsr     D2Seek
        dec     D2BUDGET+1              ; a bad track must not renew the budget
        bne     @find
        sec
        rts

; D2ReadData -- the data field that follows an address field, decoded into
; the 256 bytes at D2PTR.  Returns A = 0 on success, 1 if no data field
; turned up within a few bytes, 2 if the checksum failed.
;
; The decode happens in the read loop.  Each disk byte is a 6-bit value
; exclusive-ored with the one before it, so undoing it is one table lookup
; and one EOR against the running value, which the accumulator carries from
; byte to byte: LDX from the latch, EOR the table, STA to the buffer, and
; the loop bookkeeping, inside the thirty-two cycles before the next byte.
; The trailing byte is the last plain value again, so the chain must come
; back to zero exactly.  An invalid nibble finds $FF in the table and
; poisons everything after it, and the checksum catches that too.
D2ReadData:
        ldy     #40                     ; the data field follows within a few
        sty     D2CNT                   ; bytes; D5 AA AD
@data:  dec     D2CNT
        beq     @nodata
@d1:    lda     D2Q6L
        bpl     @d1
        cmp     #$D5
        bne     @data
@d2:    lda     D2Q6L
        bpl     @d2
        cmp     #$AA
        bne     @data
@d3:    lda     D2Q6L
        bpl     @d3
        cmp     #$AD
        bne     @data

        ldy     #0
        tya                             ; the chain starts from nothing
@aux:   ldx     D2Q6L                   ; 22 cycles round, of 32
        bpl     @aux
        eor     D2NIBDEC,x
        sta     D2NIBA,y
        iny
        cpy     #86
        bcc     @aux
        ldy     #0
@main:  ldx     D2Q6L                   ; 20 cycles round
        bpl     @main
        eor     D2NIBDEC,x
        sta     D2NIBM,y
        iny
        bne     @main
@ck:    ldx     D2Q6L
        bpl     @ck
        eor     D2NIBDEC,x              ; must bring the chain back to zero
        bne     @bad
        jmp     D2Join
@nodata:
        lda     #1
        rts
@bad:   lda     #2
        rts

; D2ReadSector -- D2TRK/D2SEC into the 256 bytes at D2PTR.
; Returns A = 0 on success, non-zero if it could not be read.
D2ReadSector:
        jsr     D2Prepare
        lda     #64                     ; four turns with no matching sector
        sta     D2TRIES
@again: dec     D2TRIES
        beq     @none
        jsr     D2FindAddr
        bcs     @none
        cmp     D2SEC
        bne     @again
        jsr     D2ReadData
        cmp     #1                      ; no data field: look for it again
        beq     @again
        rts                             ; 0, or 2 for a bad checksum
@none:  lda     #1
        rts

; D2ReadTrack -- every sector of D2TRK whose bit is set in D2NEED, into the
; 4K at D2PTR: sector s lands at D2PTR + s*256, so D2PTR's low byte must be
; zero.  Sectors are taken in whatever order they pass under the head, so
; how they were laid on the disk makes no difference, and a track costs
; about two revolutions: the join after each sector is longer than the gap
; to the next one, so the next is usually caught on the way round again.
; A sector that reads badly keeps its bit and is tried when it comes round;
; the whole thing gives up after enough fields have gone by that it cannot
; be waiting on a good one.  Returns A = 0, or 1 on giving up.
D2ReadTrack:
        jsr     D2Prepare
        lda     D2PTR+1
        sta     D2TBASE
        lda     #0
        sta     D2TRIES
@next:  lda     D2NEED
        ora     D2NEED+1
        beq     @done
        inc     D2TRIES
        bmi     @fail                   ; 128 fields is eight revolutions
        jsr     D2FindAddr
        bcs     @fail
        sta     D2TSEC
        jsr     D2NeedBit               ; A := its bit, Y := which byte
        and     D2NEED,y
        beq     @next                   ; already have it
        lda     D2TSEC
        clc
        adc     D2TBASE
        sta     D2PTR+1
        jsr     D2ReadData
        bne     @next                   ; bad or missing: it will come round
        jsr     D2NeedBit
        eor     #$FF
        and     D2NEED,y
        sta     D2NEED,y
        jmp     @next
@done:  lda     #0
        rts
@fail:  lda     #1
        rts

; A := the bit for sector D2TSEC and Y := which byte of D2NEED it is in.
D2NeedBit:
        lda     D2TSEC
        and     #7
        tax
        lda     D2BITS,x
        ldy     #0
        ldx     D2TSEC
        cpx     #8
        bcc     :+
        iny
:       rts

D2BITS: .byte   1, 2, 4, 8, 16, 32, 64, 128

; D2Mask -- D2NEED := the first A sectors of a track, 1..16.
D2Mask:
        tay
        lda     #0
        sta     D2NEED
        sta     D2NEED+1
@l:     sec
        rol     D2NEED
        rol     D2NEED+1
        dey
        bne     @l
        rts

; ---------------------------------------------------------------------------
; D2Join -- the decoded six-bit values in the buffers into the 256 bytes at
; D2PTR.  No timing pressure here, but it is on the critical path all the
; same: the next sector's address field goes by 13 ms after this one's data
; ends, and whatever is not finished by then costs another 12.5 ms waiting
; for the one after.  The table-driven version took about 15 ms and caught
; every third sector; this is the way DOS did it and takes about 8.
;
; Each auxiliary byte carries the low two bits of three data bytes, 86
; apart, and carries each pair the other way round.  Shifting the auxiliary
; byte right feeds those bits into the carry one at a time, and rotating a
; data byte left twice pulls two of them in under its six -- lowest bit
; first, which is exactly the reversal wanted.  The join happens in place
; in the main buffer, which is then copied out.
; ---------------------------------------------------------------------------
D2Join:
        ldx     #0                      ; X, because ROL abs,Y does not exist
@j:     lda     D2NIBA,x
        lsr     a
        rol     D2NIBM,x
        lsr     a
        rol     D2NIBM,x
        lsr     a
        rol     D2NIBM+86,x
        lsr     a
        rol     D2NIBM+86,x
        lsr     a
        rol     D2NIBM+172,x
        lsr     a
        rol     D2NIBM+172,x
        inx
        cpx     #86
        bcc     @j
        ; The last two auxiliary slots have no third byte to fill, so for
        ; them the third pair of rotations ran off the end of the main
        ; buffer into the first two bytes of the auxiliary one -- which
        ; follows it in both universes, and whose first two bytes were used
        ; up eighty-four iterations ago.  Then out to where it was asked for.
        ldy     #0
@copy:  lda     D2NIBM,y
        sta     (D2PTR),y
        iny
        bne     @copy
        lda     #0
        rts

.ifndef BOOTLOADER
; The two bits arrive reversed.  The reader undoes that with its rotations;
; the writer still looks it up.
D2SWAP2:
        .byte   0, 2, 1, 3

; ---------------------------------------------------------------------------
; Writing
;
; The reverse of reading, with one asymmetry that matters: a byte must be
; handed to the latch every 32 cycles exactly, and unlike reading there is no
; way to buffer your way out of it -- the shift register will emit something
; whether or not you supplied it.  So the 256 bytes are encoded into the 343
; disk bytes first, with no clock running, and the write loops then do nothing
; but stream them, padded to 32 cycles apiece.
; ---------------------------------------------------------------------------

; D2Nibblize -- the 256 bytes at D2PTR into 6-bit values in D2NIBA/D2NIBM.
; Each auxiliary byte carries the low two bits of three data bytes, each pair
; reversed, which is the same packing the read side undoes.
D2Nibblize:
        ldy     #0
@main:  lda     (D2PTR),y               ; high six bits
        lsr     a
        lsr     a
        sta     D2NIBM,y
        iny
        bne     @main

        lda     #0
        sta     D2IDX
@aux:   ldy     D2IDX
        lda     (D2PTR),y
        and     #$03
        tax
        lda     D2SWAP2,x
        sta     D2TMP
        lda     D2IDX
        clc
        adc     #86
        tay
        lda     (D2PTR),y
        and     #$03
        tax
        lda     D2SWAP2,x
        asl     a
        asl     a
        ora     D2TMP
        sta     D2TMP
        lda     D2IDX                   ; the last two slots have no third
        cmp     #84                     ; byte: 172+84 is already 256
        bcs     @put
        clc
        adc     #172
        tay
        lda     (D2PTR),y
        and     #$03
        tax
        lda     D2SWAP2,x
        asl     a
        asl     a
        asl     a
        asl     a
        ora     D2TMP
        sta     D2TMP
@put:   ldy     D2IDX
        lda     D2TMP
        sta     D2NIBA,y
        inc     D2IDX
        lda     D2IDX
        cmp     #86
        bcc     @aux
        rts

; D2Encode -- 6-bit values to disk bytes, in place.  Each is exclusive-ored
; with the one before so a single bad byte fails the checksum at the end
; rather than passing as good data.
D2Encode:
        lda     #0
        sta     D2CHK
        ldy     #0
@e1:    lda     D2NIBA,y
        sta     D2TMP
        eor     D2CHK
        tax
        lda     D2NIBENC,x
        sta     D2NIBA,y
        lda     D2TMP
        sta     D2CHK
        iny
        cpy     #86
        bcc     @e1
        ldy     #0
@e2:    lda     D2NIBM,y
        sta     D2TMP
        eor     D2CHK
        tax
        lda     D2NIBENC,x
        sta     D2NIBM,y
        lda     D2TMP
        sta     D2CHK
        iny
        bne     @e2
        ldx     D2CHK
        lda     D2NIBENC,x
        sta     D2NIBC
        rts

; ---------------------------------------------------------------------------
; D2WriteSector -- D2TRK/D2SEC written from the 256 bytes at D2PTR.
; Returns A = 0 ok, 1 sector not found, 3 write protected.
;
; Cycle counts are in the margin.  The interval that matters is between one
; STA to the latch and the next: the shift register wants a byte every 32,
; and self-sync bytes are written at 40 so they carry the extra zero bits
; that let a reader find byte boundaries again.
; ---------------------------------------------------------------------------
D2WriteSector:
        jsr     D2Nibblize              ; no clock running yet
        jsr     D2Encode
        jsr     D2MotorOn
        lda     D2READY
        bne     :+
        jsr     D2Recal
        lda     #1
        sta     D2READY
:       jsr     D2Seek
        lda     D2Q7L                   ; read mode while we look
        lda     D2Q6L
        lda     #<32000
        sta     D2BUDGET
        lda     #>32000
        sta     D2BUDGET+1

@find:                                  ; the same search the read path uses
@f1:    lda     D2Q6L
        bpl     @f1
        cmp     #$D5
        bne     @spent
@f2:    lda     D2Q6L
        bpl     @f2
        cmp     #$AA
        bne     @spent
@f3:    lda     D2Q6L
        bpl     @f3
        cmp     #$96
        bne     @spent
        jsr     D2Read44                ; volume
        jsr     D2Read44
        sta     D2GOTTRK
        jsr     D2Read44
        cmp     #16
        bcs     @spent
        pha
        lda     D2GOTTRK
        cmp     #35
        bcs     @nope
        pla
        cmp     D2SEC
        bne     @spent
        lda     D2GOTTRK
        cmp     D2TRK
        beq     @found
        asl     a                       ; head is not where we thought
        sta     D2CURH
        jsr     D2Seek                  ; keep the existing search budget
        dec     D2BUDGET+1
        bne     @find
        lda     #1
        rts
@nope:  pla
@spent: dec     D2BUDGET                ; 125 groups of 256 bytes
        bne     @find
        dec     D2BUDGET+1
        bne     @find
        lda     #1
        rts

@found: jsr     D2Read44                ; the address checksum
        ldy     #3                      ; and its epilogue, DE AA EB
@epi:   lda     D2Q6L
        bpl     @epi
        dey
        bne     @epi

        lda     D2Q6H                   ; is the disk write protected?
        lda     D2Q7L
        bpl     :+
        jmp     @protected
:
        lda     #$FF                    ; into write mode, latching a sync byte
        sta     D2Q7H
        ora     D2Q6L

        ldy     #5                      ; five self-sync bytes, 40 cycles each
@sync:  lda     #$FF                    ; 2
        sta     D2Q6H                   ; 4
        ora     D2Q6L                   ; 4
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        bit     $00                     ; 3
        dey                             ; 2
        bne     @sync                   ; 3   = 40
        .assert >* = >@sync, lderror, "Disk II sync branch crosses a page"

        lda     #$D5                    ; data field prologue
        sta     D2Q6H
        ora     D2Q6L
        .repeat 11
        nop
        .endrep
        lda     #$AA
        sta     D2Q6H
        ora     D2Q6L
        .repeat 11
        nop
        .endrep
        lda     #$AD
        sta     D2Q6H
        ora     D2Q6L
        .repeat 9
        nop
        .endrep
        ldy     #0                      ; 2

@waux:  lda     D2NIBA,y                ; 4
        sta     D2Q6H                   ; 4
        ora     D2Q6L                   ; 4
        iny                             ; 2
        cpy     #86                     ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        bit     $00                     ; 3
        bcc     @waux                   ; 3   = 32
        .assert >* = >@waux, lderror, "Disk II waux branch crosses a page"

        ldy     #0                      ; 2
        nop                             ; 2
        nop                             ; 2
        ; BIT is the only 3-cycle filler to hand, and it clobbers Z -- so the
        ; increment goes after it, not before, or BNE tests BIT's result
        ; instead of the loop counter.
@wmain: lda     D2NIBM,y                ; 4
        sta     D2Q6H                   ; 4
        ora     D2Q6L                   ; 4
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        nop                             ; 2
        bit     $00                     ; 3
        iny                             ; 2
        bne     @wmain                  ; 3   = 32
        .assert >* = >@wmain, lderror, "Disk II wmain branch crosses a page"

        lda     D2NIBC                  ; the trailing checksum
        sta     D2Q6H
        ora     D2Q6L
        .repeat 11
        nop
        .endrep
        lda     #$DE                    ; epilogue
        sta     D2Q6H
        ora     D2Q6L
        .repeat 11
        nop
        .endrep
        lda     #$AA
        sta     D2Q6H
        ora     D2Q6L
        .repeat 11
        nop
        .endrep
        lda     #$EB
        sta     D2Q6H
        ora     D2Q6L
        .repeat 11
        nop
        .endrep
        lda     #$FF
        sta     D2Q6H
        ora     D2Q6L

        lda     D2Q6L                   ; back to reading
        lda     D2Q7L
        lda     #0
        rts

@protected:
        lda     D2Q6L
        lda     D2Q7L
        lda     #3
        rts

; ---------------------------------------------------------------------------
; The decode table is the inverse of the 64 legal disk bytes, built once at
; cold start rather than stored: it is 256 bytes either way, and this way the
; only thing in the image is the 64-byte forward table.
.endif  ; BOOTLOADER: the loader only reads, and the PROM loads it a
        ; revolution per sector, so it carries none of the write side

; ---------------------------------------------------------------------------
; X is the Forth data stack pointer everywhere else in this system, so every
; entry point here parks it first -- the decode and the phase stepping both
; use X as an index.
D2BuildTable:
        stx     XSAV
        lda     #$FF
        ldy     #0
@clear: sta     D2NIBDEC,y
        iny
        bne     @clear
        ldy     #0
@fill:  ldx     D2NIBENC,y
        tya
        sta     D2NIBDEC,x
        iny
        cpy     #64
        bne     @fill
        ldx     XSAV
        rts

D2NIBENC:
        .byte   $96,$97,$9A,$9B,$9D,$9E,$9F,$A6
        .byte   $A7,$AB,$AC,$AD,$AE,$AF,$B2,$B3
        .byte   $B4,$B5,$B6,$B7,$B9,$BA,$BB,$BC
        .byte   $BD,$BE,$BF,$CB,$CD,$CE,$CF,$D3
        .byte   $D6,$D7,$D9,$DA,$DB,$DC,$DD,$DE
        .byte   $DF,$E5,$E6,$E7,$E9,$EA,$EB,$EC
        .byte   $ED,$EE,$EF,$F2,$F3,$F4,$F5,$F6
        .byte   $F7,$F9,$FA,$FB,$FC,$FD,$FE,$FF

; ---------------------------------------------------------------------------
        .segment "DATA"
; The driver's scratch is above the catalog (kernel.inc); only the three
; bytes whose boot value matters are carried in the image.
D2READY: .byte  0                       ; has the head been recalibrated?
D2MOTRUN:.byte  0
D2DRVN:  .byte  0                       ; 0 = drive 1, 1 = drive 2
; D2NIBDEC is above the catalog with the other cold-start buffers: kernel.inc
        .segment "CODE"
