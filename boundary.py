"""A separate Linnea timing study, using two releases and one pinned source build."""

import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from engine import LOCK, ROOT, binary, check_build, digest, project, require

PATCH = "b68daff5651393e35736171fffd5a8548ee150e8"
RELEASES = ("2.52.0", "2.52.1")
VERSIONS = (*RELEASES, PATCH[:7])
TARGET = ROOT / "evidence" / "linnea"
REPEATS = 3
WAITS = tuple(range(29, 42))
CRUSH = "Lumi Million Ton Crush"
NORMAL = "Normal 0"
ERROR = "unexpected charges less than 0"


@dataclass(frozen=True)
class Probe:
    id: str
    wait: int = 0
    group = "linnea"
    cr = 0

    def config(self):
        if self.wait:
            move = f"linnea skill:4; wait({self.wait}); linnea attack;"
        else:
            move = {"attack": "linnea attack;", "skill": "linnea skill:5;"}[self.id]
        return (
            "options iteration=1 duration=8 workers=1;\n"
            "linnea char lvl=90/90 cons=0 talent=9,9,9;\n"
            'linnea add weapon="huntersbow" refine=1 lvl=90/90;\n'
            "linnea add stats cr=-0.242;\n"
            "target lvl=100 resist=0.1;\n"
            "active linnea;\n"
            f"{move}\n"
        )


CASES = (Probe("attack"), Probe("skill"), *(Probe(f"w{w}", w) for w in WAITS))


def observation(case, raw):
    """Classify an observed action, never a release number or the requested delay."""
    trace = project(case, raw)
    act = trace["actions"]
    if case.wait:
        require([x[1] for x in act] == ["skill"] * 4 + ["wait", "attack"], "sequence")
        require(act[4][2] == str(case.wait), "wrong delay")
        require(act[5][0] - act[4][0] == case.wait, "wait did not match execution")
    else:
        require(
            [x[1] for x in act] == [case.id] * (5 if case.id == "skill" else 1),
            "control sequence",
        )
    hits = trace["hits"]
    require(all(not hit["is_crit"] for hit in hits), "unexpected CRIT")
    first = hits[0]
    require(first["abil"] in (CRUSH, NORMAL), "unknown first hit")
    require(sum(h["abil"] in (CRUSH, NORMAL) for h in hits) == 1, "ambiguous hit")
    require(first["frame"] > act[-1][0] and first["damage"] > 0, "bad hit record")
    return {
        "kind": "crush" if first["abil"] == CRUSH else "normal",
        "actions": act,
        "hit": first,
    }


def execute(path, case):
    with TemporaryDirectory(prefix="rc-linnea-") as tmp:
        config, output = Path(tmp) / "in.txt", Path(tmp) / "sample.json"
        config.write_text(case.config(), encoding="utf8", newline="\n")
        proc = subprocess.run(
            [str(path), "-c", str(config), "-nr", "-sample", str(output)],
            cwd=tmp,
            capture_output=True,
            timeout=15,
            check=False,
        )
        if proc.returncode:
            # No output trace means no attack frame or damage may be inferred.
            log = (proc.stdout + proc.stderr).decode(errors="replace")
            if ERROR not in log or output.exists():
                raise RuntimeError(
                    f"{case.id}: unexpected simulator exit {proc.returncode}"
                )
            return {"exit": proc.returncode, "error": ERROR}, None
        raw = json.loads(output.read_bytes())
        return {"exit": 0, "seed": str(raw["seed"]), **observation(case, raw)}, raw


def run_probe(task):
    v, path, case, folder = task
    samples = []
    for i in range(REPEATS):
        sample, raw = execute(path, case)
        samples.append(sample)
        if i == 0 and raw is not None:
            dest = folder / v / f"{case.id}.json"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(
                json.dumps(raw, ensure_ascii=False, separators=(",", ":")) + "\n",
                encoding="utf8",
                newline="\n",
            )
    return {
        "id": case.id,
        "wait": case.wait,
        "version": v,
        "input": case.config(),
        "samples": samples,
    }


