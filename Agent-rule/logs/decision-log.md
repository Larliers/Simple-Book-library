# Decision Log

## 最新决策
```json
{"decision_id":"decision-20261209-002","timestamp":"2026-12-09T11:00:00+08:00","owner":"ui-agent","title":"漫画集合规则用来源文件路径匹配已入库漫画","context":"漫画自动集合需要按目录收录最小单位漫画，例如路径包含 dfeg 时收进该目录下的叶子漫画","options":["新增操作符并重新扫描磁盘","只在漫画规则增加 source_path，沿用现有操作符匹配已入库 path"],"decision":"漫画 availableFields 增加 source_path。条件比较 comics.path，比较前统一斜杠。书籍和文本小说校验仍返回 invalid_field","rationale":["库里的漫画记录已经是叶子文件夹或 CBZ，父目录不会单独入库","包括继续是子串，与标题和来源原名一致","不扫磁盘，保存和扫描后的既有重算路径就能收进新成员"],"impact":["下拉在标签之后显示来源文件路径","旧规则不含该字段，行为不变"],"rollback":"回退代码与文案；已写入的 source_path 条件需在恢复后的版本中改回合法字段"}
```

```json
{"decision_id":"decision-20261209-001","timestamp":"2026-12-09T10:45:00+08:00","owner":"ui-agent","title":"蒸汽波搜索建议用实色底，不恢复实时模糊","context":"蒸汽波 layout 把顶栏和主区都压成 z-index 1，后绘制的页头盖住搜索建议；建议面板又只有 72% 的 --glass，且蒸汽波 .glass 没有模糊","options":["只抬高顶栏","抬高顶栏并给建议层加 backdrop-filter","抬高顶栏，建议面板改用随昼夜变化的 --bg-1 实色"],"decision":"顶栏恢复 z-index 6。建议面板背景改为 var(--bg-1)。不给顶栏或建议层加 backdrop-filter","rationale":["子元素的 z-index 出不了顶栏的层叠上下文，必须先让顶栏高于主区","实色底能挡住 38px 页标题，日间 #30224D、夜间 #21133E","封面网格上的实时模糊曾造成整块闪烁，浮动菜单在蒸汽波里已经用实色而不是模糊"],"impact":["只改蒸汽波 layout.css 与 components.css","玻璃主题的模糊建议层保持原样"],"rollback":"回退这两处 CSS"}
```

```json
{"decision_id":"decision-20261120-001","timestamp":"2026-11-20T21:30:00+08:00","owner":"ui-agent","title":"侧栏大标题的自定义名称单独持久化","context":"用户要点击「书架」后改名，并在之后一直显示自定义文本","options":["只改当前会话","写入 app_settings，空白恢复默认文案，超过 32 字拒绝"],"decision":"使用 sidebar_title。空字符串显示 sidebar.title。setSidebarTitle 去掉首尾空白和换行，超长不写库。窗口标题保持不变","rationale":["名称属于这本书库的偏好，应跟其他界面设置一起留下","空白是明确的恢复默认方式，避免改完无法回到「书架」","侧栏宽度有限，32 字足够且仍会换行"],"impact":["不建表","旧版本忽略未知设置键"],"rollback":"回退代码与文案；已写入的 sidebar_title 可留在库中"}
```

```json
{"decision_id":"decision-20261119-001","timestamp":"2026-11-19T20:20:00+08:00","owner":"ui-agent","title":"侧栏收录数跟随三个主页的可见条数","context":"侧栏需要展示图书、纯文本小说和漫画的收录数量。书库视图模型会装入缺失行，但主页载荷用 include_missing=False 把它们滤掉","options":["统计全部数据库行，含已标记缺失","只统计三个主页未搜索时仍可见的未缺失记录"],"decision":"catalogCounts 三项都要求 is_missing = 0。图书为非 text_novel，小说为 text_novel，漫画来自 comics 表。合集不计数。搜索筛选不得改写侧栏","rationale":["侧栏数字应与打开图书馆、文本小说、漫画时看到的条数一致","缺失行已经不在主页列表里，再计入会让两处数字对不上"],"impact":["getBootstrap 与每次 push_resources 都带 catalogCounts","无数据库结构变更"],"rollback":"回退本次代码与文案"}
```

```json
{"decision_id":"decision-20261020-001","timestamp":"2026-10-20T14:29:36+08:00","owner":"ui-agent","title":"仅漫画合集规则将预览改为可选","context":"用户要求取消漫画合集必须先预览才能保存，已确认其余资源类型保持原流程","decision":"漫画 UI 依配置有效性开放保存；Bridge 按数据库 kind 跳过漫画预览 token，继续使用 Repository 原子保存与成员重算。书籍/小说及作者预设保留当前 token 约束","impact":["右键弹窗和 Settings 复用同一修改","不改数据库 schema、手动成员或排除生命周期","漫画预览为空及变更后文案均为建议语气"],"rollback":"回退本次代码与文案；已保存配置和成员变化需另外在应用中恢复"}
```

```json
{"decision_id":"decision-20260926-001","timestamp":"2026-09-26T11:07:27+08:00","owner":"parser-agent + indexer-agent + ui-agent","title":"集合规则 v2 读取已存字段并保留文本小说手动标签意图","context":"按来源原名归档不足以识别已提取的作者、标签和系列；原扫描会覆盖文本小说手动标签，旧标签没有来源记录","options":["沿用来源原名并要求改文件名","直接拼接所有字段为一个匹配字符串","每条件选择字段，按 kind 校验，并为小说分存导入与手动标签"],"decision":"规则 v2 条件增加 field；v1 按 source_name 兼容。空字段不命中，标签逐项匹配；小说 series 独立持久化，旧标签迁为手动保留基线。手动/批量标签改动在同事务内定向重算规则成员","rationale":["保留既有规则行为及来源原名边界","逐项标签避免跨标签拼接造成误命中","保留不可区分来源的旧标签，优先不丢用户数据","事务保证标签及归档成员不会出现部分写入"],"impact":["旧小说系列下次文本扫描补齐","Text Novel 主列表第四列为系列、详情保留路径","设置页与右键弹窗复用字段选择器，切换字段需重新预览","v2.5.0 稳定版说明不变，新增能力只标记当前 main"],"followups":[]}
```

