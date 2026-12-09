# UI Contract

## Purpose
- 规范资源展示、交互事件与外部打开流程的数据契约。

## Input Schema
```json
{
  "request_id": "string",
  "task_id": "string",
  "view_mode": "list|grid|cover_grid|waterfall|comic_grid|recommendation_grid|tag_index|tag_detail",
  "data_source": {
    "resources": [
      {
        "resource_id": "string",
        "title": "string",
        "thumbnail_path": "string|null",
        "resource_type": "string",
        "path": "string",
        "cover_image_path": "string|null",
        "info_text": "string|null"
      }
    ]
  },
  "ui_state": {
    "sort_by": "string",
    "filter": "string",
    "page": 1,
    "page_size": 50
  },
  "trace_id": "string"
}
```

## Output Schema
```json
{
  "status": "success|partial|failed",
  "output": {
    "render_plan": {
      "view_mode": "list|grid|cover_grid|waterfall|comic_grid|recommendation_grid|tag_index|tag_detail",
      "visible_count": 0,
      "virtualized": true
    },
    "interaction_events": [
      {
        "event": "open_external|filter|sort|paginate|comic_favorite_toggle|reroll_recommendations|open_tag",
        "resource_id": "string|null",
        "timestamp": "ISO-8601"
      }
    ]
  },
  "errors": [],
  "trace_id": "string"
}
```

## Guarantees
- 保证 UI 不承担文件扫描职责。
- 保证列表/瀑布流模式共用统一字段。
- 保证关键交互事件可追踪。
- 保证 `comic_grid` 模式可展示 `info_text`。
- 保证 Text Novel 的 `grid` 显示封面和标题，`list` 不渲染封面列；两种模式复用详情、打开和右键交互。
- 保证 Text Novel 主页提供原十档排序及 `series_asc|desc`，List 的第四列由路径改为可排序系列；小说合集详情仍用标题/作者/标签/路径四列及原十档。主页与合集分键持久化，默认 `file_mtime_desc`；活动表头显示方向并提供 `aria-sort`。路径仍在详情中；随机推荐不受影响。
- 保证 Library 主页提供同样的十档字段排序并默认 `title_asc`；书籍合集详情另支持 `added_asc|added_desc` 并默认 `added_desc`。两页分别用 `library_sort_order_main` / `library_sort_order_fav` 持久化，payload 均提供 `sort`。Library List 保留封面列，标题/作者/标签/路径表头与下拉共享状态。
- 保证 Library 与书籍合集 payload 为图片文件夹书提供 `extension=.imgfolder` 和 `coverImage`；Grid 复用现有左上角 `.format-badge` 显示 `IMG`。双击始终打开 `coverImage`，手动卡片封面不得改变打开目标；目标失效时提示且不发 `open_external` 成功事件，“打开文件夹”仍打开目录路径。
- 保证随机推荐按 Library/Text Novel/Comic 三个来源分别返回最多 `recommendationItemsPerCategory` 个不重复且未缺失的资源；允许值为 3/6/9/12，默认 6。
- 保证每个推荐列携带 `sourcePage`，列内卡片继承该来源上下文；详情与打开动作必须使用该来源上下文。
- 保证标签目录和详情仅统计当前 `tagManagerScopes` 纳入的未缺失资源；混合卡片携带真实 `sourcePage` 并复用来源动作。

## UI Skin Hot Swap Extension

- settings payload 继续提供 `uiSkin`，合法值仅为 `glass|vaporwave`；`setUiSkin(skin)` Bridge interface 保持不变并负责持久化。
- 公共 `base.css` 常驻；目标皮肤 CSS 全部加载完成前，当前皮肤必须保持活动。加载完成后在同一前端任务中停用旧皮肤、启用目标皮肤，并缓存两套 stylesheet 供后续切换复用。
- 成功切换必须同步 `State.uiSkin`、`body[data-ui-skin]`、Settings 分段控件、Vaporwave scene 和当前 day/night 对应的 Qt 页面背景，再持久化目标皮肤。
- 切换不得 reload WebView、重新执行 bootstrap、导航或重建 Settings；当前路由、滚动、搜索、选择、详情、弹窗和昼夜模式必须保持。
- 任一目标 stylesheet 加载失败时保留原皮肤、不持久化目标值，并显示可恢复的 warning。

## Random Recommendations Extension
```json
{
  "mode": "recommendations",
  "columns": [
    {"key": "books", "sourcePage": "library", "items": []},
    {"key": "novels", "sourcePage": "text_novel", "items": []},
    {"key": "comics", "sourcePage": "comic", "items": []}
  ]
}
```

