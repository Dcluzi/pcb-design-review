# KiCad 电脑操作手册

S 为本技能目录，K 为包含 symbols、footprints、template 的 KiCad 数据目录。以下按 Bash 表示，PowerShell 可用 & 调用含空格的程序路径。只在工程副本操作，不与编辑器同时写文件。所有输出使用新路径。

## 探测环境

查 kicad-cli version、sch erc --help、pcb drc --help、sch export netlist --help。Windows 可用 Get-Command kicad-cli，检查安装目录的 bin 与 share/kicad。Linux 数据目录常为 /usr/share/kicad。核对库表、环境变量和主版本。

audit.py 只需 Python 3.9+ 标准库及支持 JSON 的 CLI。board.py、seed.py 需要与 CLI 匹配的 pcbnew。用候选解释器执行 python -c "import pcbnew as p; print(p.GetBuildVersion())"。Linux 可试 /usr/bin/python3。脚本验证环境为 KiCad 10.0.8。其他版本先核对本机帮助，缺绑定时继续做 CLI 检查与导图。可用兼容 IPC API 或编辑器补充。插件与外部布线工具均可选。

## 审核

~~~bash
python3 -B "$S/scripts/audit.py" "work/main.kicad_pro" "review/before"
python3 -B "$S/scripts/board.py" "work/main.kicad_pcb" "review/map.json"
kicad-cli sch export pdf -o review/schematic.pdf work/main.kicad_sch
kicad-cli pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet -l F.Cu,Edge.Cuts -o review/front.svg work/main.kicad_pcb
~~~

- 可传工程、原理图、PCB 或同名路径前缀。只找同目录同名文件，异名、多板与分层工程先核准根图。缺少 .kicad_pro 时规则不确定。用 --cli 指定程序全路径。
- 检查 summary.json 的 issues、ignored、commands，erc.json 的 sheets[].violations、drc.json 的 violations、unconnected_items、schematic_parity 和 nets.xml。分列 error、warning、exclusion。退出码 0 为执行的检查没有活动发现，1 为有发现，2 为不完整或传参错误。程序异常、缺报告或未启用对应检查均为未验证。
- 支持时在内存重填铜及检查一致性，不加 --save-board。重填结果不会自动回写。审图导出在副本重铺保存或加本机支持的 --check-zones。分别查看各铜层、板框、装配和阻焊图。
- map.json 的 xy 为绝对毫米坐标，deg 为 KiCad 角度。tracks 逐图元列出，width_mm 对过孔为起始层外径，特殊焊盘栈另核。不解析铜区、禁布、阻抗、焊盘边缘与连接路径。bypass_candidates 仅适配部分 U 和 C 位号、常见供电脚名和地网，按同网电源焊盘平面距离找最近候选。可能漏检或误认储能电容，逐个核实回流、引脚及变体。

## 新建原理图和板

~~~bash
python3 -B "$S/scripts/draft.py" "$S/assets/filter.json" "draft-v1" --symbols "$K/symbols" --template "$K/template" --footprints "$K/footprints"
python3 -B "$S/scripts/audit.py" "draft-v1/filter" "review/filter-v1"
~~~

- 目标为 KiCad 10 全新简单单页图。把示例另存到工作区。文件名用英文、数字、下划线或连字符。parts 每项含 ref 位号、lib 库名:符号、value 值、fp 库名:封装、at 图纸锚点毫米、pins 脚号字符串到简单局部网名。优先用 1.27 mm 网格。明确不接才填 null，全部脚号必须给出。
- 嵌入本机符号，以同页标签连接。只用普通单元且全部脚可见的简单符号。继承、多单元、多样式、隐藏或重叠脚、电源符号等改用原生工具。检查 PDF，文字重叠须修正。roundtrip.xml 核对已映射脚，另查 NC、封装和实际功能。
- 不需 PCB 时移除 board。需要时给出 rect=[左,上,宽,高]、place={位号:[x,y,角度]} 和可选 routes。仅矩形双层、顶面放置。先不填 routes，读取真实焊盘中心再规划。--template 适用于原厂默认模板和库表，默认规则未按板厂配置。没有模板须补齐工程配置。重生成会创建新 UUID，原理图与板须成对保留。
- seed.py 由 draft.py 调用，从回读网表建初始 PCB。报错后半成品不得作为完成稿。排除缺库及脚号差异后换目录重试。已有工程使用原生“从原理图更新 PCB”预览变更并复核关联，禁止用 seed.py 替换。

## 对已有板做小范围改动

~~~bash
python3 -B "$S/scripts/board.py" "work/main.kicad_pcb" "candidate/main.kicad_pcb" --plan "review/plan.json"
python3 -B "$S/scripts/audit.py" "candidate/main" "review/after"
~~~

candidate 内保留原同名工程、原理图、库、规则和相对路径，目标板文件必须尚不存在。plan.json 可只有 place 或只有 routes。例如 {"place":{"C8":[103.2,65.1,90]}}。有轨迹或过孔时拒绝移动，锁定或分组器件不动。另查机械约束与铜区。

routes 每项为 [精确网络名,铜层,线宽毫米,折点数组]。示例 {"routes":[["/OUT","F.Cu",0.25,[[102,88.285],[102,90]]]]} 仅适用于随附示例的相应未布线版本。仅写 F.Cu 和 B.Cu 显式直线段，不自动吸附、避障、拆旧线、放过孔或加铜区。检查端点、焊盘所在面、层间连接、重复段和禁布。

