# ---------------------------------------------------------------------------
# Apple ][+ build system:  6502 source -> flat binary -> bootable DOS 3.3 disk
#
#   make            assemble + link every src/*.s into build/$(PROG).bin
#   make disk       lay it on a bootable disk with our own boot sector
#   make run        boot that disk in MAME, exit after $(SECS)s, save a PNG
#   make gui        boot it and leave the window up to drive by hand
#   make poke       no-disk path: type the program into the monitor (tiny only)
#   make clean
#
# Knobs:  PROG=name  ORG=0x0800  SECS=20  VOLUME=254
# ---------------------------------------------------------------------------

.DEFAULT_GOAL := all
.DELETE_ON_ERROR:

PROG    ?= forth
SRCDIR  ?= src
ORG     ?= 0x4000
VOLUME  ?= 254
SECS    ?= 42

A2KIT   := $(HOME)/.cargo/bin/a2kit
ROMS    := $(CURDIR)/roms
SHOTS   := $(CURDIR)/shots

SRCS    := $(wildcard $(SRCDIR)/*.s)
# forth.s pulls the system in with .include, so every .inc is a dependency
INCS    := $(wildcard src/*.inc)
# The boot disk carries the system and its own documentation; every code
# sample lives on the Programs disk in drive 2, which is also where big
# programs get built -- it has no kernel underneath it, so nearly the whole
# floppy is free.
DISKFILES := $(wildcard disk/*)
PROGFILES := $(wildcard examples/*.FTH)
# The autoload hook maps an unknown word to WORD.FTH, so a library that
# defines several words is cataloged under each name a person is likely to
# type first -- the same arrangement SEE.FTH has on the system disk.  Each
# alias is a whole copy of the file, ten sectors or so, so a library gets
# one: the name it announces itself by, and the one other word a person is
# likeliest to reach for first.
PROGALIAS := VALUE.FTH:DEFER.FTH DOUBLE.FTH:DMAX.FTH COMPARE.FTH:SEARCH.FTH
PDSK      := build/programs.dsk
STUDIO    := build/studio.dsk
STUDIO_WORK ?= artwork/studio-v2.dsk
# Generated into build/: the font is carved out of the Apple character ROM,
# and the boot source is src/system.fth converted to a byte table.
GENERATED := build/font.inc build/srcsecs.inc
# The boot loader is sized for the kernel it loads, so both it and the sector
# count it embeds are named after PROG.  They used to be shared, which meant
# that building anything else -- `make run PROG=hirestest` to check the
# standalone driver test, say -- left a boot loader behind that reads the
# wrong number of sectors, and the next build of the real disk picked it up
# and booted to the monitor.
BOOTDIR := build/$(PROG)
BOOT1   := build/$(PROG)-boot1.bin
OBJS    := $(patsubst $(SRCDIR)/%.s,build/%.o,$(SRCS))
BIN     := build/$(PROG).bin
DSK     := build/$(PROG).dsk
DOSNAME := $(shell echo $(PROG) | tr '[:lower:]' '[:upper:]').BIN

# Enhanced //e: 128K via the Extended 80-column card, which MAME already has
# as the default aux device -- that is what makes double hi-res available.
# -sl4 "" drops the Mockingboard (we have no ROM for its Votrax speech chip).
# Slot 6 keeps its default Disk II controller so -flop1 has somewhere to go.
MACHINE ?= apple2ee
# Double hi-res is a colour mode by default and one-pixel strokes fringe badly.
# MAME's monitor-type config selects B&W, which is what makes 560x192 read as
# 560 monochrome pixels.  Written before each run so it is never lost.
MONITOR ?= 4
# `make gui` boots at SPEED and then drops to true 1 MHz, because the //e
# repeats keys in hardware: held at 8x, one keypress arrives several times.
# BOOTFRAMES caps the wait for the prompt -- 60 frames is an emulated second.
SPEED ?= 8
BOOTFRAMES ?= 2000
# Window size as a multiple of the emulated screen.  MAME keeps the aspect
# ratio, so this is the box it fits the picture into.
SCALE ?= 1
MAME_COMMON := $(MACHINE) -rompath "$(ROMS)" -sl4 "" -aux rw3 -gameio joy -skip_gameinfo \
               -snapshot_directory "$(SHOTS)" \
               -cfg_directory "$(CURDIR)/cfg" -mouse

# Only the interactive target puts anything on the display, and it opens a
# plain window -- never full screen, which on macOS takes over a Space.
# SCALE=2 or 3 for a bigger one.
MAME_WINDOW := -window -nomaximize \
               -resolution $(shell echo $$((560*$(SCALE))))x$(shell echo $$((384*$(SCALE))))

# Headless, and it takes both halves: -video none on its own still opens a
# window on macOS, and a dummy SDL driver on its own fails to start OpenGL.
# MAME will still take a snapshot like this, which is the whole point -- an
# automated run has nothing to show anyone while it runs.
MAME_HEADLESS := SDL_VIDEODRIVER=dummy
MAME_NOVIDEO  := -video none -sound none

.PHONY: all roms disk dist run gui poke monitor test clean

# MAME's per-machine config: the B&W monitor, and the mouse button bound to
# the game port's button 1.  MAME maps the mouse to the analog axes by default
# but not to the button, so clicks never reached the OS -- the pointer moved
# and nothing responded to pressing it.
monitor:
	@mkdir -p cfg
	@printf '<?xml version="1.0"?>\n<mameconfig version="10">\n <system name="%s">\n  <input>\n   <port tag=":a2video:a2_video_config" type="CONFIG" mask="7" defvalue="0" value="%s" />\n   <port tag=":gameio:joy:joystick_buttons" type="P1_BUTTON1" mask="16" defvalue="0">\n    <newseq type="standard">MOUSECODE_1_BUTTON1</newseq>\n   </port>\n  </input>\n </system>\n</mameconfig>\n' \
	  '$(MACHINE)' '$(MONITOR)' > cfg/$(MACHINE).cfg

all: $(BIN)

# Apple's ROMs are not in this repository; rebuild them from AppleWin and
# apple2js, verifying every CRC against what MAME expects.
roms:
	python3 tools/fetch-roms.py --dest "$(ROMS)"

build:
	@mkdir -p build

build/font.inc: roms/apple2p/341-0036.chr tools/mkfont.py | build
	@python3 tools/mkfont.py $< $@ | head -1

# The system's own source goes on the disk rather than into the image, and
# the kernel reads it a track at a time -- see tools/mkboot.py.
# macOS ships GNU Make 3.81, which runs a grouped &: recipe twice in
# parallel builds. Generate the pair once and repair a missing companion.
build/bootsrc.bin: src/system.fth tools/mkboot.py | build
	@python3 tools/mkboot.py $< $@ build/srcsecs.inc

build/srcsecs.inc: build/bootsrc.bin
	@test -f $@ || python3 tools/mkboot.py src/system.fth $< $@

roms/apple2p/341-0036.chr:
	@echo "Apple ROMs are not present.  Run: make roms" >&2; exit 1

build/%.o: $(SRCDIR)/%.s $(INCS) $(GENERATED) src/apple2.cfg | build
	ca65 -g -I src -I build -D DOS=1 -l build/$*.lst $< -o $@

# The boot loader replaces DOS entirely.  It has to know how big the kernel
# is, so that comes from the linked binary.
# The boot loader is sized for the kernel it loads, and it also hands the
# kernel the drive state it has already paid for -- the head position and
# the running motor -- so the kernel need not recalibrate and spin up again.
# Two of those bytes are in the kernel image, at addresses only the linked
# kernel knows, so they come out of its label file; the head position is a
# fixed address in the kernel's memory map (src/kernel.inc), which is the
# one place it is defined.
$(BOOTDIR)/kernsecs.inc: $(BIN) src/kernel.inc | build
	@mkdir -p $(BOOTDIR)
	@{ printf 'KERNSECS = %s\n' $$(( ($$(wc -c < $(BIN)) + 255) / 256 )); \
	   for sym in D2READY D2MOTRUN; do \
	     printf 'K%s = $$%s\n' $$sym $$(awk -v s=".$$sym" '$$3 == s {print substr($$2, 3)}' build/$(PROG).lbl); \
	   done; \
	   printf 'KD2CURH = $$%s\n' $$(awk '$$1 == "D2CURH" && $$2 == "=" {print substr($$3, 2)}' src/kernel.inc); } > $@
	@echo "kernel is $$(( ($$(wc -c < $(BIN)) + 255) / 256 )) sectors"

$(BOOT1): boot/boot1.s $(BOOTDIR)/kernsecs.inc src/d2core.inc src/apple2.cfg | build
	ca65 -g -I src -I $(BOOTDIR) -I build boot/boot1.s -o $(BOOTDIR)/boot1.o
	ld65 -C src/apple2.cfg -S 0x0800 -o $@ $(BOOTDIR)/boot1.o
	@echo "$@: $$(wc -c < $@ | tr -d ' ') bytes loading at 0x0800"

$(BIN): $(OBJS) src/apple2.cfg
	ld65 -C src/apple2.cfg -S $(ORG) -m build/$(PROG).map -Ln build/$(PROG).lbl -o $@ $(OBJS)
	@echo "$@: $$(wc -c < $@ | tr -d ' ') bytes loading at $(ORG)"

# dist/ rides along with every disk build.  The images in dist are
# committed -- they are how the system runs without the toolchain -- and
# a committed artifact that only refreshes when someone remembers to ask
# goes stale silently: the repo shipped a morning-old boot disk for half
# a day exactly that way.  Refreshing on every build costs a copy; the
# binary churn in commits is the price of dist never lying again.
disk: $(DSK) $(PDSK) dist

# The Programs disk: a plain DOS 3.3 filesystem, no boot loader, no kernel,
# no reserved tracks beyond what the format itself takes.  It is never
# booted from, only mounted in drive 2.
$(PDSK): $(PROGFILES) Makefile | build
	@rm -f $@
	$(A2KIT) mkdsk -v 253 -t do -o dos33 -d $@
	@set -e; for f in $(PROGFILES); do \
	   $(A2KIT) put -d $@ -f $$(basename $$f) -t txt < $$f; done
	@set -e; for a in $(foreach a,$(PROGALIAS),'$(a)'); do \
	   $(A2KIT) put -d $@ -f "$${a#*:}" -t txt < "examples/$${a%%:*}"; done
	@$(A2KIT) catalog -d $@

$(DSK): $(BIN) $(BOOT1) build/bootsrc.bin $(DISKFILES) src/system.fth Makefile
	@rm -f $@
	$(A2KIT) mkdsk -v $(VOLUME) -t do -o dos33 -d $@
	@python3 tools/mkdisk.py --reserve $@ build/bootsrc.bin
	@# This a2kit version aliases the second list sector with its first
	@# data sector. Keep the readable OS listing within a single list.
	@sed '/^\\/d' src/system.fth > build/system.txt
	@test $$(wc -c < build/system.txt) -lt 31232 || { echo "SYSTEM.FTH exceeds one DOS list"; exit 1; }
	@$(A2KIT) put -d $@ -f SYSTEM.FTH -t txt < build/system.txt
	@set -e; for f in $(DISKFILES); do \
	   $(A2KIT) put -d $@ -f $$(basename $$f) -t txt < $$f; done
	@# the autoload hook maps WORD to WORD.FTH, so the inspection kit is
	@# cataloged under each name a person will actually type
	@$(A2KIT) put -d $@ -f DUMP.FTH -t txt < disk/SEE.FTH
	@$(A2KIT) put -d $@ -f MARKER.FTH -t txt < disk/SEE.FTH
	@python3 tools/mkdisk.py $@ $(BOOT1) $(BIN) build/bootsrc.bin
	@$(A2KIT) catalog -d $@
	@# The test suite saves files onto this disk, and the help file has a
	@# way of growing until it cannot: refuse a system disk that has fewer
	@# than six sectors free rather than find out from six failing cases.
	@python3 tools/mkdisk.py --free $@ 6

# -nothrottle lets the host run the 1 MHz 6502 flat out (~17x), so $(SECS)
# emulated seconds cost about a second of wall clock.  Timing stays exact --
# the emulation is deterministic, only the real-time pacing is dropped.
# The OS writes to its own disk (delete, rename, lock), and MAME writes those
# changes back to the image.  Automated runs boot a scratch copy so they stay
# reproducible; `make gui` uses the real image so interactive changes stick.
run: $(DSK) $(PDSK) monitor
	@cp $(DSK) build/run.dsk
	@cp $(PDSK) build/run2.dsk
	$(MAME_HEADLESS) mame $(MAME_COMMON) $(MAME_NOVIDEO) -flop1 build/run.dsk \
	  -flop2 build/run2.dsk \
	  -nothrottle -snapname %g/boot -seconds_to_run $(SECS)
	@echo "screenshot -> $(SHOTS)/$(MACHINE)/boot.png"

gui: $(DSK) $(PDSK) monitor
	PROMPT_PC=$$(awk '$$3 == ".ReadLineWait" {print $$2}' build/$(PROG).lbl) \
	  BOOTSPEED=$(SPEED) BOOTFRAMES=$(BOOTFRAMES) \
	  mame $(MAME_COMMON) $(MAME_WINDOW) -flop1 $(DSK) -flop2 $(PDSK) \
	  -autoboot_delay 0 -autoboot_script tools/fastboot.lua

# The separate art disk leaves space for full-screen pictures.
$(STUDIO): examples/PAINT.FTH examples/WRITE.FTH studio/DESK.FTH Makefile | build
	@rm -f $@
	$(A2KIT) mkdsk -v 252 -t do -o dos33 -d $@
	@set -e; for f in examples/PAINT.FTH examples/WRITE.FTH studio/DESK.FTH; do \
	   $(A2KIT) put -d $@ -f $$(basename $$f) -t txt < $$f; done

# Personal work lives outside build/ so clean and disk rebuilds leave it alone.
.PHONY: studio
studio: monitor | build
	@mkdir -p artwork
	@test -e "$(STUDIO_WORK)" || cp -n dist/studio.dsk "$(STUDIO_WORK)"
	@cp dist/2eforthos.dsk build/studio-v2-boot.dsk
	STUDIO_BOOT=1 BOOTSPEED=$(SPEED) BOOTFRAMES=$(BOOTFRAMES) \
	  mame $(MAME_COMMON) $(MAME_WINDOW) -flop1 build/studio-v2-boot.dsk -flop2 "$(STUDIO_WORK)" \
	  -autoboot_delay 0 -autoboot_script tools/fastboot.lua

# Refresh all three committed images.
dist: $(DSK) $(PDSK) $(STUDIO)
	@mkdir -p dist
	@cp $(DSK) dist/2eforthos.dsk
	@cp $(PDSK) dist/programs.dsk
	@cp $(STUDIO) dist/studio.dsk
	@echo "dist/2eforthos.dsk: $$(wc -c < dist/2eforthos.dsk) bytes"
	@echo "dist/programs.dsk: $$(wc -c < dist/programs.dsk) bytes"

# Type Forth at the console and check machine state afterwards.  Each test is
# a separate boot, so the whole suite takes a few minutes.
#   make test              everything
#   make test T="arith"    named tests
test: $(DSK) $(PDSK) $(STUDIO) monitor
	python3 tools/contest.py $(T)

# The standalone path that predates the kernel: assemble one file and run
# it on a bare machine, no disk and no Forth.  examples/hello.s is the
# whole of it.
poke:
	./run.sh examples/hello.s

clean:
	rm -rf build shots
