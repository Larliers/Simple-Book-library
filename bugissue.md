# 本地遗留 Issue 主清单

更新时间：2026-12-12

修复基线：`main`（阶段 A 已提交；阶段 B、阶段 D 改动未提交，由用户手动 commit/push）。

范围：2026-09-19 批次修复并归档 `BUG-6`、`BUG-8`、`BUG-9`；2026-09-27 新增标签目录滚动缺陷的修复记录；2026-11-15 全项目性能审查，修复 `DATA-1`（重扫清空书籍标签），并按「小于 5000 本、本地盘、4K 屏」新增 A～E 阶段条目、刷新既有条目行号；同日完成阶段 A、阶段 B（实测 4K 屏为 200% 系统缩放）、阶段 D（交互与刷新，另修复实机发现的 D-4）。
详细证据：`Agent-rule/logs/evidence/2026-09-19-p1-bug-fixes.md`、`Agent-rule/logs/evidence/2026-11-15-performance-audit.md`

> 2026-11-15 审查标注：新增条目多数为 `静态证据`（四路只读审查 + 主 Agent 抽查），未做 20k 级实测或 4K 真机截图；进入修复前需按各条验收条件补运行时证据。

> 本文件是唯一主清单。主待办只包含“确认存在”或“部分存在”；已修复/当前未复现项、产品设想和发布事项分别归档。

## 1. 状态与证据口径

- `确认存在`：当前工作树可稳定复现，且有明确根因。
- `部分存在`：风险或代码缺口成立，但只在部分入口复现，或运行压力未触发最终故障。
- `当前不存在`：按当前工作树和指定条件未复现。
- `已修复`：修复前有失败复现，修复后同一场景通过。
- `无法验证`：缺少环境、样本或执行成本不适合本轮。
- `历史过时`：来源描述对应的代码路径已移除或已被当前实现取代。
- `产品候选`：需要产品取舍，不能直接当作缺陷修复。

证据层级：`运行时复现` > `GUI 隔离复现` > `自动测试` > `静态证据` > `历史日志`。运行日志只用于提出候选，不单独证明缺陷。所有复现均使用临时数据库、缓存和虚构资源，未读写真实书库。

## 2. 主待办

### P2

#### [ ] BUG-7：SQLite 未启用 WAL；并发风险成立，但普通压力未复现锁错误

- 状态：`部分存在`
- 来源：旧 ISSUE-003 / BUG-7。
- 影响：扫描、缩略图和 UI 写入峰值重叠时仍有 `database is locked` 风险；本轮不能把“未配置 WAL”直接等同为现存故障。
- 当前代码路径：`src/bookhub/library/repository.py:329-339`（2026-11-15 复核：仍只设 `foreign_keys` 与 `busy_timeout`；扫描每文件一次连接+commit，见 C-1）。
- 复现条件：临时数据库 8 个线程、每线程 40 次独立写入；使用当前连接工厂。
- 期望/实际：期望明确的并发策略；实际 `journal_mode=delete`，但 320 次写入、约 1.7 秒、0 锁错误。
- 验证命令：临时库并发写循环并读取 `PRAGMA journal_mode`；增加长事务/扫描与缩略图真实重叠后再做高压验收。
- 证据：WAL 确实未配置；普通压力未出现失败，因此只判部分存在。
- 根因：连接仅配置 `foreign_keys` 和 5000ms `busy_timeout`，并发写串行依赖等待，没有显式日志模式/写入队列策略。
- 修复方向：先做贴近真实工作负载的基准，再选择 WAL、批量写或单写者队列；不要只为消除静态告警而改 PRAGMA。
- 验收条件：记录 DELETE 与候选方案的锁错误率/吞吐；迁移、备份和退出流程通过；无新增 `-wal/-shm` 残留问题。

### P3

#### [ ] 低-1：`_comic_page_payload` 是未使用实现

