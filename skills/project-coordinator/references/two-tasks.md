# 十分钟走通分工、并行与验收

以下在一次性演练工作区运行，示例角色来自 project.example.json。演练可使用下列示例 ID；实际项目分别绑定真实主会话和任务聊天。命令分属各角色，生产中的 ack 和 accept 由实际接收人、验收人触发。所有路径以执行主机为准。

```sh
board() { python3 coordination/board.py "$@"; }
session() { python3 coordination/sessions.py "$@"; }
run() { python3 coordination/execution.py "$@"; }

session bind coordination --host local --thread coord-demo
session bind development --host local --thread dev-main
session bind validation --host local --thread review-main
board create DEMO-1 --actor coordination --title "性能分析" --owner development --reviewer validation --acceptance "报告区分实测、推算和样本边界" --file app/perf.py
board create DEMO-2 --actor coordination --title "离线复核一次失败" --owner development --acceptance "保留原始回执和未确定项" --file app/perf.py
session bind development --task DEMO-1 --host local --thread dev-performance
session bind development --task DEMO-2 --host local --thread dev-worker
board list
```

角色主会话负责收单，两个任务聊天分别负责 DEMO-1 和 DEMO-2。两张卡都显示 development；预计同改 app/perf.py 时，先协商哪项负责写该文件。依赖方向发生变化可用 `board plan DEMO-2 --actor development --version 1 --depends-on DEMO-1 --file app/perf.py`，该命令以完整列表替换依赖及路径，并增加版本。角色单纯等待资料时无需建代码树。

正式开发从 workspace 内独立基础仓派生任务 worktree。下面是无网络演练仓：

```sh
git init -q -b main repos/demo-source
git -C repos/demo-source -c user.name=Demo -c user.email=demo@example.invalid commit -q --allow-empty -m initial
git clone -q --bare repos/demo-source repos/app.git
mkdir -p worktrees/app evidence/DEMO-1
for task in DEMO-1 DEMO-2; do
    git -C repos/app.git worktree add -q -b "task/$task" "$PWD/worktrees/app/$task" main
done
```

运行 `board list` 获得各自最新版本。以下例子假设尚未执行可选的 plan 命令；若版本已经改变则替换对应数字。

```sh
board workspace DEMO-1 --actor coordination --version 1 --path "$PWD/worktrees/app/DEMO-1" --repo app --branch task/DEMO-1
board workspace DEMO-2 --actor coordination --version 1 --path "$PWD/worktrees/app/DEMO-2" --repo app --branch task/DEMO-2
board update DEMO-1 --actor development --version 2 --state 进行中 --note "正在统计样本耗时"
board update DEMO-2 --actor development --version 2 --state 进行中 --note "正在回放失败样本"
run enter DEMO-1 --host local --thread dev-performance --path "$PWD/worktrees/app/DEMO-1"
run enter DEMO-2 --host local --thread dev-worker --path "$PWD/worktrees/app/DEMO-2"
run check DEMO-1 --host local --thread dev-performance --path "$PWD/worktrees/app/DEMO-1"
run check DEMO-2 --host local --thread dev-worker --path "$PWD/worktrees/app/DEMO-2"
board list
run leave DEMO-1 --host local --thread dev-performance
run leave DEMO-2 --host local --thread dev-worker
```

执行结束后保留两张卡的聊天映射。

```sh
printf '%s\n' '演练数据：固定输入下两次耗时 2s、3s；样本不足以报告 P95。' > evidence/DEMO-1/report.md
board update DEMO-1 --actor development --version 3 --state 待验收 --evidence evidence/DEMO-1/report.md --note '提交样本和统计边界'
board handoff DEMO-1 --actor development --version 4 --to validation --note '请核对样本与统计结论'
board list
```

把交接内容发送给验证角色。全新库中的第一条交接编号为 1，接收方回读报告并按实际结论回复：

```sh
board ack DEMO-1 --actor validation --version 5 --handoff-id 1 --note '已核实两条样本分别为 2 秒和 3 秒，样本量不足以报告 P95'
board accept DEMO-1 --actor validation --version 6 --note '报告符合卡中交付条件，验收通过'
session archive-target development --task DEMO-1 --host local --thread dev-performance
board list
```

验收标准是两个不同会话可以同时进入两张卡，错误的会话、分支和过期版本被拒绝；卡片、角色、状态和交接回执经服务重启仍可回读。
