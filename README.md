# Bin Skills

个人研发协作技能库。各技能独立维护版本，工程和科研两种模式共用项目协作中枢。

| 技能 | 适用场景 | 更新记录 |
| --- | --- | --- |
| [项目协作中枢](skills/project-coordinator/SKILL.md) | 角色、任务看板、交接、质量管理和归档 | [版本记录](skills/project-coordinator/CHANGELOG.md) |
| [工程交付研发体系](skills/engineering-rd-system/SKILL.md) | 需求拆解、集成回归、版本交付和回滚 | [版本记录](skills/engineering-rd-system/CHANGELOG.md) |
| [科研探索研发体系](skills/research-rd-system/SKILL.md) | 假设设计、对照实验、独立复核和技术移交 | [版本记录](skills/research-rd-system/CHANGELOG.md) |

## 看板示例

以下截图均使用演练数据，点击图片可查看大图。

### 项目协作中枢 · 任务分布

按角色对照未完成与已完成的任务，查看工作集中在哪些环节。

![各角色的任务数量与占比](skills/project-coordinator/docs/images/role-task-pies.png)

### 工程交付 · 6 个角色

从接口评审到版本交付，查看开发、集成、发布与独立测试的分工。

![工程交付团队的职责与任务状态](docs/images/engineering.png)

### 科研探索 · 9 个角色

围绕同一个假设，研究、数据和模型团队并行验证，独立评测组负责复跑与核验。

![科研团队的四个协作组与实验交接流程](docs/images/research.png)

## 使用

将所需技能目录放入客户端的技能目录。使用工程或科研模式时，请同时安装同级的 `project-coordinator`。已有项目升级前先备份并核对差异，保留原有任务和角色绑定。

- 使用 `$project-coordinator` 管理现有项目的任务和交接。
- 使用 `$engineering-rd-system` 搭建工程交付团队。
- 使用 `$research-rd-system` 设计科研实验与验收流程。

[协作看板演示与部署说明](skills/project-coordinator/README.md)
