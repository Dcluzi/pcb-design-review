# PCB Design Review

适用于 KiCad 的 PCB 原理图设计、元器件排布与布线审查 Skill。支持 ERC/DRC、封装核对、改版对比和投板前检查。

## 写在前面

我是一名大学生。身处 AI 技术飞速发展的时代，我也想亲手做出一些属于自己的东西，哪怕它还很小，哪怕它很快就会过时。这个项目就是我的一次尝试。

在尝试用 AI 设计 PCB 的过程中，我发现，从向模型输入一句自然语言的“许愿”，到得到一块边界明确、满足严格工程约束的 PCB，中间存在着相当大的鸿沟。这一过程过于依赖模型临场发挥，往往需要反复沟通、检查和修改，既耗时耗力，又有些像抽奖。

近日，我想起了之前看到的 Lidang 关于 AI 优势应用领域的一篇帖子。这给了我一个启发。我可以从三个维度判断一个问题是否适合交给 AI 持续求解。

- 问题的边界是否足够明确？
- 问题是否具有足够大的搜索空间？
- 验证一个解的成本是否足够低？

今天，我决定把这个思路应用到 PCB 设计上。

我希望先将一个复杂的 PCB 设计问题拆解成若干边界明确、能够独立验收的子问题，再借助 `/goal` 等机制，让 Agent 在明确的约束下持续搜索、验证和迭代。为此，我选择先构建独立的验收体系，再逐步实现自动布局、自动布线和更复杂的设计能力。既然已经有许多成熟的 EDA 工具与相关研究，我也希望充分借鉴它们的经验，尽可能少走弯路。

当然，我很清楚基础模型的能力还在快速进步。也许未来的 GPT-7 不需要这个 Skill，就能直接完成比我这个项目更出色的 PCB 设计。届时，这个项目的具体实现甚至可能失去存在的必要。

但我依然觉得这件事值得做。如何把现实世界中一个模糊、复杂的问题，转化为 AI 能够持续求解、独立验证并逐步收敛的工程问题，这种思维方式对 Agent 的实际应用有着更长久的价值。无论未来的模型有多强大，明确我们真正想要的结果，以及如何判断这个结果是否达成，仍然是值得思考的事情。

**这个项目既是我对 PCB 自动化设计的一次探索，也是我在 AI 时代学习如何理解问题、拆解问题，并借助 Agent 解决现实工程问题的一次实践。**

我会公开记录整个开发过程，包括成功、失败和不断修正的思路。如果这些记录能够给同样想利用 AI 做点什么的人带来一点启发，那就已经很有意义了。

- [Skill 指令](SKILL.md)
- [设计与审查规范](references/rules.md)
- [KiCad 操作手册](references/kicad.md)
- [技术资料](references/sources.md)
- [开发日志与验证记录](docs/DEVELOPMENT.md)
- [前人工作、实际复用与许可核查](docs/REUSE.md)

## 哪些工作适合 /goal

[任务判定和可复制目标](references/goals.md) · [开发任务与依赖](docs/GOAL-BACKLOG.md)

分步运行只用于边界清楚、验收可重复且确实需要多轮推进的工作。scripts/goal.py 提供 init、status 和 step。每次验证一个候选，达到长度目标后还要独立复验。预算耗尽、输入变化或缺证据都不会返回已达标。脚本本身不启动平台目标。

```bash
/usr/bin/python3 -B tests/goals.py work/goal-regression
```

## 持续修复与多次独立尝试，如何公平比较？

按任务和种子预先登记四个组别，每组只计一次最终交付。超时和漏交仍进入分母，另列双方均有明确工程判定的配对。现已用合成反例验证统计，并重放 G7 两条实际布线记录。三种 Agent 尚未做正式对照。

[实验登记与复现](references/g8.md) · [开发日志](docs/DEVELOPMENT.md) · [候选测试板](docs/g8/candidates.json)

## 可复现的 RC 自动布局实验

用 KiCad 10.0.8 和配套 pcbnew、标准库验证。脚本生成自带样例，初筛 100 组布局并默认复验 3 组。候选 001 的顶层线段总长从 38.109 mm 缩短至 14.643 mm，详见 [板图与开发日志](docs/DEVELOPMENT.md)。仅适用于本样例，复杂板继续使用通用审查流程。

```bash
/usr/bin/python3 -B scripts/optimize.py work/run1 --libs /usr/share/kicad --verify 3
/usr/bin/python3 -B tests/regression.py work/regression
/usr/bin/python3 -B tests/search.py work/search
```

在仓库根目录执行，按本机修改 Python 和标准库路径。每次使用新的输出目录。第一条命令输出 search.json，只有 improved 状态下才采用 selected.path 指向的候选工程。后两条命令重建反例并检查优化结果。详见 [操作方法与验收边界](references/kicad.md)。

## Freerouting 真实布线与复验

[复现步骤](references/freerouting.md) · [测量与反例](docs/g7/results.json) · [第三方程序来源](docs/REUSE.md)

![RC 样例两组真实顶层走线，右图白线为锁定铜线，红框为禁布区](docs/g7/routes.svg)

两图按 KiCad 回读坐标绘制，展示局部走线，焊盘为示意。左图从空走线开始。右图锁定一段 /IN 并添加禁布区，橙色 /OUT 绕过禁布区。两组均通过各自的工程检查和新目录复验。相同元件位置下，保护组比普通组多走了 1.636 mm。此例只覆盖三器件 RC 电路。

## 一个 DRC 看不出来的例子

在 Glasgow 的四层参考板副本上，我们固定 J2 和 D17，给一段走线人为加上绕行。四个版本的焊盘直距都是 5.34 mm，都没有新增 DRC 违规，沿铜线的距离却分别为 6.50、6.17、6.00 和 5.92 mm。前三轮超出自定的 5.94 mm 回归上限。第四轮在新副本上复验通过。参考板原线长 5.84 mm，仍然更短。

这个测试借助 DeepPCB 的测量工具，验证 Agent 何时能继续修复、何时应当停下。它只检查特定路径，原板 30 条警告仍在，不能据此确认 ESD 性能或投板。见[复现与 /goal 任务卡](references/deeppcb.md)和[本地实测数据](docs/glasgow-run.json)。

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
