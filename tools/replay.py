"""Run from the data root with the matching Wingman Core checkout on PYTHONPATH."""
import gzip
import json
from pathlib import Path
import sys

from services.sc_gamelog.reader import Instructions
from services.sc_gamelog.item_names import _Table
from services.sc_telemetry.handler import Handler
from services.sc_telemetry.schema import message_classes
from services.sc_telemetry.field_events import EventData
from services.sc_telemetry.updates import load_schema, package

Instructions.load(Path("gamelog/instructions.json").read_bytes())
_Table.load(Path("gamelog/item_names.json").read_bytes())
schema = Path("telemetry/schema.json")
response = load_schema(schema.read_bytes()).response if schema.exists() else message_classes()[1]
data = package(Path("telemetry/events.json").read_bytes())
EventData(data, response)
fixtures = Path(sys.argv[1]) / "tests/star_citizen/sc_telemetry_fixtures"
paths = [*fixtures.glob("*.jsonl.gz"), *Path("telemetry/fixtures").glob("*.jsonl.gz")]
if not paths:
    raise ValueError("No recorded telemetry fixtures found")
for path in paths:
    events = EventData(data, response)
    handler = Handler(events)
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            t, frame = row["t"], row["frame"]
            handler.update(frame, t)
            events.evaluate(handler.latest, frame, t)
