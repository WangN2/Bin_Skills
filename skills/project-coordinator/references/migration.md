# 接管一项正在开发的需求

## 确定来源

按会话标题、仓库 origin、分支、完整提交、MR 源与目标核对同一需求。发现标题与 MR 指向不同功能时，列出对照，让用户确认接管对象。只读核查用户点名的外部检出。迁移前让原会话确认停写、在途进程及额外交付物。每个仓单独记录源路径、上游、HEAD、基础提交、索引、未跟踪和有价值的被忽略文件。检查嵌套仓、submodule gitlink、LFS、局部提交或 stash、容器挂载和历史测试材料。记录哪个测试对应哪个版本。

## 在新空间恢复

- 仓库清单见 coordination/project.json 的 repositories，登记 URL 使用 SSH 或凭据助手，示例地址需替换。按卡号创建 evidence/TASK 和 worktrees/REPO/TASK-topic。共享基础仓放 repos/，保持 Git 对象和管理文件独立于旧路径。远端仓可用 `git clone --bare --no-local URL repos/REPO.git`，随后用显式 refspec（例如 `git -C repos/REPO.git fetch origin refs/heads/main:refs/remotes/origin/main refs/heads/FEATURE:refs/remotes/origin/FEATURE`）刷新所需分支。
- 新任务可以从确认后的主线创建新分支。接管已有功能时以源树的完整 HEAD 为准。bare clone 有时已创建同名本地分支；若存在，核对其 SHA 后直接 `git -C repos/REPO.git worktree add ABSOLUTE_DEST FEATURE`。若不存在，使用 `worktree add -b FEATURE ABSOLUTE_DEST FULL_SHA`。对不一致的引用先保全并调查，避免覆盖别的会话。当源提交只存在本地时，可以从点名的旧仓 fetch 到新仓的专用引用，再验证 SHA。远端已重写历史时区分本地缓存与服务端实际状态。
- 多仓卡逐仓登记。算法锁定资产时，核对 `git -C ALGO rev-parse HEAD:ASSET_PATH` 和实际资产 HEAD；已有未提交的 gitlink 更新须另核对索引和工作态。保持源工作关系，分支间依赖用父目标分支或精确提交描述。
- 有尚未提交的工作时，在冻结源树分别保存 `git diff --cached --binary --full-index` 和 `git diff --binary --full-index`。在相同基线的新树先对非空的 staged 补丁运行 `git apply --index --binary`，再对非空的 unstaged 补丁运行 `git apply --binary`。传输 `git ls-files --others --exclude-standard -z` 列出的实际未跟踪文件，保留模式与符号链接。可使用 `rsync -a --from0 --files-from=LIST SRC/ DEST/`。逐仓处理子模块的本地工作。遇到未合并索引、特殊索引标志、仅容器内的文件等，先冻结完整源快照并独立核对，不能把普通补丁当作无损恢复证明。
- 大型实验、不可重建的录屏、日志及其运行环境按实际需要留档，数据资产可记录有权限的版本化位置与校验值。勿将凭证、整个开发主目录或真实项目证据带进可分发模板。

## 接收与清理

新会话按卡独立核对 Git 根、分支、HEAD、差异、暂存/未暂存状态、未跟踪文件内容与证据摘要。原树干净时目标也应干净，原树有改动时逐项比对补丁和哈希。用 board workspace 登记每个实际路径和 MR，运行 enter/check/leave 并回写；离线核验、历史 CI 和现场验收分别注明。源会话留下当前入口和接收角色。

用户要求清理时再检查旧树的挂载、进程、共享 git-common-dir、其他 worktree、未推送引用和不可重建文件；列出每个候选项与影响。带 .git 目录的主仓可能承载多棵树。得到清理授权后仅对已核实的目标执行，保留新仓独立性的证据。