回滚方案：关闭应用并备份当前数据库；若要切回旧版代码，须同时恢复升级前数据库备份。仅回退代码不会撤销新增列、旧标签来源迁移或已保存的 v2 条件；没有升级前备份时，不让旧版程序写入现库，应先导出并核对数据。

```json
{"decision_id":"decision-20260923-002","timestamp":"2026-09-23T19:48:03+08:00","owner":"ui-agent + maintenance-agent","title":"皮肤切换采用预加载后的 stylesheet 原子交换","context":"现有 setUiSkin 只持久化并提示重启；历史 WebView reload 会重建 DOM，导致页面、滚动与交互状态丢失","options":["继续要求重启","切换后 reload WebView","常驻 base.css，预加载目标皮肤并原子切换 stylesheet media"],"decision":"采用 stylesheet media 原子交换；目标皮肤首次全部加载成功后才提交视觉状态与持久化，失败保留旧皮肤","rationale":["不重建 DOM，可保持路由、滚动、搜索、选择、详情与弹窗","两套皮肤留在内存后可即时双向切换","成功后持久化可避免配置值与可见皮肤不一致","保持 settings.uiSkin 与 setUiSkin(skin) 兼容且不新增后端 API"],"impact":["base.css 不参与皮肤启停","设置页分段按钮仅原位更新 active 与 aria-pressed","Qt 页面背景随当前昼夜模式同步","不新增动画、快捷入口、依赖或启动方式"],"followups":[]}
```

```json
{"decision_id":"decision-20260922-001","timestamp":"2026-09-22T21:53:44+08:00","owner":"ui-agent + maintenance-agent","title":"集合规则先交付独立单文件原型，正式实现继续搁置","context":"集合规则涉及合集右键、设置统一管理、规则编辑、预览和自动成员处置，用户要求先检查交互再决定是否进入运行时实现","options":["直接修改正式 Web UI 和数据库","在 Dev_Document 内追加静态稿","在项目根目录提供可双击、可交互、无依赖的单文件原型"],"decision":"选择根目录独立 HTML 原型；使用虚构三类合集和内存状态模拟完整交互，不连接 Bridge、数据库或真实书库","rationale":["用户可不经命令行直接检查关键路径","隔离原型避免在交互未批准前引入 schema 和运行时返工","双皮肤与三档宽度能提前暴露响应式问题"],"impact":["新增 collection-rules-prototype.html 与必要日志/结构说明","正式 UI、Repository、Bridge、扫描、contracts、README 不变","原型状态刷新即重置，不能视为产品能力"],"followups":["用户审核原型后，再单独确认正式实现范围和计划"]}
```

```json
{
  "decision_id": "decision-20260923-001",
  "timestamp": "2026-09-23T12:00:00+08:00",
  "owner": "parser-agent + indexer-agent + ui-agent",
  "title": "集合规则使用独立匹配器、双来源成员和持久排除",
  "context": "三类资源的来源命名规范不同，需要自动进入所有命中合集，同时不能破坏既有手动成员或让手动移除在下一次扫描立即失效",
  "options": [
    "复用 Text Rules 元数据提取引擎",
    "仅保存规则，不记录成员来源",
    "独立匹配器 + manual/rule 双来源 + 同类型排除表"
  ],
  "decision": "采用独立 collection_rules 模块；成员关系记录 manual_source/rule_source，排除在持续命中期间生效",
  "rationale": [
    "集合规则只做布尔匹配，与 Text Rules 的字段提取职责不同",
    "双来源允许规则失配时只撤销自动来源并保留手动成员",
    "排除表表达用户明确意图，失配时自动清除以允许未来重新命中",
    "预览 token 保证保存的正是用户刚检查过的配置"
  ],
  "impact": [
    "旧库自动迁移，既有成员全部视为手动，规则默认关闭",
    "保存配置、成员变化和排除变化在同一 SQLite 事务",
    "扫描后按 scope 重算，失败不回滚资源扫描",
    "UI 只定向回写合集页，不重绘资源主页"
  ],
  "followups": [
    "在后续 Release 前继续观察大型书库全规则重算耗时"
  ]
}
```

## 2026-09-26 - 文本小说作者归档预设归属与回退

```json
{
  "decision_id": "decision-20260926-002",
  "timestamp": "2026-09-26T21:30:00+08:00",
  "owner": "indexer-agent + ui-agent",
  "title": "文本小说作者归档预设归属与回退",
  "context": "单集合规则无法批量覆盖跨路径的全部作者，且必须保留手动成员、排除和旧空集合",
  "options": ["让用户逐作者新建规则", "以全局预设批量分组并标记归属", "在扫描时直接覆盖所有同名集合"],
  "decision": "text_novel_author 作为默认关闭的全局预设；集合用 archive_preset/archive_key 标识归属；启用和扫描重算均使用同一 SQLite 事务",
  "rationale": [
    "trim + casefold 分组可跨路径复用普通同名集合，独立归属标记可锁定受管操作",
    "预览令牌加数据库快照避免用户确认时应用已变更的归档计划",
    "保留空集合、手动成员和排除记录，关闭后允许解除预设归属"
  ],
  "impact": [
    "Repository/Bridge/SPA 增加预设流程并优化集合卡片批量读取",
    "升级前备份数据库；回退旧版时恢复匹配的升级前备份"
  ],
  "followups": []
}
```

```json
{"decision_id":"decision-20260920-002","timestamp":"2026-09-20T15:20:05+08:00","owner":"maintenance-agent + ui-agent","title":"README 采用稳定版/main 双口径与匿名真实运行截图","context":"稳定版下载能力、main 源码进展和公开截图隐私需要同时准确表达","options":["仅改 README","新增 documentation agent/contract","在 shared-rules 增加最小文档规则"],"decision":"选择最小规则补丁；README 分开稳定版与 main，主图使用真实 Qt WebEngine 和隔离匿名数据","rationale":["避免向下载用户承诺未发布能力","保留 main 进展透明度","真实匿名截图兼顾可信度、隐私和版权边界"],"impact":["规则版本升至 v0.1.1","双语 README 保持事实与版本标记同步","业务接口和 registry 不变"],"followups":["下一次 Release 后同步版本口径和截图"]}
```

