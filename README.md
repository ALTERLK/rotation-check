# Rotation Check

**中文**　[English](README.en.md)

**同一套操作，同在第 176 帧命中。为什么一个版本打出 537.20，另一个只有 378.91？**

[从这次重击开始逐帧查看](https://alterlk.github.io/rotation-check/?case=Y1)。Rotation Check 在《原神》社区模拟器 [gcsim](https://github.com/genshinsim/gcsim) 的 **5 个发布版本**上回放 **24 个场景**，复现了 **4 个已修复的问题**。这里展示的是模拟器版本之间的差异，不能直接推断正式游戏的表现。

**[打开交互报告](https://alterlk.github.io/rotation-check/)**　·　[观看 38 秒演示](https://alterlk.github.io/rotation-check/?lang=zh#video)　·　[莉奈娅时序实验](https://alterlk.github.io/rotation-check/linnea.html)　·　[下载 MP4](https://raw.githubusercontent.com/ALTERLK/rotation-check/main/docs/media/walkthrough-zh.mp4)　·　[查看实测数据](evidence/report.json)

[![Rotation Check 中文演示。烟绯离场后，两个版本在第 176 帧打出不同的重击伤害。](docs/media/report-zh.png)](https://alterlk.github.io/rotation-check/?case=Y1)

打开报告后，先点时间轴下方的 **F25 元素爆发**，再点 **F176 重击**。也可以用左右方向键逐次切换命中事件。

## 同一发重击，为什么多出 158.29 点伤害？

烟绯施放元素爆发，切到温迪普攻一次，再切回烟绯重击。两个版本都在第 176 帧命中，基础伤害相同，也都没有暴击。差异来自离场后仍然生效的重击增伤。

| 场景 | v2.51.0 | v2.52.0 | 验证目的 |
|---|---:|---:|---|
| [Y1 开大后切出再切回](https://alterlk.github.io/rotation-check/?case=Y1) | **537.20** | **378.91** | 切换角色后应清除增益 |
| [Y4 未开大，同样切人](https://alterlk.github.io/rotation-check/?case=Y4) | 378.91 | 378.91 | 切回后的伤害应与这组相同 |
| [Y5 开大后留场 150 帧](https://alterlk.github.io/rotation-check/?case=Y5) | 891.70 | 891.70 | 留场时增益应继续生效 |

Y1 的伤害加成从 **75.8% 回落到 24.0%**。Y4 排除了基础伤害变化，Y5 说明修复后留场增益依然生效。对照[上游修复 #3302](https://github.com/genshinsim/gcsim/pull/3302)，旧版在离场时清理的是全局状态，角色自身的增益仍在。

[旧版逐帧日志](evidence/samples/2.51.0/Y1.json)　·　[修复版逐帧日志](evidence/samples/2.52.0/Y1.json)　·　[未开大对照](evidence/samples/2.52.0/Y4.json)

## 四个历史问题，五个发布版本

每格为该组 6 个场景中的失败数。点击机制名称可以直接切换到对应的修复前后版本。

| 机制 | 上游修复 | 2.48.8 | 2.49.0 | 2.51.0 | 2.52.0 | 2.52.1 |
|---|---|---:|---:|---:|---:|---:|
| [烟绯离场增益](https://alterlk.github.io/rotation-check/?case=Y1) | [#3302](https://github.com/genshinsim/gcsim/pull/3302) | 3 | 3 | 3 | 0 | 0 |
| [钟离岩脊初始命中](https://alterlk.github.io/rotation-check/?case=Z1) | [#3301](https://github.com/genshinsim/gcsim/pull/3301) | 3 | 3 | 3 | 0 | 0 |
| [温迪暴击率边界](https://alterlk.github.io/rotation-check/?case=V1) | [#3210](https://github.com/genshinsim/gcsim/pull/3210) | 2 | 0 | 0 | 0 | 0 |
| [叶洛亚精通与防御倍率](https://alterlk.github.io/rotation-check/?case=I1) | [#3205](https://github.com/genshinsim/gcsim/pull/3205) | 6 | 0 | 0 | 0 | 0 |
| **失败场景合计** | | **14** | **6** | **6** | **0** | **0** |

24 个场景包含 12 个触发用例、10 个正常对照和 2 个基础面板参照。每个版本各运行 3 轮，共 **120 个版本与场景组合、360 次回放**。10 个正常对照在 5 个版本中均通过。

这些用例依据社区模拟器的已知修复设计。结果仅适用于所列输入，不能据此推断正式游戏客户端存在相同问题，或估计新缺陷的检出率。

## 莉奈娅的普攻会被判成战技吗？

[打开时序对照表](https://alterlk.github.io/rotation-check/linnea.html)　·　[实验代码](boundary.py)　·　[每轮记录](evidence/linnea/results.json)

莉奈娅连续施放四次战技后，改变最后一次普攻前的等待值。三个构建各跑 13 个连续取值和 2 个对照，每项重复 3 次。

| 模拟器构建 | wait(34) | wait(35) | wait(36) |
|---|---|---|---|
| v2.52.0 | 普攻 | 普攻 | 普攻 |
| v2.52.1 | 露米强化攻击 | **3 次均执行报错** | 普攻 |
| [b68daff](https://github.com/genshinsim/gcsim/commit/b68daff5651393e35736171fffd5a8548ee150e8) 源码构建 | 普攻 | 普攻 | 普攻 |

[上游 #3304](https://github.com/genshinsim/gcsim/pull/3304) 让普攻可以触发重施。[后续 #3306](https://github.com/genshinsim/gcsim/pull/3306) 同时调整了重施和冷却时间，并将 `attack` 解释为普攻动作。前后版本的预期因此不同。这里记录观测结果，不据此归因到单行修改。

这组实验独立于主报告。**135 次执行**中 132 次有完整记录，3 次在同一输入下返回 1，提示技能可用次数小于零。执行失败没有命中日志，没有用零伤害替代。`wait` 是脚本参数，与两次操作间的实际帧数不等。

<details>
<summary>核验记录和复跑时序实验</summary>

运行 `python boundary.py` 即可离线核对记录。仓库保存了 44 份成功组合的首轮日志，以及每次执行的关键字段或错误摘要。运行 `python boundary.py --export` 可更新实验页面。

要实际复跑，以下命令假定仓库目录为 `rotation-check`，使用独立的同级目录编译上游。存档使用 Windows x64 和 Go 1.27.5。新结果写入 `out/linnea`，已存在时请用 `--out` 指定其他目录。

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

## 如何判定

1. [执行器](engine.py) 校验发布包摘要，用独立进程运行每份[输入配置](scenarios.py)，交叉检查命中记录和计算日志。缺少日志、输入不符或重复运行的关键事件不一致时，单独报告执行错误。
2. [判定函数](engine.py) 只接收用例、实测记录和对照记录。它检查离场状态、岩脊生成与共鸣、暴击边界和属性变化对伤害的影响，不接收版本号。
3. 完成判定后，才将失败分布与上游修复版本比对。输出 [JSON](evidence/report.json) 和 [JUnit XML](evidence/junit.xml)。网页可切换用例，查看两版的技能顺序、各次命中和关联日志。

## 在本地复核

**直接看报告**　下载仓库后打开 [docs/index.html](docs/index.html)。报告内含对比数据，无需启动服务。视频文件位于 [docs/media](docs/media)。

**校验存档**　只需 Python 3.11 或更高版本。以下命令使用标准库从 120 份首轮日志重新计算判定，核对 JUnit 和 360 个种子。其余两轮保留种子，完整复跑需调用模拟器。

```sh
python verify.py
```

**运行模拟器**　在虚拟环境中执行。下列命令下载 5 个固定版本的 [gcsim CLI](https://github.com/genshinsim/gcsim/releases)（Windows x64 约 190 MB），按 [SHA-256 清单](releases.lock.json) 校验。存档在 Windows x64、Python 3.12 下生成。

```sh
python -m pip install -r requirements.txt
python -m pytest -q
python fetch.py all
python run.py matrix --repeat 3 --raw
```

新结果写入 `out/`，不会覆盖存档。`matrix` 检查各版本是否呈现预期的历史失败分布。要对单个版本设置通过条件，运行 `python run.py 2.52.1 --repeat 1`。返回码 0 表示全部通过，1 表示有场景失败，2 表示执行或数据校验异常。换成 `2.51.0` 应有 6 个场景失败，返回 1。

## Web 复测服务

`python server.py` 默认在 [127.0.0.1:8150](http://127.0.0.1:8150) 提供只读报告。要发起复测，请为本机 MySQL 8.4 准备专用空库，并通过环境变量提供 `RC_DATABASE`、`RC_USER`、`RC_PASSWORD` 和可选的 `RC_PORT`（默认 3306）。账号只需该库的建表、读写和更新权限。重启后可在网页中发起复测、查看历史和比对存档。

- `POST /api/runs` 接受固定版本及 1 至 3 次重复。携带 `Idempotency-Key` 请求头，重复请求返回同一任务，同键不同参数返回 409。
- `GET /api/runs` 查询最近 20 条记录，`GET /api/runs/{id}` 查看判定与逐帧数据。单进程最多并发两批，超额返回 429。
- 设置 `RC_INTEGRATION=1` 后运行 pytest 可执行 MySQL 集成测试。服务只供本机使用，进程中断后未完成任务不会自动恢复。

修改 [界面源码](web/) 或存档后，运行 `python server.py --export` 更新静态报告。GitHub Pages 只展示存档，不连接数据库或执行模拟器。

[上游仓库](https://github.com/genshinsim/gcsim)　·　[命令行文档](https://docs.gcsim.app/reference/cli/)　·　[配置语法](https://docs.gcsim.app/reference/config/)

本仓库提供测试用例、判定逻辑和报告界面。模拟器实现和历史修复归 gcsim 社区贡献者所有。测试仅调用社区模拟器，无需游戏账号或客户端。
