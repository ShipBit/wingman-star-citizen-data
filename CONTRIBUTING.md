# Contributing Star Citizen data

A useful change starts with a reproducible observation. For example, “On PTU build X the hull warning
repeats while health stays below 20%” gives another player something specific to check. A small synthetic
example is enough to get started without the game.

## Choose a file

| Observation | Where to start |
| --- | --- |
| A line in `Game.log` changed | Find the corresponding rule in [instructions.json](gamelog/instructions.json). Keep its ID. Test a matching line and a similar line that should be ignored. Update the release notes and record builds actually checked. |
| An item or vehicle name is missing | Run `python gamelog/tools/build_item_names.py --help`. Use the matching English `global.ini`, build number and next revision. Write to a temporary file first. Without `--sc-bridge`, the GUID table will be empty. Compare all three name tables before replacing [item_names.json](gamelog/item_names.json). |
| An existing warning needs different timing or wording | Edit the corresponding entry in [events.json](telemetry/events.json). Keep the existing IDs, parameter keys, numeric types and units. |
| A single value changes or crosses a threshold | Try a [field rule](#field-rule-reference) in the `rules` array. |
| A new SDK field is missing | [Check the schema](#review-an-sdk-update) before relying on the field. |

For changes involving several frames or sources beyond what a rule can express, include a short example
with the expected result in a [Core issue](https://github.com/ShipBit/wingman-ai/issues). The reader,
normalization and built-in event logic live in Core under `services/sc_telemetry/`.

## Check a change

Run commands from this repository's root. Fetch the latest base and increase the positive integer
`revision` of each changed data file above its published value. Each file has its own sequence.
Keep the published paths and format stable. Check compatibility before raising `minimum_reader_version`
for log instructions or `minimum_core_version` for telemetry.

```sh
git fetch origin main
python tools/check_data.py origin/main
```

This checks the two Game.log files and the events file against the base, including duplicate JSON keys
and revision increases. CI also loads them with the loaders of Core's production release (`main`) and of
`develop` (`tools/check_core.py`): every Core that downloads a file must accept it. For full rule validation, use a sibling [Wingman AI](https://github.com/ShipBit/wingman-ai)
checkout called `wingman-ai` with `services/sc_telemetry/field_events.py` present. Activate its Python
environment. The [CI workflow](.github/workflows/check-data.yml) lists the minimal replay dependencies.
The inspector below uses the Core environment including gRPC.

```sh
PYTHONPATH=../wingman-ai python tools/replay.py ../wingman-ai
```

In PowerShell use the following in a fresh terminal with the same environment active.

```powershell
$env:PYTHONPATH = (Resolve-Path ../wingman-ai).Path
python tools/replay.py ../wingman-ai
```

Replay loads the log instructions, name tables, events and any local `telemetry/schema.json`.
It runs the Core fixtures and any `telemetry/fixtures/*.jsonl.gz` through the evaluator.
A successful exit means the files loaded and replay completed. Check the actual event IDs and timing
separately with the inspector. Until the reader reaches Core's `develop` branch, CI can pass with a
notice that it skipped replay. Mention which checks ran in the PR.

## Field rule reference

The built-in `events` list has a fixed set of IDs. A built-in report can reuse placeholders from its
original text and suggest a cooldown of 0–86400 seconds. The `holds` pairs give on and off delays in
seconds. Keep `shields_low` below `shields_rearm`.

Add custom reports to `rules`. They cannot run commands. Keep the events file within 1 MiB and the
list within 100 rules. Core gives the list 3 ms per frame and resets rules it cannot evaluate in time.

| Key | Meaning |
| --- | --- |
| `id` | Unique, stable ID matching `^field\.[a-z][a-z0-9_]{0,62}$`. |
| `group` | One of `telemetry_combat`, `telemetry_ship_alerts`, `telemetry_flight`, `telemetry_survival`, `telemetry_body`, `telemetry_wallet`. Check the corresponding skill setting when testing speech. |
| `path` | Up to ten dot-separated names ending in a scalar. Core checks normalized state first, then the protobuf response, e.g. `vehicle.health` or `vehicle.state.health`. Omit `state.` and `raw.` prefixes. Repeated fields, array indexes and whole messages are unsupported. |
| `trigger`, `value`, `rearm` | Choose one row below. Use numbers for thresholds and the field's own units. |
| `when` (optional) | A single condition such as `{"path":"vehicle.landed","op":"eq","value":false}`. Use `eq`, `ne`, `gt` or `lt` and a compatible number, boolean or string. |
| `hold_s` (optional) | 0–60 seconds, default 0. The condition must persist until a sample confirms the delay. |
| `cooldown_s` | 5–86400 seconds. A trigger during cooldown is consumed. There is no delayed report. |
| `text` | 1–300 printable characters. `{value}` and `{enum}` insert the value as text. For numbers, `{integer}` rounds and `{percent}` rounds after multiplying by 100. Include the % sign yourself. Format specifiers and arbitrary expressions are unsupported. |

| Trigger | Required parameters and behavior |
| --- | --- |
| `changes` | Omit `value` and `rearm`. Each change restarts the hold timer. |
| `becomes` | Enter the specified `value` (number, string or boolean). Staying there does not repeat the report. |
| `crosses_below` | First observe a number at or above `rearm`, then one strictly below `value`. Set `rearm` higher than `value`. |
| `crosses_above` | First observe a number at or below `rearm`, then one strictly above `value`. Set `rearm` lower than `value`. |

The first sample sets a baseline silently. A missing value or a false or missing `when` condition
resets tracking, including the hold and arming state. Some normalized fields have defaults. If absence
matters, check the raw field or a presence flag such as `vehicle.instruments.altitude_sent`.

## Try a hull warning offline

This example uses a temporary copy of the package. Save the Python block as `../try_hull.py` and run
`python ../try_hull.py` from the data root. Use fresh filenames. The script creates two files beside
the repository and leaves the published data unchanged.

```python
import gzip
import json
from pathlib import Path

events = json.loads(Path("telemetry/events.json").read_bytes())
events["rules"] = [{
    "id": "field.hull_low", "group": "telemetry_combat",
    "path": "vehicle.health", "trigger": "crosses_below",
    "value": 0.2, "rearm": 0.4, "hold_s": 1, "cooldown_s": 60,
    "text": "Hull at {percent}%"
}]
with open("../hull-events.json", "x", encoding="utf-8") as target:
    json.dump(events, target)

samples = [(0, .8), (1, .2), (2, .19), (3, .18), (4, .17),
           (5, .4), (6, .1), (7, .1), (64, .1), (65, .4), (66, .1), (67, .1)]
with gzip.open("../hull.jsonl.gz", "xt", encoding="utf-8") as target:
    for sequence, (seconds, health) in enumerate(samples, 1):
        frame = {"header": {"sequence": sequence},
                 "game": {"state": "GAME_STATE_IN_GAME"},
                 "vehicle": {"state": {"health": health}}}
        target.write(json.dumps({"t": 1000 + seconds, "frame": frame}) + "\n")
```

```sh
python ../wingman-ai/scripts/sc_telemetry_inspect.py --replay ../hull.jsonl.gz --events ../hull-events.json
```

Expect `field.hull_low` only at frames **4** and **12**. Exactly 20% is silent. The first second
below 20% ends at frame 4. Recovery to 40% arms the rule again, but frame 8 is inside the cooldown.
Frame 9 stays silent even after cooldown expires. A fresh recovery and drop produce the second report.
To check a proposed package, pass `--events telemetry/events.json` instead. The inspector uses Core's
bundled schema, so check new schema paths with the repository replay too.

## Check LIVE and PTU

Record results separately for each channel and game build. The [4.10.2 field notes](telemetry/research/TELEMETRY_REPORT.md)
are useful test ideas. Mark untested cases explicitly when reporting 5.0 results.

Enable Game Telemetry in the game options. Run the inspector on the same machine as the game.
Keep the port local. Enter the passphrase at the prompt. Stop with Ctrl+C.

```sh
python ../wingman-ai/scripts/sc_telemetry_inspect.py --port 2942 --events telemetry/events.json
```

Compare the game's own viewer with the inspector's gauges and event IDs. Use Wingman for
speech, setup and input checks. The inspector never sends actions.

- [ ] Check the menu, spawn, seat change, exit to menu and reconnect. A connected menu can be silent.
      Look for live frames after spawning and stale or repeated reports after changing seats.
- [ ] Regenerate the passphrase and reconnect with the new one. Record the status transitions only.
      If using optional file setup, check which settings survive a game restart.
- [ ] Compare hull and shield readings before damage, during recovery and after a second drop.
      Check zero and absent fuel or altitude separately.
- [ ] Start, finish and abort quantum travel. Compare destination, ETA and the point at which the jump clears.
- [ ] Track a contract, change objectives and stop tracking. Check frames with only a revision between
      detail updates. Compare location, jurisdiction and CrimeStat changes with the game.
- [ ] With both sources enabled, check that a reward seen in telemetry and Game.log is spoken once.
      For an optional input check, deliberately request a harmless action in a safe situation.
      Check cancellation and confirm that a report alone never sends input.

## Share a reproduction

If you need to inspect a transition locally, choose a **new private path outside every checkout**.
The following example assumes the parent directory is private.

```sh
python ../wingman-ai/scripts/sc_telemetry_inspect.py --record ../private-flight.jsonl.gz
python ../wingman-ai/scripts/sc_telemetry_inspect.py --replay ../private-flight.jsonl.gz --events telemetry/events.json
```

1. Find the smallest interval that includes the baseline, trigger, hold and recovery. Each gzip-compressed
   JSON line contains `t` (arrival time in seconds) and `frame` (the raw response).
2. Build a fresh example using only the necessary fields, like the [hull example](#try-a-hull-warning-offline).
   Use synthetic values and sequence numbers. Preserve relative timing and replace absolute timestamps.
   Omit handles, IDs, positions, balances, contract text and any unrelated free text.
3. Replay the example and compare the event IDs and relative times with the original. Inspect every
   decompressed line before sharing. Leave raw recordings, logs, config files, backups and secrets private.
4. Include the synthetic steps or a cleared minimal `telemetry/fixtures/*.jsonl.gz` in the PR.
   Give the channel, build, SDK tag, Core version, data revisions, expected and observed frames,
   checks run and anything still unverified. For a log rule, include sanitized matching and nonmatching lines.

## Review an SDK update

The [SDK workflow](.github/workflows/sdk.yml) runs daily or on demand. It checks the latest
[CIG SDK release](https://github.com/cig-oss/starcitizen-sdk/releases) and uploads a
`telemetry-review` artifact for review. Publishing to `main` is a separate step.

1. Match the checkout to the exact release tag. To reproduce a build locally, use a separate Python
   environment for the generator. Substitute the actual path and tag, and add `--build` with the game
   build number if known.

   ```sh
   python -m pip install grpcio-tools==1.76.0
   python tools/build_schema.py ../starcitizen-sdk-sc-5.0.4 sc-5.0.4
   ```

2. Start from the latest published `telemetry/schema.json` when one exists. The generator reads it
   to advance the revision and preserve previously published fields whose tags were reserved.
   It exits early for the same SDK tag. An empty output directory starts at revision 1.
3. Review the proto diff, package, field numbers and types, enum values, RPCs and release metadata.
   Check the copied `LICENSE` and `NOTICE` and confirm redistribution terms before proposing publication.
   The SHA-256 digest checks integrity only.
4. Switch back to the Core environment. Run [the checks](#check-a-change) with the candidate schema
   in place. Replay validates compatibility with Core's bundled descriptor. Built-in events still use
   that bundled descriptor. Check new fields in the skill view and record results from LIVE and PTU.
   List any rules that depend on the new schema so reviewers can test the pair together.

## Correct a published revision

Core checks for telemetry updates every 30 minutes and activates validated downloads on connection.
After three consecutive schema decoding failures it falls back to the bundled view and remembers
the rejected revision.

Restore the last working content **with a revision higher than every published revision of that file**.
For example, if revision 8 broke a rule, publish the contents of 7 as 9. A plain revert to 7 leaves
installations that cached 8 unchanged. For a schema correction keep its descriptor, checksum, release
metadata and source files together. Recheck dependent rules and advance their revision if changed.
Run the checks again, explain what failed in the PR and verify the corrected behavior after refresh
and reconnect.
