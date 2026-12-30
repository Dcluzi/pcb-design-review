# 在 Glasgow 局部板上验证持续修复

研究来源为 Loren Ashfield 和 Daniel Rupawalla 的 [DeepPCB](https://github.com/arx-lab/deeppcb/tree/4489bbd3ae925bda374c02a5e19599a1fd5b5e87)。直接调用其原版测量程序。参考设计出自 [Glasgow Interface Explorer](https://github.com/GlasgowEmbedded/glasgow/tree/fe84050f28)。按[上游许可范围](https://github.com/arx-lab/deeppcb#license-and-attribution)分别处理软件、板和评测材料，详见[复用记录](https://github.com/Dcluzi/pcb-design-review/blob/main/docs/REUSE.md)。

## 从研究中取舍

上游固定起始工程和任务说明，区分布通与工程要求，评审时隐藏生成模型身份。原版 check_results.py 汇总已有判定，run_review.py 需要模型调用。我们只复用可离线执行的测量程序，将一个局部要求写成自己的确定性回归。未运行其模型评审，也未采用其评分文本。已知答案的样本只能用于调试。

| 子任务 | 谁验证 | 失败时做什么 |
|---|---|---|
| 固定项目、外部工具版本与输入 | SHA-256、同名工程、固定的配置文件 | 缺件或内容漂移则停，禁止模型补猜 |
| 检查 D17 装配标志、J2 锁定和位置 | KiCad 回读，加上编辑范围检查 | 拒绝越界，交回工程审查 |
| 确认连通和规则 | 重填铜后复跑参考板和候选的 DRC，按违规类型、严重度、对象与位置比较 | 有错误、未布通或新增违规即拒绝，既有警告继续展示 |
| 测量同一网络两焊盘之间的路径 | 原版 measure.py 的 path 命令 | 仅路径过长可缩小绕行量，其他失败停下 |
| 核对终态 | 另建副本从头复跑，对比整份结构化判定 | 有差异则保留证据并停下 |
| 确认 ESD 性能 | 器件资料、真实回流路径与实测 | 本实验不能放行 |

## 复现准备

从本仓库根目录运行，示例使用 Linux、KiCad 10.0.8 和能够导入对应 pcbnew 的 Python。外部依赖放在独立目录。已有对应副本时仅设置 D 和 PY。检查脚本不联网。

```bash
D="$PWD/../deeppcb-4489"
PY=/usr/bin/python3
git clone --filter=blob:none --no-checkout https://github.com/arx-lab/deeppcb.git "$D"
git -C "$D" -c core.autocrlf=false checkout 4489bbd3ae925bda374c02a5e19599a1fd5b5e87 -- verifier/tools tasks/esd-protection/answer-key tasks/SOURCES.md LICENSE README.md
"$PY" -B "$D/verifier/tools/tests/test_measure.py"
PCB="$D/tasks/esd-protection/answer-key/glasgow.kicad_pcb"
"$PY" -B scripts/engineering.py "$D" "$PCB" ../glasgow-base
```

将 PCB 换成候选的路径即可单次审查。要求同名 .kicad_pro，不能另带 .kicad_dru。输出必须为新目录。检查 evaluation.json、base/drc.json、trial/drc.json 和 path-0.log。返回码 0 表示局部满足，1 表示有明确违反，2 表示证据不足或调用失败。多项检查中已有硬性失败时即使后续测量失败仍拒绝，另存 error。

assets/glasgow.json 固定了输入和规则。只允许替换指定 UUID 对应的走线，保持首尾、线宽、层与网络，按原方向依次连接。文件其他区域要求文本相同，重新保存整板导致的格式变化也会保守拒绝。错料号由范围检查识别，不提供通用物料识别。可用 --profile 指定经审查的同格式配置，调整后必须重新建基线和反例。修复器只支持随附配置。

此处沿线最短路径为 5.84 mm。为区分小幅变化与人为绕行，本项目规定最多增加 0.10 mm，采用工具输出的百分之一毫米精度，且不增加过孔。5.94 mm 只用于这个回归，与器件电性能极限无关。path 不跟踪铺铜区内的通路，不能靠它判断回流完整性。此板缺完整原理图和制造上下文，未检查 ERC、完整图板一致性或实物。

## 续跑

```bash
RUN="$PWD/../glasgow-run"
"$PY" -B scripts/path_goal.py init "$D" "$RUN" --budget 4
"$PY" -B scripts/path_goal.py status "$D" "$RUN"
"$PY" -B scripts/path_goal.py step "$D" "$RUN"
```

每次只执行一次 step。根据输出继续，勿使用忽略所有非零码的循环。10 continue 可再试一个候选，11 recheck 只做一次复验，0 achieved 才有 selected，1 exhausted 保留失败，2 needs_review 停止。每次重启先查 status。预算 1 至 4，在初始化固化，复验另计一次。每次从同一参考板副本重建。检查点记录脚本、策略、历史文件的摘要，防止意外漂移，不提供对抗篡改的安全保证。一个目录只允许一个执行者，中断导致多出文件时保留现场并在新目录重跑。

> /goal 对固定 Glasgow 绕线实验执行最多四轮候选和一次复验。先检查外部依赖、验收器与初始板，按本页 init 或 status 恢复。唯一允许持续处理的是 path_length:0。每轮读 action.json、review/evaluation.json 和剩余预算。禁止修改原板、脚本、阈值、检查点或历史产物。仅 achieved 时交付 selected 的副本路径、四项测量信息（直线距离、路径、过孔、DRC 变化）与未覆盖项。其他终态报告阻断原因，不得扩大预算或声称投板通过。

四步操作足以脚本化，任务卡用于演练恢复和停机。真正需要 /goal 的场合应当有更大的可选方案空间和多轮诊断需求。脚本不会自行启动平台目标。
