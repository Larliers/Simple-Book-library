# Module Registry

## 模块登记规范
- 每个模块必须登记且字段完整。
- 字段名固定，不允许自定义同义字段。
- 变更模块状态时必须同步记录到 `logs/worklog.md` 与 `logs/decision-log.md`。

## 字段模板
```json
{
  "module_name": "string",
  "owner_agent": "string",
  "status": "planned|active|deprecated",
  "purpose": "string",
  "input": ["string"],
  "output": ["string"],
  "upstream": ["string"],
  "downstream": ["string"],
  "notes": "string"
}
```

## 格式模块（2026-07-18）

### collection_rules
```json
{
  "module_name": "collection_rules",
  "owner_agent": "parser-agent + indexer-agent + ui-agent",
  "status": "active",
  "purpose": "按来源原名与已存元数据为书籍、Text Novel、Comic 的独立合集执行可预览、可排除、可回滚的自动归档",
  "input": ["collection kind", "source original name", "stored metadata fields", "versioned rule JSON", "manual/rule member source", "exclusions"],
  "output": ["match result", "impact preview", "atomic member delta", "scan summary", "targeted collection page data"],
  "upstream": ["LibraryRepository", "ScanWorker", "UiBridge"],
  "downstream": ["collection_rule_editor", "collection pages", "scan_report.json"],
  "notes": "独立于 Text Rules；v1 名称条件升级读取为 v2 source_name；按 kind 限定字段，空值不命中且标签逐项判断；规则默认关闭；同资源可命中多个合集；手动来源与规则来源可重叠；排除只在持续命中时有效；规则保存及手动标签变更分别与对应成员变更同一 SQLite 事务；漫画规则预览可选并可直接保存重算，书籍/小说仍校验当前预览令牌"
}
```

### text_novel_author_archive
```json
{
  "module_name": "text_novel_author_archive",
  "owner_agent": "indexer-agent + ui-agent",
  "status": "active",
  "purpose": "按非空作者跨路径归档文本小说，并在后续文本扫描中同步",
  "input": ["text_novel author", "app_settings preset switch", "collection archive marker", "manual/rule member source", "exclusions", "preview token and snapshot"],
  "output": ["paged preview and conflicts", "atomic archive delta", "scan summary", "novel collection page data"],
  "upstream": ["LibraryRepository", "ScanWorker", "UiBridge"],
  "downstream": ["auto archive settings", "novel_collections", "scan_report.json"],
  "notes": "预设 ID 固定 text_novel_author，默认关闭；作者键 trim + casefold，空作者跳过，多作者字段整体处理；普通同名集合可复用，自定义规则或重名歧义跳过；受管集合启用期间禁止重命名、删除与单集合规则编辑；关闭保留集合和排除记录"
}
```

### text_novel_sidecar_cover
```json
{
  "module_name": "text_novel_sidecar_cover",
  "owner_agent": "thumbnail-agent",
  "status": "active",
  "purpose": "为 Text Novel 选择同 stem 图片、生成 WebP 缓存、独立跟踪封面变化，并支持设置页清空或重建",
  "input": ["txt_path", "existing_cover_source", "existing_cover_fingerprint", "preview_root", "thumbnail_task_kind"],
  "output": ["thumbnail_path", "cover_source", "cover_fingerprint", "scan_warning", "thumbnail_task_result"],
  "upstream": ["scanner.scan_text_roots", "ThumbnailTaskWorker"],
  "downstream": ["LibraryRepository.upsert_book", "resource_list_view", "settings_thumbnail_tasks"],
  "notes": "ScanWorker 后台执行；webp/png/jpg/jpeg 优先；manual 且文件有效时优先；sidecar 缓存不超过 360x540；cleanup 只删受控缓存并清状态，regenerate 保留有效 manual"
}
```

### library_format_extractors
```json
{
  "module_name": "library_format_extractors",
  "owner_agent": "indexer-agent",
  "status": "active",
  "purpose": "Library 新格式元数据与封面提取（html/md/fb2/docx）",
  "input": ["file_path", "extension"],
  "output": ["ParsedMetadata", "thumbnail_file_uri"],
  "upstream": ["scanner.scan_roots"],
  "downstream": ["LibraryRepository.upsert_book", "thumbnail_tasks"],
  "notes": "formats/registry.py 为后缀、元数据提取与缩略图生成的唯一注册入口（延迟导入）；HTML 不做浏览器整页渲染；依赖 python-docx==1.1.2 / lxml==6.1.1"
}
```

