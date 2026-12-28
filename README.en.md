# Rotation Check

[简体中文](README.md)

Rotation Check is a set of regression tests for [gcsim](https://github.com/genshinsim/gcsim), a community combat simulator for Genshin Impact. It replays 24 scenarios on five releases, checks how off-field buffs, geo constructs, crit boundaries and stat changes affect damage, and reproduces four defects that have since been fixed. The comparisons describe the simulator. In-game behaviour needs separate testing.

The [report](https://alterlk.github.io/rotation-check/?lang=en) lets you step through every hit. In [this charged attack](https://alterlk.github.io/rotation-check/?lang=en&case=Y1), the same rotation lands on frame 176 in both versions: v2.51.0 reports 537.20 damage and v2.52.0, with the fix, 378.91. There is also a [38-second walkthrough](https://alterlk.github.io/rotation-check/?lang=en#video) ([MP4](https://raw.githubusercontent.com/ALTERLK/rotation-check/main/docs/media/walkthrough-en.mp4)). The raw results are in [evidence/report.json](evidence/report.json).

[![The English report compares Yanfei’s charged hit at frame 176 across two gcsim releases.](docs/media/report-en.png)](https://alterlk.github.io/rotation-check/?lang=en&case=Y1)

In the report, select **F25 Burst** and then **F176 Charged hit** below the timeline. Use the left and right arrow keys to move between hits.

## Example: a bonus that survived the swap

Cast Yanfei’s Burst, switch to Venti for one normal attack, then switch back to Yanfei for a charged attack. Both versions land the hit on frame 176 with identical base damage. Neither hit is critical. The difference comes from a damage bonus that survived the swap.

| Scenario | v2.51.0 | v2.52.0 | What it checks |
|---|---:|---:|---|
| [Y1 Burst, swap out and back](https://alterlk.github.io/rotation-check/?lang=en&case=Y1) | **537.20** | **378.91** | Leaving the field should clear the bonus. |
| [Y4 Same swap without Burst](https://alterlk.github.io/rotation-check/?lang=en&case=Y4) | 378.91 | 378.91 | The hit after the swap should match this control. |
| [Y5 Burst, stay on field for 150 frames](https://alterlk.github.io/rotation-check/?lang=en&case=Y5) | 891.70 | 891.70 | The buff should remain active on field. |

The Y1 damage bonus fell from **75.8% to 24.0%**. Y4 checks for a change in baseline damage. Y5 confirms that the fix preserved the on-field effect. The [upstream patch](https://github.com/genshinsim/gcsim/pull/3302) clears the status on the character. The previous code cleared a global status instead.

Frame logs: [before](evidence/samples/2.51.0/Y1.json), [after](evidence/samples/2.52.0/Y1.json) and the [control without Burst](evidence/samples/2.52.0/Y4.json).

## Four historical issues across five releases

Each cell counts failures among six scenarios. Select a mechanic to inspect the affected release alongside the upstream fix.

| Mechanic | Upstream fix | 2.48.8 | 2.49.0 | 2.51.0 | 2.52.0 | 2.52.1 |
|---|---|---:|---:|---:|---:|---:|
| [Yanfei buff expiry](https://alterlk.github.io/rotation-check/?lang=en&case=Y1) | [#3302](https://github.com/genshinsim/gcsim/pull/3302) | 3 | 3 | 3 | 0 | 0 |
| [Zhongli’s initial stele hit](https://alterlk.github.io/rotation-check/?lang=en&case=Z1) | [#3301](https://github.com/genshinsim/gcsim/pull/3301) | 3 | 3 | 3 | 0 | 0 |
| [Venti at CRIT Rate limits](https://alterlk.github.io/rotation-check/?lang=en&case=V1) | [#3210](https://github.com/genshinsim/gcsim/pull/3210) | 2 | 0 | 0 | 0 | 0 |
| [Illuga EM and DEF scaling](https://alterlk.github.io/rotation-check/?lang=en&case=I1) | [#3205](https://github.com/genshinsim/gcsim/pull/3205) | 6 | 0 | 0 | 0 | 0 |
| **Failed scenarios** | | **14** | **6** | **6** | **0** | **0** |

The 24 scenarios include 12 triggers, 10 unaffected controls and two base-stat references. Three repetitions of each release and scenario give **120 distinct combinations and 360 replays**. All ten unaffected controls passed in every release.

The scenarios target known fixes in a community simulator. The results apply only to these inputs. They cannot establish how the game client behaves or estimate detection rates for unseen bugs.

## Linnea’s normal attack timing

This study varies the wait before Linnea’s next attack after four consecutive skills, to see when the attack triggers a skill recast. The [timing table](https://alterlk.github.io/rotation-check/linnea.html?lang=en) and [all observations](evidence/linnea/results.json) come from [boundary.py](boundary.py). Each of the three builds ran 13 consecutive wait values and two controls, three times each.

| Build | wait(34) | wait(35) | wait(36) |
|---|---|---|---|
| v2.52.0 | Normal hit | Normal hit | Normal hit |
| v2.52.1 | Lumi crush | **3 execution errors** | Normal hit |
| [b68daff](https://github.com/genshinsim/gcsim/commit/b68daff5651393e35736171fffd5a8548ee150e8) source build | Normal hit | Normal hit | Normal hit |

[Upstream #3304](https://github.com/genshinsim/gcsim/pull/3304) allowed a normal attack to trigger a recast. [Follow-up #3306](https://github.com/genshinsim/gcsim/pull/3306) changed cooldown and recast timing and interpreted `attack` as a normal attack action. Expectations change with that definition. This comparison cannot isolate the contribution of any one code change.

These **135 executions** are separate from the main report. 132 produced complete traces. Three runs with the same input exited with code 1 and reported a negative charge count. They have no hit data. The wait parameter differs from the elapsed frames between actions.

<details>
<summary>Verify or repeat this experiment</summary>

Run `python boundary.py` to verify the archive offline. It contains a first-run trace for each of the 44 successful combinations, plus observations or an error summary for every run. Run `python boundary.py --export` to regenerate the study page.

To run the experiment again, start in a directory named `rotation-check`. These commands build the upstream CLI in a separate sibling directory. The archived source build used Go 1.27.5 on Windows x64. The output directory must be new. Use `--out` to change the default of `out/linnea`.

```sh
python fetch.py 2.52.0
python fetch.py 2.52.1
git clone https://github.com/genshinsim/gcsim.git ../gcsim-src
git -C ../gcsim-src checkout --detach b68daff5651393e35736171fffd5a8548ee150e8
cd ../gcsim-src
go build -mod=readonly -trimpath -buildvcs=false -o gcsim-b68daff.exe ./cmd/gcsim
cd ../rotation-check
python boundary.py --source-build ../gcsim-src/gcsim-b68daff.exe
```

</details>

## How a verdict is computed

1. The [runner](engine.py) verifies the release digest and runs each [scenario](scenarios.py) in a separate process. It cross-checks hit events against calculation logs. If inputs differ, logs are missing or key events drift across repeats, it raises an execution error.
2. Each assertion receives the scenario, the observed trace and an optional control trace. The release number is absent from the assertion inputs. Checks cover buff expiry, initial hits and pulses, critical hits at 0% and 100%, and damage changes after a stat increase.
3. The historical check compares the resulting verdicts with the expected fix boundaries. Results are available as [JSON](evidence/report.json) and [JUnit XML](evidence/junit.xml). The report links each case to the first execution trace.

## Verify locally

**Open the report.** After downloading the repository, open [docs/index.html](docs/index.html) in a browser. It contains the comparison data. The two walkthroughs are in [docs/media](docs/media).

**Check the archive.** With Python 3.11 or newer, run the following command. It needs only the standard library. It recomputes decisions from 120 first-run logs and checks the JUnit results and all 360 recorded seeds. Only the first trace per combination is stored.

```sh
python verify.py
```

**Run fresh simulations.** Start in a virtual environment. This downloads five pinned [gcsim releases](https://github.com/genshinsim/gcsim/releases) and verifies their [SHA-256 digests](releases.lock.json). The archived run used Python 3.12 on Windows x64, where the binaries take about 190 MB.

```sh
python -m pip install -r requirements.txt
python -m pytest -q
python fetch.py all
python run.py matrix --repeat 3 --raw
```

Fresh results go to `out/`, leaving the archive intact. Matrix mode checks whether the historical failure pattern matches the known fixes. To gate a single release, run `python run.py 2.52.1 --repeat 1`. Exit code 0 means all scenarios passed, 1 indicates failed scenarios and 2 indicates an execution or validation error. Using `2.51.0` should yield six failures and exit code 1.

## Local replay service

`python server.py` starts a read-only report at [127.0.0.1:8150](http://127.0.0.1:8150). For live replays, create a dedicated empty schema in local MySQL 8.4. Set `RC_DATABASE`, `RC_USER`, `RC_PASSWORD` and optionally `RC_PORT` (default 3306). Grant only CREATE, SELECT, INSERT and UPDATE on that schema. Restart the server to submit runs, inspect recent results and compare them with the archive.

- `POST /api/runs` accepts a pinned release and one to three repeats. Supply an `Idempotency-Key` header. Identical retries return the existing run. Reusing a key with different inputs returns HTTP 409.
- `GET /api/runs` returns the 20 most recent runs. `GET /api/runs/{id}` returns verdicts and trace details. A worker accepts two batches at a time and returns HTTP 429 when busy.
- Set `RC_INTEGRATION=1` to include the MySQL integration test in pytest. The service is intended for local use. Interrupted tasks do not resume after a process restart.

After editing the [viewer](web/) or archive, run `python server.py --export` to refresh the static report. GitHub Pages displays archived results without running the simulator or connecting to a database.

See the gcsim [CLI reference](https://docs.gcsim.app/reference/cli/) and [configuration syntax](https://docs.gcsim.app/reference/config/) for the simulator itself.

## Licence

The test cases, assertions and reporting interface in this repository are under the [MIT licence](LICENSE). The simulation engine and historical fixes are the work of the gcsim community. The tests run entirely in the community simulator and require no game account or client.
