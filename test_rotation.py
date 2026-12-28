import json
import os
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import server
from engine import CASES, GROUPS, LOCK, VERSIONS, adjudicate, build, compare, project

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "evidence" / "report.json").read_text(encoding="utf8"))
BY_V = {x["version"]: {r["id"]: r for r in x["rows"]} for x in DATA["builds"]}


def raw(v, k):
    return json.loads(
        (ROOT / "evidence" / "samples" / v / f"{k}.json").read_text(encoding="utf8")
    )


@pytest.mark.parametrize("v", VERSIONS)
@pytest.mark.parametrize("k", CASES)
def test_rederive_saved_verdict(v, k):
    case = CASES[k]
    record = raw(v, k)
    trace = project(case, record)
    ref = project(CASES[case.ref], raw(v, case.ref)) if case.ref else None
    verdict = adjudicate(case, trace, ref)
    row = BY_V[v][k]
    assert row["seeds"][0] == str(record["seed"])
    assert row["config"] == case.config()
    for field, value in {**verdict, **trace}.items():
        assert row[field] == value


def test_published_report_matches_archive():
    page = (ROOT / "docs" / "index.html").read_text(encoding="utf8")
    assert page == server.render(True)
    url = "https://alterlk.github.io/rotation-check/"
    assert page.count('name="description"') == 1
    assert f'rel="canonical" href="{url}"' in page
    assert page.count('rel="icon"') == 1
    assert f'property="og:image" content="{url}social-preview.png"' in page
    assert 'name="twitter:card" content="summary_large_image"' in page
    assert "<noscript>" in page and "https://github.com/ALTERLK/rotation-check" in page
    assert (ROOT / "docs/social-preview.png").read_bytes().startswith(b"\x89PNG")
    assert all(
        tag not in page for tag in ("__MATRIX__", "__STYLE__", "__SCRIPT__", "__TEXT__")
    )
    for language in ("zh", "en"):
        media = ROOT / "docs" / "media"
        assert (media / f"report-{language}.png").read_bytes().startswith(b"\x89PNG")
        assert (media / f"walkthrough-{language}.mp4").read_bytes()[4:8] == b"ftyp"


def test_archive_without_runtime():
    from verify import verify

    assert verify() == (120, 360)


def test_release_boundaries_and_totals():
    assert compare(DATA["builds"])
    assert len(CASES) == 24
    assert len({c.config() for c in CASES.values()}) == len(CASES)
    assert len(DATA["builds"]) == 5
    for x in DATA["builds"]:
        assert x["sha256"] == LOCK[x["version"]][x["asset"]]
        assert x["failed"] == sum(not r["pass"] for r in x["rows"])
        assert x["groups"] == sorted({r["group"] for r in x["rows"] if not r["pass"]})
        assert all(len(set(r["seeds"])) == x["repeat"] == 3 for r in x["rows"])
        assert all(r["pass"] for r in x["rows"] if r["role"] == "对照")
    assert DATA["groups"] == {k: g._asdict() for k, g in GROUPS.items()}


@pytest.mark.parametrize(
    "reason",
    [
        "no_damage",
        "different_config",
        "wrong_crit",
        "bad_damage",
        "missing_calc",
        "no_swap",
    ],
)
def test_bad_observation_is_an_error_not_a_pass(reason):
    a = raw("2.52.0", "Y1")
    if reason == "different_config":
        a["config"] += " invalid"
    if reason == "no_damage":
        a["logs"] = []
    if reason == "wrong_crit":
        next(x for x in a["logs"] if x["event"] == "calc")["logs"]["cr"] = 0.8
    if reason == "bad_damage":
        next(x for x in a["logs"] if x["event"] == "damage")["logs"]["damage"] = -1
    if reason == "missing_calc":
        a["logs"] = [x for x in a["logs"] if x["event"] != "calc"]
    if reason == "no_swap":
        a["logs"] = [x for x in a["logs"] if x["msg"] != "executed swap"]
    with pytest.raises(ValueError):
        adjudicate(CASES["Y1"], project(CASES["Y1"], a), BY_V["2.52.0"]["Y4"])


def test_junit_crosschecks(tmp_path):
    from xml.etree import ElementTree as ET

    from run import junit

    junit(DATA["builds"], tmp_path / "junit.xml")
    root = ET.parse(tmp_path / "junit.xml")
    assert len(root.findall(".//testcase")) == 120
    assert len(root.findall(".//failure")) == 26
    assert "Frame 176" in root.find(".//testcase[@classname='yanfei']/failure").text


def test_unknown_version():
    with pytest.raises(ValueError):
        build("../unknown")


def test_changed_control_fails_matrix():
    d = deepcopy(DATA["builds"])
    next(x for x in d[0]["rows"] if x["id"] == "Y4")["pass"] = False
    with pytest.raises(ValueError):
        compare(d)


def test_missing_row_fails_matrix():
    d = deepcopy(DATA["builds"])
    d[-1]["rows"].pop()
    with pytest.raises(ValueError):
        compare(d)


def test_exclude_drift(monkeypatch):
    monkeypatch.setattr("engine.check_build", lambda v: None)
    count = [0]

    def unstable(v, c, save):
        count[0] += 1
        return {"hits": [count[0]]}, "123"

    monkeypatch.setattr("engine.run_one", unstable)
    with pytest.raises(ValueError, match="unstable"):
        build("2.52.1", 2, workers=1)


def test_offline_and_api_contract(monkeypatch):
    monkeypatch.delenv("RC_DATABASE", raising=False)
    client = TestClient(server.app)
    assert client.get("/").status_code == 200
    assert client.get("/api/runs").status_code == 503
    for params in [
        {"version": "x"},
        {"version": "2.52.0", "repeats": 0},
        {"version": "2.52.1", "path": "file"},
    ]:
        assert (
            client.post(
                "/api/runs", headers={"Idempotency-Key": "replay_a"}, json=params
            ).status_code
            == 422
        )
    assert client.post("/api/runs", json={"version": "2.52.1"}).status_code == 422


@pytest.mark.skipif(
    os.getenv("RC_INTEGRATION") != "1",
    reason="requires isolated MySQL schema & local binaries",
)
def test_mysql_roundtrip_and_retry():
    server.init()
    c = TestClient(server.app)
    for v in ("2.51.0", "2.52.0"):
        tag = uuid4().hex

        def send(ver, tag=tag):
            return c.post(
                "/api/runs", headers={"Idempotency-Key": tag}, json={"version": ver}
            )

        a = send(v)
        assert a.status_code == 202
        id = a.json()["id"]
        assert send(v).json()["id"] == id
        assert send("2.48.8").status_code == 409
        assert c.get("/api/runs/a").status_code == 404
        assert c.get("/api/runs").json()[0]["id"] == id
        saved = c.get(f"/api/runs/{id}").json()
        assert saved["state"] == "done"
        assert saved["failed"] == sum(not row["pass"] for row in BY_V[v].values())
        assert len(saved["result"]["rows"]) == 24
        assert (
            server.execute(
                "SELECT COUNT(*) AS n FROM rotation_runs WHERE idem=%s",
                (tag,),
                one=True,
            )["n"]
            == 1
        )
