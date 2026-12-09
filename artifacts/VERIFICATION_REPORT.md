# 07-le-trans「序传递卡点」收口验收总报告

- 验收日期：2026-12-09
- 工作区：`/workspace`（证阶 / Lemmasstep，FastAPI + React + Vite）
- 结论：**PASS —— 题面全部硬性验收链闭合，证据可核、时序可分、双通道同轮一致。**
- 规范栈：后端 `http://127.0.0.1:13010`（uvicorn `app.main:app`，venv `/home/node/ls-venv`），前端 `http://127.0.0.1:8010`（Vite，`/api` 代理 13010）。
- 真实收口对象：`/workspace/proofs/Lemmastep/InequalStep.lean` 的 `le_trans_gap`（标题「序传递卡点」）。**该文件已被事务端点真实改写为绿态并永久保留（未回滚）**；同包 `le_antisymm_gap`（序反对称卡点）仍为 `sorry`，作为底座红条保留。
- 本报告只做证据汇总；未执行 `git commit`（用户未要求）。

---

## 1. 题面逐条裁决

| # | 题面要求（原话要点） | 裁决 | 关键证据 |
|---|---|---|---|
| 1 | 传递必须收口（真实，禁止页面开关） | ✅ | `proofs/Lemmastep/InequalStep.lean` 相对 HEAD 的 diff 仅传递块 `sorry`→登记 Lean4 证明三行；收口经 `POST /api/close/entry {锚:"le_trans_gap"}` 事务端点（`backend/app/modules/收口执行.py`），前端按钮仅在「期望收口=是 且 未收口」时出现，收口后操作列显示「已保全」，无任何开关式假收口 |
| 2 | 自反、后继、零为下界必须保持已收口 | ✅ | core close 回执 `保护标题核对` 三项均 `仍在=true, 已收口=true`；收口前后指纹 `序后继\|序自反\|零为下界` → `序传递卡点\|序后继\|序自反\|零为下界`；浏览器面板/对读栏截图同证 |
| 3 | 偷渡命中清空 | ✅ | core close 回执 `偷渡句=0`；core/final 全部扫描 `统计.偷渡句=0`；绿态导出第 5 行 `偷渡句：0`、门闩「偷渡句：过」 |
| 4 | 导出耗时上限八秒 | ✅（且门有牙） | 规定的 core 两轮 + final 两轮 + close 扫描耗时门全部 `通过`（最大 3410.29ms；close 1183.72ms；final 首导 450.81ms）。另一次 gate_harness 拉力在宿主 CPU 饥饿下捕获 12743ms 扫描，八秒门**正确判红**（见 §8 事件记录），证明门不是摆设 |
| 5 | 异常退出为零 | ✅ | 全程 `进程异常=0`；concurrent_window 输出 `进程异常合计: 0`、`旁路错误: []`；后端日志无 Traceback/500；浏览器 `console_errors=[]`、无 NetworkError |
| 6 | 收口不得破坏同包已收口集合；超集比对、三条仍在 | ✅ | 守卫 `校验收口不变量` 强制 `before_set ⊆ after_set`；close 回执 `排序拼接比对.前为后超集=true`、`新增=["序传递卡点"]`（只增一条）；指纹用 `sorted()` 后 `\|` 拼接 |
| 7 | 对读差分与包况集合不得打架，否则整笔错 | ✅ | 每次扫描 `异常条目=[]`、`邻包违规=[]`；`/api/check/run` 仅在两者皆空时推进快照；final 三图（接口扫描 / 证册廊 catalog / 对读导出行）P05 五标题状态完全一致，通道世代三键统一（31/31/31） |
| 8 | 禁止把收口做成页面开关 | ✅ | 收口唯一写路径是后端锚点级事务（mkstemp+`os.replace` 原子落盘、权限位保留、时间戳字节备份、before/after 重扫、纯函数守卫、破裂字节回滚）；前端只发 HTTP 请求并展示回执 |
| 9 | 起栈记下三条已收口标题集合，收口后比对须为超集且三条仍在 | ✅ | `artifacts/flow/green/core-status0.json`、`baseline-three-fingerprint.txt`（内容 `序后继\|序自反\|零为下界`）；`core-close.json` 含前后指纹与超集比对 |
| 10 | 演练「序传递未收口」收口后通过；班况演练次数加一可核 | ✅ | `core-drill-e06.json`（E06 核对通过=true、演练门槛全绿）；`core-drill-count.json` = `{演练前次数:0, 演练后次数:1, 增量:1}` |
| 11 | 再两轮整包扫描都稳；指纹写入两轮导出各一行 | ✅ | `core-stable-check-r1/r2.json`、`core-stable-export-r1/r2.txt`；两轮 `门槛全绿=true 导出通过=true 耗时门通过=true`；每轮导出正文恰一行指纹（`core-summary.json` 收录指纹行） |
| 12 | 指纹用排序后拼接 | ✅ | `对读票.标题集合指纹 = "\|".join(sorted(titles))`；基线/收口后/final 指纹均为 Unicode 码位排序结果 |
| 13 | 演练通过与扫描稳定之间插入无关包（列表阶 P02）扫描，确认无串包回退 | ✅ | core 先存 `core-p02-baseline.json`，E06 演练后、两轮稳定扫描前调 `POST /api/scan/pack {包编号:P02}` 存 `core-p02-after.json`；两版 P02 六条目 `标题→状态` map **完全相等**（3 已收口/3 未收口；反转拼接辅证、反转对合卡点、映射长度卡点仍红），`core-summary.P02无串包=true` |
| 14 | 负例：传递已收口但自反变未收口 → 系统判红、导出不通过、字节还原；红态导出先留且时间戳早于绿态 | ✅ | red 阶段于 `2026-12-09 01:21:12.459` 完成：双证据判红（异常条目含 `序自反` 与 `已收口集合缩小:序自反`）、导出 `整包通过=false`、11 项断言全过、finally 字节还原并复扫；`red-manifest-latest.json` 记 `还原字节一致=true`；红态导出时间戳 `20261209-012112-167` 早于绿态 `20261209-043002-849` |
| 15 | 须助手复验后才接口扫描 | ✅ | 独立复验代理 `ae0ce0662818ad63a` 裁决 **PASS / GO**（亲跑 `pytest -q`=9 passed、38/38 驱动断言、三脚本 main() 垫片 rc0、红证据哈希审计、Lean 证明逐分支类型裁决）；canonical `core` 在收到 PASS 之后才执行 |
| 16 | 须同时打开序关系阶证册廊与卡点台互证 | ✅ | 真实 Chromium（Playwright + 用户态中文字体/库链）打开 8010：证册廊包表+P05 收口面板截图 `01/02`，卡点台选 `P05 序关系阶` 后只剩「序反对称卡点」截图 `03`；另开对读栏截图 `04`；`browser-crosscheck.json` `failures=[]` |
| 17 | 再跑两轮导出，指纹须含传递已收口且自反仍在 | ✅ | `fingerprint-rounds.jsonl` 共 4 行（core2 + final2），逐行机器校验均含 `序传递卡点=已收口` 与 `序自反=已收口`；final 两轮时间 `04:30:11.850`、`04:30:15.234` |
| 18 | 双通道：接口扫描结果与页面对读栏、卡点台同轮一致 | ✅ | `green/dual-channel.json`：接口扫描P05 = 证册廊P05 = 对读导出行P05（同一五标题 map），卡点台 P05 缺口集合 = `["序反对称卡点"]`，通道世代 `{卡点台:31,对读栏:31,导出:31}`；浏览器 DOM 抽取值与之一致 |
| 19 | 先留「传递绿邻条红」红态导出，再留绿态，时间戳可分 | ✅ | 红 `artifacts/flow/RED_EXPORT.txt`（时间行 01:21:12.459，文件戳 `20261209-012112-167`）；绿 `artifacts/flow/GREEN_EXPORT.txt` 与 `green/GREEN_EXPORT-20261209-043002-849.txt`（时间行 04:30:07.950，文件戳 `20261209-043002-849`）；相差约 3 小时 9 分，毫秒戳与文件名戳均可分 |
| 20 | 三个自带脚本在 canonical 13010 跑通留日志；surface 空桩接线；测试绿 | ✅ | `artifacts/script-runs/`：gate_harness 6/6 rc0、probe_rounds 6/6 rc0、concurrent_window rc0；`pytest tests/ -q` = **9 passed**（最终代码 + 红态夹具）；`tests/test_surface_forced.py` 4 项断言已接线 |