## Resource Change Signal
```json
{
  "pages": {},
  "recommendationsInvalidated": false,
  "tagCatalogInvalidated": false,
  "catalogCounts": {"books": 0, "novels": 0, "comics": 0}
}
```

- `getBootstrap` 与每次 `push_resources`（含 `partial`）都必须带 `catalogCounts`。三项都只计 `is_missing = 0`：`books` 为非 `text_novel` 的书籍（含图片文件夹书），`novels` 为纯文本小说，`comics` 为漫画目录。合集本身不计数。这与三个主页未搜索时的可见条数一致；主页载荷会滤掉缺失行。
- 前端把该对象格式化为 `sidebar.catalog_count`，显示在侧栏「本地数据库」下方。搜索替换页面列表时不得改写这行；推送缺少该字段时保留上次数字。

- `recommendationsInvalidated=true` 仅表示推荐候选集合因扫描、资源根增删或资源删除而变化；标签、收藏、合集、排序、封面与缩略图更新必须保持 `false`。
- 前端收到 `true` 时必须淘汰进行中的旧推荐响应，并从最新候选集合整组重抽。
- `tagCatalogInvalidated=true` 仅表示标签候选集合因扫描、资源删除或标签增删而变化；收藏、合集、封面与缩略图更新保持 `false`。前端必须用 request id 丢弃旧目录/详情响应。
- settings payload 必须提供 `recommendationItemsPerCategory`（3/6/9/12，默认 6）与 `recommendationColumnsPerCategory`（1/2/3，默认 2）。数量变化使会话推荐缓存失效；内部列数变化只重排现有推荐。
- settings payload 必须提供 `sidebarTitle`（字符串，默认 `""`）。空字符串表示使用 `sidebar.title`。`setSidebarTitle(title)` 去掉首尾空白和换行后保存，超过 32 个字符返回 `{ok:false, error:"too_long"}` 且不写库；成功返回 `{ok:true, title}` 并推送 settings。只替换侧栏大标题，不改窗口标题。
- settings payload 必须提供 `textNovelViewMode`（`grid|list`，默认 `grid`）；Text Novel 顶部切换后立即持久化，Library 的现有视图状态不受影响。
- Text Novel 主页 payload 必须提供 `sort`（文件日期、标题、作者、标签、路径和系列各升降序，默认 `file_mtime_desc`），对应设置键 `text_novel_sort_order_main`；小说合集详情仍用原十档及 `text_novel_sort_order_fav`，成员列表必须按所选排序。
- Library 主页 payload 必须提供 `sort`（十档字段排序，默认 `title_asc`），对应设置键 `library_sort_order_main`；书籍合集详情用 `library_sort_order_fav`，允许十档字段排序及 `added_asc|added_desc`，默认 `added_desc`。
- Settings 的缩略图管理必须分别提供 Library、Comic 与 Text Novel 的清空/重建入口；Text Novel 两个入口通过 `scope=text_novel` 调用既有任务通道。
- 外层固定三列；每类内部按行优先排列，设置列数仅为上限。容器宽度不足时按 120px 目标最小宽度从 3→2→1 列降级，卡片最大 260px、间距 18px，极窄时允许继续缩小且不得横向溢出。

## Tag Management Extension

settings payload 必须提供三个互斥来源开关，默认全选且至少一项为 `true`：

```json
{
  "tagManagerScopes": {
    "library": true,
    "text_novel": true,
    "comic": true
  }
}
```

- `setTagManagerScopes(payloadJson)` 仅接受上述三个布尔字段，原子校验后返回 `{ok,error,scopes}`；全关时返回 `error=empty_scope` 且不写入。
- `getTagCatalog(order)` 返回 `mode=tag_index`、`order=asc|desc`、唯一标签总数和字母分组；中文按完整拼音排序并以拼音首字母分组，英文忽略大小写排序，数字/符号进入始终置尾的 `#`。
- 降序同时反转字母组与组内标签顺序，排序只保留在当前会话。
- `getTagResources(tag)` 返回 `mode=tag_detail`、精确大小写标签名及按 Library/Text Novel/Comic 稳定来源顺序排列的混合资源；每项必须包含 `sourcePage`。
- 用户从目录进入标签详情时，Bridge 必须发出 `open_tag` 交互事件（`event`、`resource_id`=精确标签名、`timestamp`）；空/空白标签不发，空详情仍发。`getTagResources`、改范围、改排序、失效重载和返回目录后重载不得发出。
- `addResourceTag(page,resourceId,tag)` / `removeResourceTag(...)` 支持三类来源；旧两参数 `addTag` / `removeTag` 只作为 Library 兼容入口保留。
- 标签页禁用顶部搜索，不提供全局重命名或删除；空详情仍保留标题、返回入口和空状态。
- 目录与快捷添加候选必须截掉早期元数据字段标签：`author:` / `publisher:` / `language:` / `series:`（允许空格与全角冒号）。作者、出版社、语言继续走独立列，不再写入 `tags_json`。
- `exit_collection` / `reopen_recent_collection` 在标签管理页同样表示后退/前进：详情态退出并记住本次会话最近标签，目录态重开；不新增动作 ID。

