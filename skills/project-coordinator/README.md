# Project Coordinator · 公共协作基础设施

在新服务器建立独立工作区，角色主会话负责收单，每张任务卡绑定一个可见聊天。并行编码使用各自的 Git 工作树，验收后归档任务聊天。当前工作和完成记录分开浏览，每列完整展示前十张卡；飞书可按汇报角色独立投递。

角色入口按配置展示组织架构、交付物和任务状态。参见[研发体系设计与验收](references/rd-system.md)。

## 效果展示

以下截图来自本地运行的示例工作区，使用演练数据。

### 质量管理

从任务详情回看防范措施，在质量管理页追踪重复症状、MR 复核和分版本验收。[登记示例](references/quality.md)可用于本地演练。新项目默认空台账。更新 Skill 不会覆盖现有工作区，旧版升级时先备份，按差异合并看板、命令行和规范，保留数据库、角色绑定和已有记录。

![质量看板演练](docs/images/quality.png)

### 各角色的未完成与已完成任务

「当前工作」中的两张饼图按负责角色分别统计未完成和已完成的任务卡。两图中同一角色使用同一颜色，零任务角色也列在图例中。搜索任务或筛选角色时，图表与卡片同步更新。

![示例看板按角色展示未完成和已完成任务的占比和数量](docs/images/role-task-pies.png)

### 一个角色同时推进两张卡

两个任务聊天分别负责 **DEMO-1 性能分析** 和 **DEMO-2 离线复核一次失败**。点开 DEMO-1，可以看到活动工作树、分支，以及两张卡都计划修改的 `app/perf.py`。两位执行者可以据此约定谁先改这个文件。

![任务看板中两张开发卡同时处于进行中，选中的性能分析卡列出了可能同改的文件、工作树和分支](docs/images/parallel-tasks.png)

### 验证角色留下交接回执

开发角色请求核对耗时样本，验证角色回读报告，确认两条样本分别为 2 秒和 3 秒，并指出样本不足以计算 P95。协调员可以在“跨组交接”查看请求和答复。交接回执记录独立于指定验收人的 `accept` 决定 后结项。

![跨组交接页面展示开发发给验证角色的请求、验证角色的回执以及双方时间](docs/images/handoff-receipt.png)

## 第一次使用

1. 从本仓库取出完整的 `skills/project-coordinator/` 目录，放入 Codex 的个人技能目录 `~/.agents/skills/project-coordinator/`，或团队项目的 `.agents/skills/project-coordinator/`。
2. 复制[示例配置](assets/project.example.json)，填写自己的项目名、执行主机、角色和仓库地址。选择一个新目录或空目录作为协作工作区。如果先体验本地演练，可以直接使用示例配置；演练使用本地 Git 仓库。
3. 在 Codex 中发送下面这条启动提示，把目录换成你的实际路径：

> 使用 $project-coordinator，按我提供的 project.json 在指定目录初始化协作工作区，启动只读看板。先用两张示例卡演示同角色的两个任务聊天并行、交接及指定角色验收。

**想先看空看板**，也可以在技能目录直接运行以下命令。执行主机需有 Python 3.9+、支持 JSON 函数的 SQLite 和 Git 2.31+。

```sh
python3 scripts/init_workspace.py "$HOME/coord-demo" --config assets/project.example.json
cd "$HOME/coord-demo"
python3 coordination/server.py --port 8765
```

本机浏览器打开 [http://127.0.0.1:8765/](http://127.0.0.1:8765/)。页面每 15 秒同步，刚初始化时没有任务；跟随[十分钟双任务演练](references/two-tasks.md)即可建卡、绑定两个会话、查看交接并验收。服务运行在远端时，按[运行指南](references/operations.md)建立 SSH 转发。

## 接入自己的项目

| 想做的事 | 入口 |
|---|---|
| 确定协调员、开发和验收人的职责，约定按卡派工 | [Skill 工作流](SKILL.md) |
| 把已有分支、未提交改动和历史证据一起迁入 | [迁移与工作树核对清单](references/migration.md) |
| 绑定或回收会话，恢复看板，接入飞书通知 | [运行、恢复与通知](references/operations.md) |