```json
{
  "decision_id": "decision-20260921-001",
  "timestamp": "2026-09-21T12:53:18+08:00",
  "owner": "indexer-agent + thumbnail-agent + ui-agent",
  "title": "图片目录作为普通 book 资源并以 .imgfolder 贯通现有能力",
  "context": "部分书籍以逐页图片目录存在，但应参与总书库搜索、排序、Tag、推荐和书籍合集，而不是进入漫画页",
  "options": ["新增第四类资源页面", "复用 Comic 资源类型", "以 .imgfolder 内部扩展作为普通 book 入库"],
  "decision": "选择普通 book + .imgfolder；扫描复用总书库根与深度，封面复用漫画图片集合和自然序首图，UI 只增加 IMG 格式映射",
  "rationale": ["不增加入口和设置，符合现有总书库工作流", "资源继续复用 Library 搜索、排序、Tag、推荐和合集", "持久化 cover_image_path 可让缩略图重建和外部打开不依赖 UI 临时扫描", "失格删除与根不可访问保护避免悬空关联或误删"],
  "impact": ["books 增加可空 cover_image_path 并自动迁移", "ScanResult 增加四个图片书指标", "Bridge payload 增加 coverImage", "v2.4.0 稳定版不包含该能力，README 仅列入 current main"],
  "followups": []
}
```

## 决策记录规则
- 每个关键架构决策必须在日志文件中突出注释，该记录存放到logs文件夹下的history文件夹中，文件名以年-月-日进行命名，若有同名文件，直接追加进去，**保存为md文档**，本文件下方的内容仅为模板和实际参考
- 决策记录必须包含原因、备选方案与影响评估。
- 决策一经生效，相关规则文件必须同步更新。

## 决策模板
```json
{
  "decision_id": "decision-YYYYMMDD-XXX",
  "timestamp": "ISO-8601",
  "owner": "master-agent|maintenance-agent",
  "title": "string",
  "context": "string",
  "options": ["string"],
  "decision": "string",
  "rationale": ["string"],
  "impact": ["string"],
  "followups": ["string"]
}
```

```json
{
  "decision_id": "decision-20260920-001",
  "timestamp": "2026-09-20T09:30:00+08:00",
  "owner": "library-agent + ui-agent",
  "title": "批量 Quick Add 使用单事务命令与定向缓存响应",
  "context": "多资源同时添加到多个 typed collection 和多个 Tag 时，逐项调用旧接口会产生部分成功、重复刷新和来源页丢失风险",
  "options": [
    "前端循环调用既有单项合集与 Tag 接口",
    "Bridge 聚合但 Repository 仍逐项提交",
    "Repository 单事务接收完整意图，Bridge 只做严格适配并返回定向缓存"
  ],
  "decision": "选择 Repository 单事务命令；全部资源、kind、合集 ID、名称和 Tag 校验完成后才写入，任一 SQLite 错误整体回滚；成功只返回受影响缓存，不广播 resourcesChanged",
  "rationale": [
    "事务边界与用户一次提交的意图一致，失败不会留下半批数据",
    "真实 sourcePage 与 typed collection 显式进入 payload，避免混合标签页跨类误写",
    "定向缓存保持当前页面和滚动位置，避免批量写入触发全量重绘",
    "旧 applyCollectionQuickAdd 和单项 Tag interface 保持兼容"
  ],
  "impact": [
    "新增 apply_batch_quick_add 与 applyBatchQuickAdd，不新增数据库表或依赖",
    "合集名称在同 kind 内按 trim+casefold 复用；Tag 按精确大小写、输入顺序去重",
    "错误稳定为 invalid_payload、resource_not_found、resource_kind_mismatch、invalid_collection、storage_error",
    "前端失败保留弹窗和选择，成功清选但不重绘当前结果视图"
  ],
  "followups": []
}
```

```json
{
  "decision_id": "decision-20260920-002",
  "timestamp": "2026-09-20T15:20:05+08:00",
  "owner": "maintenance-agent + ui-agent",
  "title": "README 采用稳定版/main 双口径与匿名真实运行截图",
  "context": "现有 README 首屏缺少当前 UI 证据，版本标题仍停留在 v2.1.0；main 已有 v2.4.0 之后的功能，若与 Release 混写会误导下载用户。现有规则也没有约束双语同步、版本标记和公开截图隐私。",
  "options": [
    "A: 仅改写 README，不增加长期维护规则",
    "B: 新增独立 documentation agent 与 contract",
    "C: 在 shared-rules 中增加最小对外文档规则，保持业务 agent/contract/registry 不变"
  ],
  "decision": "选择 C；README 明确分开稳定版 v2.4.0 与 current main，主截图使用真实 Qt WebEngine 和隔离匿名数据",
  "rationale": [
    "用户下载入口需要只承诺已发布能力，main 新功能仍可透明展示",
    "真实运行截图比静态设计稿更能证明当前界面，同时隔离数据库和生成封面避免泄露私人书库或版权内容",
    "文档维护是跨模块约束，不需要创造第二套 agent/contract 或修改运行时 registry"
  ],
  "impact": [
    "规则版本由 v0.1.0 升至 v0.1.1；两份 README 必须同步事实并保留发布工作流版本标记",
    "新增 docs/assets/screenshots 公开资产路径，src_construction 同步当前结构",
    "无运行时、数据库、CLI、模块合同或依赖变化；远端 GitHub Description/Topics 不在本次写入范围"
  ],
  "followups": [
    "下一次 Release 前将已验证的 main 能力移入稳定版描述并重新采集版本截图",
    "仓库管理员可手动更新 GitHub Description 与 Topics"
  ]
}
```

## 2026-09-19 - CBZ 读取缓存匿名 marker 与两层淘汰

完整决策记录见 `logs/history/2026-09-19.md`。