### 标签目录文字高亮

- settings payload 必须包含 `tagHighlights: {byTag: {"标签原名": "#rrggbb"}, customColors: ["#rrggbb"]}`；旧库无配置时返回空映射与空列表。键按标签原名精确匹配，不受目录范围或排序影响；暂不可见标签的配置不删除。
- `updateTagHighlight(payloadJson)` 接受 `set(tag,color)`、`clear(tag)`、`create_color(tag,color)`、`delete_color(color)` 四种 `action`，返回 `{ok,error,config}`。颜色仅接受六位十六进制 RGB，保存为小写；自定义色去重，删除色块仅修改 `customColors`，已应用的 `byTag` 保留。写入使用当前书库的 `app_settings.tag_highlights`，无需表结构迁移。
- 标签行保留圆点、原名、数量及排序；仅名称使用圆角底色卡片，文字颜色保持原样。右键和 Shift+F10 共用 `#contextMenu`；取色输入期间显示未保存的预览色块，确认后写库并保持菜单打开，色块的 `×` 按钮可用键盘操作。Esc/外部点击关闭菜单并恢复标签焦点。
- 页面可在保存前预览高亮，但失败时必须回滚到返回前的配置并提示；成功时仅原位更新标签行与色盘，不重新加载标签目录。两套皮肤共用布局，底色跟随当前皮肤变量。

### 标签目录忽略名单

- settings payload 必须包含 `ignoredTags: ["标签原名"]`。旧库无配置时返回空数组。名字按去掉首尾空白后的原名精确匹配，区分大小写；新忽略的名字插到开头，重复忽略不改顺序，也不删除已有高亮。
- `updateIgnoredTags(payloadJson)` 接受 `ignore(tag)` 与 `restore(tag)`，返回 `{ok,error,tags}`。空白或非字符串标签返回 `error=invalid_tag` 且不写库；未知 action 或无法解析的 JSON 返回 `error=invalid_action`；SQLite 失败返回 `error=save_failed`。成功后推送包含 `ignoredTags` 的 settings。
- 忽略只从 `getTagCatalog` 的字母分组和 `tagCount` 中排除。`getTagResources`、`getTags`、资源列表、详情、搜索和集合规则仍使用书上的原始标签。取消忽略只在设置页进行；名单变化时清掉目录缓存。当前正打开其他标签详情时不重载该详情，返回目录后再取新目录。目录视图上的忽略要保留滚动位置，并把焦点落到原行的下一个标签，没有则落到上一个。

## Shortcut Bindings Extension

settings payload 必须提供完整的 `shortcutBindings`，十三个固定动作都必须返回；未绑定的动作使用空字符串：

```json
{
  "shortcutBindings": {
    "exit_collection": "",
    "reopen_recent_collection": "",
    "open_resource": "",
    "open_folder": "",
    "quick_add": "",
    "edit_cover": "",
    "remove_from_collection": "",
    "remove_from_library": "",
    "focus_search": "Ctrl+KeyF",
    "clear_search": "Ctrl+Shift+KeyF",
    "go_library": "Alt+Digit1",
    "go_text_novel": "Alt+Digit2",
    "go_comic": "Alt+Digit3"
  }
}
```

`setShortcutBinding(actionId, inputToken)` 返回：

```json
{
  "ok": true,
  "error": "",
  "conflictAction": "",
  "bindings": {}
}
```

