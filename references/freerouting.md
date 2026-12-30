# G7 · 在 RC 样例上调用 Freerouting

这组命令只生成仓库自带的低通 RC 样例，每次只调用一次布线器。脚本不接受已有 PCB 工程。适用于复现求解、验证交换接口、演练失败分流。安装依赖后可离线运行。

## 运行条件

- Linux，libseccomp.so.2，KiCad 10.0.8 CLI、配套 pcbnew、符号、模板和封装库。默认库根目录 /usr/share/kicad，其他位置使用 --libs。
- [Freerouting 2.6.0 官方发行页](https://github.com/freerouting/freerouting/releases/tag/v2.6.0) 的 freerouting-2.6.0.jar。脚本核验 SHA-256 `a2929fe37767a71d119f52ac99a1615a9aa2b0538742fa514ddafd72a7785729`。使用独立 JRE 25，实测为 Eclipse Temurin 25.0.5.1+2。
- 本地调用外部进程，未分发 Java、第三方程序或依赖。详见[项目来源及许可](https://github.com/Dcluzi/pcb-design-review/blob/main/docs/REUSE.md)。关闭 GUI、API、分析和遥测，用 libseccomp 禁止 Java 进程新建 socket。过滤器不可用时停止，不静默换为联网运行。

## 单次求解与独立回读

从技能根目录运行。把 JAR 与 JAVA 改为本地文件位置。每次使用新的输出目录。以下脚本遇到失败会停止。

```bash
set -e
JAR=/path/to/freerouting-2.6.0.jar
JAVA=/path/to/jre-25/bin/java
PY=/usr/bin/python3
"$PY" -B scripts/freeroute.py ../plain --java "$JAVA" --jar "$JAR"
"$PY" -B scripts/freeroute.py ../plain-check --recheck ../plain
"$PY" -B scripts/freeroute.py ../guarded --guarded --java "$JAVA" --jar "$JAR"
"$PY" -B scripts/freeroute.py ../guarded-check --guarded --recheck ../guarded
```

第一组清空自带样例的所有走线。第二组只保留 /IN 顶层 0.25 mm 宽的直线，从 (95,87.46) 到 (99,87.46) mm，并将其锁定。在 F.Cu 建立名为 RC_KEEP 的矩形禁布区，x 为 98 至 100 mm，y 为 89 至 91 mm，禁走线、过孔。本实验额外要求铜边与矩形有正间隙，贴边也拒绝。这是局部实验约定，不能移植为板厂规则。

运行时只向布线器提供新生成的 filter.dsn。限制正面走线、单线程、最多 10 轮自动布线，item_order_seed 固定为 42。此参数仅影响布线项顺序，不能保证全局确定性。90 秒为一次求解进程的超时。KiCad 在副本上导入 filter.ses 并另存，保留原工程设置。验收核对板框、铜层数、器件与焊盘、锁定几何、网络、装配、图板一致性、ERC、DRC 和禁布间隙。普通 RC 模式仍禁止任何区域，受保护模式只接受上述指定区域。

--recheck 在另一个新目录重建样例，对同一 SES 再次导入，检查脚本、输入、候选、日志和报告摘要，并比较线段几何、计数、网络长度和约束结果。这只验证同一求解结果的可复验性。若只想单次读入已有的同一 RC 样例会话，可用 --ses 文件名替代 --jar 和 --java，此时不证明求解来源。

## 判断与恢复

- 最终以 run.json 为准。退出码 0 代表该次检查通过，1 代表拒绝，2 或无有效报告代表待核。review/evaluation.json 是子检查，尚未包含全部交换前后差异。
- 只有 solve 和 recheck 均通过才可选用 candidate/filter.kicad_pro 及同目录工程。原始诊断在 router.log、draft.log 和 review/checks。不要把个人设置目录或其他工程作为证据提交。
- 恢复时若已有通过的 solve，仅执行 --recheck。输入变化、锁丢失、禁布定义变化、未布通、证据不全均应停止。保留失败现场，先诊断，不通过改阈值继续。此处每组只有一个候选，直接运行即可，无需启用 /goal。
- 在完整 GitHub 仓库中可执行 `/usr/bin/python3 -B tests/guarded.py ../guarded ../controls` 生成六个对照副本。实测记录见[开发日志](https://github.com/Dcluzi/pcb-design-review/blob/main/docs/DEVELOPMENT.md)。