### library_image_folder_book_scanner
```json
{
  "module_name": "library_image_folder_book_scanner",
  "owner_agent": "indexer-agent",
  "status": "active",
  "purpose": "在总书库一次遍历中把符合门槛的图片目录作为普通书籍导入，并稳定传递首图、缓存和外部打开目标",
  "input": ["library_roots", "scan_depth", "direct_child_names", "direct_file_size_mtime_ns"],
  "output": ["book .imgfolder upsert payload", "cover_image_path", "book/compressed thumbnail", "scan_metrics"],
  "upstream": ["ScanWorker", "scanner.scan_roots"],
  "downstream": ["LibraryRepository", "thumbnail_tasks", "UiBridge", "resource_list_view"],
  "notes": "仅根下 1..scan_depth 层；无子目录、图片至少 3 张且严格多于其他文件；复用漫画扩展集合和自然序首图；失去资格删除记录及关联；不可访问根不清理"
}
```

### comic_cbz_scanner
```json
{
  "module_name": "comic_cbz_scanner",
  "owner_agent": "indexer-agent",
  "status": "active",
  "purpose": "在 comic root 内识别 CBZ 归档为一本漫画并生成封面占位",
  "input": ["comic_roots", "comic_scan_strategy", "title_conflict_policy"],
  "output": ["comic upsert payload", "scan_metrics"],
  "upstream": ["ScanWorker"],
  "downstream": ["LibraryRepository.upsert_comic", "thumbnail_generator"],
  "notes": "path 为 CBZ 文件；cover_image_path 形如 path::member；CBR 非目标"
}
```

## 初始模块示例

### comic_folder_scanner
```json
{
  "module_name": "comic_folder_scanner",
  "owner_agent": "indexer-agent",
  "status": "active",
  "purpose": "扫描漫画目录并识别目录型资源单元",
  "input": ["scan_roots", "scan_mode", "last_checkpoint"],
  "output": ["resource_index_delta", "scan_metrics"],
  "upstream": ["master-agent"],
  "downstream": ["filename_parser", "thumbnail_generator", "resource_list_view"],
  "notes": "优先增量扫描，避免全量重复遍历"
}
```

### filename_parser
```json
{
  "module_name": "filename_parser",
  "owner_agent": "parser-agent",
  "status": "active",
  "purpose": "解析文件名与目录名并提取结构化元数据",
  "input": ["records", "ruleset"],
  "output": ["parsed_records", "unresolved_records", "ruleset_version"],
  "upstream": ["comic_folder_scanner"],
  "downstream": ["resource_list_view"],
  "notes": "规则配置化，支持不同命名风格"
}
```

### thumbnail_generator
```json
{
  "module_name": "thumbnail_generator",
  "owner_agent": "thumbnail-agent",
  "status": "active",
  "purpose": "生成并缓存资源缩略图",
  "input": ["resources", "thumbnail_profile", "generation_mode"],
  "output": ["thumbnails", "deferred_queue", "metrics"],
  "upstream": ["comic_folder_scanner"],
  "downstream": ["resource_list_view", "resource_waterfall_view"],
  "notes": "Library/Comic 采用延迟生成策略保障首屏响应；Text Novel 同名封面由 ScanWorker 后台扫描阶段生成"
}
```

### resource_list_view
```json
{
  "module_name": "resource_list_view",
  "owner_agent": "ui-agent",
  "status": "active",
  "purpose": "渲染资源列表并提供筛选排序交互",
  "input": ["resources", "ui_state", "view_mode"],
  "output": ["render_plan", "interaction_events"],
  "upstream": ["filename_parser", "thumbnail_generator"],
  "downstream": ["external_open_action"],
  "notes": "UI 仅消费数据，不执行扫描；Text Novel 独立持久化 Grid/List，主页第四列表头为系列且提供十二档下拉，小说合集仍为路径及十档；Library List 保留封面列并复用同一字段排序 seam，总书库与书籍合集分别持久化，合集额外支持加入时间升降序"
}
```

