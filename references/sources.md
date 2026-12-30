# 工程资料索引

用 E 组定位易错场景，T 组核验机理与适用条件，O 组核验操作方式。下列为公开资料入口，项目使用时重新核对修订版。只查阅了公开摘录的条目已标明。开源项目未逐一完成电气或实物验证。

## 技术依据与工艺边界
- T01｜[ADI · AN-139](https://www.analog.com/media/en/technical-documentation/application-notes/an139f.pdf)｜从两种开关状态识别热回路，比较高频电流面积。
- T02｜[TI · SLVA959B](https://www.ti.com/lit/an/slva959b/slva959b.pdf)｜电机驱动器的局部旁路、储能、功率路径与布局。
- T03｜[TI · SPRAAR7J](https://www.ti.com/lit/an/spraar7j/spraar7j.pdf)｜高速接口参考面、过孔与差分对，见第 2、3 节。
- T04｜[ST · AN2867](https://www.st.com/resource/en/application_note/an2867-oscillator-design-guide-for-stm8afals-and-stm32-microcontrollers-stmicroelectronics.pdf)｜晶体匹配、寄生与振荡器布局，护环按具体示例判断。
- T05｜[TI · SLVA680A](https://www.ti.com/lit/an/slva680a/slva680a.pdf)｜ESD 泄放、支线与保护器件的相对位置。
- T06｜[ADI · MT-031](https://www.analog.com/media/en/training-seminars/tutorials/MT-031.pdf)｜数据转换器接地、模拟与数字回流条件。
- T07｜[TI · SBOA197](https://www.ti.com/lit/ab/sboa197/sboa197.pdf)｜图 2 对比取样引线和载流铜产生的测量误差。
- T08｜[TI · SLVA689A](https://www.ti.com/lit/an/slva689a/slva689a.pdf)｜电阻上拉范围、总线电容与上升时间的 RC 计算。
- T09｜[JLCPCB · 工艺能力](https://jlcpcb.com/capabilities/pcb-capabilities/)｜按板种、铜厚及选项核对制造条件，不能跨订单套用。
- T10｜[乐鑫 · ESP32-S3](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32s3/pcb-layout-design.html)｜模组在底板的位置、天线净空与整机外壳影响。
- T11｜[KiCad · KLC](https://klc.kicad.org/)｜符号与封装库约定，最终脚号按器件机械图复核。
- T12｜[IPC-2152 · 公开目录](https://www.ipc.org/TOC/IPC-2152.pdf)｜载流能力相关标准的范围，未引用付费正文或表格数值。
- T13｜[TI · SDAA284](https://www.ti.com/lit/an/sdaa284/sdaa284.pdf)｜区分 USB-C 源端、受电端以及控制器的 CC 终端配置。
- T14｜[ST · AN5225](https://www.st.com/resource/en/application_note/an5225-usb-typec-power-delivery-using-stm32-mcus-and-mpus-stmicroelectronics.pdf)｜Type-C 检测电阻、方向与供电角色，结合 T13 查阅。

## 经验、复盘与开源实践
- E01｜[Robert Feranec · FEDEVEL](https://courses.fedevel.com/blog/advanced-pcb-layout-step-by-step)｜优先规划关键扇出、去耦和总线出口。
- E02｜[Andrew Huang · bunnie’s blog](https://www.bunniestudios.com/blog/2013/the-factory-floor-part-2-of-4on-design-for-manufacturing/)｜将装配公差与量产良率纳入方案选择。
- E03｜[Philip Salmony · Phil’s Lab 18](https://www.fedevel.com/blog/how-to-improve-your-pcb-designs-common-mistakes-phils-lab-18)｜据课程简介提取过孔、铜皮与丝印检查主题。
- E04｜[FEDEVEL · 原理图设计经验](https://www.fedevel.com/blog/9-essential-tips-for-schematic-design-you-might-not-be-doing)｜查勘误、参考设计和不同装配版本。
- E05｜[KiCad 论坛 · 投板前审查](https://forum.kicad.info/t/sanity-check-before-printing/30203)｜零 DRC 之外的封装、接口和制造条件。
- E06｜[EE Stack Exchange · 旁路讨论](https://electronics.stackexchange.com/questions/742408/which-is-the-better-pcb-layout-for-decoupling-capacitors)｜不同叠层下的去耦布局取舍。
- E07｜[立创开源 · STM32 核心板](https://oshwhub.com/coldtrek/stm32f-r-t6-hu-xin-ban-shuang-bei-kuai-le-v-0-2)｜跳线配置、串口冲突和换料边界。
- E08｜[Raspberry Pi 论坛 · CC 复盘](https://forums.raspberrypi.com/viewtopic.php?t=243875)｜据公开帖摘录追溯线缆兼容性，结合 T13。
- E09｜[立创开源 · 环境监测仪改版](https://oshwhub.com/eda_ssvuedyfj/huan-jing-jian-ce-yi-qi-ying-jia)｜据公开项目摘录核对焊盘过孔与漏锡。
- O01｜[KiCad 10 · CLI](https://docs.kicad.org/10.0/en/cli/cli.html)｜按本机帮助核对 ERC、DRC 与导出选项。
- O02｜[GitLab · Arduino Uno 模板](https://gitlab.com/kicad/libraries/kicad-templates/-/tree/9.0.7/Projects/Arduino_Uno)｜结构模板示例，飞线按完成阶段判断。
- O03｜[GitHub · Open CAN Controller](https://github.com/ilicmiljan/open-can-controller/blob/main/hardware/stm32/README.md)｜串联 STM32、CAN、USB 和制造输出。
- O04｜[KiCad · S-expression](https://dev-docs.kicad.org/en/file-formats/sexpr-schematic/)｜原理图实例、符号与文件结构。
- O05｜[GitHub · KiBot](https://github.com/INTI-CMNB/KiBot)｜复用可重复导出及检查思路。
- O06｜[GitHub · Freerouting](https://github.com/freerouting/freerouting/blob/master/integrations/KiCad/README.md)｜按版本核对集成方式，回写后重查。
- O07｜[GitHub · kicad-sch-api](https://github.com/circuit-synth/kicad-sch-api/blob/main/docs/GETTING_STARTED.md)｜可选的原理图读写工具，先验证版本兼容。
- O08｜[KiCad · IPC API](https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/)｜按安装版本确认编辑接口和运行条件。

## 改版、采样与拼板资料
- E10｜[Olimex · ESP32-EVB](https://github.com/OLIMEX/ESP32-EVB/blob/master/HARDWARE/README.md)｜E、H1、I1 版的时钟、返工与继电器切换记录。
- E11｜[Olimex · ESP32-P4-DevKit](https://github.com/OLIMEX/ESP32-P4-DevKit/blob/main/HARDWARE/Hardware-revision-changes.txt)｜C、D1、F 版的 SD 供电、启动与芯片修订。
- E12｜[mjbots · moteus r4.1](https://blog.mjbots.com/2019/12/02/moteus-controller-r4-1/)｜r4 的 STM32G4 封装脚表错误与失效后果。
- E13｜[mjbots · ADC 触发](https://blog.mjbots.com/2026/01/29/moteus-hardware-adc-triggering/)｜低侧分流、调制深度与采样触发时机。
- T15｜[Raspberry Pi · RP2040](https://datasheets.raspberrypi.com/rp2040/hardware-design-with-rp2040.pdf)｜图 5、6、29 的去耦取舍、避让孔与底板禁铜。
- T16｜[Espressif · ESP32 EMAC](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/network/esp_eth.html)｜外部 RMII 参考时钟和 GPIO0 启动采样。
- T17｜[ST · MCSDK 单分流](https://wiki.st.com/stm32mcu/wiki/STM32MotorControl%3ASingle_Shunt_Phase_Shift)｜据官方摘要核对边界区采样窗口和移相思路。
- O09｜[KiRI · 版本对照](https://github.com/leoheck/kiri)｜按修订版查原理图及多层 PCB 视觉差异。
- O10｜[InteractiveHtmlBom · KiCad](https://github.com/openscopeproject/InteractiveHtmlBom/blob/master/InteractiveHtmlBom/ecad/kicad.py)｜读取原生 DNP 标志与字段的实现。
- O11｜[KiKit · 拼板示例](https://github.com/yaqwsx/KiKit/blob/master/docs/panelization/examples.md)｜连接桥、邮票孔、偏移和铣刀内角补偿。
- O12｜[KiCad 10 · PCB 编辑器](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html)｜规则区域的作用层、禁布对象与封装属性。
