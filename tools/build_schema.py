"""Compile a checked-out CIG SDK into a versioned descriptor for review."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from google.protobuf import descriptor_pb2, descriptor_pool

API = "sc/game/telemetry/v1/api.proto"


def _wire(field):
    """A field as it is read: everything but the options CIG may change within v1 (`deprecated`)."""
    copy = descriptor_pb2.FieldDescriptorProto()
    copy.CopyFrom(field)
    copy.options.ClearField("deprecated")
    if not copy.options.ListFields():
        copy.ClearField("options")
    return copy


def preserve_fields(old, new):
    """Retain removed fields only when explicitly reserved. Reject reused tags.

    Within v1 a patch "can add fields, deprecate fields and reserve the numbers of removed fields" (SCHEMAS.md):
    deprecation is not a change, a reserved removal is kept in the union, anything else needs a person."""
    messages = {m.name: m for m in new}
    for previous in old:
        current = messages.get(previous.name)
        if current is None:
            raise ValueError(f"review removal of message {previous.name}")
        names = {field.name: field for field in current.field}
        for field in previous.field:
            if field.name in names:
                if _wire(names[field.name]) != _wire(field):
                    raise ValueError(f"review changed field {previous.name}.{field.name}")
                continue
            n = field.number
            if field.HasField("oneof_index") or any(f.number == n for f in current.field):
                raise ValueError(f"review removal of {previous.name}.{field.name}")
            reservation = next((r for r in current.reserved_range if r.start <= n < r.end), None)
            if reservation is None:
                raise ValueError(f"review removal of {previous.name}.{field.name}: its number is not reserved")
            start, end = reservation.start, reservation.end
            current.reserved_range.remove(reservation)
            if start < n:
                current.reserved_range.add(start=start, end=n)
            if n + 1 < end:
                current.reserved_range.add(start=n + 1, end=end)
            if field.name in current.reserved_name:
                current.reserved_name.remove(field.name)
            current.field.add().CopyFrom(field)
        preserve_fields(previous.nested_type, current.nested_type)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sdk", type=Path)
    parser.add_argument("release")
    parser.add_argument("--out", type=Path, default=Path("telemetry"))
    parser.add_argument("--build", default="unknown")
    args = parser.parse_args()
    if not re.fullmatch(r"sc-5\.\d+\.\d+", args.release):
        parser.error("review new major versions manually")
    target = args.out / "schema.json"
    old = json.loads(target.read_bytes()) if target.exists() else {}
    if args.release == old.get("sdk_release"):
        return
    root = args.sdk / "crates/sc-telemetry-proto/proto"
    with tempfile.TemporaryDirectory() as tmp:
        desc = Path(tmp) / "schema.desc"
        subprocess.run([sys.executable, "-m", "grpc_tools.protoc", f"-I{root}",
                        "--include_imports", f"--descriptor_set_out={desc}", API], check=True)
        files = descriptor_pb2.FileDescriptorSet.FromString(desc.read_bytes())
    if old:
        previous = descriptor_pb2.FileDescriptorSet.FromString(base64.b64decode(old["descriptor"]))
        by_name = {f.name: f for f in files.file}
        for file in previous.file:
            preserve_fields(file.message_type, by_name[file.name].message_type)
    pool = descriptor_pool.DescriptorPool()
    for file in files.file:
        if file.package != "sc.game.telemetry.v1":
            raise ValueError("review package change")
        pool.AddSerializedFile(file.SerializeToString())
    raw = files.SerializeToString()
    package = dict(format_version=1, revision=old.get("revision", 0) + 1,
                   schema_package="sc.game.telemetry.v1", sdk_release=args.release,
                   game_build=args.build, minimum_core_version="3.3.0",
                   descriptor=base64.b64encode(raw).decode(), sha256=hashlib.sha256(raw).hexdigest())
    proto = args.out / "proto"
    proto.mkdir(parents=True, exist_ok=True)
    for name in ("NOTICE", "LICENSE"):
        shutil.copyfile(args.sdk / name, proto / name)
    for file in files.file:
        dest = proto / file.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / file.name, dest)
    (proto / "README.md").write_text(
        f"Unchanged Star Citizen SDK sources from {args.release}. See LICENSE and NOTICE here.\n"
        "The compiled descriptor also preserves previously published fields with reserved tags.\n")
    target.write_text(json.dumps(package, indent=2) + "\n")


if __name__ == "__main__":
    main()
