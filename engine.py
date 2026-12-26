"""Execute pinned gcsim builds in isolation. No game client or account required."""

import hashlib
import json
import math
import os
import platform
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from scenarios import CASES, GROUPS, VERSIONS

ROOT = Path(__file__).resolve().parent
BIN = Path(os.getenv("ROTATION_BIN", ROOT / ".runtime")).resolve()
LOCK = json.loads((ROOT / "releases.lock.json").read_text(encoding="utf8"))
EXT = ".exe" if sys.platform == "win32" else ""
OS = {"win32": "windows", "darwin": "darwin", "linux": "linux"}.get(
    sys.platform, "unknown"
)
ARCH = {"x86_64": "amd64", "aarch64": "arm64"}.get(
    platform.machine().lower(), platform.machine().lower()
)
ASSET = f"gcsim_{OS}_{ARCH}{EXT}"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def binary(v):
    return BIN / f"v{v}{EXT}"


def check_build(v):
    if v not in VERSIONS or ASSET not in LOCK[v]:
        raise ValueError("Unsupported platform or version")
    if not binary(v).is_file() or digest(binary(v)) != LOCK[v][ASSET]:
        raise RuntimeError(f"Missing or unverified gcsim v{v}. Run python fetch.py {v}")


def require(expr, description):
    if not expr:
        raise ValueError(description)


def project(case, raw):
    """Keep only deterministic numeric fields. Check the damage and calculation logs agree."""
    require(
        raw["config"].strip().replace("\r\n", "\n") == case.config().strip(),
        "unexpected simulation input",
    )
    require(raw["initial_character"] == case.group, "actor mismatch")
    logs = raw["logs"]
    hits = []
    actions = []
    keys = (
        "abil",
        "damage",
        "is_crit",
        "cr",
        "base_dmg",
        "bonus_dmg",
        "em",
        "flat_def",
    )
    for line in logs:
        event = line["event"]
        data = line.get("logs") or {}
        if event == "action" and line["msg"].startswith("executed "):
            if line["msg"] == "executed wait":
                actions.append([line["frame"], "wait", str(data["f"])])
            else:
                actions.append([line["frame"], data["action"], data.get("target", "")])
        if event == "calc" and line["char_index"] == 0:
            row = {k: data[k] for k in keys}
            require(
                all(math.isfinite(row[k]) for k in keys[1:]), "invalid combat value"
            )
            require(
                type(row["is_crit"]) is bool and abs(row["cr"] - case.cr) < 1e-8,
                "wrong crit rate or flag",
            )
            row["frame"] = line["frame"]
            hits.append(row)
    damage = [
        (l["frame"], l["logs"]["abil"], l["logs"]["damage"], l["logs"]["crit"])
        for l in logs
        if l["event"] == "damage" and l["char_index"] == 0
    ]
    require(
        hits
        and damage
        == [(h["frame"], h["abil"], h["damage"], h["is_crit"]) for h in hits],
        "damage and calc logs missing or inconsistent",
    )
    return {"actions": actions, "hits": hits}


