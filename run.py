"""Replay pinned releases or gate one candidate. All output is local."""

import argparse
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from engine import VERSIONS, build, compare, pack


def junit(data, path):
    suites = ET.Element("testsuites")
    for d in data:
        suite = ET.SubElement(
            suites,
            "testsuite",
            name="gcsim." + d["version"],
            tests=str(len(d["rows"])),
            failures=str(d["failed"]),
        )
        for row in d["rows"]:
            case = ET.SubElement(
                suite,
                "testcase",
                classname=row["group"],
                name=row["id"] + " " + row["title"],
            )
            if not row["pass"]:
                ET.SubElement(case, "failure", message=row["detail"]).text = (
                    "Frame " + str(row["frame"]) + "\n" + row["config"]
                )
    ET.ElementTree(suites).write(path, encoding="utf-8", xml_declaration=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=(*VERSIONS, "matrix"))
    parser.add_argument("--repeat", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--raw", action="store_true", help="Keep first-run sample logs")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    matrix = args.target == "matrix"
    versions = VERSIONS if matrix else [args.target]
    builds = []
    for version in versions:
        row = build(
            version,
            args.repeat,
            args.out / "samples" if args.raw else None,
            args.workers,
        )
        print(
            f"{version}: {row['failed']} / {len(row['rows'])} failed; {row['groups']}",
            flush=True,
        )
        builds.append(row)
    report = pack(builds)
    junit(builds, args.out / "junit.xml")
    (args.out / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    if matrix:
        compare(builds)
        print("Verified historical fix boundaries, including final follow-up release.")
        return 0
    return 1 if row["failed"] else 0


if __name__ == "__main__":
    import sys

    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001 - reserve exit code 2 for infrastructure errors
        print(f"Execution or contract error: {exc}", file=sys.stderr)
        sys.exit(2)
