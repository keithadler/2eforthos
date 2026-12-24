"""Deterministic DOS image tests. Set DISKCHECK_MAME=1 for cold emulator runs."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import random
import shutil
from tempfile import TemporaryDirectory
import unittest

if __package__:
    from . import diskcheck
else:
    import diskcheck


def address(t, s):
    return (16*t + s)*256


V = address(17, 0)
C = address(17, 15) + 11


def fixture(seed, files, blocks, system=False):
    """Generate a known ownership set independently of the checker."""
    rng = random.Random(seed)
    data = bytearray(143360)
    if system:
        data[:4] = bytes.fromhex('04 d8 a2 ff')
        data[32768:32768+18] = b"12 CONSTANT SRCEND"
    data[V+1:V+4] = bytes([17, 15, 3])
    data[V+39] = 122
    data[V+52:V+56] = bytes([35, 16, 0, 1])
    for s in range(15, 1, -1):
        a = address(17, s)
        data[a+1:a+3] = bytes((17, s-1))

    pool = [(t, s) for t in range(13 if system else 1, 35) if t != 17 for s in range(16)]
    rng.shuffle(pool)
    for n in range(files):
        # File zero exercises long chains. Others consume one list and one page.
        count = blocks if n == 0 else 1
        lists = [pool.pop() for _ in range(max(1, (count+121)//122))]
        ent = address(17, 15-n//7) + 11 + (n % 7)*35
        data[ent:ent+3] = bytes((*lists[0], 128 if n % 2 == 0 else 0))
        data[ent+3:ent+33] = bytes(b | 128 for b in f"FILE{n:<26}".encode())
        data[ent+33:ent+35] = (count + len(lists)).to_bytes(2, 'little')
        for i, loc in enumerate(lists):
            a = address(*loc)
            if i+1 < len(lists):
                data[a+1:a+3] = bytes(lists[i+1])
            data[a+5:a+7] = (122*i).to_bytes(2, 'little')
            for j in range(min(122, count-122*i)):
                dest = pool.pop()
                data[a+12+2*j:a+14+2*j] = bytes(dest)
                p = address(*dest)
                data[p:p+256] = bytes([1 + n % 255])*256

    def set_free(t, s):
        start = V + 56 + 4*t
        bits = int.from_bytes(data[start:start+2], 'big') | (1 << s)
        data[start:start+2] = bits.to_bytes(2, 'big')

    lost = sorted(pool[:rng.randint(1, len(pool))])
    for loc in pool[len(lost):]:
        set_free(*loc)
    for loc in lost:
        p = address(*loc)
        data[p:p+256] = bytes(loc)*128
    dirty = bytes(data)
    for loc in lost:
        set_free(*loc)
    return dirty, bytes(data), lost


class DiskTests(unittest.TestCase):
    def test_random_maps(self):
        for seed in range(1000):
            system = bool(seed % 2)
            blocks = (0, 1, 121, 122, 123, 244, 245)[seed % 7]
            files = 1 + seed % (36 if system else 105)
            dirty, clean, lost = fixture(seed, files, blocks, system)
            report = diskcheck.scan(dirty)
            self.assertEqual((report.files, report.orphans), (files, lost), seed)
            self.assertEqual(diskcheck.reclaim(dirty), clean, seed)
            self.assertEqual(diskcheck.reclaim(clean), clean, seed)

    def test_corruption_blocks_repair(self):
        image = fixture(2, 3, 124)[0]
        table = address(*image[C:C+2])
        page = image[table+12:table+14]
        pos, mask = diskcheck.bit(*page)
        edits = [(0, b'X'), (V+52, b'!'), (V+196, b'2EJ1'), (V+58, b'X'),
                 (C-10, bytes([17, 15])), (C+33, b'!'), (C, bytes([17, 1])), (C, bytes(1)),
                 (table+1, image[C:C+2]), (table+12, bytes([1, 16])),
                 (table+14, page), (table+5, b'X'), (pos, bytes([image[pos] | mask]))]
        for start, payload in edits:
            with self.subTest(start=start):
                bad = bytearray(image)
                bad[start:start+len(payload)] = payload
                with self.assertRaises(diskcheck.DiskError):
                    diskcheck.reclaim(bad)
        with self.assertRaises(diskcheck.DiskError):
            diskcheck.reclaim(image[:-1])

    def test_legacy_system_listing(self):
        # Old a2kit duplicated one sector in the SYSTEM.FTH listing.
        # Recreate that layout without depending on git or old binaries.
        _, clean, _ = fixture(0, 0, 0, system=True)
        disk = bytearray(clean)
        links = [(18, 15), (25, 4)]
        payload = [(t, s) for t in range(18, 26) for s in range(15, -1, -1)
                   if (t, s) not in links][:122]
        disk[C:C+2] = bytes(links[0])
        disk[C+3:C+33] = bytes(b | 128 for b in b"SYSTEM.FTH".ljust(30))
        disk[C+33] = 125
        first, second = (address(*p) for p in links)
        for start in (first, second):
            disk[start:start+256] = bytes(256)
        disk[first+1:first+3] = bytes(links[1])
        for i, loc in enumerate(payload):
            disk[first+12+i*2:first+14+i*2] = bytes(loc)
        disk[second+5] = 122
        disk[second+12:second+14] = bytes(links[1])
        for loc in links + payload:
            pos, mask = diskcheck.bit(*loc)
            disk[pos] &= ~mask
        expected = bytes(disk)
        pos, mask = diskcheck.bit(34, 15)
        disk[pos] &= ~mask
        self.assertTrue(diskcheck.scan(disk).legacy)
        self.assertEqual(diskcheck.reclaim(disk), expected)
        disk[C+13] = 0xc1  # A different filename must fail closed.
        with self.assertRaises(diskcheck.DiskError):
            diskcheck.reclaim(disk)

    def test_export_and_copy(self):
        dirty, clean, lost = fixture(5, 65, 123)
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            src, dst, raw = (Path(tmp) / f for f in ("src.dsk", "fixed.dsk", "raw"))
            src.write_bytes(dirty)
            self.assertEqual(diskcheck.main([str(src)]), 1)
            self.assertEqual(diskcheck.main([str(src), "--repair", str(src)]), 2)
            self.assertEqual(diskcheck.main([str(src), "--repair", str(dst), "--salvage", str(raw)]), 0)
            self.assertEqual(dst.read_bytes(), clean)
            self.assertEqual(src.read_bytes(), dirty)
            self.assertEqual(len(list(raw.iterdir())), len(lost))
            for t, s in lost:
                self.assertEqual((raw / f'track-{t:02d}-sector-{s:02d}.bin').read_bytes(), bytes((t, s))*128)


    @unittest.skipUnless(os.environ.get("DISKCHECK_MAME") == "1", "requires make disk monitor and MAME")
    def test_native_images(self):
        if __package__:
            from . import contest
        else:
            import contest

        def boot(mode):
            system = mode == "system"
            files = 35 if system else 105
            dirty, clean, lost = fixture(45, files, 245, system)
            error = 0
            table = address(*dirty[C:C+2])
            bad = bytearray(dirty)
            if mode == "crosslink":
                bad[table+14:table+16] = dirty[table+12:table+14]
                error = 5
            elif mode == "free-live":
                pos, mask = diskcheck.bit(*dirty[table+12:table+14])
                bad[pos] |= mask
                error = 4
            elif mode == "blank":
                bad[C] = 0
                error = 2
            elif mode == "size":
                bad[C+33] ^= 1
                error = 6
            script = f"""
            drive 2
            wait 1200
            type DISKCHECK
            wait 8500
            check DC-ERROR {error}
            depth 0
            """
            expected = bad
            if error:
                script += "check DC-DRIVE 0\ntype REPAIR\n"
            else:
                script += f"check DC-FILES {files}\ncheck DC-LOST {len(lost)}\n"
                if mode != "preview":
                    script += "type REPAIR\nwait 18000\ncheck DC-LOST 0\ncheck DC-ERROR 0\ndepth 0\n"
                    expected = clean
            with TemporaryDirectory(dir=contest.ROOT / "build") as tmp:
                work = Path(tmp)
                shutil.copyfile(contest.ROOT / "build/forth.dsk", work / "forth.dsk")
                disk = work / "programs.dsk"
                disk.write_bytes(bad)
                _, failures = contest.run_machine("diskcheck-" + mode, script, work, work / "shots")
                self.assertEqual(failures, 0, mode)
                self.assertTrue(disk.read_bytes() == expected, f"{mode} changed unexpected bytes")

        with ThreadPoolExecutor(3) as pool:
            list(pool.map(boot, ["data", "system", "preview", "crosslink", "free-live", "size", "blank"]))


if __name__ == "__main__":
    unittest.main()
