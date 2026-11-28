"""BizHawk client for Crash Bandicoot (PS1, NTSC-U).

The client's work lives in ``session.py`` (shared with the DuckStation client); this module only connects it to
BizHawk through Archipelago's BizHawk Client.
"""
import logging
from typing import TYPE_CHECKING

import worlds._bizhawk as bizhawk
from worlds._bizhawk.client import BizHawkClient

from .items import GAME_NAME
from .memory import BizHawkMemory, EmulatorUnavailable
from .session import Session, find_serial

if TYPE_CHECKING:
    from worlds._bizhawk.context import BizHawkClientContext

logger = logging.getLogger("Client")

KNOWN_HASHES: frozenset[str] = frozenset()
"""BizHawk disc hashes of verified NTSC-U dumps. Filled in as people report them."""


class Crash1Client(BizHawkClient):
    game = GAME_NAME
    system = "PSX"
    patch_suffix = None

    def __init__(self) -> None:
        super().__init__()
        self.session = Session()

    async def validate_rom(self, ctx: "BizHawkClientContext") -> bool:
        try:
            rom_hash = await bizhawk.get_hash(ctx.bizhawk_ctx)
            # No caching of misses: during the BIOS intro the ID isn't in RAM yet, even for Crash.
            if rom_hash not in KNOWN_HASHES and not await find_serial(BizHawkMemory(ctx.bizhawk_ctx)):
                return False
        except (bizhawk.RequestFailedError, EmulatorUnavailable):
            return False

        ctx.game = self.game
        ctx.items_handling = 0b111  # every item comes from the server, including our own
        ctx.want_slot_data = True
        ctx.watcher_timeout = 0.1   # fast enough to redirect a level load
        self.session.reset()
        return True

    def on_package(self, ctx: "BizHawkClientContext", cmd: str, args: dict) -> None:
        if cmd == "Connected":
            self.session.reset()  # rebuilt from the new slot data

    async def game_watcher(self, ctx: "BizHawkClientContext") -> None:
        try:
            await self.session.step(ctx, BizHawkMemory(ctx.bizhawk_ctx))
        except EmulatorUnavailable:
            pass  # emulator busy or disconnected; try again next poll
