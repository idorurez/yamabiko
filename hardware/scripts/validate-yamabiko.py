#!/usr/bin/env python3
"""Validate generated Yamabiko KiCad files without KiCad.

Checks: s-expression syntax of every KiCad file, KiCad load-format rules
(symbol unit naming, lib_id resolution, instance pin match, uuid uniqueness,
PCB net references, footprint/lib-table resolution, project file), schematic
wiring matches the design data (union-find connectivity proof, no shorts,
no-connect flags, junction placement), PCB pad nets match the design data,
every schematic component exists on the PCB. This is not ERC or DRC.
"""
from __future__ import annotations
import json, pathlib, re, sys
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

# schematic file structures (wired design: wires + junctions + no-connects)
sch = trees["yamabiko.kicad_sch"]
if list(find_all(sch, "label")):
    errors.append("schematic must be fully wired (no net labels)")
file_wires = []
for w in find_all(sch, "wire"):
    pts = next(c for c in w[1:] if isinstance(c, list) and c and c[0] == "pts")
    file_wires.append([gen._rk((float(p[1]), float(p[2])))
                       for p in pts[1:] if isinstance(p, list) and p and p[0] == "xy"])
file_junctions = set()
for j in find_all(sch, "junction"):
    at = next(c for c in j[1:] if isinstance(c, list) and c and c[0] == "at")
    file_junctions.add(gen._rk((float(at[1]), float(at[2]))))
file_noconns = set()
for n in find_all(sch, "no_connect"):
    at = next(c for c in n[1:] if isinstance(c, list) and c and c[0] == "at")
    file_noconns.add(gen._rk((float(at[1]), float(at[2]))))
print(f"schematic file: {len(file_wires)} wires, {len(file_junctions)} junctions, "
      f"{len(file_noconns)} no-connects, 0 labels")

# KiCad load-format rules kicad-cli rejects outright (found via real KiCad 10):
# wires are strictly 2-point segments, and symbol units other than _0_1 hold
# pins only (no graphic items, no "polygon" token in symbol defs at all).
bad_wires = [w for w in file_wires if len(w) != 2]
if bad_wires:
    errors.append(f"schematic: {len(bad_wires)} wire(s) not 2-point segments, "
                  f"e.g. {bad_wires[0]} (KiCad refuses to load)")
for node in find_all(sch, "lib_symbols"):
    for _sym in node[1:]:
        if not (isinstance(_sym, list) and _sym and _sym[0] == "symbol"):
            continue
        for _unit in _sym[1:]:
            if not (isinstance(_unit, list) and _unit and _unit[0] == "symbol"):
                continue
            _uname = _unit[1].strip('"')
            for _item in _unit[1:]:
                if isinstance(_item, list) and _item and _item[0] == "polygon":
                    errors.append(f"schematic symbol {_sym[1]}: polygon graphic "
                                  f"(KiCad symbol parser rejects it)")
                if (isinstance(_item, list) and _item and _uname.endswith("_1_1")
                        and _item[0] in ("polyline", "rectangle", "circle", "arc")):
                    errors.append(f"schematic symbol {_sym[1]}: graphic {_item[0]} "
                                  f"in pin unit {_uname} (KiCad refuses to load)")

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

# --- KiCad load-format rules (things that stop KiCad opening the files) ---
def direct(node, head):
    return [c for c in node[2:] if isinstance(c, list) and c and c[0] == head] \
        if isinstance(node, list) and len(node) > 2 and isinstance(node[1], str) \
        else [c for c in node[1:] if isinstance(c, list) and c and c[0] == head]

UNIT_RE = re.compile(r"^(.+)_(\d+)_(\d+)$")