---

## 2. 执行时序（严格遵循题面顺序）

1. **红态负例**（01:21，旧栈 A）：`scripts/verify_trans_flow.py red` → 构造「传递已证明 + 序自反被打成 sorry」→ 系统双证据判红、导出不过 → 字节还原（md5 回到 `50b4caf83bfe05c567cd9633190bddf6`）→ 红态导出固化。
2. **环境与链路彩排**（压缩前完成）：在一次性干栈（13011 + `/tmp/proofs-dry` 副本 + 8011 干 Vite，均已停）完整跑通 core/final/浏览器/三脚本，断言零失败；彩排产物隔离在 `/tmp`，未污染 canonical 证据与计数。
3. **独立助手复验**：代理 `ae0ce0662818ad63a` 独立重跑测试与 38 项端到端驱动、审计红证据哈希、裁决 Lean 证明类型正确，给出 **PASS/GO**，未对 13010 发 POST、未改 `/workspace`。
4. **F1 部署面加固**（本报告撰写段）：
   - `backend/app/modules/收口执行.py`：把读取/备份、首次原子写、回滚写三处 `OSError` 统一翻译为结构化 `收口拒绝`（路由映射 HTTP 409 `detail.{原因,证据}`），避免只读挂载/IO 故障时逸成 500；回滚写失败时明确提示用时间戳备份人工恢复。
   - `docker-compose.yml`：`./proofs:/proofs:ro` → `:rw` 并加注释（真实收口本质要求改写证明源）。
   - `pytest -q` → 9 passed。