```json
{"decision_id":"decision-20260919-001","timestamp":"2026-09-19T18:30:00+08:00","owner":"maintenance-agent","title":"CBZ 读取缓存使用匿名 v2 marker 和同源即时加 30 天 TTL","context":"路径加 mtime token 会在同一 CBZ 修改后遗留完整解压目录，旧 marker 无法识别同源，也没有全局生命周期","options":["只删除同源旧 token","只按全局 TTL 清理","匿名来源哈希识别同源并叠加 30 天 TTL"],"decision":"保留既有 token；marker 写入版本、规范化源路径哈希和 mtime_ns，成功访问刷新 marker mtime；当前缓存成功后立即删除同源旧 token，其他直接子目录超过 30 天再删除","rationale":["保留 token 避免扩大调用方改动","来源哈希支持同源识别且不把私人绝对路径落盘","先确认当前缓存成功再清理，避免提取失败放大影响","直接子目录和逐项容错限制删除边界"],"impact":["兼容旧纯 mtime marker，命中后自动升级","无数据库 schema 或 Bridge API 变化","清理失败不阻断漫画打开"],"followups":["若缓存规模仍不可控，再以运行数据评估容量上限；本轮不引入 LRU 数据库"]}
```

## 2026-09-19 - 总书库与书籍合集持久化排序

完整决策记录见 `logs/history/2026-09-19.md`。

```json
{"decision_id":"decision-20260919-002","timestamp":"2026-09-19T15:57:44+08:00","owner":"library-agent + ui-agent","title":"总书库与书籍合集复用字段排序契约并保持独立默认值","context":"总书库与书籍合集需要获得与 Text Novel 一致的字段排序体验，同时保留各自既有默认顺序和独立持久化状态","options":["两类页面共用一个设置键与同一默认值","独立设置键并共享字段排序实现，合集额外支持加入时间","仅在前端临时排序，不持久化"],"decision":"独立设置键；共享字段排序实现；合集额外支持加入时间","rationale":["总书库默认标题 A-Z，合集默认最新加入，不能共用单一状态","Repository 统一空值、大小写和标题/路径稳定兜底，避免页面间语义漂移","下拉、表头按钮、箭头与 aria-sort 共用后端 sort 状态，重启后可恢复"],"impact":["settings 新增 library_sort_order_main 与 library_sort_order_fav","library payload 与书籍合集详情 payload 新增 sort","setPageSort 支持 library 与 collections，不改变合集总览、Text Novel、Comic 和搜索范围","600px 以下沿用单列响应式 seam 以容纳返回按钮、排序控件和五列表格","兼容性：无 schema 迁移，旧库补默认设置，旧版本忽略新增键","回滚：回退本功能代码即可，遗留设置键可安全保留且无需清库"],"followups":[]}
```

## 2026-09-15 - Quick Add 定向回写

完整决策记录见 `logs/history/2026-09-15.md`。

```json
{"decision_id":"decision-20260915-001","timestamp":"2026-09-15T11:17:18+08:00","owner":"ui-agent","title":"Quick Add 合集写入定向回写且 Unicode casefold 由 Bridge 下发","context":"加入合集会触发 resourcesChanged 重建 contentArea，滚动丢失；搜索框需要快捷创建且前后端同名判断必须一致","options":["前端忽略 resourcesChanged 仍走旧逐条 setCollectionMembership","成功后全页重绘但恢复 scrollTop","单事务批量写入、停广播、只补合集页缓存与当前详情"],"decision":"新增 applyCollectionQuickAdd；Repository 单事务完成校验/复用/创建/增删；精确同名用 Bridge Unicode casefold；仅当前合集移除可见资源时保存滚动后重绘","rationale":["全量广播是刷新感的根因，恢复 scrollTop 仍会闪白/重建 DOM","一次提交避免部分写入","toLocaleLowerCase 无法覆盖 Straße/STRASSE"],"impact":["普通 Library/Text Novel/Comic 与来源感知页加入合集不重绘","无数据库或资源 payload 迁移","兼容性：旧 setCollectionMembership 仍可用但不广播；回滚即回退本功能提交"],"followups":["Quick Add 标签路径仍广播，本轮不改"]}
```

## 2026-09-13 - Text Novel 表头与下拉共享排序 seam

完整决策记录见 `logs/history/2026-09-13.md`。

```json
{"decision_id":"decision-20260913-001","timestamp":"2026-09-13T13:30:05+08:00","owner":"ui-agent","title":"Text Novel 表头与下拉复用后端排序 seam","context":"List 四列需要资源管理器式点击排序，同时保持 Grid、主页与合集的现有持久化语义","options":["仅前端临时排序","为表头新增独立状态","扩展现有 setPageSort 与排序枚举"],"decision":"扩展现有 setPageSort 为十档；表头和下拉共享 payload sort，主页与合集继续分键持久化","rationale":["避免前后端顺序漂移","Grid/List 切换继续复用同一排序","不增加 Bridge 方法或数据库迁移"],"impact":["Text Novel 主页与合集 List 支持四列表头升降序","Library 与漫画行为不变","兼容性：旧四档设置继续有效，非法值仍回退 file_mtime_desc；无数据库或资源 payload 迁移","回滚方案：回退本功能提交即可；旧版本读到新增枚举时会回退 file_mtime_desc，无需数据库回滚"],"followups":[]}
```

## 2026-09-12 - 字段标签截断与标签前进后退

完整决策记录见 `logs/history/2026-09-12.md`。

```json
{"decision_id":"decision-20260912-003","timestamp":"2026-09-12T10:45:00+08:00","owner":"ui-agent","title":"字段标签从目录截掉并复用合集前进后退","context":"早期扫描把 author/language 写入 tags_json；标签详情没有前进后退快捷识别","options":["只改 CSS 省略号","目录过滤并停写","复用合集动作","新增标签专用动作"],"decision":"目录和快捷添加截掉字段前缀；扫描不再写入；exit_collection/reopen_recent_collection 在标签页同样生效","rationale":["这些不是用户标签","已有后退/前进绑定无需重绑"],"impact":["存量字段标签立刻从目录消失","书本详情仍可能显示旧值直到重扫"],"followups":["不批量改写库内 tags_json"]}
```

## 2026-09-12 - open_tag 只从目录点击发出

完整决策记录见 `logs/history/2026-09-12.md`。

