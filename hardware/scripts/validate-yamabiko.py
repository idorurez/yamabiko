#!/usr/bin/env python3
"""Validate generated Yamabiko KiCad files without KiCad.

Checks: s-expression syntax of every KiCad file, schematic net labels match
the design data, PCB pad nets match the design data, every schematic
component exists on the PCB. This is not ERC or DRC.
"""
from __future__ import annotations
import pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import importlib.util
spec = importlib.util.spec_from_file_location(
    "gen", pathlib.Path(__file__).resolve().parent / "generate-yamabiko.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)
HW = gen.HW

def parse_sexp(text: str):
    tokens = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', text)
    pos = 0
    def parse():
        nonlocal pos
        tok = tokens[pos]; pos += 1
        if tok == "(":
            out = []
            while tokens[pos] != ")":
                out.append(parse())
            pos += 1
            return out
        if tok.startswith('"'):
            return tok[1:-1]
        return tok
    tree = parse()
    assert pos == len(tokens), f"trailing tokens: {len(tokens) - pos}"
    return tree

def find_all(tree, head):
    if isinstance(tree, list):
        if tree and tree[0] == head:
            yield tree
        for item in tree:
            yield from find_all(item, head)

errors = []
files = [HW / "yamabiko.kicad_sch", HW / "yamabiko.kicad_pcb",
         HW / "lib/yamabiko.kicad_sym"] + sorted((HW / "lib/yamabiko.pretty").glob("*.kicad_mod"))
trees = {}
for f in files:
    try:
        trees[f.name] = parse_sexp(f.read_text())
        print(f"sexp ok: {f.relative_to(HW)}")
    except Exception as e:
        errors.append(f"{f.name}: {e}")

# schematic labels vs design data
sch = trees["yamabiko.kicad_sch"]
labels = sorted(node[1] for node in find_all(sch, "label"))
expected_labels = sorted(net for c in gen.COMPONENTS for net in c["pin_nets"].values())
if labels != expected_labels:
    errors.append(f"schematic labels mismatch: {len(labels)} labels, {len(expected_labels)} expected")
else:
    print(f"schematic labels ok: {len(labels)} pin labels")

# PCB pad nets vs design data
pcb = trees["yamabiko.kicad_pcb"]
pcb_refs = {}
for fp in find_all(pcb, "footprint"):
    ref = None
    for prop in find_all(fp, "property"):
        if len(prop) > 2 and prop[1] == "Reference":
            ref = prop[2]
    if ref:
        pads = {}
        for pad in fp:
            if isinstance(pad, list) and pad and pad[0] == "pad" and len(pad) > 1 and pad[1]:
                for item in pad:
                    if isinstance(item, list) and item and item[0] == "net":
                        pads.setdefault(pad[1], set()).add(item[2])
        pcb_refs[ref] = pads
for c in gen.COMPONENTS:
    if c["ref"] not in pcb_refs:
        errors.append(f"PCB missing {c['ref']}")
        continue
    for pin, net in c["pin_nets"].items():
        got = pcb_refs[c["ref"]].get(pin, set())
        if got != {net}:
            errors.append(f"PCB {c['ref']} pad {pin}: nets {got}, expected {net}")
print(f"pcb footprints: {len(pcb_refs)} (incl. mounting holes)")
segs = list(find_all(pcb, "segment"))
print(f"routed segments: {len(segs)} (LED ring chain only)")
zones = list(find_all(pcb, "zone"))
print(f"zones: {len(zones)} (GND, both layers, unfilled until KiCad refill)")

if errors:
    print("\nFAIL:")
    for e in errors:
        print(" -", e)
    sys.exit(1)
print("\nAll checks passed. Note: this is not KiCad ERC/DRC.")