- 状态：`确认存在`
- 来源：旧 `bugissue.md`。
- 影响：维护者需同时判断两套近似 payload 逻辑，增加误改风险；无直接用户故障。
- 当前代码路径：`src/bookhub/ui/web_bridge.py:818-825`（2026-11-15 复核仍存在）。
- 复现条件：静态查找 `_comic_page_payload(` 的定义与调用。
- 期望/实际：期望单一路径；实际只有定义，运行时使用 `_comic_page_payload_from_items`。
- 验证命令：对 `src/bookhub` 做符号引用搜索，并运行 Bridge/漫画行为测试。
- 证据：入站调用数为 0。
- 根因：漫画分页重构后旧 rows 适配器未删除。
- 修复方向：确认无外部反射依赖后删除函数。
- 验收条件：漫画主列表、收藏、分页测试全通过；无符号引用。

#### [ ] 低-4：虚拟网格缓存键不含条目身份/版本，存在过期卡片窗口

- 状态：`部分存在`
- 来源：旧 `bugissue.md`。
- 影响：同一挂载实例内，如果可见范围几何不变但条目内容原地变化，`sync()` 会跳过 DOM 重建，短时显示旧标题/封面/状态。
- 当前代码路径：`src/bookhub/ui/web/js/app.js:1425-1427`；列表虚拟化同类键 `1706-1708`（2026-11-15 复核仍存在）。
- 复现条件：保持列数、可见起止行和 padding 不变，只替换/修改可见条目后再次触发同一 `sync()`。
- 期望/实际：期望内容变化重建对应卡片；实际 key 只含几何字段。当前大多数生产更新会外层重挂载，因此未证实为稳定用户故障。
- 验证命令：Node DOM 夹具中对同一 mount 原地修改 items，再触发 resize/scroll，比较资源 ID 与文本。
- 证据：缓存键不包含 `item.id`、内容版本或数据世代；生产最小复现尚缺。
- 根因：虚拟化优化把“几何未变”等同为“DOM 数据未变”。
- 修复方向：加入可见 slice 的稳定签名/版本，或数据变化时显式清空 `lastKey`。
- 验收条件：同几何数据替换后可见 DOM 更新；滚动性能无明显回退。

#### [ ] 低-6：`item.type` 一字段两义（文件格式 vs 资源类别），格式角标会渲染出内部枚举名

- 状态：`部分存在`（当前已被前端守卫挡住，属休眠地雷）
- 来源：2026-12-12 视频时长排序 + 合集网格 VIDEO 角标开发中查出。
- 影响：`formatBadgeLabel()` 的兜底分支 `type.toUpperCase()` 本为书籍格式设计（`epub` → `EPUB`），但漫画行把 `type` 复用为资源类别。一旦某个漫画页面开启格式角标，全部漫画卡会显示内部枚举名 `COMIC_FOLDER`（视频为 `COMIC_VIDEO`）。当前漫画页 `showFormatBadge` 恒为 false，故用户不可见；该开关历史上同时是「合集视频无标注」的原因，说明这条守卫与业务需求直接冲突，改动时极易触发。
- 当前代码路径：
  - 产生端：`src/bookhub/ui/web_bridge.py` 的 `_comic_payload()` 与 `_comic_item_payload()`，`"type": "comic_folder" if media_kind != COMIC_MEDIA_KIND_VIDEO else "comic_video"`（两处均已就地加 `TECH-DEBT (bugissue 低-6)` 注释）。
  - 消费端：`src/bookhub/ui/web/js/app.js` 的 `formatBadgeLabel()`，视频优先返回 `VIDEO`，其余带 `mediaKind` 的行提前返回空串（已就地加 `TECH-DEBT` 注释）。
  - 门控：`app.js` 的 `renderGrid()` 中 `showFormatBadge = page === "library" || (isCollectionDetail && page !== "comic" && page !== "comic_collections")`，以及 `renderGrid()` 内对视频行显式传入 `VIDEO` 标签字符串。
