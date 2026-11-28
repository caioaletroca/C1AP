from worlds.LauncherComponents import Component, Type, components, launch as launch_component

from .items import GAME_NAME
from .world import Crash1World
from . import client  # noqa: F401  (registers the BizHawk client)


def launch_duckstation_client(*args: str) -> None:
    from .duckstation_client import launch
    launch_component(launch, name="Crash1DuckStationClient", args=args)


components.append(Component("Crash Bandicoot DuckStation Client", func=launch_duckstation_client,
                            component_type=Type.CLIENT, game_name=GAME_NAME, supports_uri=True,
                            description="Play Crash Bandicoot (NTSC-U) on DuckStation (Windows)."))

__all__ = ["Crash1World"]