```json
{"decision_id":"decision-20260912-002","timestamp":"2026-09-12T10:30:00+08:00","owner":"ui-agent","title":"open_tag 只从目录点击经 Bridge 发出","context":"合同已登记 open_tag 但无发出点；getTagResources 同时服务刷新","options":["getTagResources 一律发","前端自记事件","Bridge.openTag 仅用户点目录时发"],"decision":"新增 openTag Slot，形状对齐 open_external；resource_id 为精确标签名；空标签不发，空详情仍发；刷新/改范围/改排序/失效重载不发","rationale":["与 09-11 open_external 同一可追踪入口","避免刷新误记为打开"],"impact":["interactionEvent 增加 open_tag","目录 click 先 openTag 再 loadTagResources"],"followups":["loading 硬锁与改范围双请求本轮不修"]}
```

## 2026-09-12 - 标签身份、分组与失效边界

完整决策记录见 `logs/history/2026-09-12.md`。

```json
{"decision_id":"decision-20260912-001","timestamp":"2026-09-12T10:08:29+08:00","owner":"ui-agent","title":"标签保持精确身份并通过统一来源 seam 聚合","context":"标签目录需要同时覆盖图书、文本小说和漫画，又不能破坏既有资源动作语义","options":["独立标签索引表","Repository 统一汇总现有 tags_json","前端直接拼接三类 payload"],"decision":"Repository 统一聚合，详情携带真实 sourcePage，并用独立失效信号和 request id 防旧响应","rationale":["避免第二份索引漂移","兼容既有标签身份和资源动作"],"impact":["comics 增加 tags_json","新增 tagManagerScopes 与标签 Bridge 接口","锁定 pypinyin==0.55.0"],"followups":[]}
```

## 2026-09-11 - 扫描字段刷新与 loop_inline

```json
{
  "decision_id": "decision-20260911-009",
  "timestamp": "2026-09-11T19:20:00+08:00",
  "owner": "parser-agent",
  "title": "文本扫描每次重抽规则字段，指纹只省封面",
  "context": "改规则后重扫作者不更新；Title: 被默认 take_after_text(T) 吃成 itle:；loop_lines 一行只能 search 一次",
  "options": [
    "指纹未变整本跳过",
    "指纹未变仍跑规则并窄更新元数据",
    "每次整本 upsert"
  ],
  "decision": "每次扫描都用当前 rules 重抽；文件+封面未变只写 title/author/tags/info_text；新增 loop_inline；默认标题链剥 Title:/标题：",
  "rationale": [
    "用户明确要求每次扫文本都必须按当前规则写回",
    "upsert_book UPDATE 会把 status 打成 UNREAD 并改封面列",
    "#tag1#tag2 需要 finditer 而不是改 split_tags"
  ],
  "impact": [
    "无自定义 title 时标题改为首行",
    "规则结果覆盖库内同名字段",
    "阅读状态在文件未变时保留"
  ],
  "followups": [
    "不改漫画合集排序",
    "不按 # 拆标签"
  ]
}
```

## 2026-09-11 - 本批功能走 minor 发布为 v2.4.0

```json
{
  "decision_id": "decision-20260911-010",
  "timestamp": "2026-09-11T19:15:00+08:00",
  "owner": "maintenance-agent",
  "title": "本批功能走 minor 发布为 v2.4.0",
  "context": "用户要求 commit、push 并远程打包发布；latest tag 为 v2.3.0",
  "options": ["patch", "minor", "major"],
  "decision": "workflow_dispatch bump=minor，预期 v2.4.0",
  "rationale": [
    "含小说排序、loop_inline、扫描每次重抽规则等用户可见能力",
    "与 v2.2.0/v2.3.0 功能批次同级"
  ],
  "impact": [
    "工作流会再提交 chore: release 并打 tag",
    "Nuitka 远程构建可能超过一小时"
  ],
  "followups": ["发布完成后核对 zip 与 Release 页"]
}
```

## 初始决策
```json
{
  "decision_id": "decision-20260411-001",
  "timestamp": "2026-04-11T13:05:00Z",
  "owner": "master-agent",
  "title": "项目定位为资源管理器而非阅读器",
  "context": "项目聚焦本地资源治理，需要优先保障扫描、索引、解析与展示链路",
  "options": [
    "A: 内置阅读器 + 管理能力",
    "B: 仅资源管理，阅读交给第三方软件"
  ],
  "decision": "选择 B",
  "rationale": [
    "降低系统复杂度",
    "将性能预算集中在扫描与展示",
    "减少阅读引擎兼容性维护成本"
  ],
  "impact": [
    "UI 需提供稳定的外部打开交互",
    "核心模块不引入阅读渲染依赖"
  ],
  "followups": [
    "在 UI 合同中固化 external_open_action",
    "在 shared-rules 中声明非目标边界"
  ]
}
```

## 2026-09-11 - 小说排序合集详情真正生效

```json
{
  "decision_id": "decision-20260911-008",
  "timestamp": "2026-09-11T18:40:00+08:00",
  "owner": "ui-agent",
  "title": "小说排序镜像漫画四档且合集详情真正生效",
  "context": "用户要求文本小说区域增加排序，细则参考漫画；漫画合集下拉目前只记设置不改成员顺序",
  "options": [
    "仅主页",
    "主页+合集下拉但合集仍按加入时间",
    "主页+合集详情都真正按所选排序"
  ],
  "decision": "主页与小说合集详情都真正排序；默认 file_mtime_desc；图书馆不动",
  "rationale": [
    "用户明确要合集详情真正生效",
    "日期字段用 INTEGER file_mtime 对齐漫画 folder_mtime，不在 SQL 里拆指纹字符串"
  ],
  "impact": [
    "现有小说库默认顺序变为文件日期新到旧",
    "新增 text_novel_sort_order_main/fav"
  ],
  "followups": [
    "不修漫画合集排序缺口"
  ]
}
```

## 2026-09-11 - 文本小说能力按 minor 发版

