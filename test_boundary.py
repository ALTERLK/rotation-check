import json

import pytest

import boundary as lab


def read():
    return json.loads((lab.TARGET / "results.json").read_bytes())


def test_archive_integrity_and_render():
    assert lab.check() == (132, 3)
    page = (lab.ROOT / "docs/linnea.html").read_text(encoding="utf8")
    assert page == lab.render()
    url = "https://alterlk.github.io/rotation-check/"
    assert page.count('rel="icon"') == page.count('name="description"') == 1
    assert f'rel="canonical" href="{url}linnea.html"' in page
    assert f'property="og:image" content="{url}linnea-preview.png"' in page
    assert (lab.ROOT / "docs/linnea-preview.png").read_bytes().startswith(b"\x89PNG")


def test_transition_is_bracketed_by_complete_runs():
    rows = {(r["version"], r["id"]): r for r in read()["rows"]}
    for v in lab.VERSIONS:
        assert rows[(v, "attack")]["samples"][0]["kind"] == "normal"
        assert rows[(v, "skill")]["samples"][0]["kind"] == "crush"
        for w in lab.WAITS:
            runs = rows[(v, f"w{w}")]["samples"]
            if v == "2.52.1" and w == 35:
                assert all(s == {"exit": 1, "error": lab.ERROR} for s in runs)
                continue
            expected = "crush" if v == "2.52.1" and w < 35 else "normal"
            assert all(s["exit"] == 0 and s["kind"] == expected for s in runs)
            assert all(s["actions"][-1][0] == 90 + w for s in runs)


@pytest.mark.parametrize("field", ["hit", "delay", "input", "actor"])
def test_malformed_trace_cannot_supply_a_verdict(field):
    case = lab.Probe("w34", 34)
    raw = json.loads((lab.TARGET / "2.52.1" / "w34.json").read_bytes())
    if field == "hit":
        next(event for event in raw["logs"] if event["event"] == "damage")["logs"][
            "damage"
        ] = 0
    elif field == "delay":
        next(event for event in raw["logs"] if event["msg"] == "executed wait")["logs"][
            "f"
        ] = 12
    elif field == "input":
        raw["config"] = raw["config"].replace("wait(34)", "wait(35)")
    else:
        raw["initial_character"] = "yanfei"
    with pytest.raises(ValueError):
        lab.observation(case, raw)
