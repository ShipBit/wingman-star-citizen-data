# Wingman AI: Star Citizen data

The data [Wingman AI Core](https://github.com/ShipBit/wingman-ai) downloads to stay current with Star Citizen between
its own releases. Star Citizen changes its log wording, item names and telemetry far more often than Wingman ships, so
these files live here and Core checks for newer revisions while it runs.

Contributions are welcome. The [contributing guide](CONTRIBUTING.md) covers
[testing a rule offline](CONTRIBUTING.md#try-a-hull-warning-offline),
[checking LIVE and PTU](CONTRIBUTING.md#check-live-and-ptu) and
[updating the SDK](CONTRIBUTING.md#review-an-sdk-update).

## What is here

| Path | What | Read by Core |
|---|---|---|
| `gamelog/instructions.json` | The rules that turn `Game.log` lines into events (missions, trades, zones, hangar, …) | `services/sc_gamelog/rules.py` |
| `gamelog/item_names.json` | In-game names for the item class names and GUIDs the log contains | `services/sc_gamelog/item_names.py` |
| `gamelog/tools/build_item_names.py` | Builds `item_names.json` from the game's localization (and optional item records) | — |
| `telemetry/events.json` | Built-in event parameters and [field rules](CONTRIBUTING.md#field-rule-reference) for Wingman 3.3 | `services/sc_telemetry/field_events.py` |
| `telemetry/research/` | Mallachi's field test of the telemetry stream (Star Citizen 4.10.2) and the tools from it | — |

## The paths are an API

Core downloads these files from `raw.githubusercontent.com/ShipBit/wingman-star-citizen-data/main/<path>`. Released
versions of Core can keep reading these files for years.

- Never move or rename a file Core reads. Add a new one instead.
- Raise `revision` with every change. Core only replaces what it has when a download validates and carries a higher
  revision.
- Keep a file valid for every Core version that reads it. A file can name the oldest Core it needs
  (`minimum_reader_version` in `instructions.json`).

Until every Core reads from here, the two Game.log files are also kept current at their old location in
`Diftic/wingman-ai` (`skills/sc_log_reader/updates/`).

## History

Imported with their history from Mallachi's repositories `Diftic/wingman-ai` (`skills/sc_log_reader/updates/`) and
`Diftic/wingman-skills` (`sc_log_reader/tools/build_item_names.py`, branch `feat/sc-telemetry`: `sc_telemetry/`).

## Licence

GPL-3.0, like Wingman AI Core. See [LICENSE](LICENSE). Star Citizen® is a trademark of Cloud Imperium Games. This
project is independent and neither endorsed nor supported by Cloud Imperium Games or Roberts Space Industries.

## Checking a change

Run `python3 tools/check_data.py origin/main` from the repository root before opening a PR.
The check compares parsed files, so whitespace changes alone do not require a new revision.
For semantic validation and fixture replay, follow the [Core checks](CONTRIBUTING.md#check-a-change).
Keep raw recordings, game logs and passphrases private.