def run_one(v, case, save=None):
    with TemporaryDirectory(prefix="rotation-") as tmp:
        base = Path(tmp)
        inp = base / "input.txt"
        out = base / "output.json"
        inp.write_text(case.config(), encoding="utf8", newline="\n")
        proc = subprocess.run(
            [str(binary(v)), "-c", str(inp), "-nr", "-sample", str(out)],
            check=False,
            cwd=base,
            timeout=15,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        if proc.returncode or not out.exists():
            raise RuntimeError(
                f"Failed to execute {v} {case.id}: "
                + proc.stdout.decode(errors="replace")[:250]
            )
        buf = out.read_bytes()
        raw = json.loads(buf)
        record = project(case, raw)
        if save:
            dest = Path(save) / v
            dest.mkdir(exist_ok=True, parents=True)
            (dest / f"{case.id}.json").write_bytes(buf)
        return record, str(raw["seed"])


def adjudicate(case, record, reference):
    """Oracles depend only on the input and observed trace, never on release metadata."""
    hits = record["hits"]
    h = hits[0]
    act = record["actions"]
    other = reference["hits"] if reference else []

    def result(ok, detail, hit):
        return {
            "pass": bool(ok),
            "detail": detail,
            "frame": hit["frame"],
            "damage": hit["damage"],
        }

    if case.group == "yanfei":
        charges = [x for x in hits if x["abil"] == "Charge Attack"]
        require(len(charges) == 1, "missing or ambiguous charge")
        h = charges[0]
        swaps = [a[2] for a in act if a[1] == "swap"]
        require(
            swaps == ([] if case.id in ("Y5", "Y6") else ["venti", "yanfei"]),
            "wrong swap sequence",
        )
        require(
            sum(a[1] == "burst" for a in act) == int(case.id != "Y4"),
            "unexpected burst count",
        )
        if case.id == "Y4":
            return result(
                h["damage"] > 0 and math.isclose(h["bonus_dmg"], 0.24),
                "未开大，基础增伤应为 24%",
                h,
            )
        ref = other[-1]
        require(ref["abil"] == "Charge Attack", "invalid reference")
        delta = (h["bonus_dmg"] - ref["bonus_dmg"]) * 100
        if case.control:
            return result(
                delta > 0 and h["damage"] > ref["damage"],
                f"留场重击增伤比未开大高 {delta:.1f} 个百分点，预期为正",
                h,
            )
        ok = (
            math.isclose(h["damage"], ref["damage"], rel_tol=1e-7) and abs(delta) < 1e-6
        )
        return result(
            ok, f"切回后重击增伤与未开大相差 {delta:+.1f} 个百分点，预期为 0", h
        )
    if case.group == "zhongli":
        require(h["abil"] == "Stone Stele (Hold)", "missing hold")
        spawns = [x for x in hits if x["abil"] == "Stone Stele (Initial)"]
        ticks = [x for x in hits if x["abil"] == "Stone Stele (Tick)"]
        target = 4 if case.control else 0
        expected = [h["frame"] + 120 * i for i in range(1, target + 1)]
        ok = (
            len(spawns) == 1
            and spawns[0]["frame"] == h["frame"]
            and [x["frame"] for x in ticks] == expected
        )
        if not case.control and ok:
            expected_hit = next(
                x for x in other if x["abil"] == "Stone Stele (Initial)"
            )
            ok = math.isclose(spawns[0]["damage"], expected_hit["damage"], rel_tol=1e-7)
        return result(
            ok,
            f"生成伤害 {len(spawns)} 次，共鸣 {len(ticks)} 次，预期分别为 1 和 {target} 次",
            spawns[0] if spawns else h,
        )
    if case.group == "venti":
        name = (
            "Normal"
            if "attack" in case.move
            else ("(Hold)" if "hold" in case.move else "(Press)")
        )
        require(all(name in x["abil"] for x in hits), "unexpected skill")
        count = sum(x["is_crit"] for x in hits)
        expected = case.cr * len(hits)
        return result(
            count == expected,
            f"面板暴击率 {case.cr * 100}%，{len(hits)} 次命中有 {count} 次暴击，预期 {expected} 次",
            h,
        )
    require(
        case.group == "illuga"
        and len(hits) == 1
        and ("(Hold)" if "hold" in case.move else "(Tap)") in h["abil"],
        "wrong skill",
    )
    if case.control:
        return result(
            h["damage"] > 0, f"基础面板战技伤害 {h['damage']:.2f}，预期大于 0", h
        )
    ref = other[0]
    key, value = ("em", 300) if case.stats == "em=300" else ("flat_def", 400)
    require(
        math.isclose(h[key] - ref[key], value) and h["abil"] == ref["abil"],
        "attribute intervention missing",
    )
    diff = h["damage"] - ref["damage"]
    return result(diff > 0, f"相对于基础面板的伤害变化为 {diff:+.2f}，预期为正", h)


def build(test_version, repeat=3, save=None, workers=4):
    check_build(test_version)
    require(1 <= repeat <= 10 and 1 <= workers <= 8, "invalid run limits")
    traces = {}
    seeds = {k: [] for k in CASES}
    jobs = [(i, k) for i in range(repeat) for k in CASES]

    def execute(job):
        i, k = job
        return k, run_one(test_version, CASES[k], save if i == 0 else None)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for k, (trace, seed) in ex.map(execute, jobs):
            require(
                traces.setdefault(k, trace) == trace, f"{k} unstable across repetitions"
            )
            seeds[k].append(seed)
    rows = []
    for k, c in CASES.items():
        result = adjudicate(c, traces[k], traces.get(c.ref))
        role = "参照" if k in ("I5", "I6") else "对照" if c.control else "触发"
        rows.append(
            dict(
                id=k,
                group=c.group,
                title=c.title,
                role=role,
                ref=c.ref,
                config=c.config(),
                seeds=seeds[k],
                **result,
                **traces[k],
            )
        )
    errors = Counter(r["group"] for r in rows if not r["pass"])
    return {
        "version": test_version,
        "asset": ASSET,
        "sha256": LOCK[test_version][ASSET],
        "repeat": repeat,
        "failed": sum(errors.values()),
        "groups": sorted(errors),
        "rows": rows,
    }


def compare(data):
    """Check known fix boundaries separately, after all verdicts have been computed."""
    seen = {d["version"]: d for d in data}
    require(
        set(seen) == set(VERSIONS) and len(data) == len(VERSIONS),
        "incomplete release matrix",
    )
    for v, d in seen.items():
        require(
            {r["id"] for r in d["rows"]} == set(CASES) and len(d["rows"]) == len(CASES),
            "incomplete case matrix",
        )
        for row in d["rows"]:
            c = CASES[row["id"]]
            affected = not c.control or c.id in ("I5", "I6")
            expected_fail = affected and VERSIONS.index(v) < VERSIONS.index(
                GROUPS[c.group].fixed
            )
            require(row["pass"] != expected_fail, f"unexpected outcome in v{v} {c.id}")
    return True


def pack(data):
    return {"groups": {k: g._asdict() for k, g in GROUPS.items()}, "builds": data}
