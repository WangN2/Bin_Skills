# 安装、访问与运行

## 给同事使用

从技能仓取出完整的 skills/project-coordinator 目录。Codex 可放入个人技能目录（例如 ~/.agents/skills/project-coordinator），或团队项目的 .agents/skills/project-coordinator。若已安装，先比较版本。Kimi 等客户端按其支持的技能目录放置同一包。桌面跨聊天发送、可点击的 Codex 会话链接取决于客户端；终端 CLI、SQLite 和网页在执行主机运行。

用户可用一句话启动：“用 $project-coordinator 按 project.json 在指定目录建立协作区，先演练一张卡。”远程时只传此技能和本项目配置，核对 ssh 别名、主机身份和写入边界。在服务器运行 init_workspace.py，在客户端技能目录加载 SKILL.md。工作区是独立快照，重新安装技能不会直接更新正在运行的项目。

## 看板

在工作区根运行：

```sh
python3 coordination/server.py --bind 127.0.0.1 --port 8765
```

同机访问 http://127.0.0.1:8765/；远程通过 SKILL.md 的 SSH 转发后访问 http://127.0.0.1:18765/。localhost 始终是打开浏览器的机器。排错顺序为服务器本机 GET /api/board、客户端端口监听、SSH 转发、浏览器首页。已有端口被占用时单独选端口。服务只读但能展示项目数据，面向团队网络时使用项目已有的访问控制。若用户需要常驻，再按执行主机的服务管理器配置重启拉起；Mac 端可通过用户级 launchd 管理同一个仅监听回环的 SSH 转发。工作区和聊天主机可不同，分开记录。

项目同时提供看板和研发日志时，用页面标题或接口返回的项目名核对每条链接指向的服务。新增摘要或重点结论后，打开用户实际访问的页面和锚点，在桌面及窄屏各检查一次导航、正文边界和证据链接。

## 角色与恢复

每个长期角色执行 sessions.py bind，在角色专用聊天中核对根、角色、任务和 ID 并回执。新项目从空绑定开始；客户端缺少可寻址的聊天 ID 时如实说明，只能建立人工转交的路由，不伪造自动派发。新工作区使用 per_task 模式。需要沿用主会话执行的项目可以在初始化配置中指定 `"session_mode": "role"`。旧项目缺少该字段时保留原行为。

1. 主会话按卡号查重，创建或复用用户可见的桌面聊天，记录真实的客户端 host 和 thread，再运行 `sessions.py bind ROLE --task CARD --host HOST --thread THREAD`。参见[双任务演练](two-tasks.md)。如果客户端当前不能建聊天，记录待绑定状态。
2. 代码开工先 enter/check，结束后 leave，写证据，由指定验收人 accept。运行 `sessions.py archive-target ROLE --task CARD --host HOST --thread THREAD` 核对已完成状态、唯一任务绑定和无活动执行，使用返回的 hostId/threadId 调用桌面归档工具并回读归档状态。CLI 只核对目标。保留绑定以便追溯。
3. 同卡恢复时先将卡更新为开放状态，用相同参数运行 `restore-target`，然后通过桌面工具取消归档。需要真正移交或纠正绑定时才使用 unbind。角色主会话常驻。


用户找不到已有聊天时，先按角色或卡片绑定的 host/thread 查询，再核对客户端的活动列表、归档列表和最近一次工作记录。返回原聊天的准确标题和直达入口。需要恢复侧栏可见性时，复用原聊天并回读归档或置顶结果。

数据库位于 coordination/data/board.sqlite3，变更用 CLI 写入。每次更新读取最新 version，冲突后核实并重试。备份运行中 SQLite 使用 sqlite3.Connection.backup；同时保存角色配置、工作区脚本、仓库、未提交文件和证据。恢复到新机器后核对绝对工作树路径、Git 元数据以及绑定的主机身份。运行版本更新先在副本演练，初始化脚本拒绝覆盖现有项目。

## 可选飞书通知

仅在用户已授权向指定群发送时启用。发送器在 Linux/macOS 上使用文件锁。将 Webhook 地址独占写入执行账号可读的项目外文件（权限 600）；签名校验开启时同样保管签名密钥。用项目专属关键词，群消息只写允许披露的事件摘要、卡号、角色和证据引用。一般通知走看板、阻塞与需决策事件发群。默认发送器选择 update、handoff、ack、verify、accept；通过新建任务不会触发历史群发。

```sh
export FEISHU_WEBHOOK_FILE=/absolute/private/project-webhook
export FEISHU_KEYWORD='项目协作'
# 仅在飞书机器人启用签名时设置
# export FEISHU_SECRET_FILE=/absolute/private/project-signing-secret
python3 coordination/feishu_notify.py init
python3 coordination/feishu_notify.py
```

init 发一条测试，检查飞书应用层 code=0，以当前最大事件号初始化游标。常规运行处理游标之后的事件。若需自动发送，在已获授权的主机调度器按分钟运行同一脚本，并显式传入相同的环境变量和脚本绝对路径。一台主机有多个项目时分别配置凭据及关键词。超时或中断后若状态文件 feishu-notify.json 中有 pending，先核查群消息；确认已送达时将 cursor 调至该事件号并移除 pending，明确未送达时仅移除 pending。更新状态前暂停调度并备份游标，恢复后再运行。初始化的 pending 为 init；测试消息已送达则保留原 cursor 并移除 pending，确认失败则移走状态文件再 init。不要盲目重试不确定的投递。


### 按汇报角色分流

为项目配置中的每个角色提供一个条目。角色键可自定义，投递取事件 actor，正文仍显示任务 owner。将以下结构写入执行账号独享的项目外 JSON 文件，权限设为 600。每条路由可另设 `secret_file` 指向该机器人的私有签名密钥文件。

```json
{
  "coordination": {"url": "<项目助理机器人地址>", "keyword": "<助理关键词>"},
  "development": {"url": "<研发机器人地址>", "keyword": "<研发关键词>"},
  "validation": {"url": "<验收机器人地址>", "keyword": "<验收关键词>"}
}
```

在执行主机和对应的定时任务中设置 `FEISHU_ROUTES_FILE=/absolute/private/project-routes.json`。新工作区运行 `python3 coordination/feishu_notify.py init` 建立各自的游标，随后定时运行同一脚本。这个模式初始化时仅记录当前事件边界，各渠道在首次真实汇报时取得送达回执。

已有单渠道项目先停旧调度，备份脚本、数据库与通知状态。在副本演练更新运行文件后，配置角色文件，运行 `python3 coordination/feishu_notify.py switch-to-roles`。切换在通知锁内保留旧状态于 `legacy`，记录 `boundary`，新渠道从边界之后的事件开始。旧游标至边界间的事件仍在数据库，可按需核对处理。启用新调度后，每个角色独立推进；遇到送达未知时仅暂停对应角色。核实并备份后，在停调度期间仅按上述办法处理该角色的 `channels.<角色键>`。