def check_lib_defs(owner, defs, want_prefix):
    """Parents 'lib:Name' (embedded) or 'Name' (library); children 'Name_u_v'
    with no library prefix. Returns {parent_name: set(pin numbers)}."""
    pin_map = {}
    for d in defs:
        pname = d[1]
        has_prefix = ":" in pname
        if has_prefix != want_prefix:
            errors.append(f"{owner}: parent symbol name {pname!r} "
                          f"{'must' if want_prefix else 'must not'} carry a lib prefix")
        base = pname.split(":", 1)[1] if has_prefix else pname
        children = direct(d, "symbol")
        if not children:
            errors.append(f"{owner}: {pname} has no unit children")
        pins = set()
        for u in children:
            uname = u[1]
            if ":" in uname:
                errors.append(f"{owner}: unit {uname!r} must not carry a lib prefix "
                              f"(KiCad rejects it: invalid symbol unit name prefix)")
            m = UNIT_RE.match(uname)
            if not m or m.group(1) != base:
                errors.append(f"{owner}: unit {uname!r} must be {base}_<unit>_<variant>")
            for pin in find_all(u, "pin"):
                for num in pin:
                    if isinstance(num, list) and num and num[0] == "number":
                        pins.add(num[1])
        pin_map[pname] = pins
    return pin_map

sch_lib = next(find_all(sch, "lib_symbols"))
sch_defs = check_lib_defs("kicad_sch lib_symbols",
                          direct(sch_lib, "symbol"), want_prefix=True)
sym_tree = trees["yamabiko.kicad_sym"]
sym_defs = check_lib_defs("kicad_sym",
                          [c for c in sym_tree[1:]
                           if isinstance(c, list) and c and c[0] == "symbol"],
                          want_prefix=False)
if set(n.split(":", 1)[1] for n in sch_defs) != set(sym_defs):
    errors.append("schematic embedded symbols differ from yamabiko.kicad_sym")
else:
    print(f"symbol defs ok: {len(sch_defs)} embedded, unit names without lib prefix")

# every placed symbol resolves to an embedded def, with matching pins
instances = [n for n in find_all(sch, "symbol")
             if isinstance(n, list) and len(n) > 1 and isinstance(n[1], list)]
for inst in instances:
    lib_id = next((c[1] for c in inst[1:]
                   if isinstance(c, list) and c and c[0] == "lib_id"), None)
    if lib_id not in sch_defs:
        errors.append(f"schematic instance with lib_id {lib_id!r} has no lib_symbols def")
        continue
    want = sch_defs[lib_id]
    got = {c[1] for c in inst[1:]
            if isinstance(c, list) and c and c[0] == "pin"}
    if got != want:
        ref = next((c[2] for c in find_all(inst, "property")
                    if len(c) > 2 and c[1] == "Reference"), "?")
        errors.append(f"schematic {ref} ({lib_id}): pins {sorted(got)} != def {sorted(want)}")
print(f"schematic instances ok: {len(instances)} placed, lib_id + pins resolve")

# placement rule: symbols are never rotated (angle must be 0; mirrored pin
# order is handled by dedicated defs, not instance rotation), and no symbol
# body may cover a wire (checked in the geometry section below).
for inst in instances:
    _at = next((c for c in inst[1:] if isinstance(c, list) and c and c[0] == "at"), None)
    _ref = next((c[2] for c in find_all(inst, "property")
                 if len(c) > 2 and c[1] == "Reference"), "?")
    if _at is not None and len(_at) > 3 and float(_at[3]) != 0.0:
        errors.append(f"schematic {_ref}: symbol rotated {float(_at[3])} deg (rule: no rotated symbols)")

# wiring proof: union-find over file wires + expected pin positions
inst_ref, inst_pos, inst_flags = {}, {}, {}
for inst in instances:
    lib_id = next((c[1] for c in inst[1:]
                   if isinstance(c, list) and c and c[0] == "lib_id"), None)
    ref = next((c[2] for c in find_all(inst, "property")
                if len(c) > 2 and c[1] == "Reference"), None)
    at = next((c for c in inst[1:]
               if isinstance(c, list) and c and c[0] == "at"), None)
    flags = {c[0]: c[1] for c in inst[1:]
             if isinstance(c, list) and len(c) == 2 and c[0] in ("in_bom", "on_board")}
    inst_ref[ref] = lib_id
    inst_pos[ref] = (float(at[1]), float(at[2]))
    inst_flags[ref] = flags