- `inputToken` 使用 `KeyboardEvent.code` 与固定修饰键顺序 `Ctrl+Alt+Shift+Meta+Code`，或 `MouseBack` / `MouseForward`；空字符串表示清除。
- 一个动作仅允许一个输入，一个输入仅允许一个动作；冲突返回 `error=duplicate` 与占用动作，不覆盖原绑定。
- 新增五项仅在旧配置缺少对应键时使用上述默认值；明确清除后的空字符串必须保持。旧动作的已存键位优先于新默认值，冲突的新动作返回空绑定。
- `nativeShortcutInput(inputToken)` 与键盘事件进入同一分发器；原生视图必须在自身及 Chromium 子控件上过滤并吞掉鼠标侧键的按下和释放事件，避免网页历史前进/后退。
- 侧键录入与触发还必须接受页面 `button=3/4`、`which=4/5`、`buttons` 的 X1/X2 位、系统 `BrowserBack`/`BrowserForward`/`keyCode` 166/167，以及 Windows `WM_XBUTTONDOWN` / `WM_APPCOMMAND`，并规范化为 `MouseBack`/`MouseForward`。
- 同一侧键在 `mousedown` / `mouseup` / `auxclick` / `pointerdown` 上只消费一次，避免重复录入。
- 快捷键仅在应用聚焦时生效；输入/下拉/可编辑区域、普通模态框及 Text Rules 面板开启时暂停，录入状态除外。搜索框自身允许 `focus_search` 与 `clear_search`，其余输入仍暂停。
- `focus_search` 只在现有可搜索页聚焦顶部栏并全选当前关键词；`clear_search` 仅清空当前页关键词、取消待执行搜索并刷新结果，旧搜索与建议回包不得覆盖新状态。不可搜索页两动作静默无效果；`go_library` / `go_text_novel` / `go_comic` 复用页面导航并保留各页独立查询。
- 统一动作上下文必须包含当前选中资源的真实页面来源、资源、合集详情标记与合集 ID；无选择或不可用动作必须提示，危险动作继续确认。
- `open_resource` 必须经 Bridge 在成功解析到可打开目标后发出 `open_external` 交互事件（`event`、`resource_id`、`timestamp`）；资源或文件不存在时不得发出成功事件。
- 合集导航拆成 `exit_collection`（退出当前系列）与 `reopen_recent_collection`（进入最近系列），语义对应后退/前进；在合集页按三类合集独立记忆，在标签管理页改为退出/重开最近标签。
- 最近系列与最近标签仅保存于当前前端会话；成功打开或退出详情时更新，重启不恢复；合集目标删除后只清空该页记忆并提示。

## Quick Add Collection Membership Extension

`applyCollectionQuickAdd(page, resourceId, payloadJson)` 为图书、文本小说与漫画共用的合集提交 interface。输入：

```json
{
  "addIds": [1, 2],
  "removeIds": [3],
  "createName": "新合集"
}
```

成功输出：

```json
{
  "ok": true,
  "error": "",
  "createdCollection": {"id": 4, "name": "新合集"},
  "memberIds": [1, 2, 4],
  "collectionPage": "collections",
  "collectionPageData": {},
  "detail": {}
}
```

- `page` 必须为真实 `sourcePage` 或对应合集页；Repository 在单事务内校验资源 kind、合集 kind 和全部 ID 后再写入。
- `getCollections(page)` 的每项包含后端生成的 `nameKey`；`getCollectionNameKey(name)` 返回 trim 后的 Unicode casefold key，前端必须用二者判断精确同名。`createName` 使用同一规则在同 kind 合集中复用同名项；非空且不存在时创建并加入当前资源。
- 成功结果不触发全量 `resourcesChanged`；前端只替换 `collectionPageData` 并更新当前选中详情。
- Library、Text Novel、Comic、随机推荐和标签详情不得因合集写入重绘。仅从当前打开合集移除该资源时，保存滚动位置并重绘该合集详情。
- 校验与 SQLite 写入失败均返回 `{ok:false,error:string}`，不得部分写入；弹窗保持打开并恢复可操作状态。提交期间关闭、遮罩、标签与合集操作全部锁定。
- 旧 `setCollectionMembership` 保留兼容，但不得广播全量页面刷新。

## Collection Rules Extension

