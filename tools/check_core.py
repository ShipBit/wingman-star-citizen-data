"""Load the published data with a Wingman Core checkout's own loaders, as that Core will after a download.

Run from the data root with the Core checkout on PYTHONPATH and its path as the argument. A Core without the 3.3
telemetry reader checks the Game.log files only: those are what it downloads.
"""
from pathlib import Path
import sys

from services.sc_gamelog.item_names import _Table
from services.sc_gamelog.reader import Instructions

core = Path(sys.argv[1])
Instructions.load(Path("gamelog/instructions.json").read_bytes())
_Table.load(Path("gamelog/item_names.json").read_bytes())
if (core / "services/sc_telemetry/field_events.py").exists():
    from services.sc_telemetry.field_events import EventData
    from services.sc_telemetry.schema import message_classes
    from services.sc_telemetry.updates import load_schema, package

    schema = Path("telemetry/schema.json")
    response = load_schema(schema.read_bytes()).response if schema.exists() else message_classes()[1]
    EventData(package(Path("telemetry/events.json").read_bytes()), response)
print(f"Core at {core}: the data loads")
