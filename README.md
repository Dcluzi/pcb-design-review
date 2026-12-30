# PCB Design Review

适用于 KiCad 的 PCB 原理图设计、元器件排布与布线审查 Skill。支持 ERC/DRC、封装核对、改版对比和投板前检查。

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
