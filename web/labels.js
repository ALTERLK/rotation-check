// Both languages use the same numeric observations and verdicts.
const labels = {
  library:["测试用例","Test cases"],
  timeline:["战斗时间轴","Combat timeline"],
  choose:["点击命中标记查看伤害","Select a hit to inspect damage"],
  prev:["上一个命中","Previous hit"],
  next:["下一个命中","Next hit"],
  overview:["查看版本矩阵 ↓","Release matrix ↓"],
  title: ["战斗数值回归", "Combat regression report"],
  intro: ["选择版本和用例，回看 gcsim 的逐帧伤害与上游修复。", "Compare frame-level combat logs across gcsim releases and inspect upstream fixes."],
  matrix: ["版本矩阵", "Release matrix"],
  legend: ["每格显示 6 个场景中的失败数", "Failures per six scenarios"],
  watch: ["看演示","Watch demo"],
  input: ["模拟输入", "Simulation input"],
  evidence: ["原始记录与随机种子", "Raw samples and random seeds"],
  local: ["本机复测", "Local replay"],
  run: ["运行 24 个场景", "Run 24 scenarios"],
  history: ["每次运行单独保存至本地 MySQL。点击记录与存档比较。","Runs are saved in local MySQL. Select one to compare it with the archive."],
  note: ["本报告复测社区模拟器的历史问题，结果仅适用于所列配置，不代表正式游戏客户端表现。", "These checks reproduce historical issues in a community simulator. Results apply only to the tested configurations, not the game client."],
  source: ["上游修复","Upstream fix"],
  totals: ["失败总数","Failures"],
  mode: ["gcsim  /  战斗数值回归","gcsim  /  Combat regressions"],
  live: ["本地服务","Local server"],
  flip: ["交换版本","Swap releases"],
  left: ["左侧版本","First release"],
  right: ["右侧版本","Second release"],
  version: ["复测版本","Replay release"],
  ref: ["对照","Compare with"],
  more: ["输入与日志 ＋","Inputs and logs ＋"],
  less: ["收起日志 −","Hide inputs and logs −"],
  ok: ["通过","Pass"],
  fail: ["失败","Fail"],
  raw: ["首轮日志","First sample"],
  close: ["关闭","Close"]
};
const parts = {
  yanfei: [["烟绯","离场增益"],["Yanfei","Buff expiry"]],
  zhongli: [["钟离","岩脊判定"],["Zhongli","Stele hit"]],
  venti: [["温迪","暴击边界"],["Venti","CRIT limits"]],
  illuga: [["叶洛亚","属性倍率"],["Illuga","Scaling"]]
};
const english = {
  Y1:"Burst, swap out and back, then charge", Y2:"Burst, swap out for 150 frames, return", Y3:"Burst, swap out for 360 frames, return",
  Y4:"Swap without Burst, then charge", Y5:"Burst, stay on field for 150 frames", Y6:"Burst, stay on field for 360 frames",
  Z1:"Break stele immediately, talent 9", Z2:"Break stele immediately, talent 1", Z3:"Break stele immediately, talent 6",
  Z4:"Keep stele, talent 9", Z5:"Keep stele, talent 1", Z6:"Keep stele, talent 6",
  V1:"Tap skill at 0% CRIT", V2:"Hold skill at 0% CRIT", V3:"Normal attack at 0% CRIT",
  V4:"Tap skill at 100% CRIT", V5:"Hold skill at 100% CRIT", V6:"Normal attack at 100% CRIT",
  I1:"Tap skill with +300 EM", I2:"Hold skill with +300 EM", I3:"Tap skill with +400 DEF", I4:"Hold skill with +400 DEF",
  I5:"Tap skill at base stats", I6:"Hold skill at base stats"
};
const moves = {
  burst:["开大","Burst"], attack:["普攻","Attack"], swap:["切换","Swap"], charge:["重击","Charge"],
  wait:["等待","Wait"], skill:["战技","Skill"], yanfei:["烟绯","Yanfei"], venti:["温迪","Venti"]
};
const abilities = {
  "Done Deal":["元素爆发","Burst"],"Charge Attack":["重击","Charged hit"],
  "Stone Stele (Hold)":["长按","Hold"],"Stone Stele (Initial)":["生成","Initial hit"],"Stone Stele (Tick)":["共鸣","Pulse"],
  "Skyward Sonnett (Press)":["点按","Tap"],"Skyward Sonnett (Hold)":["长按","Hold"],"Normal 0":["普攻","Normal hit"],
  "Dawnbearing Songbird (Tap)":["点按","Tap"],"Dawnbearing Songbird (Hold)":["长按","Hold"]
};
const kind = {"对照":"Control","触发":"Trigger","参照":"Baseline"};
function expectation(row) {
  if(row.id==="Y4")return tr("不施放元素爆发，重击增伤应为基础值 24%。","Without Burst, the charged attack should retain only the 24% base bonus.");
  if(row.group==="yanfei")return row.role==="对照"
    ?tr("开大后留在场上，重击伤害和增伤应高于未开大的 Y4。","Staying on field should preserve the Burst bonus and deal more damage than Y4.")
    :tr("切换角色应清除元素爆发的重击加成。切回后，重击应与未开大的 Y4 一致。","Swapping out should clear the Burst bonus. The charged hit should match Y4 (no Burst).");
  if(row.group==="zhongli")return row.ref
    ?tr("岩脊立即破碎时，应保留生成伤害，不再触发持续共鸣。","An immediately broken stele should deal its initial hit but never pulse.")
    :tr("岩脊持续存在时，应在生成后每 120 帧触发一次共鸣，本用例共 4 次。","The stele should deal one initial hit and four pulses at 120-frame intervals.");
  if(row.group==="venti")return tr("将暴击率固定在 0% 或 100%，逐次核对命中的暴击标志。","Set CRIT Rate to 0% or 100% and check every hit against that boundary.");
  return row.ref?tr("提高元素精通或防御力后，同一招式的伤害应高于基础面板。","Raising Elemental Mastery or DEF should increase damage for the same skill.")
    :tr("不额外增加属性时，基础战技伤害应大于零。","The skill should still deal positive damage at base stats.");
}