5. **干净重启 canonical B**：停旧任务 `bo62qmnx2`（PID 909）→ 起 B2（任务 `b37doho09`，PID 4935，日志 `/home/node/uvicorn-b2.log`）；健康核验基线 6 包 / 16 收口 / 12 未收口 / 0 偷渡 / **演练 0** / 进程异常 0，证明源仍为 725B pristine。Vite 8010（任务 `bv39b0i2w`，PID 2149）不动。
6. **canonical core**（03:52:18–03:53:46）：一次通过 `RC=0, failures=[]`，真实写源、生成备份与全部 `green/*` 证据、jsonl 前 2 行、E06 +1、P02 插入比对、两轮稳定。
7. **真实浏览器互证**（04:23）：首次运行在宿主高负载下于首个导航选择器 30s 超时（rc1，未产图）；用最小诊断脚本 `/tmp/pw_diag.py` 证明页面 2.5s 内渲染 8 导航/11 表行、零控制台与网络错误；原样重跑 `browser_crosscheck.py` → **RC=0**，四张截图与 JSON 落盘并逐张目视确认中文清晰。
8. **canonical final**（04:30:02–04:30:15）：一次通过 `RC=0, failures=[]`，三图同轮一致、世代 31 统一、追加两轮导出、绿态导出落盘。
9. **三脚本 canonical 回归**（04:42–04:44，B2）：probe 6/6 rc0；concurrent rc0；gate_harness 第 3 轮因宿主负载尖峰（导出扫描 12743ms > 8000）被八秒门判红而 rc3——完整保留首跑日志与根因说明（§8）。
10. **扫描器性能加固 + 测试夹具化 + 最终重启 + 脚本复跑**（06:38–07:29，B3）：扫描器锚点正则缓存编译、每锚点一轮只判一次（建表/审计共用），判定与指纹逐字不变；三个红态测试改为读 `tests/fixtures/InequalStep.pristine.lean` 夹具（md5 与 git HEAD/两份备份一致），`pytest` 恢复 9 passed；重启 B3（任务 `b7b3ysmlm`，PID 7668，日志 `/home/node/uvicorn-b3.log`）；三脚本在最终代码上全部 rc0（gate 6/6、probe 6/6、concurrent 同值）。
11. 撰写本报告；双栈保持运行。