- 复现条件（若移除前端守卫）：在漫画页或漫画合集详情调用 `buildCoverSlot(item, "cover", true)`，传入 `{type: "comic_folder", mediaKind: "image_folder"}`，即可得到角标文本 `COMIC_FOLDER`。
- 期望/实际：期望 `type` 只表达文件格式（书籍的 `epub`/`pdf`，漫画无格式概念），资源类别由 `mediaKind` 唯一表达；实际同一字段承载两套语义。
- 自动测试证据：`src/tests/js/test_comic_video_segment.js` 已固化两条断言 —— `formatBadgeLabel({type: "comic_video", mediaKind: "video"}) === "VIDEO"`、`formatBadgeLabel({type: "comic_folder", mediaKind: "image_folder"}) === ""`；合集中「仅视频卡带 `VIDEO`、漫画卡无角标」亦由该文件与 `qa_comic_video_webengine.py` 覆盖。此断言即为防止守卫被无声移除的回归网。
- 根因：漫画资源沿用书籍 payload 形状，缺少独立的格式字段，早期为省一次迁移把类别塞进 `type`。
- 最小修复（已落地）：消费端按 `mediaKind` 分流并提前收口，不触碰 payload 形状，零迁移风险。
- 大修方向（后端）：让 `type` 回归「文件格式」语义，漫画行改为 `type: ""`（或省略），类别只由 `mediaKind` 表达；同步把 `isComicCollectionDetail()`、`tagSourcePage()`、`comicPages` 判定等仍在读 `type` 的地方切到 `mediaKind`，再删除前端 `mediaKind` 守卫与本条备注。
- 验收条件：全量 pytest 与 Node 行为测试通过；漫画主页/合集/标签页/随机推荐的角标仍为「书籍显示 PDF/EPUB 等、漫画不显示、视频显示 VIDEO」；`grep` 确认 `app.js` 内不再有 `type.toUpperCase()` 作为类别兜底。

### 2026-11-15 性能审查新增（按阶段 A～E 分组）

场景定级依据：书库小于 5000 本、本地 SSD/HDD、显示器含 4K 100% 缩放。条目默认 `静态证据`，除非另注。

#### 阶段 A：数据正确性与稳定性

A-1、A-3、A-4 与低-3 已于 2026-11-15 修复，A-2 经实验证伪，均见第 3 节归档。

##### [ ] A-5：子目录遍历失败会让整个根目录跳过缺失清理

- 状态：`部分存在`（静态；保守方向，只会残留记录、不会误删）
- 来源：2026-11-15 原 A-1 的「相反方向」部分，本轮未处理。
- 当前代码路径：`src/bookhub/library/scanner.py` `scan_roots` 中 `_iter_library_scan_entries` 产出任一 `OSError` 即 `root_scan_succeeded = False`，该根整体进入 `protected_roots`。
- 影响：根下某个子目录无权限时，同一根下真正被删掉的书永远不会从库里清除。
- 修复方向：只保护遍历失败的那个子目录前缀，而非整个根。
- 验收条件：一个子目录不可读时，其他子目录内已删除的文件仍被清理，不可读子目录内的记录保留。

#### 阶段 B：4K 大屏体验

> B-1～B-5 与新增 B-6（缩放百分比提示）已于 2026-11-15 修复，见第 3 节归档。实测纠正：用户 4K 屏（UE19U 3840×2160）为 Windows 200% 缩放而非 100%，页面逻辑宽度 1920、`devicePixelRatio` 2。

#### 阶段 C：扫描提速（当前规模收益中等）

##### [ ] C-1：扫描每文件独立连接 + commit，无批量写入

- 状态：`确认存在`（静态）
- 当前代码路径：`repository.py` `_connection` 329-339；`upsert_book`/`upsert_comic`/`find_duplicate_name` 各开一次连接；Worker 内 `LibraryRepository(...)` 构造时重跑全部启动迁移。
- 修复方向：扫描期间复用单连接、每约 200 条一个事务、批量预载重名映射；与 BUG-7 一并评估 WAL。
- 验收条件：5000 本首扫/重扫耗时与锁错误率有对比数据；中断扫描不留半批脏数据。

##### [ ] C-2：默认 quick 策略对未变化文件仍读前 4MB

- 状态：`确认存在`（静态）
- 当前代码路径：`metadata.py` `compute_fingerprints` 57-79；跳过判定在指纹之后（`scanner.py` 约 1343-1365）。
- 修复方向：先比 size+mtime，命中即跳过；仅在其变化时计算 quick/sha256。
- 验收条件：未变化文件重扫不打开文件（可用 `Path.open` mock 断言）。

##### [ ] C-3：TXT 每次扫描整文件读两遍、重跑编码探测和规则

