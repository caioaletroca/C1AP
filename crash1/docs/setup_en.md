# Crash Bandicoot (PS1) Setup Guide

## Required software

- [Archipelago](https://github.com/ArchipelagoMW/Archipelago/releases) 0.6.8 or newer.
- One emulator:
  - [BizHawk](https://tasvideos.org/BizHawk/ReleaseHistory) 2.9.1 or newer (2.10 recommended), Windows prerequisites
    installed. Windows and Linux.
  - [DuckStation](https://www.duckstation.org/), Windows only (Linux through Wine). Any recent build: the client
    needs the `RAM` symbol DuckStation exports for external tools.
- `crash1.apworld` from the [C1AP releases](https://github.com/caioaletroca/C1AP/releases).
- Your own NTSC-U disc image of Crash Bandicoot (SCUS-94900) and a PS1 BIOS. These are not provided.

## Installation

1. Double-click `crash1.apworld` (or copy it to `Archipelago/custom_worlds`).
2. BizHawk: set the PSX core to **Nymashock** (`Config > Preferred Cores > PSX`).
3. DuckStation, in `Settings`:
   - `Console > CPU Emulation > Execution Mode`: **Interpreter**. The Upside Down, Reverse Controls and Button Swap
     traps change the game's code in RAM, and the recompiler modes keep running their old copy. This is the usual
     setting for PS1 Archipelago games.
   - Rewind and Runahead **off** (they replay frames and undo what the client writes).

## Create a YAML

Use the Archipelago Launcher's *Options Creator* or *Generate Template Options*, and pick
"Crash Bandicoot".

## Playing on BizHawk

1. Start a **new game** (save files from vanilla play will confuse the client).
2. Open the Archipelago Launcher and click **BizHawk Client**.
3. In BizHawk, open `Tools > Lua Console` and run `data/lua/connector_bizhawk_generic.lua` from your
   Archipelago folder.
4. In the client, connect to the server (`/connect address:port`) and enter your slot name.

## Playing on DuckStation

1. Start a **new game** in DuckStation.
2. Open the Archipelago Launcher and click **Crash Bandicoot DuckStation Client**. It finds DuckStation by itself
   (start them in any order) and says `Crash Bandicoot (NTSC-U) found.` once the game has booted.
3. In the client, connect to the server (`/connect address:port`) and enter your slot name.

`/duckstation` in the client shows the connection. If DuckStation runs as administrator, run the client as
administrator too. Closing DuckStation or resetting the game is fine: the client waits and picks the game up again
once it has booted, and items you received meanwhile are applied once.

Keep the client running while you play: it handles map progress, gems, keys and level shuffle live.
Items resync from the server every poll. Avoid loading save states in the middle of a level: a state with
different gems can look like a new gem to the client.
