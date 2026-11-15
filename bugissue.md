# 本地遗留 Issue 主清单

更新时间：2026-11-15

修复基线：`main` / `a4e836c`（工作树含未提交改动）。

范围：2026-09-19 批次修复并归档 `BUG-6`、`BUG-8`、`BUG-9`；2026-09-27 新增标签目录滚动缺陷的修复记录；2026-11-15 全项目性能审查，修复 `DATA-1`（重扫清空书籍标签），并按「小于 5000 本、本地盘、4K 100% 缩放」新增 A～E 阶段条目、刷新既有条目行号。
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

#### [ ] 低-3：`saveTextRules` 在扫描忙碌时仍返回 `scanned=true`

- 状态：`确认存在`
- 来源：旧 `bugissue.md`。
- 影响：规则已保存但扫描未启动时，调用方会收到错误的“已扫描”状态，Toast/后续状态判断可能误导。
- 当前代码路径：`src/bookhub/ui/web_bridge.py:2085-2108`；`src/bookhub/ui/web_window.py:621-634`（2026-11-15 复核仍存在）。
- 复现条件：开启自动扫描，宿主处于已有扫描或缩略图任务中，然后保存 Text Rules。
- 期望/实际：期望返回 `scanned=false` 或明确 `busy`；实际 `start_scan()` 无返回值，Bridge 调用后无条件置 true。
- 验证命令：向 `UiBridge.saveTextRules` 注入拒绝启动的 BusyHost，解析返回 JSON。
- 证据：返回 `{ok:true, scanned:true}`，宿主仅收到一次调用但未接受任务。
- 根因：宿主 API 不暴露是否接受任务，Bridge 把“已调用”当成“已启动”。
- 修复方向：让 `start_scan` 返回 accepted/busy，或由 Bridge 在调用前查询统一任务状态。
- 验收条件：空闲时 true，扫描/缩略图忙时 false 且保留“规则保存成功”语义；前端文案区分保存与扫描。

#### [ ] 低-5：图书详情和打开文件夹每次全表物化并线性查找

- 状态：`确认存在`
- 来源：旧 `bugissue.md`。
- 影响：大书库中 `getDetail` / `openFolder` 延迟随图书总量线性增长，并产生不必要的字典列表。
- 当前代码路径：`src/bookhub/ui/web_bridge.py:1153-1163`（`_find_comic_row` 同样全表；调用方 `getDetail` 1141、`openFolder` 1818；2026-11-15 复核仍存在）。
- 复现条件：Repository 返回 20,000 条图书，连续查找尾部资源 100 次。
- 期望/实际：期望按 `resource_id` 单行索引查询；实际每次调用 `list_books()` 后 Python 遍历。
- 验证命令：用 20,000 行假 Repository 调用 `_find_book_row` 100 次并计时/统计 `list_books` 调用。
- 证据：100 次约 0.115 秒；算法稳定执行 2,000,000 次比较，真实 SQLite 物化成本尚未计入。
- 根因：Repository 缺少/未使用按 `resource_id` 查询接口。
- 修复方向：增加受索引支持的单行 Repository 查询，并让相关 Bridge 路径复用。
- 验收条件：查询计划命中索引；20k 数据下耗时不随总行数线性增长；详情和打开文件夹行为不变。

#### [ ] OPT-1：标签变更和合集增删改仍广播完整 `resourcesChanged`

- 状态：`确认存在`
- 来源：2026-09-12 标签管理日志；2026-09-15 Quick Add 收尾日志。
- 影响：单条标签或合集元数据变化会重建全部页面 payload，可能造成无关页面重绘、滚动和选择状态抖动。
- 当前代码路径：`src/bookhub/ui/web_bridge.py:1338-1353,1598-1616,1800,1813`；`push_resources` 1039-1053 每次序列化全部 `NAV_ITEMS` 页（2026-11-15 复核仍存在；`toggleFavorite` 1248/1259、`setPageSort` 1118 同样全量推送）。
- 复现条件：分别添加标签、创建合集、重命名合集、删除合集，监听 `resourcesChanged`。
- 期望/实际：期望定向更新受影响详情/目录；实际四种操作各触发一次完整 payload 广播。
- 验证命令：临时 Repository + `UiBridge`，对四项操作分别连接信号计数并解析 payload。
- 证据：四项计数均为 1；`push_resources()` 会序列化完整 `pages`。
- 根因：历史上以全局刷新作为一致性通道；Quick Add 已有定向返回，但普通标签/合集 CRUD 尚未迁移。
- 修复方向：复用 Quick Add 的定向回写 seam；保留兼容信号时仅发送失效范围，不携带全量页面。
- 验收条件：四项操作不广播完整 pages；当前详情、合集页、标签页准确更新；滚动位置和选中项保持。

