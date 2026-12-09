# 质量管理

在工作区根目录执行以下命令。看板的「质量管理」入口也可通过 `/?view=quality` 直接访问。看板只读，记录由负责人维护。不要在记录中保存令牌、私有凭证或原始敏感日志。

## 开工与问题登记

运行 `python3 coordination/quality_ledger.py search "模块 症状"`，按任一词查找。建卡和登记工作树时，命令行会按任务号、标题与验收条件提示历史问题。任务详情中可以回看措施。负责人在任务卡说明哪些措施适用。重复症状按不同回执登记，只有确认修复已部署且根因一致后才记为同因复发。

以下均为虚构示例。将各段 JSON 分别保存到工作区的 evidence 目录，再按文末命令导入。问题编号使用 PRB-001 或项目名前缀加 -PRB-001。terms、tasks、issues 用空格分隔。events 每行一条，标明时间、环境和证据。

```json
{"id":"PRB-001","date":"2026-01-10","title":"导入超时","owner":"开发","category":"性能","status":"待复核","cause":"大批量输入时重复查询，待复核","prevention":"核对批量查询次数与响应时间","terms":"导入 批量","tasks":"DEMO-001","events":"01-10 测试环境 A 回执 R1\n01-11 测试环境 B 回执 R2"}
```

## 公共依赖与部署影响

1. 从改动的函数、头文件、设备代码或配置反查直接调用与间接依赖。检查未修改的消费者是否要重新链接、编译或刷新缓存。例如 Warp 共享函数变化可能触发导入它的队列内核重新编译。
2. 按目标设备、源版本、驱动、运行时和编译选项分组。使用隔离缓存目录，分别记录空缓存首次编译、已有缓存服务重启、正常业务执行的计时边界、样本与证据。首次可用时间包含加载和初始化时，不能全部记作编译耗时。
3. 每次创建或更新 MR，在 impact 写受影响模块、用户及启动预算，在 proof 写各项实测与环境，在 remaining 写未测风险、补测负责人、预热窗口和配套回退。跨组提前通知并核对回执。没有相关影响可简述判断依据。
4. 不清空生产缓存做对照，不绕过检查或降低安全约束。预热通过和业务验收分开记录。已有项目按授权同步规则，保留原有定制和数据。

## MR 复核

每次创建或更新 MR，从当前分支对照最新目标分支，默认 main。记录来源 SHA、目标基线、预期效果、影响范围、验证、剩余风险和回退方案。变更涉及接口时向使用方交接并取得确认。未命中问题时直接在卡片说明检索范围。存在关联时按下面格式登记。多仓项目用仓库短名加编号区分 MR，可选 url 填实际 HTTP(S) 链接。状态由负责人回读更新。

```json
{"id":"app-42","title":"合并导入查询","status":"待复核","sha":"abc1234","issues":"PRB-001","impact":"对照 main@def5678，减少批量导入查询，不改变单条导入","proof":"测试环境 A，回执 R3","remaining":"待验证环境 B，异常时回退本提交"}
```

## 版本验收

robot 表示设备或环境，asset 表示资产或配置版本。每个场景、环境、部署版本、代码和配置组合单独建档。runs 按时间每行填写唯一回执号、通过或失败、依据。L0 开发完成、L1 离线通过、L2 部署通过可登记对应阶段检查。实测另建记录，L3 至少一次成功，L4 最近连续三次成功，L5 最近连续十次成功且另有跨环境证据。L5 需填写 cross_machine_proof 并人工核实。按项目约定选用等级，保留失败记录。等级不会更改任务状态或触发部署、CI 和归档。

```json
{"id":"import-a-v1","title":"批量导入","release":"v1","robot":"环境 A","sha":"abc1234","asset":"config-1","level":"L3","runs":"R3 通过 导入完成\nR4 失败 等待超时","proof":"evidence/import-a.log"}
```

## 保存和复核

```sh
python3 coordination/quality_ledger.py save problems < evidence/problem.json
python3 coordination/quality_ledger.py save reviews < evidence/review.json
python3 coordination/quality_ledger.py save acceptance < evidence/acceptance.json
python3 coordination/quality_ledger.py check
```

更新时从 quality 下相应分类复制当前 JSON 到草稿，保留 version，修改后再保存。同一组实测只能追加轮次。并发冲突时重读后合并，旧版保存在 quality/history。检查通过仅说明数据可读取，验收人仍需核对真实证据。
