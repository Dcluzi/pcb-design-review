# 复用清单与研究来源

2026-12-30 核对。根目录 GPL-3.0-only 管理本仓库自写代码。第三方程序、硬件和数据各自适用上游条件。下表按实际采用范围区分，公开可见本身不构成再分发授权。

## 实际调用

- Loren Ashfield 与 Daniel Rupawalla（Arcanum Labs）提出 [DeepPCB: Can AI Models Function as Practical PCB Co-Designers?](https://github.com/arx-lab/deeppcb/blob/4489bbd3ae925bda374c02a5e19599a1fd5b5e87/DeepPCB.pdf)。我们固定其 [4489bbd3](https://github.com/arx-lab/deeppcb/tree/4489bbd3ae925bda374c02a5e19599a1fd5b5e87)，直接在本地独立进程运行原版 [measure.py](https://github.com/arx-lab/deeppcb/blob/4489bbd3ae925bda374c02a5e19599a1fd5b5e87/verifier/tools/measure.py) 及其测试。按 [上游范围说明](https://github.com/arx-lab/deeppcb#license-and-attribution)，原创 scripts、environment、verifier/tools 软件适用 Apache-2.0。论文、品牌、任务描述、提示词、评分规则、对话和结果数据均不在该软件许可内。本库不打包这些文件，不移植评分文本，不要求模型密钥。
- [Glasgow Interface Explorer 贡献者](https://github.com/GlasgowEmbedded/glasgow/tree/fe84050f28) 提供原始硬件。DeepPCB [来源表](https://github.com/arx-lab/deeppcb/blob/4489bbd3ae925bda374c02a5e19599a1fd5b5e87/tasks/SOURCES.md) 为 esd-protection 指明 0BSD 或 Apache-2.0。上游 [0BSD](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f28/LICENSE-0BSD.txt) 与 [Apache](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f28/LICENSE-Apache-2.0.txt) 文本均已核对。本项目按 0BSD 使用本地副本做扰动实验，保留归属。基准来自已布线的 answer-key，属于已知参考回归，不是从空板完成公开评测。仓库不重新发布原板和变体。
- [KiCad](https://www.kicad.org/) 的 pcbnew 与 kicad-cli 负责工程读写、DRC 和交换文件。工具需另行安装。复用依赖的版本、命令和本地结果见开发日志。

### G7 新增的外部程序

- [Freerouting 2.6.0](https://github.com/freerouting/freerouting/releases/tag/v2.6.0)，感谢 Freerouting 项目的维护者和贡献者。已核对 [发布源码 aa7d6c0](https://github.com/freerouting/freerouting/tree/aa7d6c0a0dc8b2e861fe20a501839ac5a6a79519) 和 [LICENSE](https://github.com/freerouting/freerouting/blob/aa7d6c0a0dc8b2e861fe20a501839ac5a6a79519/LICENSE) 的 GPL v3 文本（blob ef7e7efc09c9）。实际使用官方发布的 JAR，按 GitHub Release 资产摘要核验 SHA-256。该项目实现布线搜索和 SES 生成。本库自写调用、回读、几何验收和复验逻辑。[命令行参数](https://github.com/freerouting/freerouting/blob/v2.6.0/docs/command_line_arguments.md)与[布线顺序种子](https://github.com/freerouting/freerouting/blob/v2.6.0/src/main/java/app/freerouting/settings/AutorouterSettings.java#L129-L135)以该版本为准。
- Java 使用 [Eclipse Temurin 25](https://adoptium.net/temurin/releases/?version=25) 的 Linux x64 JRE 25.0.5.1+2，下载包与 Adoptium 元数据中的 SHA-256 相符（2edef9e4f81ec5ee426d023336d4cfbd7b4644e99884e7a73a6a867b70b17acf）。[libseccomp](https://github.com/seccomp/libseccomp) 由系统提供。上述运行时和 JAR 均不随本库打包。发布了本项目自有 RC 样例产生的两份 SES，未引入上游样例和模型。

## 仅评估，未纳入代码或模型

下表列出本次实际读取的根 LICENSE 文件，短编号是 Git blob 的前 12 位，便于复核当时所见文本。它不代表所有依赖、设计和资源均按同一许可发布。

| 项目与许可原文 | 根许可及文件编号 | 计划借鉴，尚未引入 |
|---|---|---|
| [KiCad Agentic MCP / Konnect](https://github.com/nevenfo/kicad-agentic-mcp/blob/agentic/main/LICENSE) | AGPL v3 文本 be3f7b28e564 | 研究事务回滚和证据保存，不复制实现 |
| [PCBWorld](https://github.com/LGAI-Research/PCBWorld/blob/main/LICENSE) | BSD-3-Clause eed09b335f55 | LG AI Research 的统一对照实验。按上游 README，独立引擎为 GPLv3，已发布权重另有非商业条款，不能按主仓许可处理权重及输出 |
| [pcb-router](https://github.com/embeddedci-com/pcb-router/blob/main/LICENSE) | Apache-2.0 d64569567334 | 按网络反馈失败原因 |
| [Gordian](https://github.com/Gordian-EDA/agent/blob/main/LICENSE) | Apache-2.0 98bbf66592fc | 网表与布局决策分离 |
| [NVIDIA Cypress](https://github.com/NVlabs/Cypress/blob/main/LICENSE) | Apache-2.0 270215d01cc9 | 位置约束与搜索 |
| [PCB Layout with Agent](https://github.com/haohao-0725/PCB_Layout_with_AGENT_in_KiCAD/blob/main/LICENSE) | MIT 692d134db9b1 | 人工决策点 |
| [atopile](https://github.com/atopile/atopile/blob/main/LICENSE) | MIT 83a6d8495200 | 模块化约束 |
| [tscircuit Skill](https://github.com/tscircuit/skill/blob/main/LICENSE) | MIT 962286f0e0bb | 工具调用规范，仅核对该 Skill |

Cadence、Flux 和 Quilter 仅作公开工作流参考。未取得其内部实现授权。若未来分发第三方源码、二进制、模型或硬件，应重新核对具体版本、文件头、NOTICE、依赖与实际分发方式。

## 2026-12-31 · G8 候选板来源

根据 [DeepPCB 固定版本来源表](https://github.com/arx-lab/deeppcb/blob/4489bbd3ae925bda374c02a5e19599a1fd5b5e87/tasks/SOURCES.md) 和原项目固定版本核对。只记录 [starting-board 元数据](g8/candidates.json)，未复制图板和评测材料。inventory_sha256 是按相对路径排序的文件名到 Git blob 编号映射的规范 JSON 摘要。它用于检查选题阶段清单，正式登记仍需验证实际输入。

| 候选 | 硬件来源 | 本轮核对结果 |
|---|---|---|
| ethernet-phy | [OLIMEX ESP32-POE](https://github.com/OLIMEX/ESP32-POE/tree/deb38a377d50eadb04ddc7118a17a5ae58b1ee53) | README 单列硬件 Apache-2.0、软件 GPL3。[许可原文](https://github.com/OLIMEX/ESP32-POE/blob/deb38a377d50eadb04ddc7118a17a5ae58b1ee53/LICENSE)。起始清单 3 个文件。 |
| usb3-ss | [Antmicro Jetson Nano Baseboard](https://github.com/antmicro/jetson-nano-baseboard/tree/d8d0b2d71ab4cc4bcdb204a09f78be40d4c8cda3) | README 和 [许可原文](https://github.com/antmicro/jetson-nano-baseboard/blob/d8d0b2d71ab4cc4bcdb204a09f78be40d4c8cda3/LICENSE) 标明 Apache-2.0。起始清单 11 个文件。 |

两者均只列为待评估对象，未认定具备完整测试条件。上游软件和硬件的许可范围不能延伸到第三方评分文本、任务描述和历史结果。