#### [ ] OPT-2：标签范围切换存在双重失效/加载路径

- 状态：`部分存在`
- 来源：2026-09-12 标签管理日志。
- 影响：位于标签页时，一次范围切换可能发起重复请求；`tagLoading` 全局互斥还可能让第二次加载被静默丢弃，行为依赖 QWebChannel 回调/信号时序。
- 当前代码路径：`src/bookhub/ui/web/js/app.js:622-624,1036-1083,4277-4278`（2026-11-15 复核仍存在；`loadRandomRecommendations` 约 988 行使用同类布尔锁）。
- 复现条件：在标签页切换任一资源范围；Bridge 回调中主动失效并加载，同时 `push_settings()` 触发 `settingsChanged` 再执行同样逻辑。
- 期望/实际：期望一次用户操作只产生一次最新请求；实际存在两个触发源，静态路径明确，但本轮未稳定捕获两次 Bridge 调用。
- 验证命令：在 Node 行为夹具中 mock `setTagManagerScopes/getTagCatalog/getTagResources` 并记录时序；分别让 callback 早于/晚于 `settingsChanged`。
- 证据：两个处理器都调用 `invalidateTagManager(true)` + `loadCurrentTagPage()`；加载函数由单一 `State.tagLoading` 短路。
- 根因：本地回调与全局设置同步同时拥有刷新职责，且请求锁不是按请求/页面隔离。
- 修复方向：指定唯一刷新拥有者；采用 request id 取消旧请求，不用一个布尔值吞掉新状态。
- 验收条件：每次范围切换恰好一次有效请求；快速连续切换以后一次为准；目录/详情两态都无永久 loading。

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

#### [ ] OPT-3：添加任意根目录都会使标签目录失效

- 状态：`确认存在`
- 来源：2026-09-12 标签管理日志。
- 影响：仅登记一个新根目录、尚未扫描出资源时，也会清空并重新请求标签页数据。
- 当前代码路径：`src/bookhub/ui/web_window.py:450-451`；`remove_root` 483 同样（2026-11-15 复核仍存在）。
- 复现条件：添加 Library/Comic/Text 根目录但关闭自动扫描，监听 `resourcesChanged.tagCatalogInvalidated`。
- 期望/实际：期望只有标签数据实际变化时失效；实际添加根后固定发送 true。
- 验证命令：临时 Repository 调用根目录添加路径，记录一次 push payload；再与完成扫描后的失效信号对比。
- 证据：`add_root` 路径无条件调用 `push_resources(..., tag_catalog_invalidated=True)`。
- 根因：根目录设置变化与资源标签数据变化共用同一宽泛失效策略。
- 修复方向：添加根只推设置；扫描确有资源/标签变更后再失效标签目录。
- 验收条件：关闭自动扫描时添加空根不触发标签请求；扫描完成后标签数据仍及时更新。

### 2026-11-15 性能审查新增（按阶段 A～E 分组）

场景定级依据：书库小于 5000 本、本地 SSD/HDD、显示器含 4K 100% 缩放。条目默认 `静态证据`，除非另注。

#### 阶段 A：数据正确性与稳定性

##### [ ] A-1：缺失清理用 `Path.exists()` 判定，IO/权限错误会被当作文件丢失而删库

- 状态：`部分存在`（静态证据；未在本机复现权限错误）
- 当前代码路径：`src/bookhub/library/scanner.py:243-258`。
- 影响：`exists()` 对 `PermissionError`、临时占用或盘符暂不可用都返回 False，记录及其标签、合集成员被硬删除。相反方向：根目录遍历任一 `OSError` 会使整根跳过清理（约 1179-1182、1441-1460）。
- 修复方向：用 `os.stat` 区分 `FileNotFoundError` 与其他 `OSError`，后者只记 warning 不删；子目录失败不否决整根清理。
- 验收条件：模拟 `PermissionError` 时记录保留并出 warning；真正删除的文件仍被清理。

##### [ ] A-2：路径未 `normcase`，大小写不同的同一文件可入库两行

- 状态：`部分存在`（推断，未复现）
- 当前代码路径：`repository.normalize_path`（`Path.resolve()`）；`books.path UNIQUE` 大小写敏感；`remove_root` 用 `substr` 前缀比较也大小写敏感，而 `_path_in_roots` 用了 `normcase`。
- 影响：根目录以不同大小写重复登记时出现重复书、删根删不干净。
- 修复方向：先补测试确认触发入口，再统一路径键（新增 `path_key` 列或比较时 `normcase`），需带迁移。
- 验收条件：`D:\Lib` 与 `d:\lib` 视为同一根；不产生重复行。

