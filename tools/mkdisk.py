#!/usr/bin/env python3
"""Lay the boot loader and the kernel onto a disk image at fixed sectors.

There is no DOS on this disk.  Track 0 holds the boot loader, which the
controller's PROM loads for us, and the kernel follows from track 1.  The
DOS 3.3 filesystem is still there from track 17 onwards, because the explorer
reads that catalog -- what has gone is DOS itself.

The one thing that would silently scramble everything: a .dsk stores sectors
in DOS *logical* order, while the driver matches the *physical* sector number
written in each address field.  DOS's skew maps between the two, so a chunk
destined for physical sector P is written at logical position SKEW[P].  Get
this wrong and every sector still reads back cleanly, just in the wrong order.

    python3 tools/mkdisk.py disk.dsk boot1.bin forth.bin [src.bin]

The last argument is the system's own Forth source, which the kernel streams
from the disk rather than carrying in its image.  It goes at SRCTRACK.

Everything is laid consecutively -- sector n of an image at physical sector
n mod 16 -- because nothing reads it one sector at a time any more.  The
loader and the kernel both read a whole track and take the sectors in
whatever order they come round, so the layout on the disk stops mattering.
There used to be an interleave here, chosen so that decoding one sector
finished before the next arrived; the driver now decodes in the read loop,
and the track reader made the question moot.
"""

import pathlib
import sys

SECTOR = 256
SECTORS = 16

# physical sector -> logical position in a DOS-order image
PHYS_TO_LOGICAL = [0, 7, 14, 6, 13, 5, 12, 4, 11, 3, 10, 2, 9, 1, 8, 15]

VTOC_TRACK, VTOC_SECTOR = 17, 0
VTOC_BITMAP = 0x38                      # four bytes per track, a set bit = free


def put(img, track, phys, data):
    off = (track * SECTORS + PHYS_TO_LOGICAL[phys]) * SECTOR
    img[off:off + SECTOR] = data.ljust(SECTOR, b"\x00")


def mark_used(img, track):
    off = (VTOC_TRACK * SECTORS + VTOC_SECTOR) * SECTOR + VTOC_BITMAP + track * 4
    img[off] = 0
    img[off + 1] = 0


def free_tracks_in(img, first, last):
    """Which of tracks first..last the VTOC still says are free."""
    base = (VTOC_TRACK * SECTORS + VTOC_SECTOR) * SECTOR + VTOC_BITMAP
    return [t for t in range(first, last + 1)
            if img[base + t * 4] or img[base + t * 4 + 1]]


def lay(img, image_bytes, track, label):
    """Write a whole image from `track` onward, consecutively."""
    chunks = [image_bytes[i:i + SECTOR] for i in range(0, len(image_bytes), SECTOR)]
    for index, chunk in enumerate(chunks):
        put(img, track + index // SECTORS, index % SECTORS, chunk)
    last = track + (len(chunks) - 1) // SECTORS
    for t in range(track, last + 1):
        mark_used(img, t)
    print(f"  {label}: {len(chunks)} sectors, tracks {track}-{last}")
    return len(chunks)


SRCTRACK = 8            # must match tools/mkboot.py
LASTTRACK = 34


def src_last_track(source_bytes):
    """The last track the boot source lands on.

    Both the reserving pass and the laying pass ask this rather than each
    carrying its own idea, because they used to disagree.  The reserved
    count was a constant -- tracks 0-10 -- and the source grew past it: 70
    sectors is tracks 8 to 12.  Tracks 11 and 12 were therefore still marked
    free, the filesystem put files on them, and the source was then written
    straight over those files.

    Nothing complained.  The catalog still listed the file at its full
    length, the sectors still read back cleanly, and what came off them was
    a piece of this very source -- so a file simply turned into something
    else somewhere in its middle.  GFXLIB.FTH was one of the two that
    landed there, which is why loading it half worked.
    """
    sectors = (len(source_bytes) + SECTOR - 1) // SECTOR
    return SRCTRACK + (sectors - 1) // SECTORS


def reserve(disk, source):
    """Mark every fixed-layout track used, before the filesystem fills up.

    The boot loader, the kernel and the system's own source are laid at fixed
    sectors, outside the filesystem entirely -- but the filesystem does not
    know that, and DOS will happily put a file wherever the VTOC says is
    free.  Marking them used first is what keeps the two from writing over
    each other.  Doing it afterwards, which is what used to happen, sets the
    bitmap right and leaves the file already written underneath the kernel.
    """
    last = src_last_track(source.read_bytes())
    if last >= VTOC_TRACK:
        raise SystemExit(f"boot source reaches track {last}, which is the "
                         f"catalog at track {VTOC_TRACK}")
    img = bytearray(disk.read_bytes())
    for track in range(last + 1):
        mark_used(img, track)
    disk.write_bytes(bytes(img))
    print(f"  reserved tracks 0-{last} before the filesystem was filled")


def free_sectors(img):
    """How many sectors the VTOC bitmap says are free."""
    base = (VTOC_TRACK * SECTORS + VTOC_SECTOR) * SECTOR + VTOC_BITMAP
    return sum(bin(img[base + t * 4] << 8 | img[base + t * 4 + 1]).count("1")
               for t in range(35))


def main(argv):
    if len(argv) == 4 and argv[1] == "--reserve":
        reserve(pathlib.Path(argv[2]), pathlib.Path(argv[3]))
        return 0
    if len(argv) == 4 and argv[1] == "--free":
        free = free_sectors(pathlib.Path(argv[2]).read_bytes())
        print(f"  {free} sectors free")
        if free < int(argv[3]):
            raise SystemExit(f"only {free} sectors free on {argv[2]}; the "
                             f"suite needs room to save into -- trim the "
                             f"help file or move something to the Programs "
                             f"disk")
        return 0
    if len(argv) not in (4, 5):
        print(__doc__)
        return 2
    disk = pathlib.Path(argv[1])
    img = bytearray(disk.read_bytes())
    if len(img) != 35 * SECTORS * SECTOR:
        raise SystemExit(f"expected a 143360-byte image, got {len(img)}")

    print("laying out:")
    boot = pathlib.Path(argv[2]).read_bytes()
    lay(img, boot, 0, "boot loader")
    kernel = pathlib.Path(argv[3]).read_bytes()
    used = lay(img, kernel, 1, "kernel")
    if used > SRCTRACK * SECTORS:
        raise SystemExit(f"kernel is {used} sectors and runs into the source "
                         f"at track {SRCTRACK}")
    if len(argv) == 5:
        source = pathlib.Path(argv[4]).read_bytes()
        # The same question the reserving pass asked.  If this ever answers
        # differently from what was reserved, files have already been written
        # where the source is about to go, so say so instead of laying it.
        last = src_last_track(source)
        used = free_tracks_in(img, SRCTRACK, last)
        if used:
            raise SystemExit(
                f"boot source needs tracks {SRCTRACK}-{last} but the VTOC "
                f"still calls {used} free -- the reserving pass and the "
                f"source disagree, and files may be there")
        lay(img, source, SRCTRACK, "boot source")

    disk.write_bytes(bytes(img))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