## 验收与替代材料

回读比较位号、封装、锁定状态、网络、坐标、板框、层数、规则，记录新旧报告差异。缺 PCB 源文件时用分层图、坐标与网表复核。嘉立创 EDA 专业版可核对[网表导出](https://prodocs.lceda.cn/cn/pcb/export-netlist/)与[坐标导出](https://prodocs.lceda.cn/cn/pcb/export-pick-and-place-file/)，Altium 可核对[工程验证](https://www.altium.com/documentation/altium-designer/schematic/design-validation)。坐标镜像与零度不可凭软件名猜测。

## 改版差异与装配验证

先记录旧版、新版、目标装配和允许变更清单。复制两套完整工程，分别运行 audit.py。用匹配 pcbnew 的 Python 执行下列比较。各命令单独检查返回码，差异退出码 1 时继续后续复核。

~~~bash
python3 -B "$S/scripts/compare.py" old/main.kicad_pcb new/main.kicad_pcb review/diff.json
kicad-cli sch export bom --exclude-dnp -o review/new-bom.csv new/main.kicad_sch
kicad-cli pcb export pos --format csv --units mm --exclude-dnp -o review/new-pos.csv new/main.kicad_pcb
~~~

- 比较退出码 0 为已覆盖字段相同，1 为发现变化，2 为无法完整比较。须读取新报告并核对两条输入路径和工具版本。文件已存在时不覆盖。空位号、含问号或重复位号时改用人工映射。重编号、同位号复用或原点改变需先核对实物对应关系。
- states 列出载入状态。diff.edited 的字段按旧、新排列，pads 与 tracks 分列 removed、added，保留同编号焊盘和重复图元。图元拆分也会产生差异。按层、网络和坐标关联，勿把新增和删除直接视为断线。孔、焊盘尺寸和层号来自 pcbnew，形状和层编号按该版本枚举解释。
- 必须另查板框、铜区、阻焊和锡膏实形、特殊焊盘栈、规则、文字、机械、原理图与真实物料。按 V06 叠图。脚本读取板文件载入状态，不能代替指定装配变体。缺原生绑定时以两套导出图、网表及制造文件执行 V01–V07。
- 对旧版也导出 BOM 与坐标，用唯一输出路径。命名变体先核对两条命令支持的 --variant，再显式指定相同变体，另保留含 DNP 的资料。与独立的预期装配表逐位号核对。验证供货料号、数量、手焊、底面坐标约定和钢网。默认示例仅导出排除 DNP 后的集合。
- 库表警告先查各版项目自带的 sym-lib-table、fp-lib-table、路径变量和库版本。缺表时保留原始报告。仅在副本恢复可追溯的匹配库表后复验，分别记录前后计数。临时标准库只能用于诊断，不能据此确认未知的定制封装。

## RC 样例的独立验收和布局搜索

只对自带 assets/filter.json 及其同规格测试变体使用以下命令。要求 KiCad 10 CLI、版本完全一致的 pcbnew、标准符号/封装库和工程模板。以下为已验证的 Linux 路径。在技能根目录运行，其他环境先替换解释器和库目录。所有输出目录必须是新路径。

~~~bash
K=/usr/share/kicad
PY=/usr/bin/python3
kicad-cli version
"$PY" -c "import pcbnew as k; print(k.GetBuildVersion())"
"$PY" -B scripts/optimize.py work/run1 --libs "$K" --verify 3
"$PY" -B scripts/evaluate.py work/run1/baseline/filter.kicad_pro work/recheck
~~~

- 只验收时直接用最后一条命令并指定单页样例的 .kicad_pro。要求同名图板、sym-lib-table、fp-lib-table。只支持默认装配、双层矩形、顶层直线段、无铜区、无自定义规则。不可用于未知目录的批量工程。退出码 0 表示约定的静态检查通过，1 为拒绝，2 为证据不足或执行失败。先看 evaluation.json，再查 checks、board.json、bom.csv、pos.csv。进程异常或无完整新报告按未验证处理。
- 以 assets/rc-contract.json 为独立验收输入。按位号匹配原始值字符串、库标识、脚号、网络、板面、必装状态和固定位置。样例目标为 R1 1k 串联、C1 100n 输出到地，理想低源阻和高负载阻抗下标称截止频率约 1.59 kHz。仅验证该实现的必要条件，等效改型须另建验收规则。未验证完整焊盘几何、机械装配、公差、频响和 EMC。
- 搜索器内部生成基准，复制后清除副本走线，只在样例中搜索 R1/C1 的位置与角度，并用回读焊盘构造路径。禁止向它传入用户工程或将其拆线方法套用到现有板。程序输出 screen.json 的 100 项仅做线长初筛，--verify 取 1 到 100，默认为前三项。trial 目录包含 plan.json、工程、独立检查和结果。
- 查看 search.json 的 status 与 selected.path。退出 0 表示找到更短且通过检查的候选，1 表示复验范围内无改进，2 表示未完成。任一候选证据不足就停止推荐，保留基线。只有状态 improved 才返回候选。严格区分初筛数、复验数与合格数，不推断全局最优。复查板图和实际回流，再做实测。