##### [ ] A-3：合集相关查询 `except Exception: return []` 吞错

- 状态：`确认存在`（静态）
- 当前代码路径：`src/bookhub/library/repository.py:3908-3909,4068-4069,4094-4095,4343-4344`。
- 影响：SQL 出错（锁超时、排序表达式错误）时 UI 显示为「合集为空」，用户可能误以为数据丢失并做出删除操作。
- 修复方向：只捕获「表不存在」类 `sqlite3.OperationalError`，其余写日志并上抛给 Bridge 统一 Toast。
- 验收条件：注入 SQL 错误时出现错误提示而非空列表。

##### [ ] A-4：任务生命周期缺口：关窗不等待、缓存迁移不互斥、更新检查线程泄漏

- 状态：`确认存在`（静态）
- 当前代码路径：`src/bookhub/ui/web_window.py` 无 `closeEvent`/`aboutToQuit`；`start_scan`/`start_thumbnail_task`（621-634、748-762）不检查 `_preview_cache_worker`；`update_check_worker.py:12` 覆盖 `finished` 信号且不 `deleteLater`。
- 影响：扫描中关窗时 QThread 仍在写 DELETE-journal 数据库（推断有损坏风险）；缓存迁移与扫描并发改写缩略图 URI；每次检查更新多一个常驻 QThread。
- 修复方向：统一 `is_task_busy()`；`closeEvent` 内协作取消 + `wait(timeout)`；worker 结束 `deleteLater()`。
- 验收条件：扫描中关窗进程可在数秒内退出且库 `integrity_check` 通过；三类任务互斥。

#### 阶段 B：4K 大屏体验（用户使用 4K 100%，优先级上调）

##### [ ] B-1：网格列数吃满宽度且无卡片最大宽度，4K 下封面被放大发糊

- 状态：`确认存在`（静态计算；未做 4K 真机截图）
- 当前代码路径：`src/bookhub/ui/web/js/app.js` `measureCoverGridMetrics` 约 1335-1348、1420 行改写为 `repeat(N, minmax(0, 1fr))`，使 CSS `.cover-grid minmax(118px,148px)` 失效；缩略图尺寸 `thumbnail_tasks.py` 420×620、`metadata.py`/`text_cover.py` 360×540。
- 影响：3840 宽 100% 缩放、默认 6 列时单卡约 520 CSS px，超过缩略图源分辨率；1080p 下约 200px 正常。
- 修复方向：默认「自动列数」，按目标卡宽 160-240px 计算列数并设最大卡宽；生成 2 倍缩略图（如 840×1240）或按 `devicePixelRatio` 选图，需配合一次缩略图重建。
- 验收条件：1920×1080 与 3840×2160 下卡宽均在目标区间；4K 下封面无明显放大模糊；滚动帧率不回退。

##### [ ] B-2：只有缩小方向的媒体查询，大屏固定尺寸偏小

- 状态：`确认存在`（静态）
- 当前代码路径：`base.css` 164-231（仅 `max-width` 1300/1120/1100/740/600）；侧栏 236px、详情栏 320px、卡片标题 13px、详情封面 `max-height: 285px`（`glass/components.css` 265-271）。
- 影响：4K 100% 下详情栏和正文字号显得又窄又小。
- 修复方向：关键尺寸改 `clamp()`，增加 `min-width: 2560px` / `3840px` 断点；Glass 与 Vaporwave 两份皮肤同步。
- 验收条件：1920/2560/3840 三档截图无横向溢出，正文字号随宽度合理放大。

##### [ ] B-3：Glass 主区 `.main-stage.glass` 仍做整块 `backdrop-filter: blur(24px)`

- 状态：`确认存在`（静态）
- 当前代码路径：`glass/components.css:2-7`（`.glass` 通用模糊）；15-24 仅为侧栏/顶栏/详情关闭模糊，`index.html:41` 的 `main-stage` 未覆盖。
- 影响：4K 下对约 3200×2000 的滚动区域实时模糊，GPU 负载高，且与已注释的 QWebEngine 闪烁问题同源。
- 修复方向：`.main-stage.glass` 同样 `backdrop-filter: none` 并改实色底。
- 验收条件：Glass 日/夜外观无明显变化；性能面板中滚动合成耗时下降。

##### [ ] B-4：虚拟窗口缓冲最少 3 屏且窗内封面 `loading="eager"`

