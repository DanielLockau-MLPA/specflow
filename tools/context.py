# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Bounded context slice around a model element (WR-025).

The element, its connected neighbours up to `depth` links away (either direction), the scenarios tagged with any of them,
and the decisions that name them. Computed on demand from the model; nothing is stored. The result is capped so a focused
task never receives the whole model; truncation is reported.

Usage: uv run python tools/context.py SR-004 [--depth 2] [--json]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import specflow_core as core
import tracecheck

MAX_DEPTH = 3
MAX_ELEMENTS = 40
SNIPPET = 200


def _snippet(text):
    flat = " ".join(text.split())
    return flat if len(flat) <= SNIPPET else flat[:SNIPPET - 1] + "…"


def build(element, depth=1, max_elements=MAX_ELEMENTS, ws=None):
    ws = ws or core.Workspace()
    depth = max(0, min(int(depth), MAX_DEPTH))
    info, links, allocated = tracecheck.load_model()
    if element not in info:
        raise core.Rejected(f"unknown element ID: {element}")
    adjacent = {}
    for a, verb, b in links:
        adjacent.setdefault(a, []).append((b, verb, "out"))
        adjacent.setdefault(b, []).append((a, verb, "in"))
    seen, frontier, found = {element: 0}, [element], []
    for distance in range(1, depth + 1):
        following = []
        for node in frontier:
            for other, verb, direction in sorted(adjacent.get(node, ())):
                if other not in seen:
                    seen[other] = distance
                    following.append(other)
                    found.append((other, distance, node, verb, direction))
        frontier = following
    hidden = 0
    elements = []
    for eid, distance, via, verb, direction in found:
        name, doc = info.get(eid, (eid, ""))
        if not core.visible_element(eid, name, doc, ws):
            hidden += 1
            continue
        relation = f"{via} {verb} {eid}" if direction == "out" else f"{eid} {verb} {via}"
        elements.append({"id": eid, "kind": eid.split("-")[0], "name": name, "distance": distance, "relation": relation,
                         "text": _snippet(doc)})
    truncated = len(elements) > max_elements
    elements = elements[:max_elements]
    name, doc = info[element]
    if not core.visible_element(element, name, doc, ws):
        raise core.Rejected("content excluded by confidentiality rule")
    shown = {element, *(e["id"] for e in elements)}
    scenarios = sorted(f"{s['file']}:{s['line']} {s['name']}" for s in tracecheck.load_scenarios() if shown & set(s["tags"]))
    decisions = []
    for entry in core._entries(ws):
        named = {a.strip() for a in entry["fields"].get("affected", "").split(",")}
        if named & shown and core.visible_text(f"decisions/{entry['stage']}.md", entry["text"], ws):
            decisions.append({"id": entry["id"], "stage": entry["stage"], "type": entry["fields"].get("type", ""),
                              "status": entry["fields"].get("status", "decided"),
                              "decision": _snippet(entry["fields"].get("decision", "")),
                              "affected": sorted(named & shown)})
    decisions.sort(key=lambda d: int(d["id"].split("-")[1]))
    return {"element": {"id": element, "kind": element.split("-")[0], "name": name, "text": _snippet(doc),
                        "allocated": element in allocated, "orphan": element not in adjacent and element not in allocated},
            "depth": depth, "elements": elements, "scenarios": scenarios[:max_elements], "decisions": decisions[:max_elements],
            "truncated": truncated or len(scenarios) > max_elements or len(decisions) > max_elements,
            "hidden_by_confidentiality": hidden,
            "hint": "read_element gives the full text; raise depth (max 3) or call context on a neighbour to widen the slice."}


def main(argv):
    parser = argparse.ArgumentParser(prog="context", description="Bounded slice of the model around an element.")
    parser.add_argument("element")
    parser.add_argument("--depth", type=int, default=1, help="link hops to include")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        rep = build(args.element, args.depth)
    except core.Rejected as e:
        print(e, file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(rep, indent=2))
        return 0
    e = rep["element"]
    print(f"{e['id']} {e['name']}: {e['text']}")
    for n in rep["elements"]:
        print(f"  [{n['distance']}] {n['relation']}  {n['name']}")
    for s in rep["scenarios"]:
        print(f"  scenario {s}")
    for d in rep["decisions"]:
        print(f"  {d['id']} ({d['stage']}, {d['status']}): {d['decision']}")
    if rep["truncated"]:
        print("  (truncated)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
