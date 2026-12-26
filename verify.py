"""Recompute the archived verdicts using Python alone. No CLI, database or network."""

import json
from pathlib import Path
from xml.etree import ElementTree

from engine import CASES, LOCK, VERSIONS, adjudicate, compare, pack, project, require

ROOT = Path(__file__).resolve().parent


def verify(folder=ROOT / "evidence"):
    archive = json.loads((folder / "report.json").read_text(encoding="utf8"))
    builds = archive["builds"]
    require(archive == pack(builds), "stale rule descriptions")
    require(
        tuple(b["version"] for b in builds) == VERSIONS, "missing or misordered builds"
    )
    xml = ElementTree.parse(folder / "junit.xml").getroot()
    require(len(xml) == len(builds), "JUnit suite count mismatch")
    seeds = set()
    checked = 0
    for b, suite in zip(builds, xml, strict=True):
        v = b["version"]
        require(b["sha256"] == LOCK[v][b["asset"]], f"unexpected binary digest for {v}")
        require(len(b["rows"]) == len(CASES) == len(suite), f"incomplete data for {v}")
        require(suite.get("name") == f"gcsim.{v}", "wrong JUnit release")
        require(suite.get("tests") == str(len(CASES)), "wrong JUnit test count")
        traces = {}
        for k, case in CASES.items():
            path = folder / "samples" / v / f"{k}.json"
            sample = json.loads(path.read_text(encoding="utf8"))
            traces[k] = (project(case, sample), str(sample["seed"]))
        failed = []
        for row, test in zip(b["rows"], suite, strict=True):
            key = row["id"]
            case = CASES[key]
            trace, seed = traces[key]
            reference = traces[case.ref][0] if case.ref else None
            result = adjudicate(case, trace, reference)
            tag = f"{v} {key}"
            for name, value in {**result, **trace}.items():
                require(row[name] == value, f"{tag}: {name} differs from sample")
            require(row["config"] == case.config(), f"{tag}: input changed")
            require(
                row["title"] == case.title
                and row["group"] == case.group
                and row["ref"] == case.ref,
                f"{tag}: label mismatch",
            )
            require(row["seeds"][0] == seed, f"{tag}: primary seed mismatch")
            require(len(row["seeds"]) == b["repeat"], f"{tag}: wrong repeat count")
            require(test.get("name") == key + " " + case.title, f"{tag}: JUnit name")
            require(
                (test.find("failure") is None) == result["pass"], f"{tag}: JUnit result"
            )
            if not result["pass"]:
                failed.append(case.group)
            checked += 1
            seeds.update(row["seeds"])
        require(
            len(failed) == b["failed"] == int(suite.get("failures")),
            f"{v}: failure total",
        )
        require(sorted(set(failed)) == b["groups"], f"{v}: affected groups")
        print(f"v{v}: {len(failed):2} failures across {len(traces)} samples")
    compare(builds)
    require(
        len(seeds) == sum(b["repeat"] * len(b["rows"]) for b in builds),
        "duplicate seeds",
    )
    return checked, len(seeds)


if __name__ == "__main__":
    cases, runs = verify()
    print(
        f"Verified {cases} primary samples, {runs} distinct recorded seeds and the JUnit results."
    )