file_pwr = {}
for inst in instances:
    lib_id = next((c[1] for c in inst[1:]
                   if isinstance(c, list) and c and c[0] == "lib_id"), None)
    if not (lib_id and lib_id.startswith("yamabiko:PWR")):
        continue
    sym = lib_id.split(":", 1)[1]
    ref = next((c[2] for c in find_all(inst, "property")
                if len(c) > 2 and c[1] == "Reference"), None)
    val = next((c[2] for c in find_all(inst, "property")
                if len(c) > 2 and c[1] == "Value"), None)
    x0, y0 = inst_pos[ref]
    cx, cy = gen.PWR_CONN[sym]
    pin = gen._rk((x0 + cx, y0 - cy)) if sym in ("PWR_N", "PWR_S") \
        else gen._rk((x0 + cx, y0 + cy))
    file_pwr[ref] = (val, pin)
    if val not in gen.POWER_NETS:
        errors.append(f"schematic {ref}: power value {val!r} not a power net")
    fl = inst_flags[ref]
    if fl.get("in_bom") != "no" or fl.get("on_board") != "no":
        errors.append(f"schematic {ref}: power symbol must be in_bom/on_board no")
exp_pins = {}   # point -> (ref, num, net)
for c in gen.COMPONENTS:
    for num, net in c["pin_nets"].items():
        x, y, _dx, _dy = gen.sch_pin(c["ref"], num)
        exp_pins.setdefault(gen._rk((x, y)), []).append((c["ref"], num, net))
dupes = {p: v for p, v in exp_pins.items() if len(v) > 1}
for p, v in sorted(dupes.items()):
    if len({net for _, _, net in v}) > 1:
        errors.append(f"schematic: overlapping pins at {p}: {v}")
    # else: stacked same-net pins (shared power pads) share one stub
exp_pins = {p: v[0] for p, v in exp_pins.items()}
for _ref, (_val, _pin) in file_pwr.items():
    if _pin in exp_pins and exp_pins[_pin][2] != _val:
        errors.append(f"schematic: power {_ref} ({_val}) at {_pin} overlaps {exp_pins[_pin]}")
    # same-net coincidence is an intentional bus tap, not an overlap
    exp_pins[_pin] = (_ref, "1", _val)
parent = {}
def find(a):
    parent.setdefault(a, a)
    while parent[a] != a:
        parent[a] = parent[parent[a]]
        a = parent[a]
    return a
def union(a, b):
    parent[find(a)] = find(b)
for poly in file_wires:
    for a, b in zip(poly, poly[1:]):
        union(a, b)
for p in exp_pins:
    parent.setdefault(p, p)
byval = {}
for _ref, (_val, _pin) in file_pwr.items():
    byval.setdefault(_val, []).append(_pin)
for _pins in byval.values():
    for p in _pins[1:]:
        union(_pins[0], p)
nets_at_root, pins_by_net = {}, {}
for p, (_ref, _num, net) in exp_pins.items():
    nets_at_root.setdefault(find(p), set()).add(net)
    pins_by_net.setdefault(net, []).append(p)
for root, nets_here in nets_at_root.items():
    if len(nets_here) > 1:
        errors.append(f"schematic SHORT: {sorted(nets_here)} joined at {root}")
for net, pts in pins_by_net.items():
    if len(pts) < 2:
        if pts[0] not in file_noconns:
            errors.append(f"schematic {net}: single pin at {pts[0]} lacks no-connect")
        for poly in file_wires:
            if pts[0] in poly:
                errors.append(f"schematic {net}: single pin at {pts[0]} is wired")
    else:
        if len({find(p) for p in pts}) > 1:
            errors.append(f"schematic OPEN: {net} spans {len({find(p) for p in pts})} islands")
        for p in pts:
            if p in file_noconns:
                errors.append(f"schematic {net}: wired pin at {p} has no-connect")