```json
{
  "decision_id": "decision-20260911-007",
  "timestamp": "2026-09-11T17:45:00+08:00",
  "owner": "master-agent",
  "title": "文本小说 Grid/封面/缩略图维护按 minor 发版",
  "context": "GitHub 已发布 v2.2.0（快捷键）；Codex 会话后半段的 Grid、同名封面与缩略图维护尚未进入 Release",
  "options": [
    "patch → v2.2.1",
    "minor → v2.3.0",
    "不对 Codex 提交 push 就对 origin/main 再 bump"
  ],
  "decision": "先 rebase/push Codex 两个提交，再 workflow_dispatch bump=minor，预期 v2.3.0",
  "rationale": [
    "Grid 与同名封面是用户可见新能力，口径与当天快捷键 minor 一致",
    "不先 push 会发不含功能的空 bump"
  ],
  "impact": [
    "下一正式版为 v2.3.0",
    "不手改 APP_VERSION，由 Release workflow 从 latest GitHub Release 递增"
  ],
  "followups": [
    "Actions 成功后确认 tag、zip 与检查更新对齐"
  ]
}
```

## 2026-09-11 - 文本小说缩略图维护语义

```json
{
  "decision_id": "decision-20260911-006",
  "timestamp": "2026-09-11T17:29:42+08:00",
  "owner": "thumbnail-agent",
  "title": "文本小说缩略图维护区分清空与重建语义",
  "context": "Text Novel 同时存在 manual 与 sidecar 封面，设置任务必须避免误删外部文件或覆盖用户选择",
  "options": [
    "直接复用 Library 仅清 thumbnail_path 的语义",
    "清空后立即自动重建",
    "按封面来源分别定义 cleanup 与 regenerate"
  ],
  "decision": "cleanup 只删除 preview_root 内缓存并清除封面状态；regenerate 保留有效 manual，否则按当前同名 sidecar 恢复",
  "rationale": [
    "缓存任务不能删除 preview_root 外文件",
    "手动封面优先必须覆盖独立重建路径",
    "无 sidecar 时明确回退标题占位"
  ],
  "impact": [
    "ThumbnailTaskWorker 新增 text_novel scope",
    "Settings 新增两个 Text Novel 维护按钮",
    "扫描与重建共享同一套 sidecar 选择和压缩规则"
  ],
  "followups": []
}
```

## 2026-09-11 - 文本同名封面来源与指纹

```json
{
  "decision_id": "decision-20260911-005",
  "timestamp": "2026-09-11T16:55:06+08:00",
  "owner": "ui-agent",
  "title": "文本同名封面采用来源优先与独立指纹",
  "context": "TXT 内容未变时，同名封面仍可能新增、修改或删除；用户手动封面不能被扫描覆盖",
  "options": [
    "封面仅随 TXT 指纹变化刷新",
    "每次扫描无条件重建封面",
    "记录 cover_source 与 cover_fingerprint，封面独立参与增量判断"
  ],
  "decision": "选择独立来源与指纹；manual 优先，sidecar 按 webp、png、jpg、jpeg 匹配",
  "rationale": [
    "封面与 TXT 内容的生命周期独立",
    "独立指纹避免未变封面反复解码",
    "旧 Text Novel 非空封面迁移 manual 可避免覆盖既有用户选择"
  ],
  "impact": [
    "books 增加两个可空字段且无需新表",
    "自动封面删除后清理缓存并回退标题占位",
    "损坏封面不阻断小说入库，只记录警告"
  ],
  "followups": []
}
```

## 2026-09-11 - 侧键录入三条通道

```json
{
  "decision_id": "decision-20260911-004",
  "timestamp": "2026-09-11T13:10:00+08:00",
  "owner": "ui-agent",
  "title": "侧键走页面、Qt 子控件与 Windows 原生三条通道",
  "context": "设置页绑定框无法识别鼠标侧键",
  "options": [
    "只拦 ShortcutWebView.mousePressEvent",
    "只听 JS button 3/4",
    "页面事件 + 子控件过滤 + Windows XBUTTON/APPCOMMAND"
  ],
  "decision": "选择第三条；token 统一为 MouseBack/MouseForward，并去重",
  "rationale": [
    "Chromium 子控件会吃掉父级 mousePressEvent",
    "系统常把侧键变成 BrowserBack 或 WM_APPCOMMAND",
    "auxclick 单独出现时也必须能录入"
  ],
  "impact": [
    "应用聚焦时侧键被吞，未绑定也不走网页历史",
    "窗口失焦时不拦截原生消息"
  ],
  "followups": ["真机仍失败再加低级鼠标钩子"]
}
```

## 2026-09-11 - 合集前进/后退分键

```json
{
  "decision_id": "decision-20260911-003",
  "timestamp": "2026-09-11T12:55:00+08:00",
  "owner": "ui-agent",
  "title": "合集导航改为前进/后退两个动作且按页记忆",
  "context": "用户要求退出与进入拆成两个快捷键，并在书籍合集中独立于其他合集页记忆",
  "options": ["保持全局 toggle", "两个动作共用全局最近项", "两个动作且三类合集页独立记忆"],
  "decision": "选择按页独立记忆；退出仅在详情生效，进入仅在对应合集列表生效",
  "rationale": ["浏览器前进/后退不会跨站点串历史", "页面返回按钮不应兼做重入"],
  "impact": ["绑定表增加 exit_collection 与 reopen_recent_collection", "忽略遗留 toggle_recent_collection"],
  "followups": []
}
```

## 2026-09-11 - 快捷键动作注册表与打开事件收口

```json
{
  "decision_id": "decision-20260911-001",
  "timestamp": "2026-09-11T11:04:30+08:00",
  "owner": "ui-agent",
  "title": "快捷键采用统一动作注册表与应用内输入通道",
  "context": "按钮、右键菜单和合集导航原先各自直调函数，无法安全复用动作，也没有退出后可重新进入的会话目标",
  "options": ["为每个组件单独增加 keydown", "注册系统级全局热键", "应用内动作注册表 + KeyboardEvent.code + 原生鼠标侧键信号"],
  "decision": "选择应用内统一动作注册表；绑定持久化，最近系列仅会话保存",
  "rationale": ["同一可用性判断和危险确认可供右键与快捷键共用", "KeyboardEvent.code 不受键盘布局字符变化影响", "原生视图可阻止 Chromium 把侧键当历史导航", "不引入系统级权限和依赖"],
  "impact": ["新增 shortcut_bindings 设置和七个固定动作", "Bridge 增加 setShortcutBinding 与 nativeShortcutInput", "设置页增加快捷键导航和录入/清除界面", "合集详情可一键退出并重入最近系列"],
  "followups": ["已关闭：openResource 发出 open_external interactionEvent，见 decision-20260911-002"]
}
```

