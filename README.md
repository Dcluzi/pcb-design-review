# PCB Design Review

适用于 KiCad 的 PCB 原理图设计、元器件排布与布线审查 Skill。支持 ERC/DRC、封装核对、改版对比和投板前检查。

## 项目缘起

我们希望探索如何让 AI 真正参与 PCB 工程设计，并具备自主寻找方案、验证结果和持续改进的能力。

PCB 设计涉及电路功能、器件选型、空间排布、布线、信号完整性和制造工艺。这些问题相互耦合，合理的设计往往存在多种解法。大语言模型能够理解设计意图、分析工程经验和提出候选方案，但其输出仍需要客观、可重复的工程验证。例如，一块 PCB 即使通过 ERC 和 DRC，也可能因为关键器件被标记为不装配而丧失原有功能。

因此，我们从问题拆解入手，依据**问题边界是否明确、解空间的大小，以及验证结果的难度**，将复杂的 PCB 设计任务拆分为可以独立求解和验收的子问题。让大模型发挥理解与推理能力，让传统优化算法负责可计算的搜索，让 KiCad 和独立检查程序提供工程证据。我们同时参考 Cadence、Quilter、Flux、Freerouting 等成熟项目的公开方案，逐步建立适合自身目标的设计流程。

对于边界清晰、候选方案众多、验证成本较低的任务，我们希望借助 `/goal` 实现跨轮次的自主探索。Agent 可以在冻结的约束和预算下反复生成、验证、修正方案，保留每轮证据，并依据预先定义的验收条件决定何时结束。对于依赖经验判断、物理实验或外部决策的任务，则先补齐必要信息，再确定能够自动化的部分。

我们选择从简单、可复现的电路开始，优先建立独立验收体系，再逐步扩展到自动布局、自动布线和更复杂的硬件设计。每一阶段都保留基线、失败案例、测试结果和开发日志，使后续研发可以延续、复现和检验前面的成果。

**最终，我们希望构建一个能够以真实工程约束为依据，在可验证的范围内自主迭代的 PCB 设计 Agent。**

- [Skill 指令](SKILL.md)
- [设计与审查规范](references/rules.md)
- [KiCad 操作手册](references/kicad.md)
- [技术资料](references/sources.md)
- [开发日志与验证记录](docs/DEVELOPMENT.md)

## 哪些工作适合 /goal

[任务判定和可复制目标](references/goals.md) · [开发任务与依赖](docs/GOAL-BACKLOG.md)

分步运行只用于边界清楚、验收可重复且确实需要多轮推进的工作。scripts/goal.py 提供 init、status 和 step。每次验证一个候选，达到长度目标后还要独立复验。预算耗尽、输入变化或缺证据都不会返回已达标。脚本本身不启动平台目标。

```bash
/usr/bin/python3 -B tests/goals.py work/goal-regression
```

## 可复现的 RC 自动布局实验

用 KiCad 10.0.8 和配套 pcbnew、标准库验证。脚本生成自带样例，初筛 100 组布局并默认复验 3 组。候选 001 的顶层线段总长从 38.109 mm 缩短至 14.643 mm，详见 [板图与开发日志](docs/DEVELOPMENT.md)。仅适用于本样例，复杂板继续使用通用审查流程。

```bash
/usr/bin/python3 -B scripts/optimize.py work/run1 --libs /usr/share/kicad --verify 3
/usr/bin/python3 -B tests/regression.py work/regression
/usr/bin/python3 -B tests/search.py work/search
```

在仓库根目录执行，按本机修改 Python 和标准库路径。每次使用新的输出目录。第一条命令输出 search.json，只有 improved 状态下才采用 selected.path 指向的候选工程。后两条命令重建反例并检查优化结果。详见 [操作方法与验收边界](references/kicad.md)。

## 使用

克隆或下载本仓库，保留完整目录结构，将整个 `pcb-design-review` 目录放入支持 SKILL.md 的 Agent 技能目录。调用方式如下。

**复核 PCB 改版**

> 用 $pcb-design-review 只读对比两版 KiCad 工程。预计只移动了连接器 J1，请检查其他变化，按风险列出证据、受影响的网络和复验步骤。

## 运行 PCB 示例

参见 [KiCad 操作手册](references/kicad.md)。生成示例板需要 KiCad CLI、元件库以及能导入匹配版本 pcbnew 的 Python 环境。可先运行以下命令检查环境。

```bash
kicad-cli version
python3 -c "import pcbnew as k; print(k.GetBuildVersion())"
```

若系统有多个 Python，请在后续命令中使用通过检查的解释器。将示例输出放在新目录，保留原工程。ERC 和 DRC 只覆盖已配置的检查项，投板前仍需核实器件、工艺及实物测试要求。

## 许可证

本仓库内容按 GNU 通用公共许可证第三版（GPL-3.0-only）授权，详情见 [LICENSE](LICENSE)。