def collect(patch_binary, folder):
    for v in RELEASES:
        check_build(v)
    require(patch_binary.is_file(), "supply the compiled source build")
    paths = {v: binary(v) for v in RELEASES}
    paths[PATCH[:7]] = patch_binary.resolve()
    sha = {v: digest(path) for v, path in paths.items()}
    require(len(set(sha.values())) == 3, "expected three distinct builds")
    folder.mkdir(parents=True, exist_ok=False)
    tasks = [(v, path, case, folder) for v, path in paths.items() for case in CASES]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(run_probe, tasks))
    data = {"commit": PATCH, "digests": sha, "rows": rows}
    (folder / "results.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )
    return data


def check(folder=TARGET, archived=True):
    data = json.loads((folder / "results.json").read_text(encoding="utf8"))
    require(
        data["commit"] == PATCH and tuple(data["digests"]) == VERSIONS, "wrong builds"
    )
    for v in RELEASES:
        require(data["digests"][v] in LOCK[v].values(), "unrecognized release")
    if archived:
        require(
            data["digests"][PATCH[:7]]
            == "082b7cbc46dc7389766d5de1862598b7657b2c4df5209fcf192d9121d93456fc",
            "unrecognized archived build",
        )
    require(len(data["rows"]) == len(CASES) * len(VERSIONS), "missing result")
    seeds = set()
    errors = 0
    for i, row in enumerate(data["rows"]):
        v = VERSIONS[i // len(CASES)]
        case = CASES[i % len(CASES)]
        require(
            (row["id"], row["version"], row["wait"], row["input"])
            == (case.id, v, case.wait, case.config()),
            "input mismatch",
        )
        require(len(row["samples"]) == REPEATS, "incomplete repeats")
        first = row["samples"][0]
        for sample in row["samples"]:
            require(
                {k: r for k, r in sample.items() if k != "seed"}
                == {k: r for k, r in first.items() if k != "seed"},
                "unstable observation",
            )
            if sample["exit"]:
                require(
                    sample == {"exit": 1, "error": ERROR}, "unexpected execution error"
                )
                errors += 1
            else:
                require(
                    sample["seed"].isdigit() and sample["seed"] not in seeds,
                    "seed reuse",
                )
                seeds.add(sample["seed"])
        path = folder / v / f"{case.id}.json"
        if first["exit"]:
            require(not path.exists(), "unexpected raw trace for failed process")
        else:
            raw = json.loads(path.read_bytes())
            require(
                first
                == {"exit": 0, "seed": str(raw["seed"]), **observation(case, raw)},
                "trace disagrees with archive",
            )
        if not case.wait:
            require(
                first.get("kind") == ("normal" if case.id == "attack" else "crush"),
                "failed control",
            )
    return len(seeds), errors


def render():
    data = json.loads((TARGET / "results.json").read_text(encoding="utf8"))
    template = (ROOT / "web/boundary.html").read_text(encoding="utf8")
    style = (ROOT / "web/style.css").read_text(encoding="utf8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    return template.replace("__STYLE__", style).replace("__LABDATA__", payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-build", type=Path, help="Locally compiled CLI at the pinned revision"
    )
    parser.add_argument("--out", type=Path, default=ROOT / "out" / "linnea")
    parser.add_argument(
        "--export", action="store_true", help="Rebuild the published archive viewer"
    )
    args = parser.parse_args()
    if args.export and args.source_build:
        parser.error("--export is for the archived results only")
    if args.source_build:
        collect(args.source_build, args.out)
        ok, errors = check(args.out, archived=False)
    else:
        ok, errors = check()
        if args.export:
            (ROOT / "docs/linnea.html").write_text(
                render(), encoding="utf8", newline="\n"
            )
    print(f"Validated {ok} complete replays and {errors} recorded execution errors.")
