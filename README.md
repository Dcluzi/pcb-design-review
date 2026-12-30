# PCB Design Review

适用于 KiCad 的 PCB 原理图设计、元器件排布与布线审查 Skill。支持 ERC/DRC、封装核对、改版对比和投板前检查。

- [Skill 指令](SKILL.md)
- [设计与审查规范](references/rules.md)
- [KiCad 操作手册](references/kicad.md)
- [技术资料](references/sources.md)
- [开发日志与验证记录](docs/DEVELOPMENT.md)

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