- 状态：`确认存在`（静态）
- 当前代码路径：`text_encoding.py` 90-111（`read_bytes()` 整文件）；`scanner.py` 约 1011-1040 首行与开头文本各读一次。
- 修复方向：只读所需字节；指纹与规则 JSON 哈希都未变时跳过读盘与规则。
- 验收条件：未变化 TXT 重扫零正文读取；规则变更后仍正确重算。

##### [ ] C-4：进度信号每文件一次并复制整份摘要；漫画 snapshot 未变仍写库；扫描不可取消

- 状态：`确认存在`（静态）
- 当前代码路径：`scanner.py` `_emit_scan_progress` 约 602-616（每次 `to_summary()`）；漫画约 696-773；`ScanWorker`/`ThumbnailTaskWorker` 无中断检查。
- 修复方向：进度按 100ms 节流且不带摘要；漫画 snapshot 与缩略图都有效时直接 `continue`；增加取消标志与 UI 按钮。
- 验收条件：信号次数下降一个数量级；取消后状态可恢复且数据一致。

#### 阶段 D：交互与刷新

> 低-5、OPT-1～OPT-3、D-1～D-3 与新发现的 D-4（重渲染丢滚动位置）已于 2026-11-15 修复，见第 3 节归档。

#### 阶段 E：可维护性

##### [ ] E-1：死代码与资源泄漏

- 状态：`确认存在`（静态）
- 内容：`_comic_page_payload`（见 低-1）、`app.js` `selectResource` 约 1806 / `selectTaggedResource` 约 1826 零调用、`scanner._iter_files_with_depth` 零引用；`common.bytes_to_thumbnail` 与漫画渲染的临时 `.cover_sanitized.png` 未删除；PDF `pixmap`、Pillow `convert()` 结果未显式释放；`scan_events` 只增不删；启动迁移无 schema 版本号（`backfill_book_file_mtime` 对不可 stat 行每次启动重试）。
- 修复方向：逐项删除/补 `finally`；`scan_events` 保留最近 N 条；引入 `schema_version`。
- 验收条件：全量测试通过；连续扫描后临时文件数不增长。

##### [ ] E-2：`app.js` 5280 行单文件

- 状态：`确认存在`
- 修复方向：按虚拟网格 / 搜索 / 设置 / Quick Add 分模块；卡片构建 5 处重复先抽公共函数。仅在 B/D 阶段触及相关代码时顺带进行。

## 3. 验证归档：已修复、当前不存在或历史过时

