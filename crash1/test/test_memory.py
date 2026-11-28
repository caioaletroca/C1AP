"""The DuckStation side without DuckStation: unsynced reads and guards, and the PE export lookup."""
import asyncio
import struct
import unittest

from ..duckstation import find_export
from ..memory import UnsyncedMemory


class FakeRam:
    """RawRam whose bytes can change between reads, like a running emulator"""

    def __init__(self) -> None:
        self.data = bytearray(0x1000)
        self.reads = 0
        self.on_read = None

    def read_bytes(self, offset: int, size: int) -> bytes:
        self.reads += 1
        if self.on_read:
            self.on_read(self)
        return bytes(self.data[offset:offset + size])

    def write_bytes(self, offset: int, data: bytes) -> None:
        self.data[offset:offset + len(data)] = data


def run(coro):
    return asyncio.run(coro)


class TestUnsyncedMemory(unittest.TestCase):
    def test_read_settles_on_two_matching_passes(self) -> None:
        ram = FakeRam()
        frames = iter(range(1, 4))

        def tick(r: FakeRam) -> None:  # the "frame" advances during the first passes, then holds
            if r.reads <= 4:
                r.data[0] = next(frames, 3)
        ram.on_read = tick
        a, b = run(UnsyncedMemory(ram).read([(0, 4), (8, 4)]))
        self.assertEqual(a[0], 3)
        self.assertEqual(len(b), 4)

    def test_read_gives_up_on_data_that_never_holds(self) -> None:
        ram = FakeRam()
        ram.on_read = lambda r: r.data.__setitem__(0, (r.data[0] + 1) & 0xFF)
        run(UnsyncedMemory(ram).read([(0, 4)]))
        self.assertEqual(ram.reads, UnsyncedMemory.READ_TRIES)

    def test_guarded_write(self) -> None:
        ram = FakeRam()
        memory = UnsyncedMemory(ram)
        ram.data[0:4] = struct.pack("<I", 5)
        self.assertFalse(run(memory.guarded_write([(0, struct.pack("<I", 9))], [(0, struct.pack("<I", 4))])))
        self.assertEqual(ram.data[0], 5)
        self.assertTrue(run(memory.guarded_write([(0, struct.pack("<I", 9))], [(0, struct.pack("<I", 5))])))
        self.assertEqual(ram.data[0], 9)

    def test_no_read_back(self) -> None:
        """A value the game changes right after our write still counts as written (no double apply on retry)"""
        ram = FakeRam()
        written = run(UnsyncedMemory(ram).guarded_write([(0, b"\x07")], []))
        ram.data[0] = 6
        self.assertTrue(written)


def pe_image(exports: dict[bytes, int], pe32_plus: bool = True) -> bytes:
    """A minimal PE image with an export table"""
    image = bytearray(0x2000)
    struct.pack_into("<I", image, 0x3C, 0x80)
    image[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", image, 0x80 + 24, 0x20B if pe32_plus else 0x10B)
    export_dir = 0x400
    struct.pack_into("<II", image, 0x80 + 24 + (112 if pe32_plus else 96), export_dir, 0x100)
    names = sorted(exports)
    functions_rva, names_rva, ordinals_rva, strings = 0x500, 0x600, 0x700, 0x800
    struct.pack_into("<5I", image, export_dir + 0x14, len(names), len(names), functions_rva, names_rva, ordinals_rva)
    for index, name in enumerate(names):
        struct.pack_into("<I", image, functions_rva + 4 * index, exports[name])
        struct.pack_into("<I", image, names_rva + 4 * index, strings)
        struct.pack_into("<H", image, ordinals_rva + 2 * index, index)
        image[strings:strings + len(name) + 1] = name + b"\0"
        strings += len(name) + 1
    return bytes(image)


class TestFindExport(unittest.TestCase):
    BASE = 0x7FF600000000

    def lookup(self, image: bytes, name: bytes):
        return find_export(lambda address, size: image[address - self.BASE:address - self.BASE + size], self.BASE,
                           name)

    def test_finds_ram_and_not_a_prefix(self) -> None:
        image = pe_image({b"RAM_SIZE": 0x1100, b"RAM": 0x1200, b"RAM_MASK": 0x1300})
        self.assertEqual(self.lookup(image, b"RAM"), self.BASE + 0x1200)
        self.assertEqual(self.lookup(image, b"RAM_SIZE"), self.BASE + 0x1100)

    def test_pe32(self) -> None:
        self.assertEqual(self.lookup(pe_image({b"RAM": 0x1200}, pe32_plus=False), b"RAM"), self.BASE + 0x1200)

    def test_missing(self) -> None:
        self.assertIsNone(self.lookup(pe_image({b"VRAM": 0x1200}), b"RAM"))


class TestSerial(unittest.TestCase):
    def test_found_kept_and_lost_on_reset(self) -> None:
        from ..session import SERIAL_KNOWN_OFFSETS, find_serial_offsets, serial_still_there

        class Big(FakeRam):
            def __init__(self) -> None:
                super().__init__()
                self.data = bytearray(0x20000 + 0x100)

        ram = Big()
        memory = UnsyncedMemory(ram)
        self.assertEqual(run(find_serial_offsets(memory)), [])
        ram.data[0x1234:0x1234 + 11] = b"SCUS_949.00"  # not a known offset: found by the scan
        self.assertEqual(run(find_serial_offsets(memory)), [0x1234])
        for offset in SERIAL_KNOWN_OFFSETS[:2]:
            ram.data[offset:offset + 11] = b"SCUS_949.00"
        offsets = run(find_serial_offsets(memory))
        self.assertEqual(offsets, list(SERIAL_KNOWN_OFFSETS[:2]))
        self.assertTrue(run(serial_still_there(memory, offsets)))
        ram.data[:] = bytes(len(ram.data))  # reset wipes RAM
        self.assertFalse(run(serial_still_there(memory, offsets)))