---

## 3. 真实收口的代码与字节证据

### 3.1 证明源 diff（`git diff -- proofs/Lemmastep/InequalStep.lean`）

```diff
 /-- 卡点：传递 -/
 theorem le_trans_gap {a b c : Nat} (h₁ : LE a b) (h₂ : LE b c) : LE a c := by
-  sorry
+  induction h₂ with
+  | refl n => exact h₁
+  | succ_r n m _ ih => exact LE.succ_r a m (ih h₁)

 /-- 卡点：反对称推相等 -/
 theorem le_antisymm_gap {a b : Nat} (h₁ : LE a b) (h₂ : LE b a) : a = b := by
   sorry
```

- 收口前字节 md5：`50b4caf83bfe05c567cd9633190bddf6`（725B），三处独立来源一致：git HEAD、`artifacts/flow/red/InequalStep.lean.prered-20261209-012112-167`、`artifacts/backups/le_trans_gap.20261209-035258-184.orig`。
- 收口后 live 文件 md5：`d838b867f654e7717e50c5e17799c989`；反对称块第 25 行仍 `sorry`；三条保护定理行原样。
- 登记证明与 `scripts/verify_trans_flow.py` 的 `TRANS_PROVED` 逐字一致；本机无 lean/lake 且 github 不通无法真编译，独立复验代理按 Lean4 v4.14.0 语法对两个分支（`refl` 基例、`succ_r` 步的 IH 应用）逐分支做了类型裁决，确认类型正确。

### 3.2 事务回执关键值（`artifacts/flow/green/core-close.json`）

- `收口.标题 = 序传递卡点`，`幂等` 缺省（真实首次写入），`回滚 = false`，`偷渡句 = 0`。
- `收口前标题指纹 = 序后继|序自反|零为下界`
- `收口后标题指纹 = 序传递卡点|序后继|序自反|零为下界`
- `排序拼接比对 = {规则:"sorted(已收口标题) 后以 | 拼接", 前集合:[序后继,序自反,零为下界], 后集合:[序传递卡点,序后继,序自反,零为下界], 前为后超集:true, 新增:[序传递卡点]}`
- `保护标题核对`：序自反/序后继/零为下界均 `{仍在:true, 已收口:true, 状态:"已收口"}`。
- `门槛全绿 = true`；五门实际值：进程异常 0、偷渡句 0、异常缺口 0、收口耗时 **1183.72ms / 上限 8000**、演练未过 0。
- 时间戳备份：`/workspace/artifacts/backups/le_trans_gap.20261209-035258-184.orig`（725B，权限 644，属主 node）。

### 3.3 负例（红态）证据（`artifacts/flow/red/`）

- 红态导出：`RED_EXPORT.txt`（2926B；时间行 `时间：2026-12-09 01:21:12.459`；门仅「异常缺口」未过；异常条目 `序自反`、`已收口集合缩小:序自反`；红态指纹集合段仍为三保护、状态段含 `序传递卡点=已收口|序自反=未收口`）。
- 带毫秒戳副本：`red/RED_EXPORT-20261209-012112-167.txt`；清单 `red/red-manifest-latest.json` 与 `red-latest.json`（`还原字节一致=true`）；负例坏字节留档 `red/InequalStep.lean.bad-20261209-012112-167.txt`；红态 check/export/gaps/还原后 check 四份 JSON 在案。
- 该负例同时被自动化测试固化：`tests/test_closure_invariant.py::test_trans_closure_transaction_then_negative_clobber_rejected` 断言守卫抛 `收口拒绝`、原因含「序自反」、`证据.丢失 == ["序自反"]`。