```json
{
  "decision_id": "decision-20260911-002",
  "timestamp": "2026-09-11T12:45:00+08:00",
  "owner": "ui-agent",
  "title": "外部打开事件在 Bridge.openResource 源头发出",
  "context": "标准审查指出 open_resource 经 executeAction 进入 _open_external 后没有可追踪事件",
  "options": ["只给快捷键记事件", "在 openResource 源头发 interactionEvent", "落盘日志或新表"],
  "decision": "目标文件存在时发出合同形状的 open_external 信号；资源或文件缺失不发；不扩展 open_folder 事件名",
  "rationale": ["覆盖右键、双击和快捷键同一打开入口", "桌面端无需新消费者，测试连接信号即可断言", "避免把历史 telemetry 做成独立子系统"],
  "impact": ["interactionEvent 信号", "Shortcut 合同与模块输出补 interaction_events"],
  "followups": []
}
```

## 2026-09-09 - 随机推荐采用列级来源与显式缓存失效

```json
{
  "decision_id": "decision-20260909-001",
  "timestamp": "2026-09-09T13:10:10+08:00",
  "owner": "ui-agent",
  "title": "随机推荐采用列级 sourcePage、会话缓存和显式数据源失效标记",
  "context": "推荐页混合 Library、Text Novel、Comic 三种资源；通用 resourcesChanged 同时承载收藏、标签、合集和真实数据源变化，不能一律重抽",
  "options": [
    "A: 每次进入页面都重新抽取",
    "B: 所有 resourcesChanged 都立即清空并重抽",
    "C: 会话缓存；仅扫描、资源根增删和资源删除显式标记失效"
  ],
  "decision": "选择 C；sourcePage 放在固定推荐列上，列内卡片继承",
  "rationale": [
    "切页返回保持结果符合会话稳定性要求",
    "标签、收藏和合集变更不改变候选集合，不应让推荐跳变",
    "列级来源避免九个条目重复字段，同时保证所有动作路由一致",
    "request id 使数据源变化时的旧异步响应自动失效"
  ],
  "impact": [
    "resourcesChanged 增加 recommendationsInvalidated 布尔字段",
    "扫描完成、资源根增删、资源删除发送 true；其他 UI 数据刷新保持 false",
    "前端行为测试覆盖缓存、防重复、旧回调淘汰、搜索恢复和三类来源动作"
  ],
  "followups": []
}
```

## 追加决策
```json
{
  "decision_id": "decision-20260411-002",
  "timestamp": "2026-04-11T15:09:00Z",
  "owner": "master-agent",
  "title": "网格密度参数前置到 Library 页实时调节",
  "context": "用户需要在主界面直接观察和微调不同分辨率下的卡片密度，而非仅通过代码文件调整",
  "options": [
    "A: 仅保留 layout_config.py 手动改值",
    "B: 在 Library 页加入实时控制条并绑定配置"
  ],
  "decision": "选择 B",
  "rationale": [
    "降低调参与验证成本",
    "支持快速观察列数、卡片宽度与间距联动效果",
    "保持配置中心化，避免页面硬编码分叉"
  ],
  "impact": [
    "UI 层新增运行期参数调整入口",
    "GridDensityConfig 需支持可变更新并触发重排"
  ],
  "followups": [
    "补充配置持久化策略",
    "增加一键恢复默认值能力"
  ]
}
```

```json
{
  "decision_id": "decision-20260717-001",
  "timestamp": "2026-07-17T10:05:00+08:00",
  "owner": "indexer-agent",
  "title": "漫画同名默认 skip_incoming；Text 指纹跳过对齐 Library",
  "context": "Text 重扫仍全量跑规则链成本高；同一 comic_root 下同名叶子夹易重复入库，需可配置策略且默认保守",
  "options": [
    "A: 漫画冲突 keep_both（维持现状）为默认",
    "B: 漫画冲突 skip_incoming 为默认，另提供 keep_both / prefer_newer",
    "C: Text 继续全量 sha256 / 不跳过",
    "D: Text 使用与 Library 相同的 Settings hash_strategy 跳过（无 thumb 要求）"
  ],
  "decision": "漫画选 B；Text 选 D",
  "rationale": [
    "默认跳过新人避免同 root 重复占库，仍可用 keep_both 保留旧行为",
    "Text 与 Library 共用指纹策略，设置心智一致；Text 无封面故跳过条件不含 thumb",
    "跨 comic_root 允许同名，避免不同系列「第01卷」被全局误杀"
  ],
  "impact": [
    "Settings 新增 comic_title_conflict_policy；indexer-contract / README 需同步",
    "Text 二次扫描可计入 skipped_unchanged_count；用户改过的 title/tags 在指纹未变时得以保留",
    "Fast 指纹优化仅建议留档；TXT 编码优化后由 decision-20260717-002 落地"
  ],
  "followups": [
    "可选：落地 Fast 指纹优化建议（见 history/2026-07-17.md）；TXT 编码见 decision-20260717-002"
  ]
}
```

```json
{
  "decision_id": "decision-20260717-002",
  "timestamp": "2026-07-17T10:50:00+08:00",
  "owner": "indexer-agent",
  "title": "TXT 编码偏好 simplified|traditional|auto（默认简体）",
  "context": "纯 Big5→GB18030 强制改写会伤台繁库；需可配简/繁偏好，并降低低置信误判",
  "options": [
    "A: 维持强制 Big5→GB18030（仅面向简体）",
    "B: Settings text_encoding_preference + 64KB 样本 + normalizer 排名 + 双候选回退",
    "C: 无开关全量 GBK / errors=ignore"
  ],
  "decision": "选择 B；默认 simplified",
  "rationale": [
    "简体默认不选 Big5，避免大陆库乱码；繁体优先允许 Big5",
    "低置信双候选（GB18030↔UTF-8）比盲信 normalizer 更稳",
    "规则预览暴露 detectedEncoding/confidence，便于排查乱码"
  ],
  "impact": [
    "Worker 将偏好传入 Text/Comic 扫描；repository 持久化默认值",
    "indexer-contract / README / src_construction 需同步；design-advice-20260717-txt-encoding 标为已实现"
  ],
  "followups": [
    "Fast 指纹优化见 decision-20260718-001（文案 + 新装默认 Quick；算法本身未改）"
  ]
}
```

