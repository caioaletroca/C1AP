"""Crash Bandicoot DuckStation Client: the same work as the BizHawk client (``session.py``), with DuckStation's RAM
read and written from outside the emulator (``duckstation.py``). Windows only.

DuckStation settings: Console > CPU Emulation > Execution Mode = Interpreter (the Upside Down, Reverse Controls and
Button Swap traps patch game code, which the recompilers don't notice), and Rewind and Runahead off (they roll the
game back and undo the client's writes).
"""
import asyncio
import logging

from CommonClient import ClientCommandProcessor, CommonContext, get_base_parser, gui_enabled, handle_url_arg, \
    server_loop

from .duckstation import DuckStationRam
from .items import GAME_NAME
from .memory import EmulatorUnavailable, UnsyncedMemory
from .session import Session, find_serial_offsets, serial_still_there

logger = logging.getLogger("Client")

POLL_SECONDS = 0.02
"""Between polls while playing. Direct memory access takes microseconds, so poll often: a level redirect has a few
frames to land."""
RETRY_SECONDS = 1.0
"""Between attempts while DuckStation or the game isn't there"""


class Crash1CommandProcessor(ClientCommandProcessor):
    ctx: "Crash1DuckStationContext"

    def _cmd_duckstation(self) -> bool:
        """Show the connection to DuckStation"""
        ram = self.ctx.ram
        if not ram.attached:
            logger.info(f"Not connected to DuckStation: {self.ctx.emulator_status or 'starting'}")
        else:
            game = "Crash Bandicoot (NTSC-U) found" if self.ctx.game_found else "waiting for Crash Bandicoot (NTSC-U)"
            logger.info(f"Connected to {ram.exe} (pid {ram.pid}), RAM at 0x{ram.ram_base:X}; {game}.")
        return True


class Crash1DuckStationContext(CommonContext):
    command_processor = Crash1CommandProcessor
    game = GAME_NAME
    items_handling = 0b111  # every item comes from the server, including our own
    want_slot_data = True

    def __init__(self, server_address: str | None, password: str | None) -> None:
        super().__init__(server_address, password)
        self.session = Session()
        self.ram = DuckStationRam()
        self.memory = UnsyncedMemory(self.ram)
        self.game_found = False
        self.serial_offsets: list[int] = []
        """Where the disc ID was found; checked every poll to notice a reset"""
        self.emulator_status = ""
        self.slot_data: dict | None = None

    async def server_auth(self, password_requested: bool = False) -> None:
        if password_requested and not self.password:
            await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect()

    def on_package(self, cmd: str, args: dict) -> None:
        if cmd == "Connected":
            self.slot_data = args.get("slot_data", None)
            self.session.reset()  # rebuilt from the new slot data

    def make_gui(self):
        ui = super().make_gui()
        ui.base_title = "Crash Bandicoot DuckStation Client"
        return ui


def _status(ctx: Crash1DuckStationContext, message: str) -> None:
    """Log a waiting message once, not on every retry"""
    if message != ctx.emulator_status:
        logger.info(message)
        ctx.emulator_status = message


async def duckstation_loop(ctx: Crash1DuckStationContext) -> None:
    ram = ctx.ram
    while not ctx.exit_event.is_set():
        try:
            if not ram.attached or not ram.alive():
                ctx.game_found = False
                ram.attach()
                logger.info(f"Connected to {ram.exe} (pid {ram.pid}).")
                ctx.emulator_status = ""
            previous_base = ram.ram_base
            ram.refresh()
            if ram.ram_base != previous_base:
                ctx.game_found = False  # a game was (re)booted
            if ctx.game_found and not await serial_still_there(ctx.memory, ctx.serial_offsets):
                ctx.game_found = False  # reset: RAM was wiped and the console is rebooting
                _status(ctx, "The game was reset.")
            if not ctx.game_found:
                ctx.serial_offsets = await find_serial_offsets(ctx.memory)
                if not ctx.serial_offsets:
                    raise EmulatorUnavailable("Waiting for Crash Bandicoot (NTSC-U, SCUS-94900) in DuckStation.")
                ctx.game_found = True
                ctx.session.reset()
                _status(ctx, "Crash Bandicoot (NTSC-U) found.")
            await ctx.session.step(ctx, ctx.memory)
        except EmulatorUnavailable as error:
            if not ram.alive():
                ram.detach()
            ctx.game_found = ctx.game_found and ram.attached
            _status(ctx, str(error))
            await asyncio.sleep(RETRY_SECONDS)
            continue
        except Exception:
            logger.exception("C1AP DuckStation loop error; retrying.")
            await asyncio.sleep(RETRY_SECONDS)
            continue
        await asyncio.sleep(POLL_SECONDS)


def launch(*args: str) -> None:
    async def main(parsed) -> None:
        ctx = Crash1DuckStationContext(parsed.connect, parsed.password)
        if getattr(parsed, "name", None):
            ctx.auth = parsed.name
        ctx.server_task = asyncio.create_task(server_loop(ctx), name="ServerLoop")
        if gui_enabled:
            ctx.run_gui()
        ctx.run_cli()
        loop_task = asyncio.create_task(duckstation_loop(ctx), name="DuckStationLoop")
        await ctx.exit_event.wait()
        ctx.server_address = None
        await ctx.shutdown()
        loop_task.cancel()
        ctx.ram.detach()

    import colorama
    import Utils

    Utils.init_logging("Crash1DuckStationClient", exception_logger="Client")
    parser = get_base_parser(description="Crash Bandicoot (NTSC-U) client for DuckStation.")
    parser.add_argument("--name", default=None, help="Slot name to connect as.")
    parser.add_argument("url", nargs="?", help="Archipelago connection url")
    parsed = handle_url_arg(parser.parse_args(args), parser=parser)
    colorama.just_fix_windows_console()
    asyncio.run(main(parsed))
    colorama.deinit()