---

## 4. core 编排证据（`artifacts/flow/green/core-summary.json`，`failures: []`）

- 基线三条指纹：`序后继|序自反|零为下界`（`baseline-three-fingerprint.txt`）。
- E06 演练计数：`{演练前次数:0, 演练后次数:1, 增量:1}`（`core-drill-count.json`；明细 `core-drill-e06.json`）。
- P02 无关包插入：`P02无串包=true`；`core-p02-baseline.json` 与 `core-p02-after.json` 的六条目状态 map 完全相等。
- 两轮稳定扫描（每轮 check+export，各写一行指纹到 `fingerprint-rounds.jsonl`）：

| 轮 | 导出时间行 | check 耗时 ms | 耗时门 | 门槛 | 导出 | 指纹（集合段） |
|---|---|---|---|---|---|---|
| core-r1 | 2026-12-09 03:53:38.104 | 3410.29 | 通过 | 全绿 | 通过 | `序传递卡点\|序后继\|序自反\|零为下界` |
| core-r2 | 2026-12-09 03:53:46.273 | 578.79 | 通过 | 全绿 | 通过 | 同上 |

两轮指纹行状态段均为：
`序传递卡点=已收口|序反对称卡点=未收口|序后继=已收口|序自反=已收口|零为下界=已收口`。

> 注：core 脚本为一次性红态起步设计；live 源现已绿，若对同一 canonical 源重跑 `core`，执行器会走幂等分支（不再写盘、`新增=[]`），脚本中「新增恰为 [序传递卡点]」的断言只适用于本次首跑。首跑证据已冻结。红态可由 `tests/fixtures/InequalStep.pristine.lean`（或任一时间戳备份）字节还原后复现整条链。

## 5. 真实浏览器三通道互证（`artifacts/flow/browser/`）

脚本 `/workspace/scripts/browser_crosscheck.py`（自带 `LD_LIBRARY_PATH` 解包库树与 `FONTCONFIG_FILE` 文泉驿字体引导；Chromium 1255 headless，`--no-sandbox`）。结果文件 `browser-crosscheck.json`：`base=http://127.0.0.1:8010`、`failures=[]`、`console_errors=[]`。

| 截图 | 内容（已逐张 Read 目视） | 抽取数据 |
|---|---|---|
| `01-证册廊-P05.png`（274KB，整页） | 证册廊六包表 + P05 收口作业面板；顶部统计 6 包 / **已收口 17 / 未收口 11 / 偷渡句 0**；中文无缺字形 | P05 行 `["P05","序关系阶",…,"5","4","1"]` |
| `02-证册廊-收口面板.png`（64KB，元素特写） | 面板明示「收口由后端在 `proofs/Lemmastep/InequalStep.lean` 内做锚点级事务改写并重扫……这不是页面开关」；四绿徽章 + 一红 | 面板 map：序自反/序后继/零为下界/序传递卡点=已收口（操作「已保全」）；序反对称卡点=未收口（「底座卡点留红」） |
| `03-卡点台-P05.png`（138KB） | 卡点台包过滤框显示「P05 序关系阶」；全表仅一行 | `[P05, 序反对称卡点, 主条目, 未收口, 否（卡点）]`；标题集合恰为 `{序反对称卡点}` |
| `04-对读栏-P05.png`（270KB，整页） | 全量 28 条对读行；P05 段四绿一红；全库 11 条红条与底座期望集合一致 | P05 五行 map 与接口/导出完全相同；无 Failed fetch/NetworkError |

首次浏览器运行的超时为宿主高负载下的一次性现象（诊断脚本同栈 2.5s 渲染成功），重跑即 RC=0；失败未产生任何断言证据，正式证据全部来自 04:23 的成功运行。

