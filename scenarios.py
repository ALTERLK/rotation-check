"""Deterministic input families, independent of the tested build."""

from dataclasses import dataclass
from typing import NamedTuple


class Group(NamedTuple):
    name: str
    pr: int
    before: str
    fixed: str
    rule: str


GROUPS = {
    "yanfei": Group(
        "烟绯 · 离场状态",
        3302,
        "2.51.0",
        "2.52.0",
        "切换角色应清除大招的重击加成，切回后与未开大对照比较。",
    ),
    "zhongli": Group(
        "钟离 · 岩脊判定",
        3301,
        "2.51.0",
        "2.52.0",
        "岩脊立即破碎时保留生成伤害，不应产生持续共鸣。",
    ),
    "venti": Group(
        "温迪 · 暴击边界",
        3210,
        "2.48.8",
        "2.49.0",
        "固定面板暴击率为 0 或 100%，核对每次命中的暴击标志。",
    ),
    "illuga": Group(
        "叶洛亚 · 属性倍率",
        3205,
        "2.48.8",
        "2.49.0",
        "提高元素精通或防御力，点按和长按战技伤害应分别上升。",
    ),
}
VERSIONS = ("2.48.8", "2.49.0", "2.51.0", "2.52.0", "2.52.1")
WEAPON = {
    "yanfei": "apprenticesnotes",
    "zhongli": "beginnersprotector",
    "venti": "huntersbow",
    "illuga": "beginnersprotector",
}


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    group: str
    control: bool
    move: str
    stats: str = ""
    cr: int = 0
    ref: str = ""
    talent: int = 9

    def config(self):
        def actor(key, rate, stats, lv):
            return (
                f"{key} char lvl=90/90 cons=0 talent={lv},{lv},{lv};"
                + "\n"
                + f'{key} add weapon="{WEAPON[key]}" refine=1 lvl=90/90;'
                + "\n"
                + f"{key} add stats cr={rate - 0.05:.2f} {stats};"
                + "\n"
            )

        roster = actor(self.group, self.cr, self.stats, self.talent)
        if self.group == "yanfei":
            roster += actor("venti", 0, "", 9)
        return (
            "options iteration=1 duration=10 workers=1;\n"
            + roster
            + f"target lvl=100 resist=0.1;\nactive {self.group};\n{self.move}\n"
        )


def cases():
    yield Case(
        "Y1",
        "开大，切人后立即切回重击",
        "yanfei",
        False,
        "yanfei burst; venti attack; yanfei charge;",
        ref="Y4",
    )
    yield Case(
        "Y2",
        "开大，切人后等 150 帧再切回",
        "yanfei",
        False,
        "yanfei burst; venti attack; wait(150); yanfei charge;",
        ref="Y4",
    )
    yield Case(
        "Y3",
        "开大，切人后等 360 帧再切回",
        "yanfei",
        False,
        "yanfei burst; venti attack; wait(360); yanfei charge;",
        ref="Y4",
    )
    yield Case(
        "Y4", "未开大，切人后重击", "yanfei", True, "venti attack; yanfei charge;"
    )
    yield Case(
        "Y5",
        "开大留场，等 150 帧后重击",
        "yanfei",
        True,
        "yanfei burst; wait(150); yanfei charge;",
        ref="Y4",
    )
    yield Case(
        "Y6",
        "开大留场，等 360 帧后重击",
        "yanfei",
        True,
        "yanfei burst; wait(360); yanfei charge;",
        ref="Y4",
    )
    for n, lv in enumerate((9, 1, 6), 1):
        yield Case(
            f"Z{n}",
            f"长按后岩脊立即破碎，天赋 {lv}",
            "zhongli",
            False,
            "zhongli skill[hold_nostele=1];",
            talent=lv,
            ref=f"Z{n + 3}",
        )
        yield Case(
            f"Z{n + 3}",
            f"长按后岩脊保留，天赋 {lv}",
            "zhongli",
            True,
            "zhongli skill[hold=1];",
            talent=lv,
        )
    for i, (action, label) in enumerate(
        (("skill", "点按战技"), ("skill[hold=1]", "长按战技"), ("attack", "普通攻击"))
    ):
        for cr in (0, 1):
            yield Case(
                f"V{i + 1 + cr * 3}",
                f"{label}，暴击率 {cr * 100}%",
                "venti",
                bool(cr or i == 2),
                f"venti {action};",
                cr=cr,
            )
    for i, (param, label) in enumerate((("", "点按"), ("[hold=1]", "长按"))):
        for n, (attr, note) in enumerate(
            (("em=300", "元素精通 +300"), ("def=400", "防御力 +400"), ("", "基础面板"))
        ):
            yield Case(
                f"I{2 * n + i + 1}",
                f"{label}战技，{note}",
                "illuga",
                n == 2,
                f"illuga skill{param};",
                stats=attr,
                ref=f"I{5 + i}" if n != 2 else "",
            )


CASES = {x.id: x for x in cases()}
