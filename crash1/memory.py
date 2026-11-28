"""Emulator memory backends behind one interface, so the game logic (``session.py``) runs on BizHawk and DuckStation.

Every range is (offset, size) into the PS1's 2 MiB main RAM (``ram.offset`` of a 0x80xxxxxx address).
"""
from typing import Protocol, Sequence


class EmulatorUnavailable(Exception):
    """The emulator didn't answer (busy, closed, or no game running). Try again on the next poll."""


class Memory(Protocol):
    async def read(self, ranges: Sequence[tuple[int, int]]) -> list[bytes]:
        """Read every range from the same frame (or as close to it as the backend can)"""
        ...

    async def write(self, writes: Sequence[tuple[int, bytes]]) -> None:
        ...

    async def guarded_write(self, writes: Sequence[tuple[int, bytes]], guards: Sequence[tuple[int, bytes]]) -> bool:
        """Write only if every guard range still holds its expected bytes. False if a guard failed."""
        ...


class BizHawkMemory:
    """BizHawk through Archipelago's Lua connector: reads and guarded writes happen within one frame."""

    def __init__(self, bizhawk_ctx) -> None:
        self.bizhawk_ctx = bizhawk_ctx

    async def read(self, ranges: Sequence[tuple[int, int]]) -> list[bytes]:
        import worlds._bizhawk as bizhawk
        from .ram import DOMAIN
        try:
            return await bizhawk.read(self.bizhawk_ctx, [(start, size, DOMAIN) for start, size in ranges])
        except bizhawk.RequestFailedError as error:
            raise EmulatorUnavailable(str(error)) from error

    async def write(self, writes: Sequence[tuple[int, bytes]]) -> None:
        import worlds._bizhawk as bizhawk
        from .ram import DOMAIN
        try:
            await bizhawk.write(self.bizhawk_ctx, [(start, data, DOMAIN) for start, data in writes])
        except bizhawk.RequestFailedError as error:
            raise EmulatorUnavailable(str(error)) from error

    async def guarded_write(self, writes: Sequence[tuple[int, bytes]], guards: Sequence[tuple[int, bytes]]) -> bool:
        import worlds._bizhawk as bizhawk
        from .ram import DOMAIN
        try:
            return await bizhawk.guarded_write(self.bizhawk_ctx,
                                               [(start, data, DOMAIN) for start, data in writes],
                                               [(start, data, DOMAIN) for start, data in guards])
        except bizhawk.RequestFailedError as error:
            raise EmulatorUnavailable(str(error)) from error


class RawRam(Protocol):
    """Byte access to the PS1 RAM of a running emulator, no frame sync (DuckStation)"""

    def read_bytes(self, offset: int, size: int) -> bytes: ...

    def write_bytes(self, offset: int, data: bytes) -> None: ...


class UnsyncedMemory:
    """``Memory`` over raw process memory, for emulators that keep running while we read and write.

    - Reads: every range is read twice in a row and only accepted when both passes match, so a snapshot never mixes
      two frames (a pass takes microseconds against a 16.7 ms frame). After ``READ_TRIES`` passes the last one is
      used, for data that changes every frame anyway.
    - Guarded writes: the guards are checked right before writing. The window between check and write is
      microseconds against a 16.7 ms frame, so a race with the game is rare (BizHawk closes it completely).
    """

    READ_TRIES = 6

    def __init__(self, raw: RawRam) -> None:
        self.raw = raw

    def _pass(self, ranges: Sequence[tuple[int, int]]) -> list[bytes]:
        return [self.raw.read_bytes(start, size) for start, size in ranges]

    async def read(self, ranges: Sequence[tuple[int, int]]) -> list[bytes]:
        previous = self._pass(ranges)
        for _ in range(self.READ_TRIES - 1):
            current = self._pass(ranges)
            if current == previous:
                return current
            previous = current
        return previous

    async def write(self, writes: Sequence[tuple[int, bytes]]) -> None:
        for start, data in writes:
            self.raw.write_bytes(start, data)

    async def guarded_write(self, writes: Sequence[tuple[int, bytes]], guards: Sequence[tuple[int, bytes]]) -> bool:
        if any(self.raw.read_bytes(start, len(data)) != data for start, data in guards):
            return False
        for start, data in writes:
            self.raw.write_bytes(start, data)
        return True  # no read-back: the game may change the value right after, and a retry would apply twice
