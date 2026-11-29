"""Snapshot and assess a process with repeated, seeded runs. Python standard library."""
import argparse
import copy
import csv
import hashlib
import html
import importlib.util
import io
import itertools
import json
import math
import os
from pathlib import Path
import random
import re
import struct
import sys
import tempfile
import textwrap
import zlib


PROBE_ARM_ROLES = {"a": "suspect", "b": "control"}
MARK_FIELDS = ["snapshot_id", "sha256", "mark", "reason", "assessor"]
TOP_HEADER = "| substep | assessed | errors | rate | simulate rate | actual rate |"
TRACE_HEADER = "| snapshot id | path | mark reason |"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def put(path, data):
    """Publish a complete file, including when another reader already has it open."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = data.encode("utf-8") if isinstance(data, str) else data
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        name = temp.name
        try:
            temp.write(payload)
        except BaseException:
            temp.close()
            Path(name).unlink(missing_ok=True)
            raise
    try:
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def put_json(path, value):
    put(path, json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def get_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames),
                f"missing or duplicate CSV header in {path.name}")
        return list(reader)


def write_csv(path, fields, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    put(path, stream.getvalue())


def inside(root, relative):
    part = Path(relative)
    require(not part.is_absolute() and not part.drive, f"expected relative path: {relative}")
    path = (root / part).resolve()
    require(root.resolve() in path.parents, f"path escapes output: {relative}")
    return path


def identifier(name):
    reserved = {"con", "prn", "aux", "nul"}
    reserved.update(f"{base}{i}" for base in ("com", "lpt") for i in range(1, 10))
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", name)
            and name.lower() not in reserved, f"invalid portable identifier: {name!r}")


def number(value, label, minimum=0):
    require(type(value) is int and value >= minimum, f"invalid {label}: {value!r}")
    return value


def names(definition):
    return [step["name"] for step in definition["substeps"]]


def probe_modes(definition):
    for probe in definition.get("probes", []):
        for arm in PROBE_ARM_ROLES:
            yield f"probe_{probe['name']}_{arm}", probe, arm


def mode_order(definition):
    return ["simulate", "actual"] + [mode for mode, _, _ in probe_modes(definition)]


def quotas(definition, mode):
    if mode in ("simulate", "actual"):
        return {s["name"]: s["snapshots"][mode] for s in definition["substeps"]}
    for candidate, probe, _ in probe_modes(definition):
        if candidate == mode:
            return dict(probe["snapshots"])
    raise ValueError(f"unknown mode: {mode}")


def validate_definition(d):
    steps = names(d)
    require(steps and str(d["name"]).strip(), "name the process and its substeps")
    fields = d["condition_fields"]
    probe_names = [p["name"] for p in d.get("probes", [])]
    for group in (steps, fields, probe_names):
        require(isinstance(group, list), "expected a list of identifiers")
        for item in group:
            identifier(item)
        require(len({x.lower() for x in group}) == len(group), "duplicate identifier")
    for relative in (d["adapter"], d["actual"]["dummy_dir"]):
        require(not Path(relative).is_absolute() and not Path(relative).drive,
                "use paths relative to the definition")
    sim = d["simulate"]
    number(sim["runs"], "simulation count", 1)
    require(type(sim["seed"]) is int and sim["distributions"],
            "supply an integer seed and describe the distributions")
    number(d["actual"]["repeats"], "actual repeats", 1)
    for step in d["substeps"]:
        require(step["intended_result"].strip() and step["error_criterion"].strip(),
                f"missing assessment criterion for {step['name']}")
        require(step["format"] in ("md", "csv", "svg", "png"), "unsupported snapshot format")
        for mode in ("simulate", "actual"):
            number(step["snapshots"][mode], "snapshot count")
    for probe in d.get("probes", []):
        number(probe["repeats"], "probe repeats", 1)
        field = probe["field"]
        require(field in fields, "probe field must be a recorded condition")
        a, b = probe["suspect"], probe["control"]
        require(a.keys() == b.keys() and a[field] != b[field] and
                all(a[k] == b[k] for k in a if k != field),
                "probe inputs must differ only in the named condition")
        require(set(probe["snapshots"]) == set(steps), "give probe counts for every substep")
        for count in probe["snapshots"].values():
            require(number(count, "probe snapshot count") <= probe["repeats"],
                    "probe request exceeds repeats")


def recipe(path):
    path = path.resolve()
    raw = path.read_bytes()
    definition = json.loads(raw.decode("utf-8-sig"))
    validate_definition(definition)
    adapter_path = path.parent / definition["adapter"]
    source = adapter_path.read_bytes()
    spec = importlib.util.spec_from_file_location("six_sigma_process", adapter_path)
    require(spec is not None, "adapter must be a Python file")
    adapter = importlib.util.module_from_spec(spec)
    # Execute the hashed source, even if a stale bytecode cache exists.
    exec(compile(source, str(adapter_path), "exec"), adapter.__dict__)
    steps = names(definition)
    require(adapter.SUBSTEPS == steps, "adapter SUBSTEPS differ from the definition")
    require(set(adapter.CHECKS) == set(steps) and all(callable(adapter.CHECKS[s]) for s in steps),
            "adapter must provide a check for every substep")
    return definition, adapter, digest(raw), digest(source)


def local_reference(path, root):
    try:
        return Path(os.path.relpath(path.resolve(), root.resolve())).as_posix()
    except ValueError:
        return None


def manifest(out):
    return get_json(out / "run_manifest.json")


def index_fields(d):
    return (["snapshot_id", "run_id", "mode", "substep", "input_key"] +
            ["condition_" + field for field in d["condition_fields"]] + ["path", "sha256"])


def index(out):
    rows = read_csv(out / "snapshot_index.csv")
    require(len({r["snapshot_id"] for r in rows}) == len(rows), "duplicate snapshot id in index")
    return rows


def stored_cases(out, mode):
    path = inside(out, f"runs/{mode}.jsonl")
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def case_map(out, m):
    return {(mode, case["run_id"]): case for mode in m["modes"]
            for case in stored_cases(out, mode)}


def seed_info(seed, mode):
    if mode == "actual":
        return {"process": seed}
    result = {"process": f"{seed}|{mode}|process"}
    if mode == "simulate":
        result["sample"] = f"{seed}|simulate|sample"
    return result


def input_stream(d, adapter, base, mode, seeds):
    if mode == "simulate":
        rng = random.Random(seeds["sample"])
        for _ in range(d["simulate"]["runs"]):
            inputs = adapter.sample_inputs(rng)
            yield digest(dump(inputs).encode("utf-8"))[:16], inputs
    elif mode == "actual":
        entries = adapter.load_dummy_inputs(base / d["actual"]["dummy_dir"])
        keys = [entry["key"] for entry in entries]
        require(keys and all(isinstance(k, str) and k.strip() for k in keys)
                and len(set(keys)) == len(keys), "dummy inputs need unique nonblank keys")
        for entry in entries:
            for _ in range(d["actual"]["repeats"]):
                yield entry["key"], entry["inputs"]
    else:
        for candidate, probe, arm in probe_modes(d):
            if candidate == mode:
                for _ in range(probe["repeats"]):
                    yield f"{probe['name']}_{arm}", probe[PROBE_ARM_ROLES[arm]]
                return
        raise ValueError(f"unknown mode: {mode}")


def execute(d, adapter, base, mode, seeds):
    rng = random.Random(seeds["process"])
    cases = []
    for n, (key, inputs) in enumerate(input_stream(d, adapter, base, mode, seeds), 1):
        rid = f"r{n:04d}"
        require(isinstance(inputs, dict), f"{mode}/{rid}: expected an input object")
        for field in d["condition_fields"]:
            require(field in inputs and not isinstance(inputs[field], (list, dict)),
                    f"{mode}/{rid}: missing or nonscalar condition {field}")
        trace = adapter.run_process(copy.deepcopy(inputs), rng, rid)
        require(isinstance(trace, dict) and set(trace) == set(names(d)),
                f"{mode}/{rid}: missing or extra substep")
        for name, step in trace.items():
            require(isinstance(step, dict) and set(step) == {"input", "output"},
                    f"{mode}/{rid}/{name}: expected input and output")
        # Freeze observations before the adapter can reuse a mutable object.
        cases.append(json.loads(dump({"run_id": rid, "input_key": key, "inputs": inputs,
                                      "steps": trace})))
    return cases


def snapshot_id(mode, rid, step):
    return f"{mode}_{rid}_{step}"


def evidence(case, mode, step):
    return {"run_id": case["run_id"], "mode": mode, "substep": step,
            "input_key": case["input_key"], "input_summary": case["inputs"],
            "substep_input": case["steps"][step]["input"],
            "substep_output": case["steps"][step]["output"]}


def fenced(text, language=""):
    ticks = "`" * max([3] + [len(s) + 1 for s in re.findall(r"`+", text)])
    return f"{ticks}{language}\n{text.rstrip(chr(10))}\n{ticks}"


def text_snapshot(ext, header):
    pairs = [(key, dump(value)) for key, value in header.items()]
    if ext == "csv":
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["field", "value"])
        writer.writerows(pairs)
        return stream.getvalue().encode("utf-8")
    lines = [f"{key}: {value}" for key, value in pairs]
    if ext == "md":
        return (fenced("\n".join(lines), "text") + "\n").encode("utf-8")
    wrapped = [piece for line in lines for piece in textwrap.wrap(line, width=88)]
    height = 32 + 19 * len(wrapped)
    xml = [f'<svg xmlns="http://www.w3.org/2000/svg" width="920" height="{height}">',
           f"<metadata>{html.escape(dump(header))}</metadata>",
           '<rect width="100%" height="100%" fill="white"/>',
           '<g font-family="monospace" font-size="15" fill="black">']
    for i, line in enumerate(wrapped):
        xml.append(f'<text x="12" y="{23 + i * 19}">{html.escape(line)}</text>')
    return ("\n".join(xml + ["</g>", "</svg>"]) + "\n").encode("utf-8")


def png_with_header(raw, header):
    require(raw.startswith(PNG_SIGNATURE), "invalid PNG signature")
    pos = len(PNG_SIGNATURE)
    insert = None
    kinds = []
    while pos < len(raw):
        require(pos + 12 <= len(raw), "truncated PNG chunk")
        size = int.from_bytes(raw[pos:pos + 4], "big")
        kind = raw[pos + 4:pos + 8]
        end = pos + 12 + size
        require(end <= len(raw), "truncated PNG data")
        crc = int.from_bytes(raw[end - 4:end], "big")
        require(crc == zlib.crc32(raw[pos + 4:end - 4]), "invalid PNG checksum")
        if insert is None:
            require(kind == b"IHDR" and size == 13, "invalid PNG header")
            insert = end
        kinds.append(kind)
        pos = end
    require(insert and b"IDAT" in kinds and kinds[-1] == b"IEND", "incomplete PNG")
    payload = b"six-sigma\x00\x00\x00\x00\x00" + dump(header).encode("utf-8")
    body = b"iTXt" + payload
    chunk = struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body))
    return raw[:insert] + chunk + raw[insert:]


def snapshot(out, m, mode, step, case):
    name = step["name"]
    rid = case["run_id"]
    sid = snapshot_id(mode, rid, name)
    ext = step["format"]
    header = evidence(case, mode, name)
    if sid in m["captures"]:
        entry = m["captures"][sid]
        raw = inside(out, entry["source"]).read_bytes()
        require(digest(raw) == entry["sha256"], f"supplied capture changed: {sid}")
        data = png_with_header(raw, header)
        ext = "png"
    elif ext == "png":
        return None
    else:
        data = text_snapshot(ext, header)
    path = f"{mode}/{name}/{sid}.{ext}"
    put(inside(out, path), data)
    row = {"snapshot_id": sid, "run_id": rid, "mode": mode, "substep": name,
           "input_key": case["input_key"], "path": path, "sha256": digest(data)}
    for field in m["definition"]["condition_fields"]:
        row["condition_" + field] = dump(case["inputs"][field])
    return row


def save_catalog(out, m, rows):
    d = m["definition"]
    order = {mode: i for i, mode in enumerate(mode_order(d))}
    step_order = {step: i for i, step in enumerate(names(d))}
    rows.sort(key=lambda r: (order[r["mode"]], int(r["run_id"][1:]), step_order[r["substep"]]))
    for mode, entry in m["modes"].items():
        entry["saved"] = {name: 0 for name in names(d)}
    for row in rows:
        m["modes"][row["mode"]]["saved"][row["substep"]] += 1
    write_csv(out / "snapshot_index.csv", index_fields(d), rows)
    put_json(out / "run_manifest.json", m)


def generate(defpath, out, selection, seed=None):
    d, adapter, dhash, ahash = recipe(defpath)
    current = out / "run_manifest.json"
    if current.exists():
        m = manifest(out)
        require((dhash, ahash, d) == (m["definition_sha256"], m["adapter_sha256"], m["definition"]),
                "definition or adapter changed; use a new output directory")
        require(seed is None or seed == m["seed"], "seed changed; use a new output directory")
        rows = index(out)
    else:
        seed = d["simulate"]["seed"] if seed is None else seed
        m = {"definition": d, "definition_sha256": dhash, "adapter_sha256": ahash,
             "definition_ref": local_reference(defpath, out), "seed": seed, "seeds": {},
             "selection": "first requested runs per substep per mode", "modes": {}, "captures": {}}
        rows = []
    if d.get("probes"):
        m["probe_arm_mapping"] = PROBE_ARM_ROLES
    modes = {"both": ["simulate", "actual"], "probes": mode_order(d)[2:]}.get(selection, [selection])
    for mode in modes:
        seeds = seed_info(m["seed"], mode)
        cases = execute(d, adapter, defpath.resolve().parent, mode, seeds)
        requested = quotas(d, mode)
        require(max(requested.values()) <= len(cases), f"snapshot request exceeds {mode} run count")
        new_rows = []
        for step in d["substeps"]:
            for case in cases[:requested[step["name"]]]:
                row = snapshot(out, m, mode, step, case)
                if row:
                    new_rows.append(row)
        put(inside(out, f"runs/{mode}.jsonl"), "".join(dump(c) + "\n" for c in cases))
        rows = [r for r in rows if r["mode"] != mode] + new_rows
        m["seeds"][mode] = seeds
        m["modes"][mode] = {"runs": len(cases), "requested": requested}
        save_catalog(out, m, rows)
    if not modes and not current.exists():
        save_catalog(out, m, rows)


def add_capture(out, file, run_id, mode, substep):
    m = manifest(out)
    d = m["definition"]
    require(mode in m["modes"] and substep in names(d), "unknown mode or substep")
    match = re.fullmatch(r"r?([0-9]+)", str(run_id))
    require(match, "run id must be a number or an id such as r0001")
    n = int(match[1])
    require(1 <= n <= quotas(d, mode)[substep], "capture falls outside requested snapshot slots")
    case = stored_cases(out, mode)[n - 1]
    sid = snapshot_id(mode, case["run_id"], substep)
    raw = file.read_bytes()
    png_with_header(raw, evidence(case, mode, substep))
    source = f"supplied/{sid}.png"
    put(inside(out, source), raw)
    m["captures"][sid] = {"source": source, "sha256": digest(raw), "mode": mode,
                          "run_id": case["run_id"], "substep": substep}
    step = next(s for s in d["substeps"] if s["name"] == substep)
    row = snapshot(out, m, mode, step, case)
    old = index(out)
    previous = [r for r in old if r["snapshot_id"] == sid]
    save_catalog(out, m, [r for r in old if r["snapshot_id"] != sid] + [row])
    for prior in previous:
        if prior["path"] != row["path"]:
            inside(out, prior["path"]).unlink(missing_ok=True)


def complete(m):
    for mode, entry in m["modes"].items():
        for step, requested in entry["requested"].items():
            require(requested == entry["saved"][step],
                    f"{mode}/{step}: requested {requested}, saved {entry['saved'][step]}; "
                    "supply the outstanding captures")


def checked_bytes(out, row):
    data = inside(out, row["path"]).read_bytes()
    require(digest(data) == row["sha256"], f"snapshot hash differs: {row['snapshot_id']}")
    return data


def sheet(out):
    m = manifest(out)
    complete(m)
    d = m["definition"]
    steps = {s["name"]: s for s in d["substeps"]}
    rows = index(out)
    parts = [f"# Assessment sheet for {d['name']}",
             "Judge each observed substep output against the stated intended result using "
             "the observed input to that step. Return CSV with this header:",
             ",".join(MARK_FIELDS),
             "Use error or ok. Give a reason for each error and name the assessor on every row."]
    cases = case_map(out, m)
    for row in rows:
        data = checked_bytes(out, row)
        step = steps[row["substep"]]
        parts.extend([f"## {row['snapshot_id']}", f"SHA-256: {row['sha256']}",
                      f"Mode: {row['mode']}  \nSubstep: {row['substep']}",
                      f"Intended result: {step['intended_result']}",
                      f"Error criterion: {step['error_criterion']}"])
        ext = Path(row["path"]).suffix[1:]
        if ext == "png":
            case = cases[row["mode"], row["run_id"]]
            parts.extend([fenced(dump(evidence(case, row["mode"], row["substep"])), "json"),
                          f"![Supplied screen capture]({row['path']})"])
        else:
            if ext == "svg":
                parts.append("The SVG is included as text. Its text elements show the observation.")
            parts.append(fenced(data.decode("utf-8"), ext))
    put(out / "assessment_sheet.md", "\n\n".join(parts) + "\n")
    write_csv(out / "marks_template.csv", MARK_FIELDS,
              ({"snapshot_id": r["snapshot_id"], "sha256": r["sha256"]} for r in rows))


def precheck(out):
    m = manifest(out)
    ref = os.environ.get("SIX_SIGMA_DEFINITION")
    require(ref or m["definition_ref"], "set SIX_SIGMA_DEFINITION to the original definition")
    path = Path(ref) if ref else out / m["definition_ref"]
    _, adapter, dhash, ahash = recipe(path)
    require((dhash, ahash) == (m["definition_sha256"], m["adapter_sha256"]),
            "pre-check definition or adapter hash differs from the run")
    cases = case_map(out, m)
    checks = []
    for row in index(out):
        checked_bytes(out, row)
        name = row["substep"]
        step = cases[row["mode"], row["run_id"]]["steps"][name]
        ok = adapter.CHECKS[name](copy.deepcopy(step["input"]), copy.deepcopy(step["output"]))
        require(type(ok) is bool, f"check for {name} must return a boolean")
        checks.append({"snapshot_id": row["snapshot_id"], "sha256": row["sha256"],
                       "precheck": "ok" if ok else "error"})
    write_csv(out / "precheck.csv", ["snapshot_id", "sha256", "precheck"], checks)
    return {r["snapshot_id"]: r["precheck"] for r in checks}


def assessed(out, marks_path):
    m = manifest(out)
    complete(m)
    rows = index(out)
    expected = {r["snapshot_id"]: r for r in rows}
    marks = {}
    with marks_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames and set(reader.fieldnames) == set(MARK_FIELDS)
                and len(reader.fieldnames) == len(MARK_FIELDS), "invalid marks header")
        for mark in reader:
            sid = mark["snapshot_id"]
            require(sid in expected, f"unknown snapshot id: {sid}")
            require(sid not in marks, f"duplicate mark: {sid}")
            require(mark["sha256"] == expected[sid]["sha256"], f"mark hash differs: {sid}")
            require(mark["mark"] in ("error", "ok"), f"bad mark: {sid}")
            require((mark["assessor"] or "").strip(), f"missing assessor: {sid}")
            require(None not in mark and mark["reason"] is not None, f"malformed marks row: {sid}")
            require(mark["mark"] == "ok" or mark["reason"].strip(), f"missing error reason: {sid}")
            marks[sid] = mark
    missing = sorted(expected.keys() - marks.keys())
    require(not missing, "missing marks: " + ", ".join(missing))
    for row in rows:
        checked_bytes(out, row)
    return [dict(r, **{k: marks[r["snapshot_id"]][k] for k in ("mark", "reason", "assessor")})
            for r in rows]


def counts(rows):
    errors = sum(r["mark"] == "error" for r in rows)
    return {"assessed": len(rows), "errors": errors,
            "rate": f"{errors / len(rows):.3f}" if rows else "n/a"}


def fraction(c):
    return f"{c['errors']}/{c['assessed']} ({c['rate']})"


def make_tally(m, rows):
    modes = [mode for mode in mode_order(m["definition"]) if mode in m["modes"]]
    result = {}
    for step in names(m["definition"]):
        group = [r for r in rows if r["substep"] == step]
        result[step] = {"total": counts(group), "modes": {
            mode: counts([r for r in group if r["mode"] == mode]) for mode in modes}}
    return result


def tally(out, marks):
    result = make_tally(manifest(out), assessed(out, marks))
    flat = []
    for step, entry in result.items():
        for mode, stats in [("all", entry["total"]), *entry["modes"].items()]:
            flat.append(dict(substep=step, mode=mode, **stats))
    write_csv(out / "tally.csv", ["substep", "mode", "assessed", "errors", "rate"], flat)
    put_json(out / "tally.json", result)


def fisher_exact(a, b, c, d):
    """Two-sided conditional p, summing tables no more probable than the observed table."""
    for cell in (a, b, c, d):
        number(cell, "Fisher cell")
    successes, failures, size = a + c, b + d, a + b
    weight = lambda x: math.comb(successes, x) * math.comb(failures, size - x)
    observed = weight(a)
    possible = range(max(0, size - failures), min(size, successes) + 1)
    weights = (weight(x) for x in possible)
    return sum(w for w in weights if w <= observed) / math.comb(successes + failures, size)


def choose(n, k):
    return math.comb(n, k) if 0 <= k <= n else 0


def runs_test(sequence):
    """Return observed runs and the exact doubled smaller tail conditional on both counts."""
    seq = list(sequence)
    ones = sum(seq)
    zeros = len(seq) - ones
    runs = int(bool(seq)) + sum(a != b for a, b in zip(seq, seq[1:]))
    if not ones or not zeros:
        return runs, None
    lower = upper = 0
    for r in range(2, min(len(seq), 2 * min(ones, zeros) + 1) + 1):
        k = r // 2
        if r % 2:
            ways = (choose(ones - 1, k) * choose(zeros - 1, k - 1)
                    + choose(ones - 1, k - 1) * choose(zeros - 1, k))
        else:
            ways = 2 * choose(ones - 1, k - 1) * choose(zeros - 1, k - 1)
        if r <= runs:
            lower += ways
        if r >= runs:
            upper += ways
    return runs, min(1.0, 2 * min(lower, upper) / math.comb(len(seq), ones))


def cell(value):
    return html.escape(str(value), quote=False).replace("|", "&#124;").replace(
        "\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")


def table_row(*values):
    return "| " + " | ".join(cell(v) for v in values) + " |"


def top_table(result):
    lines = [TOP_HEADER, "|---|---:|---:|---:|---:|---:|"]
    for step, entry in result.items():
        c = entry["total"]
        main = [fraction(entry["modes"].get(mode, counts([]))) for mode in ("simulate", "actual")]
        lines.append(table_row(step, c["assessed"], c["errors"], c["rate"], *main))
    return lines


def trace_table(rows):
    return [TRACE_HEADER, "|---|---|---|"] + [
        table_row(r["snapshot_id"], r["path"], r["reason"]) for r in rows if r["mark"] == "error"]


def comparisons(d, rows, field, value):
    if field is None:
        return []
    col = "condition_" + field
    pairs = []
    for probe in d.get("probes", []):
        if probe["field"] != field:
            continue
        values = [dump(probe[role][field]) for role in PROBE_ARM_ROLES.values()]
        if value not in values:
            continue
        modes = [f"probe_{probe['name']}_{arm}" for arm in PROBE_ARM_ROLES]
        if not any(r["mode"] in modes for r in rows):
            continue
        i = values.index(value)
        pairs.append((f"{modes[i]} vs {modes[1-i]} ({value} vs {values[1-i]})",
                      [r for r in rows if r["mode"] == modes[i]],
                      [r for r in rows if r["mode"] == modes[1-i]]))
    if pairs:
        return pairs
    main = [r for r in rows if r["mode"] == "simulate"]
    label = "simulation condition split"
    if len({r[col] for r in main}) < 2:
        # One observation per actual dummy avoids treating repeats as independent inputs.
        first = {}
        for r in rows:
            if r["mode"] == "actual":
                first.setdefault(r["input_key"], r)
        main = list(first.values())
        label = "actual condition split, first observation per dummy"
    return [(label + " (selected value vs other values)",
             [r for r in main if r[col] == value], [r for r in main if r[col] != value])]


def investigate(d, group, field, value):
    selected = [r for r in group if field is None or r["condition_" + field] == value]
    label = f"{field} = {value}" if field else "all inputs"
    lines = [f"#### {cell(label)}", "",
             f"Observed errors across modes: {fraction(counts(selected))}.", ""]
    fisher_results = []
    for source, a, b in comparisons(d, group, field, value):
        left, right = counts(a), counts(b)
        x, y = left["errors"], right["errors"]
        if a and b:
            p = fisher_exact(x, len(a) - x, y, len(b) - y)
            status = "small"
            if min(len(a), len(b)) >= 6:
                status = "similar" if p >= .05 else (
                    "elevated" if x * len(b) > y * len(a) else "lower")
            fisher_results.append(status)
            p_text = f"{p:.6g}"
        else:
            fisher_results.append("small")
            p_text = "unavailable"
        lines.append(f"- Two-sided Fisher exact test, {cell(source)}: "
                     f"{fraction(left)} vs {fraction(right)}, p = {p_text}.")
    if not fisher_results:
        lines.append("- Two-sided Fisher exact test: unavailable; no defined condition split.")

    actual = sorted((r for r in selected if r["mode"] == "actual"), key=lambda r: r["input_key"])
    profiles = []
    repeat_count = d["actual"]["repeats"]
    for key, items in itertools.groupby(actual, key=lambda r: r["input_key"]):
        c = counts(list(items))
        eligible = c["assessed"] == repeat_count and repeat_count >= 3
        if eligible:
            profiles.append("always" if c["errors"] == repeat_count else
                            "mixed" if c["errors"] else "never")
        note = "complete" if c["assessed"] == repeat_count else "partial"
        lines.append(f"- Actual repeat consistency, {cell(key)}: {fraction(c)}, {note}.")
    if not actual:
        lines.append("- Actual repeat consistency: no assessed repeats for this condition.")

    order_flags = []
    for mode in mode_order(d):
        ordered = sorted((r for r in selected if r["mode"] == mode),
                         key=lambda r: int(r["run_id"][1:]))
        if not ordered:
            continue
        seq = [r["mark"] == "error" for r in ordered]
        nerr = sum(seq)
        runs, p = runs_test(seq)
        eligible = min(nerr, len(seq) - nerr) >= 2 and len(seq) >= 8
        if eligible:
            order_flags.append(p < .05)
        detail = "one outcome only" if p is None else f"p = {p:.6g}"
        if not eligible:
            detail += ", insufficient variation or count for an order decision"
        lines.append(f"- Wald–Wolfowitz runs test, {mode} in run order: "
                     f"{fraction(counts(ordered))} errors, {runs} runs, {detail}.")

    systematic = (len(profiles) >= 2 and all(p == "always" for p in profiles)
                  and fisher_results and all(s == "elevated" for s in fisher_results))
    varying = (profiles.count("mixed") >= 2 and "always" not in profiles and
               fisher_results and all(s == "similar" for s in fisher_results) and order_flags)
    verdict = "inconclusive"
    if not any(order_flags):
        if systematic:
            verdict = "systematic"
        elif varying:
            verdict = "random"
    lines.extend(["", f"Verdict: **{verdict}**.", ""])
    return lines


def concentration_lines(d, result, rows):
    lines = ["## Error concentrations", ""]
    affected = [s for s, entry in result.items() if entry["total"]["errors"]]
    if not affected:
        return lines + ["No assessed snapshot was marked error.", ""]
    def rate(step):
        c = result[step]["total"]
        return c["errors"] / c["assessed"]
    peak = max(map(rate, affected))
    leaders = [f"{s} {fraction(result[s]['total'])}" for s in affected if rate(s) == peak]
    lines.extend(["Highest overall error rate including probes: " + ", ".join(leaders) + ".", "",
                  "Each condition value with an error is examined. Counts pool the modes for "
                  "description. Fisher comparisons use matching fixed-input probes when assessed, "
                  "otherwise the main condition split. These are exploratory comparisons.", "",
                  "Decision rule: use two-sided p < 0.05, at least six assessed cases per Fisher "
                  "arm and at least three repeats per complete dummy. Systematic requires elevated "
                  "rates in every comparison and every repeat failing on each of at least two "
                  "complete dummies in the selected condition. Random requires mixed outcomes on "
                  "at least two complete dummies, no always-failing complete dummy, no significant "
                  "Fisher difference, and at least one informative order test. An order test is "
                  "informative with eight cases and at least two of each outcome. A significant "
                  "informative order test or insufficient or conflicting evidence gives "
                  "inconclusive. Constant outcomes have no testable ordering.", ""])
    for step in affected:
        group = [r for r in rows if r["substep"] == step]
        lines.extend([f"### {step}", ""])
        for field in d["condition_fields"] or [None]:
            col = "condition_" + field if field else None
            values = sorted({r[col] for r in group}) if col else [None]
            stats = {v: counts([r for r in group if col is None or r[col] == v]) for v in values}
            if field:
                maximum = max(c["errors"] / c["assessed"] for c in stats.values())
                for v, c in stats.items():
                    tag = " (highest rate)" if c["errors"] / c["assessed"] == maximum else ""
                    lines.append(f"- {field} = {cell(v)}: {fraction(c)}{tag}.")
                lines.append("")
            for v, c in stats.items():
                if c["errors"]:
                    lines.extend(investigate(d, group, field, v))
    return lines


def report(out, marks):
    m = manifest(out)
    d = m["definition"]
    rows = assessed(out, marks)
    result = make_tally(m, rows)
    lines = top_table(result) + ["", f"# {d['name']}", "",
                                 "## Run and snapshot counts", "",
                                 "| mode | runs | substep | requested | saved | assessed errors / cases (rate) |",
                                 "|---|---:|---|---:|---:|---|"]
    for mode in mode_order(d):
        if mode not in m["modes"]:
            continue
        entry = m["modes"][mode]
        for step in names(d):
            lines.append(table_row(mode, entry["runs"], step, entry["requested"][step],
                                   entry["saved"][step], fraction(result[step]["modes"][mode])))
    if "probe_arm_mapping" in m:
        mapping = ", ".join(f"{arm} = {role}" for arm, role in m["probe_arm_mapping"].items())
        lines.extend(["", f"Probe arm mapping: {mapping}."])
    people = sorted({r["assessor"] for r in rows})
    lines.extend(["", "Assessor(s): " + (", ".join(cell(p) for p in people) or "none") + ".", ""])
    lines.extend(concentration_lines(d, result, rows))
    lines.extend(["## Error traces", ""] + trace_table(rows))
    checks = precheck(out)
    disagree = [r["snapshot_id"] for r in rows if checks[r["snapshot_id"]] != r["mark"]]
    lines.extend(["", "## Rule-based agreement", "",
                  "The AI or person supplied the marks of record. The rule-based pre-check "
                  "compares recorded substep inputs and outputs for agreement only.",
                  "", f"Agreed on {len(rows) - len(disagree)}/{len(rows)} snapshots.",
                  "", "Disagreeing ids: " + (", ".join(disagree) or "none") + "."])
    put(out / "report.md", "\n".join(lines) + "\n")


def differences(a, b, path=""):
    if type(a) is not type(b):
        return [f"{path}: different types"]
    if isinstance(a, dict):
        errors = []
        for k in sorted(a.keys() | b.keys()):
            key = f"{path}/{k}"
            if k not in a or k not in b:
                errors.append(f"{key}: missing field")
            else:
                errors.extend(differences(a[k], b[k], key))
        return errors
    return [] if a == b else [f"{path}: {a!r} differs from {b!r}"]


def audit_counts(out, m):
    d = m["definition"]
    rows = index(out)
    errors = []
    modes = mode_order(d)
    if set(m["modes"]) != set(modes):
        errors.append("recorded modes differ from both main modes and all defined probe arms")
    if any(r["mode"] not in modes for r in rows):
        errors.append("index contains an unknown mode")
    for mode in modes:
        entry = m["modes"][mode]
        cases = stored_cases(out, mode)
        wanted = quotas(d, mode)
        if mode == "actual":
            grouped = {}
            for case in cases:
                key = case["input_key"]
                grouped[key] = grouped.get(key, 0) + 1
            if not grouped or set(grouped.values()) != {d["actual"]["repeats"]}:
                errors.append("actual dummy repeat counts differ")
            expected_runs = len(grouped) * d["actual"]["repeats"]
        elif mode == "simulate":
            expected_runs = d["simulate"]["runs"]
        else:
            expected_runs = next(p["repeats"] for key, p, _ in probe_modes(d) if key == mode)
        if entry["runs"] != len(cases) or len(cases) != expected_runs:
            errors.append(f"{mode}: run counts differ")
        errors.extend(differences(wanted, entry["requested"], mode + "/requested"))
        registered = [r for r in rows if r["mode"] == mode]
        paths = {r["path"] for r in registered}
        disk = {p.relative_to(out).as_posix() for p in (out / mode).rglob("*") if p.is_file()}
        if disk != paths:
            errors.append(f"{mode}: unindexed or absent files {sorted(disk ^ paths)}")
        for step, n in wanted.items():
            group = [r for r in registered if r["substep"] == step]
            expected = {snapshot_id(mode, f"r{i:04d}", step) for i in range(1, n + 1)}
            if (entry["saved"][step] != n or len(group) != n
                    or {r["snapshot_id"] for r in group} != expected
                    or sum(inside(out, r["path"]).is_file() for r in group) != n):
                errors.append(f"{mode}/{step}: requested, saved, indexed or disk counts differ")
    return errors


def compare_snapshots(original, replay):
    old = {r["snapshot_id"]: r for r in index(original)}
    new = {r["snapshot_id"]: r for r in index(replay)}
    state = {"identical": [], "differing": [], "missing": []}
    for sid in sorted(old.keys() | new.keys()):
        if sid not in old or sid not in new:
            state["missing"].append(sid)
            continue
        a, b = old[sid], new[sid]
        pa, pb = inside(original, a["path"]), inside(replay, b["path"])
        if not pa.is_file() or not pb.is_file():
            state["missing"].append(sid)
        elif a == b and digest(pa.read_bytes()) == digest(pb.read_bytes()) == a["sha256"]:
            state["identical"].append(sid)
        else:
            state["differing"].append(sid)
    return state


def verify(defpath, out, marks, replay):
    out, replay = out.resolve(), replay.resolve()
    require(out != replay and out not in replay.parents and replay not in out.parents,
            "rerun-out must be separate from the original output directory")
    require(not replay.exists() or (replay.is_dir() and not any(replay.iterdir())),
            "rerun-out must be empty or new")
    results = {}
    def check(name, action):
        try:
            errors, detail = action()
            results[name] = {"pass": not errors, "errors": errors, "detail": detail}
        except Exception as exc:
            results[name] = {"pass": False, "errors": [str(exc)], "detail": None}
        outcome = results[name]
        print(("PASS " if outcome["pass"] else "FAIL ") + name +
              (": " + " | ".join(outcome["errors"]) if outcome["errors"] else ""))

    def rerun():
        old = manifest(out)
        generate(defpath, replay, "both", old["seed"])
        generate(defpath, replay, "probes")
        for sid, cap in old["captures"].items():
            source = inside(out, cap["source"])
            require(digest(source.read_bytes()) == cap["sha256"], f"capture hash differs: {sid}")
            add_capture(replay, source, cap["run_id"], cap["mode"], cap["substep"])
        new = manifest(replay)
        errors = differences(old.get("probe_arm_mapping"), new.get("probe_arm_mapping"),
                             "probe_arm_mapping")
        for key in ("definition", "definition_sha256", "adapter_sha256", "seed", "seeds",
                    "selection", "modes", "captures"):
            errors.extend(differences(old[key], new[key], key))
        for mode in new["modes"]:
            trace = f"runs/{mode}.jsonl"
            if digest(inside(out, trace).read_bytes()) != digest(inside(replay, trace).read_bytes()):
                errors.append(f"{mode}: recorded run outputs differ")
        return errors, {"replayed_modes": list(new["modes"])}

    def snapshots():
        state = compare_snapshots(out, replay)
        summary = ", ".join(f"{len(ids)} {key}" for key, ids in state.items())
        print(summary)
        errors = [summary] if state["differing"] or state["missing"] else []
        return errors, state

    def counts_check():
        return audit_counts(out, manifest(out)) + audit_counts(replay, manifest(replay)), None

    def recomputed():
        return make_tally(manifest(out), assessed(out, marks))

    def table_check():
        first = (out / "report.md").read_text(encoding="utf-8").split("\n\n", 1)[0].splitlines()
        return differences(top_table(recomputed()), first, "opening table"), None

    def trace_check():
        text = (out / "report.md").read_text(encoding="utf-8")
        heading = "\n## Error traces\n\n"
        require(text.count(heading) == 1, "missing or ambiguous error trace section")
        trace = text.split(heading, 1)[1].split("\n## ", 1)[0].strip("\n").splitlines()
        expected = trace_table(assessed(out, marks))
        return differences(expected, trace, "error traces"), None

    check("seeded replay and run records", rerun)
    check("snapshot hashes and index", snapshots)
    check("requested, saved, indexed and on-disk counts", counts_check)
    check("tally fields", lambda: (differences(recomputed(), get_json(out / "tally.json")), None))
    check("opening report table", table_check)
    check("error marks and report traces", trace_check)
    passed = all(item["pass"] for item in results.values())
    put_json(out / "verify.json", {"pass": passed, "checks": results})
    return 0 if passed else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    for name in ("run", "probe", "sheet", "precheck", "tally", "report", "verify", "add-snapshot"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--out", type=Path, required=True)
        if name in ("run", "probe", "verify"):
            cmd.add_argument("--def", dest="definition", type=Path, required=True)
        if name == "run":
            cmd.add_argument("--mode", choices=("both", "simulate", "actual"), required=True)
            cmd.add_argument("--seed", type=int)
        if name in ("tally", "report", "verify"):
            cmd.add_argument("--marks", type=Path, required=True)
        if name == "verify":
            cmd.add_argument("--rerun-out", type=Path, required=True)
        if name == "add-snapshot":
            cmd.add_argument("--file", type=Path, required=True)
            for arg in ("run-id", "mode", "substep"):
                cmd.add_argument("--" + arg, required=True)
    args = parser.parse_args(argv)
    out = args.out.resolve()
    try:
        if args.cmd == "verify":
            return verify(args.definition, out, args.marks, args.rerun_out)
        out.mkdir(parents=True, exist_ok=True)
        # Serialize commands that update this run's catalog or derived files.
        lock = out / ".six-sigma.lock"
        try:
            lock.mkdir()
        except FileExistsError:
            raise ValueError("another command holds the output directory lock") from None
        try:
            if args.cmd == "run":
                generate(args.definition, out, args.mode, args.seed)
            elif args.cmd == "probe":
                generate(args.definition, out, "probes")
            elif args.cmd == "sheet":
                sheet(out)
            elif args.cmd == "precheck":
                precheck(out)
            elif args.cmd == "tally":
                tally(out, args.marks)
            elif args.cmd == "report":
                report(out, args.marks)
            else:
                add_capture(out, args.file, args.run_id, args.mode, args.substep)
        finally:
            lock.rmdir()
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, csv.Error) as exc:
        print(f"{args.cmd}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