- `getCollectionRules()` 返回书籍、Text Novel、Comic 合集摘要；`getCollectionRule(id)` 返回单合集规则、自动成员数与排除项。
- 单合集详情另返回 `availableFields`；编辑器每条条件提供 `field` 下拉。新规则 version 2，version 1 条件按来源原名显示；切换字段立即使预览 token 失效。漫画字段在来源原名、标题、标签之后包含 `source_path`（来源文件路径），按已入库路径用现有操作符匹配，比较前统一斜杠；书籍和文本小说的下拉不提供该字段。
- `previewCollectionRule(id,payloadJson)` 只读校验并返回分页影响列表与 `previewToken`；任一编辑必须丢弃旧 token。
- `saveCollectionRule(id,payloadJson)` 按数据库中的合集 kind 校验：漫画可直接保存当前配置，不要求 token；书籍与文本小说仍要求与当前配置一致的 token。原子保存规则及成员来源，返回 `collectionPage` / `collectionPageData` 定向缓存；不得广播全量 `resourcesChanged`。
- 漫画预览仅作建议，提示为「建议先预览当前配置，再确认保存」；修改后清空旧预览但仍可直接保存。无效条件、关闭方式未选和提交中仍禁止保存；设置页与右键弹窗共用此行为。
- `clearCollectionRuleExclusion(id,resourceId)` 取消单项排除并立即重判，返回最新规则和定向合集页。
- 影响预览固定展示 matched/add/remove/manual_kept/excluded；启用至少一条非空条件；关闭原启用规则必须提供 `disableMode=remove|convert`。
- 合集卡片右键顺序为打开、编辑集合规则、重命名、删除；Settings 左栏按 kind 分组并搜索，右栏与模态复用编辑器。两套皮肤共享结构，740px 降为单栏，600px 条件行继续降级且无横向溢出。

## Batch Quick Add Extension

`applyBatchQuickAdd(payloadJson)` 用于把多类资源原子添加到各自类型的多个合集和多个 Tag。资源必须携带真实 `sourcePage`：

```json
{
  "resources": [
    {"sourcePage": "library", "resourceId": "book-1"},
    {"sourcePage": "text_novel", "resourceId": "novel-1"},
    {"sourcePage": "comic", "resourceId": "comic-1"}
  ],
  "collections": {
    "book": {"addIds": [1], "createNames": ["待读"]},
    "text_novel": {"addIds": [2], "createNames": []},
    "comic": {"addIds": [], "createNames": ["短篇"]}
  },
  "tags": ["科幻", "2026"]
}
```

成功输出必须包含 `summary`、按 kind 分组的 `createdCollections`、每项最终 `resourceTags`、定向 `sourcePages` / `collectionPages` 缓存和 `tagCatalogInvalidated`。不得发出全量 `resourcesChanged`。

- Repository 必须先校验所有资源、资源 kind、合集 ID、合集名称与 Tag，再在同一个 SQLite 事务内创建合集、写成员关系和 Tag；任一步失败全部回滚。
- 合集名称按 trim + Unicode `casefold` 在同 kind 内复用；Tag trim 后按输入顺序、精确大小写去重；重复成员与已有 Tag 为幂等 no-op。
- Bridge 只接受 `library|text_novel|comic` 来源和 `book|text_novel|comic` 合集键；错误仅返回 `invalid_payload|resource_not_found|resource_kind_mismatch|invalid_collection|storage_error`。
- 多选范围只覆盖三类资源主页、合集详情和标签详情；虚拟列表的 Shift 范围按完整有序数据计算，漫画分页按当前页计算。
- 单选继续显示资源详情；多选显示数量、类型计数、批量添加和清空选择。全部资源节点必须可聚焦并同步 `aria-selected`。可多选视图中 `Ctrl+D` 清空当前选择并回到空详情，不销毁有序范围。
- 批量弹窗按 kind 分组，可多选既有合集、排队多个待创建名称，并以 chips 排队多个 Tag；提交期间所有关闭和编辑控件锁定。
- 成功后关闭弹窗、清空选择并保持当前滚动位置；失败时弹窗和选择保持可重试状态。

## 文本小说自动归档预设（2026-09-26）

- 小说集合目录的「自动归档」和设置中的同名入口共用一个配置组件；只支持 `text_novel_author`。启用前必须调用 `previewArchivePreset`，保存时将 `previewToken` 传给 `saveArchivePreset`。预览按作者分页，返回总数、动作、冲突原因与示例路径；数据库快照变化返回 `stale_preview`。
- 开启后同名普通集合可复用，保留名称、描述、手动成员；已有自定义规则或多个同名集合只跳过冲突作者。空作者跳过，多作者字段作为一个完整值。
- 关闭时先选「撤销自动成员」或「转为手动」再预览；保留集合与排除记录。管理中的作者集合禁止重命名、删除和单集合规则编辑，入口指向预设页；手动加书和排除仍可用。关闭后用户重命名或编辑规则会解除预设归属。
- `saveArchivePreset` 成功仅返回 `novel_collections` 的定向缓存；Glass/Vaporwave 共用结构，在 740px 和 600px 保持可操作。

## Error Shape
```json
{
  "code": "UI_ERROR_CODE",
  "message": "string",
  "retryable": true,
  "view_mode": "string|null"
}
```