- 状态：`确认存在`（静态；解码数量为估算）
- 当前代码路径：`app.js` 1314-1317、1351-1364、`buildCover` 1773-1784；设置项 4450（只能选 3-6）。
- 影响：4K 12 列时估算同时解码 300-400 张 WebP。
- 修复方向：默认缓冲 1-2 屏、允许设置为 1；窗外区域改 `lazy`。
- 验收条件：4K 首屏解码数量下降，快速滚动无空白卡。

##### [ ] B-5：设置项「卡片间距」「选中描边宽度/颜色」不驱动画面

- 状态：`确认存在`（静态）
- 当前代码路径：设置 UI `app.js` 4446、4546-4547；网格 `gap` 写死 18（约 1336）；选中描边为 CSS `outline: 2px`；`UI_LAYOUT.set_card_spacing` 无 CSS 变量消费者。
- 影响：用户改设置无效果，表现为功能失效。
- 修复方向：注入 CSS 变量并由网格度量读取；或移除这些控件。
- 验收条件：修改设置后网格间距与描边即时变化并持久化。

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

##### [ ] D-1：资源推送负载过重：网格载荷带小说预览全文、逐项 `is_file`

- 状态：`确认存在`（静态）
- 当前代码路径：`web_bridge.py` `_cover_url` 690-701（UI 线程逐项 `Path.is_file()`）；网格 item 带 `info`（预览最长 4000 字，仅详情使用）。
- 修复方向：网格 payload 去掉 `info`，详情走 `getDetail`；封面存在性交给 `app://` scheme 404。与 OPT-1 一起做。
- 验收条件：同一书库 `resourcesChanged` JSON 体积显著下降；详情预览不受影响。

##### [ ] D-2：搜索与建议节流不足

- 状态：`确认存在`（静态）
- 当前代码路径：`app.js` 约 5184-5192（搜索防抖 160ms；`updateSuggestions` 每键直调 Bridge）。
- 修复方向：搜索 300ms、建议 120ms 防抖；建议框支持方向键选择。
- 验收条件：连续输入时 Bridge 调用次数下降，最终结果正确。

##### [ ] D-3：Toast 无上限；列表虚拟行高与真实行高不一致

- 状态：`确认存在`（静态）
- 当前代码路径：`showToast` 约 2765-2777；`TABLE_ROW_HEIGHT = 64`（约 1367）vs `.table { border-spacing: 0 8px }`。
- 修复方向：Toast 最多 3 条并按 kind 着色、同文合并；行高以实测为准。
- 验收条件：扫描期间 Toast 不堆叠；长列表快速滚动无错位空缝。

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
| 高 DPI 卡片密度 | `无法验证` | 本轮离屏环境未建立多档 Windows 缩放率；旧日志仅为观察，不进入缺陷待办。 |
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
- 现状：没有证明错误缩放，只观察到高 DPI 下信息密度可能偏高。
- 需要决策：目标缩放率与卡片最小物理尺寸；确认后再建 100%/125%/150%/200% GUI 矩阵。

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

- 2026-11-15 全量 Python：`360 passed, 72 subtests passed`（含 DATA-1 回归）。
- 以下为 2026-09 批次记录：
- 全量 Python：`279 passed, 54 subtests passed`。
- 定向 Python：`87 passed, 17 subtests passed`（设置 slot、CBZ、Bridge/Web 资源）。
- Node 行为：Quick Add、随机推荐、快捷键、标签管理四组通过。
- GUI：Glass/Vaporwave；1440×860、600×749、390×844；临时 DB/缓存，未读取真实书库。
- 关键 GUI 证据：Vaporwave Sora/Space Mono 均为 true；双皮肤各视口 `scrollWidth == clientWidth`，控制台无错误。
- JS 语法与 `git diff --check`：通过；临时 GUI 脚本不进入仓库。

## 7. 建议实施顺序（2026-11-15 按用户场景重排）

1. 阶段 A：A-1、A-3、A-4、低-3（数据安全与任务契约优先；A-2 先补复现）。
2. 阶段 B：B-3、B-4（改动小、4K 立竿见影）→ B-1（自动列数 + 2 倍缩略图）→ B-2、B-5。
3. 阶段 D：低-5、OPT-1 + D-1（定向推送）、OPT-2、OPT-3、D-2、D-3。
4. 阶段 C：C-2、C-3（低风险跳过读盘）→ C-1 + BUG-7（批量写与 WAL，需基准）→ C-4。
5. 阶段 E：低-1、低-4、E-1 随相关阶段顺带清理；E-2 不单独立项。
6. 暂缓：PRODUCT-3。
