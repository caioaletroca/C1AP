# Changelog

# [0.5.0](https://github.com/caioaletroca/C1AP/compare/v0.4.0...v0.5.0) (2026-11-28)


### Bug Fixes

* DuckStation client keeps the slot data ([ac75f35](https://github.com/caioaletroca/C1AP/commit/ac75f35dead3bd3c37413bd9cb611545c2accef0))
* DuckStation client notices a game reset ([9541b70](https://github.com/caioaletroca/C1AP/commit/9541b70aa254f8dabd4a80836e8a60c1b7b35b4d))
* DuckStation client writes a log file like the BizHawk client ([3496f5f](https://github.com/caioaletroca/C1AP/commit/3496f5ff1ed3e98b02a7655bd18ced02cac5ccdd))


### Features

* DuckStation client ([57abde6](https://github.com/caioaletroca/C1AP/commit/57abde6c49d629fc56e63e8d0f0e0ec4b63ec869))

# [0.4.0](https://github.com/caioaletroca/C1AP/compare/v0.3.0...v0.4.0) (2026-11-28)


### Bug Fixes

* trap clock ran at about a third of real time ([415a0a9](https://github.com/caioaletroca/C1AP/commit/415a0a901eb57f96a0e3a346ca92b2333e4fe69f))
* Upside Down Trap hooks the camera's sin/cos instead of writing the roll ([a5a007e](https://github.com/caioaletroca/C1AP/commit/a5a007e51c0205516f973a5f80b4d25b53ef8ce2))


### Features

* queue traps and run them one at a time, only in levels ([442cb19](https://github.com/caioaletroca/C1AP/commit/442cb19dce460055cf8bacc60f50f5113b155e58))
* timed traps (No Lives, Upside Down, Reverse Controls, Button Swap) ([a653b19](https://github.com/caioaletroca/C1AP/commit/a653b19d74f00d32e651eedf370517e22857a0af))
* traps last 30 seconds by default ([153b1ff](https://github.com/caioaletroca/C1AP/commit/153b1fff625913ccec9ba511b8011ecb24594150))

# [0.3.0](https://github.com/caioaletroca/C1AP/compare/v0.2.0...v0.3.0) (2026-11-28)


### Bug Fixes

* Crash object pointer and bonus round exits (round 8) ([973d77a](https://github.com/caioaletroca/C1AP/commit/973d77af467374c94ecf91c9655fbb0d312b0a1b))
* The Lost City has 26 boxes (the game's own table) ([3c3ae7a](https://github.com/caioaletroca/C1AP/commit/3c3ae7ab51c969a4e6b7a48ff3bc3545a1c83185))


### Features

* bonus round cleared checks ([1b4b729](https://github.com/caioaletroca/C1AP/commit/1b4b729f9b92c7eb0e2980ab7a0ebccc354d262d))
* in-level filler, bonus round, box and life count checks ([e688dee](https://github.com/caioaletroca/C1AP/commit/e688dee17c0addc99671e9412def9fbdd3524db8))

# [0.2.0](https://github.com/caioaletroca/C1AP/compare/v0.1.0...v0.2.0) (2026-11-22)


### Features

* Death Link sends every death, add No Lives Trap ([a8306d8](https://github.com/caioaletroca/C1AP/commit/a8306d84a0c6c1b24673c6c9fe138889919b8cdf))

## 0.1.0 (2026-11-22)

- World: level completes, gems and keys as checks; Map Progress, colored gems, keys, clear gems and filler as items.
- Options: goal (cortex / all_gems), level shuffle, gem checks, starting nodes, death link (not reliable yet).
- BizHawk client: level shuffle, checks, items, map progress, keys and filler, all verified live in BizHawk
  (see `tools/VERIFY.md`).
- Gems follow map nodes: the check counts for the level played; colored-node bits are held until their check.
- Universal Tracker support through slot data.