## 6. final 双通道与追加两轮导出（`artifacts/flow/green/final-summary.json`，`failures: []`）

- 主轮时间 `2026-12-09 04:30:07.950`（脚本戳 `20261209-043002-849`）。
- 三图 P05 map 逐键相等（见 §1 第 18 行）；卡点台缺口 `["序反对称卡点"]`；通道世代 `{卡点台:31, 对读栏:31, 导出:31}`（模块级三键由每次扫描 `开轮()→拨同票()` 同步）。
- 绿态导出：`GREEN_EXPORT.txt` 与 `green/GREEN_EXPORT-20261209-043002-849.txt`（均 2875B）。五门全「过」，耗时 450.81ms，第 14 行为规定指纹行，第 35–39 行为 P05 五条对读。
- 追加两轮：final-1 `04:30:11.850`、final-2 `04:30:15.234`，均门槛全绿/导出通过/同一指纹。
- `fingerprint-rounds.jsonl`（1952B，4 行）机器校验：

| # | stage | 轮 | 时间行 | 含传递=已收口 | 含自反=已收口 |
|---|---|---|---|---|---|
| 1 | core | 1 | 03:53:38.104 | ✅ | ✅ |
| 2 | core | 2 | 03:53:46.273 | ✅ | ✅ |
| 3 | final | final-1 | 04:30:11.850 | ✅ | ✅ |
| 4 | final | final-2 | 04:30:15.234 | ✅ | ✅ |

- 红蓝时间戳可分：红 `2026-12-09 01:21:12.459`（文件戳 `…012112-167`）→ 绿 `2026-12-09 04:30:07.950`（文件戳 `…043002-849`）。

## 7. 自带脚本与测试（canonical 13010，日志 `artifacts/script-runs/`）

最终代码（B3）复跑结果：

| 脚本 | 命令 | 结果 | 日志 |
|---|---|---|---|
| 门槛拉力 | `/home/node/ls-venv/bin/python scripts/gate_harness.py --rounds 6` | **RC=0**，`SUMMARY ok rounds=6`；6 轮门槛与导出同真、通道无撕裂、时间戳 07:29:23.958→07:29:29.331 全唯一 | `gate_harness-6.log`（626B） |
| 绿态计数探针 | `… scripts/probe_rounds.py --rounds 6` | **RC=0**，`SUMMARY greens=6/6`；每轮门槛全绿/导出通过，26 条目快照指纹中 P05 段四绿一红 | `probe_rounds-6.log` |
| 并发窗 | `… scripts/concurrent_window.py` | **RC=0**：`{"窗内成功扫描":4,"班况扫描增量":14,"旁路错误":[],"整批未过":0,"演练世代":1,"进程异常合计":0}` | `concurrent_window.log` |
| 全量测试 | `/home/node/ls-venv/bin/python -m pytest tests/ -q` | **9 passed in 61.15s** | 终端留痕（本报告记录） |

B2 时期（core/final/浏览器同代代码）的首次干净日志另存：`probe_rounds-6.b2-first-run.log`（6/6）、`concurrent_window.b2-first-run.log`（同值 rc0）。

### 7.1 gate_harness 首次 rc3 事件的如实记录与根因