### ui_skin_runtime
```json
{
  "module_name": "ui_skin_runtime",
  "owner_agent": "ui-agent",
  "status": "active",
  "purpose": "在不重载 WebView 或重建页面状态的前提下即时切换 Glass/Vaporwave",
  "input": ["settings.uiSkin", "skin stylesheet manifest", "current day/night theme"],
  "output": ["active skin stylesheets", "body data-ui-skin", "vaporwave scene", "Qt page background", "persisted ui_skin"],
  "upstream": ["Settings appearance control", "UiBridge settings payload"],
  "downstream": ["resource_list_view", "settings view", "all Web UI surfaces"],
  "notes": "base.css 常驻；目标 CSS 全部就绪后原子启用；两套皮肤保留禁用缓存；失败保持旧皮肤且不持久化；路由、滚动、搜索、选择、详情和弹窗不变"
}
```

### quick_add_collection_membership
```json
{
  "module_name": "quick_add_collection_membership",
  "owner_agent": "ui-agent",
  "status": "active",
  "purpose": "为三类资源批量保存合集成员关系，并在 Quick Add 内快捷创建同 kind 合集",
  "input": ["source_page", "resource_id", "add_ids", "remove_ids", "create_name"],
  "output": ["member_ids", "created_collection", "collection_page_data", "resource_detail"],
  "upstream": ["LibraryRepository", "UiBridge"],
  "downstream": ["resource_list_view", "resource_detail_binding"],
  "notes": "Repository 单事务写入；成功定向回写合集页缓存，不广播 resourcesChanged，不重建当前资源列表"
}
```

### comic_cover_selector
```json
{
  "module_name": "comic_cover_selector",
  "owner_agent": "thumbnail-agent",
  "status": "active",
  "purpose": "按自然序选择漫画目录首图并生成缩略图缓存",
  "input": ["comic_folder_path", "image_extensions", "thumbnail_profile"],
  "output": ["cover_image_path", "thumbnail_path", "cache_key"],
  "upstream": ["comic_folder_scanner"],
  "downstream": ["comic_sidebar_binding"],
  "notes": "支持 jpg/png/webp/jpeg；双击打开封面图依赖 cover_image_path"
}
```

### random_recommendations_view
```json
{
  "module_name": "random_recommendations_view",
  "owner_agent": "ui-agent",
  "status": "active",
  "purpose": "按图书、文本小说、漫画三个来源随机展示封面推荐，并复用来源对应的详情交互",
  "input": ["library_resources", "text_novel_resources", "comic_resources", "recommendation_density_settings"],
  "output": ["recommendation_columns_with_source_page", "responsive_inner_grid", "resources_changed_payload", "render_plan", "interaction_events"],
  "upstream": ["filename_parser", "thumbnail_generator", "comic_cover_selector"],
  "downstream": ["resource_detail_binding", "external_open_action"],
  "notes": "三类固定顺序；每类数量 3/6/9/12（默认 6），内部最大列数 1/2/3（默认 2）并随容器宽度降级；结果不重复，UI 仅缓存会话结果"
}
```

### tag_management_view
```json
{
  "module_name": "tag_management_view",
  "owner_agent": "ui-agent",
  "status": "active",
  "purpose": "按中文拼音与英文字母分组展示标签目录，并在标签详情中以统一网格展示三类关联资源",
  "input": ["library_tags", "text_novel_tags", "comic_tags", "tag_manager_scopes", "tag_order", "tag_request_id", "tag_highlights", "ignored_tags"],
  "output": ["tag_index", "tag_detail", "mixed_resources_with_source_page", "interaction_events", "tag_highlight_updates", "ignored_tag_updates"],
  "upstream": ["LibraryRepository", "UiBridge", "filename_parser", "comic_folder_scanner"],
  "downstream": ["resource_detail_binding", "external_open_action", "shortcut_action_dispatcher"],
  "notes": "侧边栏位于随机推荐之后；A→Z/Z→A 仅会话保存，# 始终置尾；只统计所选范围内未缺失资源；请求以 request id 丢弃旧响应；名称高亮按原名精确保存到 app_settings，预设/自定义色盘复用右键菜单，删除色块不清除已应用高亮；忽略名单同样按原名精确保存，只从目录隐藏，设置页可取消忽略；Glass/Vaporwave 共用结构并支持键盘与窄屏"
}
```

