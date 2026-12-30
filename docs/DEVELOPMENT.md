# PCB 自动布局开发日志

## 2026-12-30 · 01 设定可复现的起点

基于 [dee74c7](https://github.com/Dcluzi/pcb-design-review/commit/dee74c7f3853f2bd1b90f473aa6aeedddfc3d377)。已有工具可以导出网表、检查工程和识别差异。测试板 C 的 C1 被设为不装，网表引脚仍存在，图板一致且 DRC 没有活动发现。为防止优化器通过漏装器件缩短线路，先单独定义验收条件，再实现搜索。

### 公开方案如何影响实现

| 一手资料 | 公开做法 | 本项目的决策与检验 |
|---|---|---|
| [Cadence Allegro AI Studio](https://www.cadence.com/en_US/home/tools/pcb-design-and-analysis/allegro-ai-studio.html) | 自动布局、受约束的布线 | 将固定器件、网表、板框和线宽放在搜索之外。移动 J1 必须被拒绝。 |
| [Flux 路由工作流](https://docs.flux.ai/tutorials/auto-layout) | 路由前检查规则，可指定操作范围 | 限制操作对象为示例副本中的 R1、C1 和相关走线，原工程保持不变。 |
| [Quilter 候选排序](https://docs.quilter.ai/candidate-review/sorting) | 结合布通、DRC、工艺与物理约束评价方案 | 先排除不合格和证据不足的候选，只对通过的候选比较实际铜线长度。 |
| [Freerouting 发布与基准记录](https://github.com/freerouting/freerouting/releases) | 使用固定样本和逐板记录跟踪回归 | 在仓库保存生成方法、反例、运行命令和实测摘要，区分搜索尝试数与完整核验数。 |

以上为公开工作流参考。实现采用本地 Python 和 KiCad，未调用厂商云端、复刻未公开模型或使用厂商性能数据作本项目结果。

### 交付顺序

1. T01 读取基准。30 × 20 mm 双层 RC 板，3 件、7 脚、3 网。原始走线共 38.108829 mm。
2. T02 建立独立验收。A 通过，B 应同时报线宽和漏装，C 应报漏装。补充错值、缺文件、越权移动和报告异常。
3. T03 固定 J1，探索 R1、C1 的布局并重新布线。给出回读长度、筛选记录、独立复验、失败及无改进时的行为。首轮上限 100 组。
4. 每轮记录输入版本、决策依据、改动、复现命令、结果、局限与下一步。电气性能、实物和制造放行单独验收。

## 2026-12-30 · 02 独立验收与反例回归

从 [01 的验收计划](https://github.com/Dcluzi/pcb-design-review/commit/39f0a5062884bced7a69f21044fbc5ce45ecd55e) 开始。T01、T02 只覆盖自带的单页 RC 工程。用 KiCad 10.0.8、本机配套库和 pcbnew，在新目录运行以下命令。

```bash
/usr/bin/python3 -B tests/regression.py work/rc-tests
/usr/bin/python3 -B scripts/evaluate.py work/rc-tests/C/filter.kicad_pro work/recheck-c
```

第二条预期退出 1。每个工程的 checks 保留 ERC、DRC、网表和命令记录。board.json 记录板框、器件和线路。bom.csv 与 pos.csv 分别从图和板重新导出。evaluation.json 中 0/pass 表示本样例指定检查通过，1/reject 表示发现违规，2/unknown 表示无法完整验收。复跑请换新目录。

| 样例或故障 | 实际结果 | 关键证据 |
|---|---|---|
| A 原版 | pass | 7 脚，3 网，38.108829 mm |
| B 线宽 0.15 mm，C1 不装 | reject | 低于 0.20 mm，DRC 1 错，图板 DNP 和两份装配输出均检出 |
| C 线宽 0.22 mm，C1 不装 | reject | DRC 0 错，按独立装配要求拒绝 |
| C1 从 100n 改为 10n | reject | 电气规则无活动发现，标称值与合同不符 |
| J1 右移 1 mm | reject | 固定坐标违反要求 |
| 删去 IN 一段导线 | reject | 未连接 1 项 |
| 缺少原理图 | unknown | 无法取得输入，阻止采用 |
| 额外忽略线宽检查 | 拒绝 | 超出允许忽略项 |
| 缺少图板一致性检查 | 证据不足 | 检查不完整 |

**调试记录。** 初次在循环内用 Remove 移走走线，随后出现 SWIG 对象异常，开路样本得到 unknown。对仅供丢弃的内存副本改用 Delete 后，两组运行中的异常消失。原 A/B/C 复测与从零重建的样例一致。重建的七组工程及两项报告测试均通过，脚本同时比较验收前后输入目录的文件内容。工程默认忽略 4 项 ERC 和 5 项 DRC，具体键保存在独立的 [约束文件](../assets/rc-contract.json)。未核实实物器件、工差和频响。下一步用同一套验收筛选新布局。

## 2026-12-30 · 03 有限布局搜索与复跑

以 [02 独立验收](https://github.com/Dcluzi/pcb-design-review/commit/6d4b1471dc5ae5c7a63782c6fd54e1fa7e71b4e0) 为准，完成 T03。用同一份生成的原理图和工程规则，固定 J1、板框、双层结构、线宽 0.25 mm 和三个网络。在内存副本中移除走线，R1、C1 各有 5 个横坐标和 2 个角度，纵坐标固定，合计 100 组。每次重新获取焊盘坐标，IN 和 GND 用直线或 45° 折线，OUT 共用一段主干并向两个器件分支。

| 基准 | 通过检查的最短候选 001 |
|---|---|
| ![原始布局](rc-run/before.svg) | ![候选布局](rc-run/after.svg) |

KiCad 导出的顶层铜、正面丝印和板框，同一比例，深色背景用于阅读。R1 横坐标从 102 mm 改至 98.5 mm，C1 从 109 mm 改至 98.5 mm，两者角度均保持 −90°。

| 网络 | 基准 mm | 候选 001 mm |
|---|---:|---:|
| IN | 7.341726 | 3.841726 |
| OUT | 16.446087 | 6.980000 |
| GND | 14.321016 | 3.821016 |
| 总计 | 38.108829 | 14.642742 |

筛选按路径几何长度排序，只有前三项接受完整软件复验。001、004、002 分别为 14.642742、14.805000、15.096726 mm，均通过。首项相对基准缩短 61.58%。结果仅说明这块稀疏测试板的线段总长变化，不证明全局最优、信号质量或量产能力。97 项未经完整复验。详见 [候选摘要](rc-run/search.json) 和 [获选布局与路径](rc-run/plan.json)。

```bash
/usr/bin/python3 -B tests/search.py work/search-check
```

两次独立运行的 screen.json、search.json、获选 plan.json 一致。测试另行回读两块板，对比图纸和项目文件、检查修改范围及线宽，防止拒绝项、证据不足项或等长方案胜出，并验证重复使用目录时拒绝覆盖。图形导出与板图已目视复核。当前实现只使用确定性搜索和专用布线模板。后续优先实现可中断、可验收的分步任务，再扩展障碍物、回流和多样本测试。
