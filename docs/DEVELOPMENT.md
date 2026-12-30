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