| 编号/候选 | 状态 | 当前结论与证据 |
|---|---|---|
| A-1 缺失清理的 IO 错误处理 | `已修复` | 2026-11-15 实测修正原描述：Python 3.10.6 的 `Path.exists()` 只吞 errno 2/20/9/10062 与 winerror 21/123/1921，`PermissionError` 会抛出并让整次扫描在清理阶段失败，设备未就绪（21）则被当作丢失而删除。改为 `_source_missing`：仅 `FileNotFoundError`/`NotADirectoryError` 视为丢失，其他 `OSError` 记 `missing_check_skipped` 日志并保留记录；图书、小说、漫画共用。`test_missed_cleanup.py` 新增权限错误保留与真删除清理两条回归。 |
| A-2 路径大小写导致重复入库 | `当前不存在` | `normalize_path` 使用 `Path.resolve()`，Windows 上对已存在路径返回磁盘真实大小写：`f:\coding_dev\...\readme.md` 解析为 `F:\Coding_Dev\...\README.md`。同一文件不会因输入大小写不同而入库两行。 |
| A-3 合集查询吞错 | `已修复` | `get_books_in_collection`、`get_collections_for_book` 由 `except Exception` 收窄为 `sqlite3.Error` 并写入错误日志后返回空列表（不上抛，避免整页推送失败）；删除无调用方的 `get_favorite_books`，相关测试改用 `is_favorite`。 |
| A-4 任务生命周期 | `已修复` | 扫描/缩略图/缓存迁移统一由 `_reject_if_busy` 互斥（补上缓存迁移缺口）；`UpdateCheckWorker` 信号改名 `result_ready`，原生 `finished` 触发 `deleteLater`；新增 `TaskCancelled`，两个 worker 的进度回调检查 `isInterruptionRequested`，`closeEvent` 隐藏窗口后中断并逐个等待最多 5 秒；漫画线程池退出时 `cancel_futures`。真实 `ScanWorker` 实测：1500 个 md 扫描中请求中断，0.00s 停止，写入 62 本，无完成信号与报告；新增取消传播单测（已写入的保留、不执行缺失清理）。单个文件内部的长操作仍不可中断。 |
| B-1 网格封面在 4K 被放大发糊 | `已修复` | 新增「自动」列数（`grid_columns=0`，新默认）：按最大卡宽算列数，最大卡宽 = `min(240, 360 / devicePixelRatio)`，即缩略图最窄源宽 360 不被放大；固定列数同样受该上限约束，超出时卡片封顶、右侧留白。未生成 2 倍缩略图。4K 200% 实测：100% 页面缩放下 7 列、卡宽 164 CSS = 328 设备像素 ≤ 360；2560 屏 100% 下 7 列、卡宽 236。`test_cover_grid_metrics.js` 覆盖 1920/2560/3840 与 DPR 2。 |
| B-2 大屏固定尺寸偏小 | `已修复` | `.app-shell` 列宽改 `clamp(236px,11vw,320px)` / `clamp(320px,16vw,460px)`；两皮肤详情封面槽与封面、详情标题与正文字号改 `clamp()`；新增 `min-width: 2560px` 断点放大侧栏导航。卡片标题/元信息保持固定字号，因虚拟网格按固定元信息行高估算。2560 实测侧栏 282、详情 410、导航 46px、无横向溢出；4K 200%（逻辑 1920）保持原最小尺寸。 |
| B-3 Glass 主区整块模糊 | `已修复` | `.main-stage.glass` 改 `--glass-strong` 实色底并 `backdrop-filter: none`（Vaporwave 同步选择器）；实测计算样式 `none`。未做 GPU 合成耗时对比。 |
| B-4 缓冲过大且窗内封面 eager | `已修复` | 缓冲允许 1-6、默认 2；网格封面改 `lazy`（列表 `mini-cover` 保持 eager）。实测 4K 首屏 DOM 内 35 张封面均为 lazy。 |
| B-5 卡片间距/选中描边设置不生效 | `已修复` | `applyCardStyleVars` 写入 `--card-gap`、`--cover-selected-width`、`--cover-selected-color`；网格度量读同一间距；颜色留空表示跟随皮肤（Glass 蓝、Vaporwave 青）。默认间距改 18、默认颜色改空。一次性迁移 `ui_defaults_migration_v1` 只改恰好等于旧默认的值（6 列→自动、缓冲 3→2、间距 14→18、`#8EA7C6`→空），回归测试覆盖只改旧默认与只跑一次。 |
| B-6 Ctrl+滚轮缩放看不到百分比 | `已修复` | 用户补充需求。`devicePixelRatio` 变化时经 Bridge `getZoomFactor` 取值，右上角显示「xxx%」与「重置」约 2 秒；设置页外观卡片新增「页面缩放」行；`resetZoom` 设为 100% 并立即持久化；QtWebEngine 不自带 Ctrl+0，前端补上（`Ctrl+Digit0` 本就在保留键中）。真实 Ctrl+滚轮与 Ctrl+0 在 4K 屏实测通过。 |
| 低-5 详情/打开文件夹全表查找 | `已修复` | Repository 新增 `get_book_row_by_resource_id` / `get_comic_row_by_resource_id`（与列表共用列清单和行转换），`_find_book_row`/`_find_comic_row` 改单行查询；`openFolder` 先查书再查漫画。`test_repository_single_row.py` 断言与列表记录一致、缺失行仍返回、`EXPLAIN QUERY PLAN` 命中索引。 |
| OPT-1 标签/收藏/合集 CRUD 全量推送 | `已修复` | `push_resources(pages=...)` 只推受影响页并带 `partial: true`；资源族 library+collections、text_novel+novel_collections、comic+comic_collections。标签增删、收藏、旧标签接口、合集增/改/删/移出全部定向；`setPageSort` 不再推送；漫画重载设置只推漫画族。前端 `handleResourcesChanged` 合并部分页，当前页未被触及时只刷新详情/标签页/推荐。当前页被触及时用 `reconcileSelectionAfterPartialPush` 保留单选与多选，只剔除已离开页面的项。实机：一次标签增删推送约 125 KB（全量约 1.14 MB），滚动 1500 保持、单选与详情就地更新、Ctrl 多选 2 项保持。 |
| D-1 推送载荷过重 | `已修复` | 网格/列表载荷去掉 `info`（仅 `getDetail` 带），封面 `is_file` 仅合集卡片保留，漫画给 `cover`+`coverFallback` 由前端 `onerror` 回退一次。实机全量载荷由约 3.73 MB 降到约 1.14 MB（约 -70%）。 |
| OPT-2 标签范围切换双重加载 | `已修复` | 刷新唯一拥有者改为 `handleSettingsChanged`，`setTagManagerScope` 回调只处理失败提示；`loadTagCatalog/loadTagResources(force)` 在强制刷新时不被 `tagLoading` 吞掉，以 request id 丢弃旧回调。Node 夹具覆盖回调早于/晚于信号与快速连切；实机每次切换恰好 1 次 `getTagCatalog`。 |
| OPT-3 添加根目录使标签目录失效 | `已修复` | `add_root` 只发 `recommendations_invalidated`，标签目录在扫描写入后由扫描完成推送失效；`remove_root` 会删资源，保持失效。回归测试覆盖两路。 |
| D-2 搜索与建议节流 | `已修复` | 搜索 300ms、建议 120ms 防抖；建议框方向键高亮（`.suggestion-row.active`，双皮肤）、Enter 选中高亮项或立即提交搜索、Esc 关闭；输入法组字期间忽略。实机连续 3 键只 1 次建议请求（聚焦本身另发 1 次，为既有行为），Enter 提交得 16 条、清空后恢复 220 条。 |
| D-3 Toast 堆叠；列表行高不符 | `已修复` | Toast 最多 3 条、同 kind+标题+正文合并为「×N」、按 success/warning/error 着色。列表改 `table-layout: fixed` + 单元格单行省略（`title` 悬浮全文），虚拟行距以首两行实测为准并按皮肤/有无封面缓存。实机 Glass/Vaporwave 书籍列表行距 74、小说 50，行高单一。 |
| D-4 页面重渲染后滚动归零 | `已修复` | 本轮实机发现、阶段 D 之前即存在：`renderPage` 先清空内容区使 `scrollTop` 被夹到 0，`attachVirtualWindow` 在占位高度确定前恢复，再次被夹为 0，随后 rAF 把 0 写回 `State.scrollPos`。改为恢复前先同步一次撑开占位。影响所有同页重渲染（定向推送、网格设置变更、切换列表/网格）。Node 回归 + 实机 1500 保持。 |
| 附带：网格设置即时重排、缩放提示位置 | `已修复` | 列数/间距/缓冲改动后当前网格页立即重排并保持滚动；缩放百分比提示移到底部居中，避免遮挡右上角按钮（实机水平居中、距底 24px）。 |
| 低-3 `saveTextRules` 忙时返回 `scanned=true` | `已修复` | `start_scan` 返回是否真正启动，Bridge 使用该值；新增 `test_save_text_rules_reports_whether_scan_started`（拒绝/接受两路）。注：前端当前不读取 `scanned` 字段，无用户可见变化。 |
| DATA-1 重扫清空书籍手动标签并重置阅读状态 | `已修复` | 2026-11-15：书籍标签仅存 `tags_json`，扫描 `_build_payload` 固定带 `tags_json=[]`/`status=UNREAD`，文件被修改或缩略图缺失触发重处理时 `upsert_book` 覆盖。修复为扫描载荷不再携带两字段，`upsert_book` 在字段缺省时同连接内保留旧值。对照脚本：旧载荷后标签为 `[]`、新载荷保留；新增 `test_reprocess_keeps_manual_tags_and_status`（mtime 变化 / 缩略图缺失两路）通过，全量 360 passed / 72 subtests。 |
| UI-TAG-SCROLL-1 标签目录返回后丢失滚动位置 | `已修复` | 目录与详情原来共用 `tag_manager` 滚动状态，详情加载和返回清零且目录不恢复。Node 回归修复前 `undefined !== 600`、修复后通过；临时书库 Qt WebEngine 中 Glass/Vaporwave 的返回按钮、后退快捷键、侧栏切页、排序复位和目录变空均通过。 |
| BUG-1 CBZ 路径穿越 | `当前不存在` | `/`、`\`、盘符和 `..` 四类成员均被拒绝，安全成员保留；CBZ 回归测试通过。 |
| BUG-2 根目录通配符误删 | `当前不存在` | 当前使用前缀比较；Library/Comic/Text 含 `%/_` 删除回归测试通过。 |
| BUG-3 Bauhaus 硬编码建议 | `当前不存在` | 搜索 ViewModel 当前测试通过，未发现演示项。 |
| BUG-4 损坏封面复制原图 | `当前不存在` | 损坏输入生成 96×144 PNG 安全占位；回归测试通过。 |
| BUG-5 扫描进度恒 100% | `当前不存在` | Library 事件保留 `total=0` 的 busy 语义；Comic/Text 仍有真实 total。 |
| BUG-6 Qt slot 整型设置异常 | `当前不存在` | `comicPageSize`、`viewportBufferScreens`、`gridColumns` 已原值交给 Repository normalizer；非法字符串、`None`、合法值和越界值回归通过，漫画页大小仅刷新一次。 |
| BUG-8 CBZ 旧读取缓存累积 | `当前不存在` | `.cbz_source` 已升级为匿名 v2 JSON marker；同源旧 token 在当前缓存成功后立即淘汰，其他缓存按最近成功访问 30 天清理；旧 marker、损坏 marker 与清理异常回归通过。 |
| BUG-9 Vaporwave 字体 URL 错误 | `当前不存在` | 五个 URL 均解析到现有字体；隔离 WebEngine 的 Sora/Space Mono 在 1440×860、600×749、390×844 均加载成功，控制台无字体 404。 |
| 低-2 漫画右键收藏后详情不刷新 | `历史过时` | 当前漫画右键菜单已无该收藏入口，旧空回调路径不存在；不是当前缺陷。 |
| ISSUE-007 外部打开静默失败 | `历史过时` | 旧 Widgets 路径已移除；当前 Bridge 失败会发 Toast，Smoke 测试通过。 |
| Text Rules 快速滚动白屏/重载感 | `当前不存在` | Glass/Vaporwave 中第一栏 `scrollTop=260`，连续 20 次 `renderTrBody()` 后仍为 260，overlay 存在、无白屏。 |
| Vaporwave 600px Text Novel 无内部滚动 | `当前不存在` | 600×749：容器高 186、scrollHeight 70520、scrollTop 可达 500；390×844 同样可滚动，且无水平溢出。 |
| 高 DPI 卡片密度 | `部分验证` | 2026-11-15 在真机 100%（2560 屏）与 200%（4K 屏）两档实测，自动列数按像素比控制卡宽；125%/150% 未实测。 |
| `pytest_out.txt` 的 `natsort` 缺失 | `历史过时` | 后续输出及当前全量 pytest 均通过，属于旧环境产物。 |
| Nuitka 崩溃报告 | `无法验证` | 旧报告为高成本打包阶段内存失败；本轮按计划不重跑打包，不能推断当前仍存在。 |
| 旧开发总览“尚未实现代码” | `历史过时` | 与当前 `src/`、270 项测试和现有 GUI 明显不符，仅作历史规格。 |

## 4. 产品候选（不进入缺陷主待办）

### ISSUE-006：Library/Text 重名冲突策略

- 状态：`产品候选`
- 来源：旧 `bugissue.md`。
- 现状：Comic 有 `skip_incoming / keep_both / prefer_newer`；Library/Text 仍使用既有同名规则与冲突日志。
- 需要决策：三类资源是否必须同一策略、同名判定是否包含扩展名/路径、默认策略及迁移兼容。
- 进入开发前验收定义：分别给 Library/Text 建立同名同扩展、同名不同扩展、不同路径、mtime 新旧矩阵。

### PRODUCT-1：启动最小化

- 状态：`产品候选`
- 来源：`Simple-Book-library-Dev_Document/coding document/settings选项中的内容.md` 未勾选规格。
- 现状：当前 Settings 未提供该能力；它是新增功能，不是回归缺陷。
- 需要决策：仅最小化窗口还是最小化到托盘、首次启动行为、无托盘环境回退。

### PRODUCT-2：高 DPI 密度策略

- 状态：`产品候选`
- 来源：历史 GUI 日志。
- 现状：没有证明错误缩放，只观察到高 DPI 下信息密度可能偏高。2026-11-15 B-1 已按像素比限制自动列数的卡宽，100% 与 200% 真机通过。
- 需要决策：125%/150% 矩阵是否补测；200% 下若要更大且清晰的封面，需 2 倍缩略图与全量重建。

### PRODUCT-3：大书库搜索与推送架构（按当前规模暂缓）

- 状态：`产品候选`
- 来源：2026-11-15 性能审查。
- 现状：搜索在 Python 内存中逐条子串匹配（`library_viewmodel.py` 60-149），无 FTS5；标签以 JSON 文本存储；Bridge 推送整页而非分页。
- 决策：用户书库小于 5000 本，当前成本可接受，暂不引入 FTS5、桥接层分页推送和标签表规范化。书库超过约 20000 本或出现输入卡顿时重新评估。

### 历史规格“保持原路径 / 统一管理复制”

- 状态：`历史过时`
- 当前架构以登记源目录和原路径扫描为基础，并非待补的一枚设置开关；若要引入托管复制，应另立迁移型 PRD，不能按小优化实现。

## 5. 运维/发布事项（不进入代码待办）

### OPS-1：现有未提交改动的提交与 push

- 状态：`无法验证`
- 来源：2026-09-15 日志。
- 说明：核验开始时工作树已有用户改动，且本地 `main` 领先远端 4 个提交。本轮不提交、不 push，也不判断这些变更应如何分组。
- 处理条件：由用户确认提交边界、提交信息和是否推送。

### OPS-2：Nuitka 打包内存失败是否仍存在

- 状态：`无法验证`
- 来源：根目录旧 `nuitka-crash-report.xml`。
- 说明：当前源码测试与离屏 GUI 不能替代打包验收；只有下一次正式打包仍失败时才转为可执行 Issue。

## 6. 当前验证基线

- 2026-11-15 阶段 D 后全量 Python：`374 passed, 74 subtests passed`（含新增 `test_interaction_refresh.js`、`test_repository_single_row.py`）；真实书库 CDP 实测，测试标签已删除且库内零残留，偏好 55 项与快照一致。
- 2026-11-15 阶段 B 后全量 Python：`367 passed, 74 subtests passed`（含 8 组 Node 前端行为脚本）；4K 200% 与 2560 100% 真机 CDP 实测。
- 2026-11-15 阶段 A 后全量 Python：`364 passed, 74 subtests passed`。
- 2026-11-15 DATA-1 后全量 Python：`360 passed, 72 subtests passed`。
- 以下为 2026-09 批次记录：
- 全量 Python：`279 passed, 54 subtests passed`。
- 定向 Python：`87 passed, 17 subtests passed`（设置 slot、CBZ、Bridge/Web 资源）。
- Node 行为：Quick Add、随机推荐、快捷键、标签管理四组通过。
- GUI：Glass/Vaporwave；1440×860、600×749、390×844；临时 DB/缓存，未读取真实书库。
- 关键 GUI 证据：Vaporwave Sora/Space Mono 均为 true；双皮肤各视口 `scrollWidth == clientWidth`，控制台无错误。
- JS 语法与 `git diff --check`：通过；临时 GUI 脚本不进入仓库。

## 7. 建议实施顺序（2026-11-15 按用户场景重排）

1. 阶段 A：已完成（2026-11-15）；剩余 A-5 可随阶段 C 扫描改造一并处理。
2. 阶段 B：已完成（2026-11-15，含新增 B-6）；若日后需要 200% 下更大且清晰的封面，再单独评估 2 倍缩略图与全量重建。
3. 阶段 D：已完成（2026-11-15，含 D-4 滚动归零与网格设置即时重排、缩放提示位置）。
4. 阶段 C：C-2、C-3（低风险跳过读盘）→ C-1 + BUG-7（批量写与 WAL，需基准）→ C-4。
5. 阶段 E：低-1、低-4、E-1 随相关阶段顺带清理；E-2 不单独立项。
6. 暂缓：PRODUCT-3。