print(f"wiring ok: {len(pins_by_net)} nets connected, {len(file_pwr)} power symbols, "
      f"{len([n for n, p in pins_by_net.items() if len(p) < 2])} no-connect nets")

# junctions exactly where 3+ wires/pins meet (file geometry)
fdegree = {}
for poly in file_wires:
    for v in poly:
        fdegree[v] = fdegree.get(v, 0) + 1
for p in exp_pins:
    fdegree[p] = fdegree.get(p, 0) + 1
want_j = {p for p, d in fdegree.items() if d >= 3}
if want_j != file_junctions:
    errors.append(f"schematic junctions: want {len(want_j)}, file has {len(file_junctions)} "
                  f"(missing {sorted(want_j - file_junctions)[:3]}, "
                  f"stray {sorted(file_junctions - want_j)[:3]})")
else:
    print(f"junctions ok: {len(file_junctions)} placed, none missing or stray")

# geometry hygiene: nothing foreign touched (strict interior; edge grazes pass)
file_bodies = {c["ref"]: gen.sch_body(c["ref"]) for c in gen.COMPONENTS}
for ref in file_pwr:
    x0, y0 = inst_pos[ref]
    file_bodies[ref] = (x0 - 2.54, y0 - 2.54, x0 + 2.54, y0 + 2.54)
ref_nets = {}
for c in gen.COMPONENTS:
    ref_nets[c["ref"]] = set(c["pin_nets"].values())
for ref, (val, _pin) in file_pwr.items():
    ref_nets[ref] = {val}
def _in_rect_strict(p, r):
    e = gen._GEOM_EPS
    return r[0] + e < p[0] < r[2] - e and r[1] + e < p[1] < r[3] - e
for poly in file_wires:
    # Net of a 2-point segment = nets of its union-find component (every routed
    # leg touches a pin, so interior corner/via segments resolve correctly;
    # multi-net components are shorts, reported separately above).
    here = nets_at_root.get(find(poly[0]), set())
    _nlabel = "/".join(sorted(n for n in here)) if here else "None"
    for v in poly:
        for ref, rect in file_bodies.items():
            if ref_nets.get(ref, set()).isdisjoint(here) and _in_rect_strict(v, rect):
                errors.append(f"schematic: {_nlabel} vertex {v} inside {ref}")
                break
    for a, b in zip(poly, poly[1:]):
        for p, (_ref, _num, pn) in exp_pins.items():
            if pn not in here and gen._on_interior(p, a, b):
                errors.append(f"schematic: {_ref}.{_num} ({pn}) at {p} on {_nlabel} wire")
                break
        for ref, rect in file_bodies.items():
            if not ref_nets.get(ref, set()).isdisjoint(here):
                continue
            e = gen._GEOM_EPS
            (x1, y1), (x2, y2) = a, b
            if abs(y1 - y2) < 1e-9 and rect[1] + e < y1 < rect[3] - e:
                if min(max(x1, x2), rect[2]) - max(min(x1, x2), rect[0]) > e:
                    errors.append(f"schematic: {_nlabel} wire through {ref}")
                    break
            elif abs(x1 - x2) < 1e-9 and rect[0] + e < x1 < rect[2] - e:
                if min(max(y1, y2), rect[3]) - max(min(y1, y2), rect[1]) > e:
                    errors.append(f"schematic: {_nlabel} wire through {ref}")
                    break
print("geometry ok: no foreign pins, bodies, or junctions touched")

# uuid uniqueness (duplicates corrupt selection/annotation in KiCad)
for name in ("yamabiko.kicad_sch", "yamabiko.kicad_pcb"):
    uuids = [n[1] for n in find_all(trees[name], "uuid")]
    if len(uuids) != len(set(uuids)):
        dupes = sorted({u for u in uuids if uuids.count(u) > 1})
        errors.append(f"{name}: {len(dupes)} duplicate uuid(s), e.g. {dupes[:2]}")
    else:
        print(f"{name}: {len(uuids)} uuids unique")