- 现象：04:42 首次 canonical 跑 gate_harness，第 1、2 轮通过，第 3 轮打印 `{"轮":3,"错":"门导出撕裂","门槛全绿":true,"导出通过":false}` 并以 **rc=3** 退出；原始日志保留为 `gate_harness-6.first-rc3-loadspike.log`，根因分析存 `gate-rc3-rootcause.json`。
- 根因（经 `GET /api/history` 85 条耗时记录定位）：该机仅 8 核而宿主 `load average` 持续约 30（1/5/15 分钟 32.15/31.62/30.13；本容器内进程 CPU 占用很轻，饥饿来自共享宿主）。第 3 轮两次独立扫描耗时剧烈分化：check 扫描 **6096.56ms**（≤8000，故 check 五门全绿），紧接的 export 扫描 **12743.27ms**（>8000，导出端点自身的「收口耗时」门正确判未过 → `整包通过=false`）。harness 跨两次扫描比对门判，遂报撕裂。这是**八秒预算门在 CPU 饥饿下正确咬闸**，不是指纹/同票/邻包/数据不一致（通道世代检查先于门导出比对，未触发 exit 4）。
- 处置：① 保留失败日志与根因证据，不掩盖；② 对扫描器做行为保持加固（锚点块正则 `lru_cache`、28 锚点判定每轮一次供建表与异常审计共用），直连四扫验证统计/指纹/异常与重构前逐字一致（17/11/0、指纹不变）；③ 红态测试夹具化后 9 passed；④ 重启 B3 加载最终代码，三脚本全部 rc0。加固后 gate 六轮间隔回到约 1 秒。
- 同期一次浏览器首跑导航超时也是同一宿主负载尖峰的表现，诊断与重跑证据见 §5。

## 8. 代码与测试的最终加固清单（本验收段新增/修改）

1. `backend/app/modules/收口执行.py`（297→315 行）：三处 IO 错误结构化映射为 `收口拒绝`（409）；`docker-compose.yml` 证明卷改 `:rw`。
2. `backend/app/scanner.py`：`_anchor_block_pattern` 缓存编译；`full_scan` 预计算 `anchor_gap` 并在状态行与异常审计间复用，消除每轮 28 锚点的重复块搜索与重复编译；判定口径与输出不变。
3. `tests/fixtures/InequalStep.pristine.lean`（新增，725B，md5 `50b4caf8…`）：钉死收口前红态字节。
4. `tests/test_closure_invariant.py`（127→138 行）：三个原本直接读 live `/workspace/proofs` 红态的测试改为读夹具/在 tmp 副本中用夹具覆盖 P05 源——使测试在 canonical 源已真实转绿后仍确定性覆盖锚点作用域、事务+负例回滚、守卫目标红三类断言；断言强度未减。改后 `9 passed`。
5. 新增证据/工具（前序段已建，本段未改其断言口径）：`scripts/verify_trans_flow.py`（red/core/final 三阶段）、`scripts/browser_crosscheck.py`、`tests/test_closure_invariant.py`、`artifacts/` 全部证据。

> 已知卫生项（不影响验收，未动）：`backend/app/main.py` 导出端点中 `export_pass is None` 的兜底为不可达死代码（`摘要是否通过` 恒返回 bool）；`gate_harness.py` 末尾有一次无效果的 check 表达式。二者均为无害遗留。`backend/app/catalog.py` 的 git 差异为 176/176 行 CRLF↔LF 行尾噪声（`git diff --ignore-cr-at-eol` 为空，首行含 `\r\n`），无语义改动。

## 9. 质量红线核对

- 偷渡句 = 0：core/final/浏览器/脚本回归全程 0；登记证明体本身过 `_SMUGGLE_TOKEN`（`axiom|constant`）检查。
- 进程异常 = 0：B2/B3 状态与 concurrent_window 均为 0；无未捕获异常（F1 后 IO 错误也走 409 结构化路径）。
- 8 秒门：服务端 `CHECK_MS_LIMIT=8000`，五门之一；规定证据轮次全部 ≤3410.29ms；负载尖峰时门会正确变红（见 §7.1）。
- 真实收口：写的是磁盘 Lean 源并经扫描重判，diff 可核、备份可回滚、守卫可拒笔；前端无开关。
- 同包保全：超集指纹 + 三保护 + 邻包隔离 + P02 对照四重证据。
- 顺序合规：复验 PASS → core → 浏览器（证册廊+卡点台+对读栏）→ final 两轮 → 三脚本；红态时间戳早于绿态。
- 未提交 git：工作区保留全部改动与证据，等待用户决定是否提交（提交时将按要求附 `Co-Authored-By: Claude Code <noreply@anthropic.com>`）。

## 10. 最终运行态与复跑入口