```json
{
  "decision_id": "decision-20260718-001",
  "timestamp": "2026-07-18T10:30:00+08:00",
  "owner": "indexer-agent + ui-agent",
  "title": "新装默认 Quick，路径与扫描任务共用设置入口",
  "context": "Fast 的 size+mtime 比对可能漏检内容变化；路径配置与扫描动作属于同一工作流，宜合并以便后续按文件夹定制扫描策略",
  "options": [
    "A: 继续默认 Fast 并仅增加风险提示",
    "B: 默认 Quick，保留 Fast 与 Strict 可选；旧用户已持久化值不强制迁移",
    "C: 默认 Strict",
    "D: 路径与任务继续分为两个导航页",
    "E: 路径与任务合并到一个导航页"
  ],
  "decision": "选择 B 与 E",
  "rationale": [
    "Quick 读盘成本远低于 Strict，假阴性远低于 Fast",
    "保留 Fast 给追求最低 I/O 的用户，并用 Settings 文案标明风险",
    "无法可靠区分旧默认与用户主动选 Fast，故不做强制迁移",
    "路径与扫描合并减少导航层级，并为「指定文件夹策略」预留同页布局"
  ],
  "impact": [
    "新库 / 非法值回退为 quick；已有合法 size_mtime 保持",
    "Settings 导航「路径与扫描」同时渲染路径卡与任务卡；旧 tasks 状态归一到 paths",
    "切换到 Quick 后旧记录首次补算 fingerprint_quick，第二次可 skip"
  ],
  "followups": [
    "观察大型书库使用 Quick 时的扫描耗时",
    "下一轮：支持指定文件夹使用特定扫描策略"
  ]
}
```

```json
{
  "decision_id": "decision-20260718-002",
  "timestamp": "2026-07-18T12:00:00+08:00",
  "owner": "indexer-agent + ui-agent",
  "title": "目录级扫描策略：总开关 + 全局/覆盖继承；漫画 snapshot/full",
  "context": "用户希望不同根目录使用不同指纹或漫画重扫强度；需与全局 Settings 共存且关闭开关时不丢已配覆盖值",
  "options": [
    "A: 仅全局 hash_strategy，无 per-root",
    "B: 每根强制独立策略，无全局回退",
    "C: 总开关 per_root_scan_strategy_enabled；开时根 scan_strategy 覆盖全局，关时统一全局但保留 DB 覆盖值",
    "D: 漫画仅 snapshot，不提供 full"
  ],
  "decision": "选择 C；漫画全局与 per-root 均为 snapshot|full，默认 snapshot",
  "rationale": [
    "总开关降低默认复杂度，关闭时行为与旧版一致",
    "保留覆盖值避免用户反复配置；开开关即可恢复",
    "Library/Text 复用 hash_strategy 三档；Comic 用 folder_size_mtime 快照 vs full 重扫旁注",
    "resolve_* 集中解析，scanner/worker 不重复分支"
  ],
  "impact": [
    "三表 library_roots/comic_roots/text_roots 新增可空 scan_strategy；settings 新增 per_root_scan_strategy_enabled、comic_scan_strategy",
    "UI 路径页开关 + 各根策略按钮/弹窗；General 页漫画全局策略下拉",
    "comic full 禁用 folder_size_mtime 短路并重读 info_text 旁注",
    "indexer-contract / README / src_construction / test_root_scan_strategy 需同步"
  ],
  "followups": [
    "大型多根书库下对比 per-root Quick vs Strict 耗时",
    "可选：UI 自动化覆盖 setRootScanStrategy 端到端"
  ]
}
```

### decision-20261212-001 · 漫画视频识别作为实验性拓展

```json
{
  "decision_id": "decision-20261212-001",
  "date": "2026-12-12",
  "topic": "漫画目录内的视频如何入库、取封面与陈列",
  "options": [
    "A: comics 表加 media_kind，每个视频文件一行，复用既有资源链路",
    "B: 视频仅作为漫画目录附件，不独立成条",
    "C: 一个视频文件夹聚合成一条（双击打开文件夹）"
  ],
  "decision": "选择 A；视频段落在漫画页顶栏以分段按钮切换，首帧由后台缩略图任务用 QtMultimedia 提取为 WebP",
  "rationale": [
    "复用 comics 表的搜索/排序/标签/合集/详情/双击打开，避免另建一套资源链路",
    "每文件一行让重复文件名（01.mp4）在同根内用父目录名消歧，仍可精确定位",
    "PySide6 自带 ffmpegmediaplugin，取首帧零新增运行时依赖，也无需用户安装 ffmpeg",
    "扫描阶段不取帧，避免单个坏文件拖慢整次扫描；后台补帧失败只降级占位卡",
    "实验开关关闭时扫描跳过视频且缺失清理冻结视频行，避免用户关掉实验后丢数据"
  ],
  "impact": [
    "comics 新增 media_kind/duration_ms/media_width/media_height；旧库自动迁移，.cbz 行回填 cbz",
    "新增设置 comic_video_scan_enabled（默认关）与 comic_video_sort_order（默认 folder_name_asc）",
    "漫画页 payload 拆 items / videoItems + comicCount/videoCount；count_catalog 增 videos",
    "设置侧栏新增「实验性拓展」页；漫画页顶栏新增分段按钮（仅开关开启时出现）",
    "视频可加入漫画合集，合集详情保持 3:4 混排网格",
    "新增 src/bookhub/library/video_frame.py 与四组测试（扫描/取帧降级/Node 分段/WebEngine 视觉）"
  ],
  "followups": [
    "CBZ 包内视频与内嵌字幕提取仍为「即将推出」占位",
    "若后续接入 libmpv/ffmpeg 外部依赖，可在 video_frame 内替换后端而不改调用方"
  ],
  "rollback": "关闭设置开关即冻结并隐藏视频；无破坏性迁移（仅加列），旧版本读库不受影响"
}
```