### comic_sidebar_binding
```json
{
  "module_name": "comic_sidebar_binding",
  "owner_agent": "ui-agent",
  "status": "active",
  "purpose": "在 Comic 与漫画合集详情页面渲染 grid，并把同级 txt 文本绑定到右侧详情栏",
  "input": ["comic_resources", "selected_resource", "view_mode=comic_grid"],
  "output": ["render_plan", "interaction_events", "detail_sidebar_text"],
  "upstream": ["comic_folder_scanner", "comic_cover_selector"],
  "downstream": ["external_open_action"],
  "notes": "页面仅 grid，无 list；文本区位于详情缩略图下方"
}
```

### shortcut_action_dispatcher
```json
{
  "module_name": "shortcut_action_dispatcher",
  "owner_agent": "ui-agent",
  "status": "active",
  "purpose": "把右键菜单、键盘快捷键、页面侧键与原生/Windows 侧键消息统一路由到资源、搜索和页面导航动作入口",
  "input": ["shortcut_bindings", "keyboard_event_code", "page_mouse_side_input", "native_mouse_side_input", "win_xbutton_appcommand", "selected_resource_context", "recent_collections_by_page"],
  "output": ["action_execution", "binding_result", "shortcut_notice", "collection_navigation", "search_focus_or_clear", "page_navigation", "interaction_events"],
  "upstream": ["resource_list_view", "random_recommendations_view", "UiBridge", "ShortcutWebView"],
  "downstream": ["resource_detail_binding", "external_open_action", "collection_membership", "library_removal"],
  "notes": "十三个固定动作；原八项默认留空，新增聚焦/清空搜索与三类主页导航提供默认键位，旧绑定优先且明确清除会持久化；退出/进入最近系列分属两个动作，三类合集页会话内独立记忆；侧键经 JS/Qt 子控件/Windows XButton 与 APPCOMMAND 归一为 MouseBack/MouseForward；系统保留键、编辑控件、模态框与 Text Rules 受保护，只有搜索框自身允许搜索动作"
}
```

### comic_video_scan
```json
{
  "module_name": "comic_video_scan",
  "owner_agent": "indexer-agent + thumbnail-agent + ui-agent",
  "status": "active",
  "purpose": "实验性拓展：把漫画根目录内的视频文件识别为独立条目，提供首帧封面并在漫画页以视频分段陈列",
  "input": ["comic roots", "comic video extensions", "comic_video_scan_enabled", "video file size/mtime", "QtMultimedia decode result"],
  "output": ["comics rows with media_kind=video", "first-frame WebP cache", "duration_ms/media_width/media_height", "comic_video_* scan counters", "videoItems page payload"],
  "upstream": ["comic_folder_scanner", "LibraryRepository", "ThumbnailTaskWorker"],
  "downstream": ["comic_sidebar_binding", "collection_membership", "external_open_action", "sidebar_catalog_count"],
  "notes": "默认关闭；开关关闭时扫描跳过视频且缺失清理冻结视频行（不删数据），漫画页不渲染分段按钮；每视频一行，标题取 stem、同根重名补父目录名且重扫稳定；不与目录/CBZ 行互判同名冲突；首帧由后台缩略图任务用 PySide6 自带 QtMultimedia 串行提取（单条 4s 超时），失败仅降级占位卡；视频可加入漫画合集，合集详情保持混排网格"
}
```

### video_frame
```json
{
  "module_name": "video_frame",
  "owner_agent": "thumbnail-agent",
  "status": "active",
  "purpose": "为视频条目提取首帧并压成 WebP 缓存，同时回传时长与源分辨率",
  "input": ["video_path", "output_path", "timeout_ms", "max_edge", "quality"],
  "output": ["VideoFrameResult(ok, thumbnail_uri, duration_ms, width, height, reason)"],
  "upstream": ["ThumbnailTaskWorker"],
  "downstream": ["comic_video_scan", "LibraryRepository.update_comic_video_metadata"],
  "notes": "QMediaPlayer + QVideoSink + 局部 QEventLoop + QTimer；无 Qt 应用/源缺失/损坏/不支持编码一律 ok=False 不抛异常；长边限 1280；WebP 写出不可用时回退 PNG；不新增运行时依赖"
}
```