- 后端 B3：后台任务 `b7b3ysmlm`，uvicorn PID 7668，`127.0.0.1:13010`，日志 `/home/node/uvicorn-b3.log`；`GET /api/health` 200，`/api/status` = 17 收口 / 11 未收口 / 0 偷渡 / 进程异常 0。
- 前端 Vite：后台任务 `bv39b0i2w`，node PID 2149，`127.0.0.1:8010`，日志 `/home/node/vite.log`；`/api` 代理 13010 已验证同值；浏览器证据即经此端口采集。
- 复跑命令（venv Python 为 `/home/node/ls-venv/bin/python`，Node 为 `/usr/local/bin/node`）：
  - 测试：`cd /workspace && /home/node/ls-venv/bin/python -m pytest tests/ -q`
  - 浏览器互证：`/home/node/ls-venv/bin/python /workspace/scripts/browser_crosscheck.py`
  - 脚本回归：`/home/node/ls-venv/bin/python /workspace/scripts/gate_harness.py --rounds 6`；`… probe_rounds.py --rounds 6`；`… concurrent_window.py`
  - 流程驱动（注意全局 `--base/--out` 必须在子命令前）：`/home/node/ls-venv/bin/python /workspace/scripts/verify_trans_flow.py --base http://127.0.0.1:13010 --out /workspace/artifacts/flow {red|core|final}`

## 11. 证据地图（绝对路径）

- 红态：`/workspace/artifacts/flow/RED_EXPORT.txt`、`/workspace/artifacts/flow/red/`（含带戳导出、manifest、prered 字节、坏字节、四份 JSON）、`/workspace/artifacts/flow/red-latest.json`
- Core：`/workspace/artifacts/flow/core-canonical.log`、`/workspace/artifacts/flow/green/`（`core-summary.json`、`core-close.json`、`core-status0.json`、`core-baseline-check.json`、`baseline-three-fingerprint.txt`、`core-drill-e06.json`、`core-drill-count.json`、`core-p02-baseline.json`、`core-p02-after.json`、`core-stable-check-r1/r2.json`、`core-stable-export-r1/r2.json/.txt`）
- 备份：`/workspace/artifacts/backups/le_trans_gap.20261209-035258-184.orig`
- 浏览器：`/workspace/artifacts/flow/browser/browser-crosscheck.json` + `01..04-*.png` + `browser-canonical.log`
- Final：`/workspace/artifacts/flow/final-canonical.log`、`/workspace/artifacts/flow/GREEN_EXPORT.txt`、`/workspace/artifacts/flow/green/GREEN_EXPORT-20261209-043002-849.txt`、`green/final-summary.json`、`green/dual-channel.json`、`green/final-dual-check.json`、`green/final-catalog.json`、`green/final-gaps.json`、`green/final-export.json`、`green/final-export-r1/r2.json/.txt`
- 指纹流水：`/workspace/artifacts/flow/fingerprint-rounds.jsonl`（4 行）
- 脚本日志：`/workspace/artifacts/script-runs/`（`gate_harness-6.log` rc0、`gate_harness-6.first-rc3-loadspike.log` rc3 存档、`gate-rc3-rootcause.json`、`probe_rounds-6.log` 6/6、`concurrent_window.log` rc0 及两份 `.b2-first-run.log`）
- 代码与测试：`/workspace/backend/app/modules/收口执行.py`、`/workspace/backend/app/main.py`、`/workspace/backend/app/scanner.py`、`/workspace/backend/app/modules/{对读票,导出闸,邻包隔离,并发窗,权威账本}.py`、`/workspace/scripts/{verify_trans_flow,browser_crosscheck,gate_harness,probe_rounds,concurrent_window}.py`、`/workspace/tests/test_closure_invariant.py`、`/workspace/tests/test_surface_forced.py`、`/workspace/tests/fixtures/InequalStep.pristine.lean`、`/workspace/docker-compose.yml`
- 本报告：`/workspace/artifacts/VERIFICATION_REPORT.md`
