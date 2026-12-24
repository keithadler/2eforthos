#!/usr/bin/env python3
"""Inspect a DOS-order 2E Forth OS disk and optionally salvage or reclaim space."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys


VTOC = 17 * 4096
SIZE = 35 * 4096


class DiskError(ValueError):
    """The complete ownership map cannot be established safely."""


def bit(track, sector):
    return VTOC + 56 + 4 * track + (sector < 8), 1 << (sector % 8)


def page(data, track, sector):
    start = 256 * (16 * track + sector)
    return data[start:start + 256]


@dataclass
class Report:
    files: int
    first: int
    legacy: bool
    orphans: list


def scan(data):
    if len(data) != SIZE:
        raise DiskError("expected a 143360-byte DOS-order image")
    v = page(data, 17, 0)
    if v[1:4] != bytes((17, 15, 3)) or v[39] != 122 or v[52:56] != bytes((35, 16, 0, 1)):
        raise DiskError("unsupported VTOC geometry or catalog head")
    if any(v[196:208]):
        raise DiskError("pending or damaged journal; mount a copy in 2E Forth OS first")
    first = 1
    if data.startswith(bytes.fromhex("04 d8 a2 ff")) and page(data, 8, 0).startswith(b"12 CONSTANT SRCEND"):
        first = 13
    elif any(data[:256]):
        raise DiskError("unrecognized boot sector; reserved tracks unknown")
    for t in range(35):
        row = v[56 + 4*t:60 + 4*t]
        if any(row[2:]) or ((0 < t < first or t == 17) and any(row)):
            raise DiskError(f"unexpected reserved bits on track {t}")

    used = set()

    def claim(t, s):
        if not first <= t < 35 or t == 17 or not 0 <= s < 16:
            raise DiskError(f"invalid pointer to {t}/{s}")
        if (t, s) in used:
            raise DiskError(f"repeated sector {t}/{s}")
        pos, mask = bit(t, s)
        if data[pos] & mask:
            raise DiskError(f"live sector {t}/{s} marked free")
        used.add((t, s))

    files = 0
    legacy = False
    for cat in range(15, 0, -1):
        c = page(data, 17, cat)
        if tuple(c[1:3]) != ((17, cat - 1) if cat > 1 else (0, 0)):
            raise DiskError(f"incomplete catalog at 17/{cat}")
        for offset in range(11, 256, 35):
            entry = c[offset:offset + 35]
            if not entry[0] and any(entry):
                raise DiskError(f"ambiguous unused slot in catalog sector {cat} at byte {offset}")
            if entry[0] in (0, 255):
                continue
            files += 1
            t, s = entry[:2]
            count = index = 0
            while (t, s) != (0, 0):
                claim(t, s)
                links = page(data, t, s)
                count += 1
                if int.from_bytes(links[5:7], "little") != index:
                    raise DiskError(f"bad list offset at {t}/{s}")
                for i in range(12, 256, 2):
                    pair = tuple(links[i:i + 2])
                    if pair == (0, 0):
                        continue
                    # Historical a2kit images counted list two as data slot
                    # 122 of SYSTEM.FTH. Never release that list sector.
                    if (first == 13 and (cat, offset) == (15, 11)
                            and tuple(entry[:2]) == (18, 15)
                            and entry[3:33] == bytes(b | 128 for b in b"SYSTEM.FTH".ljust(30))
                            and (index, i) == (122, 12) and pair == (t, s) == (25, 4)):
                        legacy = True
                    else:
                        claim(*pair)
                    count += 1
                t, s = links[1:3]
                index += 122
            if count != int.from_bytes(entry[33:35], "little"):
                raise DiskError(f"size mismatch in catalog sector {cat} at byte {offset}")

    lost = []
    for t in range(first, 35):
        if t == 17:
            continue
        for s in range(16):
            pos, mask = bit(t, s)
            if (t, s) not in used and not data[pos] & mask:
                lost.append((t, s))
    return Report(files, first, legacy, lost)


def reclaim(data):
    fixed = bytearray(data)
    for addr in scan(data).orphans:
        pos, mask = bit(*addr)
        fixed[pos] |= mask
    if scan(fixed).orphans:
        raise DiskError("repair did not pass rescan")
    return bytes(fixed)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--salvage", type=Path, metavar="NEW_DIR",
                        help="save each orphan as a raw 256-byte file before reuse")
    parser.add_argument("--repair", type=Path, metavar="NEW_DSK",
                        help="write a checked copy with orphan sectors marked free")
    args = parser.parse_args(argv)
    try:
        data = args.image.read_bytes()
        report = scan(data)
        print(f"{report.files} files, {len(report.orphans)} orphan sectors")
        if report.legacy:
            print("Legacy SYSTEM.FTH list protected. Its missing source bytes cannot be restored.")
        if report.orphans:
            print(" ".join(f"{t}/{s}" for t, s in report.orphans))
        if args.salvage:
            args.salvage.mkdir()
            for t, s in report.orphans:
                with (args.salvage / f"track-{t:02d}-sector-{s:02d}.bin").open("xb") as out:
                    out.write(page(data, t, s))
        if args.repair:
            result = reclaim(data)
            with args.repair.open("xb") as out:
                out.write(result)
            if args.repair.read_bytes() != result:
                raise DiskError("output read-back failed")
            print(f"Verified {args.repair}. Original unchanged.")
    except (OSError, DiskError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 2
    return 1 if report.orphans and not args.repair else 0


if __name__ == "__main__":
    sys.exit(main())
