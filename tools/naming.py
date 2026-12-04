"""Check registries against the published schema and naming policy."""

import csv
import json
import re


def check_naming(root):
    def records(path):
        with (root / path).open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream, delimiter=";"))

    issues = []
    contracts = root / "contracts/brsccp/v1"
    layout = json.loads((contracts / "csv-layout.json").read_text(encoding="utf-8"))
    schema = json.loads((contracts / "schema.json").read_text(encoding="utf-8"))
    fields = records("contracts/brsccp/v1/fields.csv")
    known = set(layout["main"] + layout["shifts"])
    for field in fields:
        name = field["CSV"]
        if name not in known:
            issues.append("Unknown CSV field: " + name)
        path = field["JSON"].replace("[]", "").split(".")
        if len(path) == 2 and path[0] in schema["properties"]:
            group = schema["properties"][path[0]]
            if path[1] not in group.get("items", group)["properties"]:
                issues.append("Unknown JSON field: " + field["JSON"])
    if known != {item["CSV"] for item in fields}:
        issues.append("Incomplete field register")
    api = records("config/architecture/public_api.csv")
    for item in api:
        if item["status"] not in {"Действует", "Целевой"} or not all(item.values()):
            issues.append("Incomplete API record: " + item["symbol"])
        if item["component"] == "R" and not re.fullmatch(
            r"[a-z][a-z0-9_]*", item["symbol"]
        ):
            issues.append("R symbol: " + item["symbol"])
    for name in ("NAMING.md", "glossary.md"):
        if not (root / "docs/00-project" / name).is_file():
            issues.append("Missing " + name)
    return issues
