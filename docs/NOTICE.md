# NOTICE — 第三方来源声明

本项目的部分设计/代码借鉴自开源项目，按各自许可证要求登记如下。
所有借鉴条目均遵守来源项目许可证（Apache-2.0 允许修改与再分发，需保留版权声明与本登记）。

## HKUDS/DeepTutor (Apache-2.0)

> DeepTutor: Lifelong Personalized Tutoring — https://github.com/HKUDS/DeepTutor
> 论文: arXiv 2604.26962 | Copyright © HKUDS（港大数据智能实验室）及贡献者
> 借鉴时间: 2026-08

| 条目 | 借鉴内容 | 落点 | 形态 |
|------|---------|------|------|
| 知识类型感知门控 | MEMORY/PROCEDURE/CONCEPT/DESIGN 分类与定性/定量门控思想（policy.py） | `blueprints/*.yaml` 的 `knowledge_type` 字段 + 判分路径 | 设计借鉴，自行实现 |
| 近因加权掌握度 | 近因加权正确率 + 置信上限（mastery.py） | `agora/kernel/mastery.py` | 算法借鉴，自行实现 |
| 间隔复习调度 | 知识类型 → 间隔序列（scheduler.py） | `agora/kernel/scheduler.py` | 间隔表数值直接采用 |
| 三层记忆 | L1 事件流 / L2 摘要 / L3 画像、文件式可审计（services/memory） | `agora/kernel/memory.py` + `~/.agora/rooms/*/memory/` | 设计借鉴，自行实现 |
| 沙盒值类型 | IsolationLevel / ResourceLimits（services/sandbox/spec.py） | 后续 M2 代码沙盒契约 | 待落地 |

修改说明：所有条目均按 Agora 的同步、零依赖内核风格重新实现，未直接复制 DeepTutor 框架代码。

## 其他

- 暂无。