# PCB: net declarations, pad/segment/zone references, footprint resolution
net_defs = {}
for node in pcb[1:]:
    if isinstance(node, list) and node and node[0] == "net" and len(node) == 3:
        net_defs[node[1]] = node[2]
if net_defs.get("0") != "":
    errors.append("pcb: missing (net 0 \"\") declaration")
for fp in find_all(pcb, "footprint"):
    fname = fp[1]
    if ":" in fname and not (HW / f"lib/yamabiko.pretty/{fname.split(':', 1)[1]}.kicad_mod").exists():
        errors.append(f"pcb: footprint {fname} has no .kicad_mod in yamabiko.pretty")
    for pad in fp:
        if isinstance(pad, list) and pad and pad[0] == "pad":
            for item in pad:
                if isinstance(item, list) and item and item[0] == "net":
                    if item[1] not in net_defs or net_defs[item[1]] != item[2]:
                        errors.append(f"pcb: pad net ({item[1]} {item[2]!r}) not declared")
for seg in find_all(pcb, "segment"):
    for item in seg:
        if isinstance(item, list) and item and item[0] == "net" and item[1] not in net_defs:
            errors.append(f"pcb: segment references undeclared net {item[1]}")
for zone in zones:
    znet = next((c[1] for c in zone if isinstance(c, list) and c and c[0] == "net"), None)
    zname = next((c[1] for c in zone if isinstance(c, list) and c and c[0] == "net_name"), None)
    if znet not in net_defs or net_defs.get(znet) != zname:
        errors.append(f"pcb: zone net ({znet} {zname!r}) not declared")
refs = []
for fp in find_all(pcb, "footprint"):
    for prop in find_all(fp, "property"):
        if len(prop) > 2 and prop[1] == "Reference":
            refs.append(prop[2])
if len(refs) != len(set(refs)):
    errors.append("pcb: duplicate footprint Reference values")
else:
    print(f"pcb refs ok: {len(refs)} unique, nets + footprints resolve")

# footprint files: name matches file stem (KiCad resolution rule)
for mod in sorted((HW / "lib/yamabiko.pretty").glob("*.kicad_mod")):
    tree = trees[mod.name]
    if tree[1] != mod.stem:
        errors.append(f"{mod.name}: footprint name {tree[1]!r} != file stem")
print("footprint names ok: all match file stems")

# lib tables resolve to files that exist
for table, kind in (("sym-lib-table", ".kicad_sym"), ("fp-lib-table", ".pretty")):
    tpath = HW / table
    if not tpath.exists():
        errors.append(f"missing {table}")
        continue
    ttree = parse_sexp(tpath.read_text())
    for lib in find_all(ttree, "lib"):
        kv = {c[0]: c[1] for c in lib[1:] if isinstance(c, list) and len(c) > 1}
        uri = kv.get("uri", "").replace("${KIPRJMOD}", str(HW))
        if not uri.endswith(kind) and kind not in uri:
            errors.append(f"{table}: {kv.get('name')} uri {kv.get('uri')!r} looks wrong")
        if not pathlib.Path(uri).exists():
            errors.append(f"{table}: {kv.get('name')} uri target missing: {uri}")
print("lib tables ok: yamabiko sym + fp libraries resolve")

# project file: valid JSON, sheet entry matches schematic uuid
try:
    pro = json.loads((HW / "yamabiko.kicad_pro").read_text())
    sch_uuid = next(c[1] for c in sch[1:]
                    if isinstance(c, list) and c and c[0] == "uuid")
    sheets = [s[0] for s in pro.get("sheets", [])]
    if sch_uuid not in sheets:
        errors.append("kicad_pro sheets entry does not match schematic uuid")
    else:
        print("project file ok: valid JSON, sheet uuid matches")
except Exception as e:
    errors.append(f"yamabiko.kicad_pro: {e}")

if errors:
    print("\nFAIL:")
    for e in errors:
        print(" -", e)
    sys.exit(1)
print("\nAll checks passed. Note: this is not KiCad ERC/DRC.")
