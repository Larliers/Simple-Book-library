# src 结构说明书（精简且完整）

更新时间：2026-11-15

## 1. 文档目标
- 保留字符串式文件路径结构。
- 给出每个代码组件（文件）的一句话用途。
- 作为 `src/` 结构与职责的当前事实文档。
- 仓库分支：`main` 为当前产品线（原 `2.0_glass_ui`，GitHub 默认）；`GUI` 为旧主干史料（原 `main`），不当开发基线。详见 `Agent-rule/project-context.md`。
- 遗留缺陷、小优化、产品候选与运维事项统一维护在根目录 `bugissue.md`；复现证据见 `Agent-rule/logs/evidence/`，不在本结构说明中重复堆叠。

## 2. 字符串式文件路径结构

### 2.1 对外文档资产

```text
docs/assets/screenshots/
└─ simple-book-library-glass-1920x1080.png  # 双语 README 共用的真实 Glass 日间界面主图；含用户向 TXT Rules 说明，1920×1080，匿名演示数据
```

### 2.2 UI 设计原型（Dev_Document，非运行时）

```text
项目根目录/
├─ collection-rules-prototype.html   # 集合规则、作者自动归档与标签文字高亮的视觉/交互参考；单文件内联 CSS/JS，使用独立虚构数据
├─ experimental-video-prototype.html # 实验性拓展（漫画视频识别）视觉/交互参考；6 张画板（视频分段/漫画分段对比/实验性设置页/扫描与补帧/首帧失败降级/合集混排右键），双皮肤与网格密度切换，独立虚构数据，不参与打包
└─ 启动书库.cmd                       # 源码工作区双击启动项；优先使用本地 .venv 的 pythonw，发行目录可启动 main.exe

Simple-Book-library-Dev_Document/UI/
├─ 新UI/
│  └─ glassmorphism-ui.html          # Glassmorphism 交互画板（单文件内联 CSS/JS）
├─ Changable_vaporwave_ui/           # 蒸汽波风格静态预览（与 glassmorphism DOM 对等、CSS 独立）
│  ├─ vaporwave-ui.html              # 入口页：全组件预览 + vw-scene 背景（大气渐变 + 扫描线）
│  ├─ fonts/                         # Sora/Space Mono woff2（本地，OFL）
│  ├─ css/
│  │  ├─ vaporwave-fonts.css         # @font-face 本地字体
│  │  ├─ vaporwave-tokens.css        # 色板/字体/阴影 CSS 变量（参考 karsyymiras.cc）
│  │  ├─ vaporwave-background.css   # 大气渐变 + CRT 扫描线（无太阳/透视网格）
│  │  ├─ vaporwave-layout.css       # app-shell 四列网格与响应式断点
│  │  └─ vaporwave-components.css    # 侧栏/顶栏/卡片/表格/弹窗/设置/Text Rules 等组件重皮肤
│  ├─ real-dom-preview.html          # 真实 DOM 镜像验证页：1:1 复刻运行时 index.html/app.js 结构并直连 src 生产 CSS，浏览器内验证皮肤排版（Library/Settings/Modal/Toast/TextRules + 皮肤/昼夜切换），不参与打包
│  └─ js/
│     └─ preview.js                 # 视图/Settings·Dialogs·States 面板切换与 Text Rules 假交互
├─ 旧UI-1.0/                         # 早期 PNG 截图
└─ 旧UI-2.0/                         # 旧版 HTML/PNG 史料
```

### 2.3 运行时源码（src）

```text
src/
├─ main.py
├─ tests/
│  ├─ js/
│  │  ├─ test_random_recommendations.js
│  │  ├─ test_tag_management.js
│  │  ├─ test_shortcuts.js
│  │  ├─ test_quick_add.js
│  │  ├─ test_multi_select.js
│  │  ├─ test_interaction_refresh.js
│  │  ├─ test_comic_video_segment.js
│  │  └─ test_collection_rules.js
│  ├─ test_comic_preview_pipeline.py
│  ├─ test_comic_page_cache.py
│  ├─ test_comic_video_scan.py
│  ├─ test_video_frame_fallback.py
│  ├─ qa_comic_video_webengine.py
│  ├─ test_rule_engine.py
│  ├─ test_rule_preview.py
│  ├─ test_text_rule_structure_parser.py
│  ├─ test_text_rule_dialog.py
│  ├─ test_scan_pdf_degrade.py
│  ├─ test_library_scan_incremental.py
│  ├─ test_image_folder_book_import.py
│  ├─ test_text_scan_incremental.py
│  ├─ test_text_novel_sort.py
│  ├─ test_text_thumbnail_tasks.py
│  ├─ test_root_scan_strategy.py
│  ├─ test_scan_summary_fields.py
│  ├─ test_text_encoding.py
│  ├─ test_missed_cleanup.py
│  ├─ test_text_scan_tags.py
│  ├─ test_update_checker.py
│  ├─ test_app_paths.py
│  ├─ test_repository_orphan_cleanup.py
│  ├─ test_repository_single_row.py
│  ├─ test_collection_kinds.py
│  ├─ test_collection_rules.py
│  ├─ test_author_archive.py
│  ├─ qa_author_archive_webengine.py
│  ├─ qa_tag_highlight_webengine.py
│  ├─ qa_tag_scroll_webengine.py
│  ├─ qa_search_shortcuts_webengine.py
│  └─ test_tag_management.py
├─ sql/
│  └─ .gitkeep
├─ assets/
│  ├─ app_icon_bookcase.ico
│  ├─ app_icon_bookcase.svg
│  └─ icons/
│     ├─ collections.svg
│     ├─ favorites.svg
│     ├─ library.svg
│     ├─ menu_vertical.svg
│     ├─ refresh.svg
│     ├─ search.svg
│     ├─ settings.svg
│     ├─ trash.svg
│     ├─ view_grid.svg
│     └─ view_list.svg
└─ bookhub/
   ├─ __init__.py
   ├─ app_paths.py
   ├─ version.py
   ├─ i18n/
   │  ├─ __init__.py
   │  ├─ language.py
   │  └─ locales/
   │     └─ zh-cn.json
   ├─ library/
   │  ├─ __init__.py
   │  ├─ collection_rules.py
   │  ├─ metadata.py
   │  ├─ models.py
   │  ├─ repository.py
   │  ├─ scanner.py
   │  ├─ text_encoding.py
   │  ├─ preview_paths.py
   │  ├─ data_paths.py
   │  ├─ preview_cache_migrate.py
   │  ├─ preview_cache_worker.py
   │  ├─ update_checker.py
   │  ├─ update_check_worker.py
│  ├─ formats/
│  │  ├─ __init__.py
│  │  ├─ registry.py
│  │  ├─ common.py
   │  │  ├─ html_md.py
   │  │  ├─ fb2.py
   │  │  ├─ docx_fmt.py
   │  │  ├─ cbz.py
   │  │  └─ zip_safety.py
   │  ├─ text_rules/
   │  │  ├─ __init__.py
   │  │  ├─ rule_engine.py
   │  │  ├─ rule_examples.py
   │  │  ├─ rule_models.py
   │  │  ├─ rule_preview.py
   │  │  ├─ source_resolver.py
   │  │  ├─ structure_parser.py
   │  │  └─ step_handlers.py
   │  ├─ thumbnail_tasks.py
   │  ├─ thumbnail_worker.py
   │  ├─ text_cover.py
   │  ├─ video_frame.py
   │  └─ worker.py
   └─ ui/
      ├─ __init__.py
      ├─ web_window.py
      ├─ web_bridge.py
      ├─ web_scheme.py
      ├─ web/
      │  ├─ index.html
      │  ├─ css/
      │  │  └─ app.css
      │  └─ js/
      │     ├─ app.js
      │     ├─ text_rules.js
      │     └─ qwebchannel.js
      ├─ models/
      │  ├─ __init__.py
      │  └─ resource.py
      ├─ resources/
      │  ├─ __init__.py
      │  ├─ assets.py
      │  ├─ font_runtime.py
      │  ├─ layout_config.py
      │  └─ styles.py
      └─ viewmodels/
         ├─ __init__.py
         └─ library_viewmodel.py
```

## 3. 每个代码组件的用处介绍

### 3.1 入口与运行目录
- `src/main.py`：应用入口；在创建 `QApplication` 前设置 `AA_ShareOpenGLContexts` 并注册 `app://` 自定义 scheme，随后创建 Qt 应用并启动 WebEngine 主窗口 `WebAppWindow`（`--check-pymupdf` 自检分支保留）。
- `src/tests/test_rule_engine.py`：Text 规则引擎回归测试（步骤提取、`loop_inline` 单行多捕获、行范围 warning、默认标题链剥 `Title:`/`标题：`、回退链、非法正则容错）。
- `src/tests/test_rule_preview.py`：Text 规则预览回归测试（自动样本、规则链回退、非法正则失败、空目录无样本）。
- `src/tests/test_text_rule_structure_parser.py`：Text 规则结构解析测试（嵌套括号、括号外分隔符、样本格式分组）。
- `src/tests/test_scan_pdf_degrade.py`：PDF 后端降级容错回归测试（PyMuPDF 不可用时的聚合 warning 与入库行为）；Library 扫描进度 `total=0` busy 语义；comic/text 扫描断言真实 total。
- `src/tests/test_repository_orphan_cleanup.py`：根目录删除 LIKE 通配符误伤回归；整型设置非法值回退/越界 clamp（BUG-6，网格列数回落为自动 0、缓冲回落为 2），`scan_depth`/`text_preview_chars` setter 与 getter 共用归一化；添加根目录不使标签目录失效、移除根目录仍失效（OPT-3）。
- `src/tests/test_repository_single_row.py`：按 `resource_id` 单行查询图书/漫画与列表记录逐字段一致、缺失源文件的行仍返回、未知 ID 返回 None，`EXPLAIN QUERY PLAN` 命中索引（低-5）。
- `src/tests/test_library_scan_incremental.py`：Library 增量扫描与 `hash_strategy` 分级指纹（未变跳过、touch 强制更新、缺缩略图重处理、COALESCE 保留指纹，以及这两条重处理路径保留书籍手动标签与阅读状态；进度回调抛出 `TaskCancelled` 时扫描在文件之间停止、已写入保留且不执行缺失清理）；`ScanRequest.roots` 使用 `LibraryScanRoot`。
- `src/tests/test_text_scan_incremental.py`：Text Novel 同名 sidecar 扫描回归；覆盖 webp/png/jpg/jpeg 优先级、非同名忽略、无封面/坏图 warning、自动封面增删改、TXT 未变时封面仍刷新、有效 manual 不被扫描覆盖；以及默认标题剥 `Title:`、改规则后窄更新、`series` 独立持久化且不写入标签。
- `src/tests/test_text_novel_sort.py`：Library/Text Novel 排序回归；覆盖原十档字段及小说系列升降序、空字段自然顺序、稳定兜底、非法设置回退、主页与合集分键持久化、书籍合集加入时间升降序，以及小说启动时从指纹回填 `file_mtime`。
- `src/tests/test_root_scan_strategy.py`：目录级扫描策略回归（旧库 `scan_strategy` 列迁移、Library/Text per-root 覆盖与全局回退、漫画 snapshot/full 旁注刷新、`set_root_scan_strategy` 合法性与 repository 默认值）。
- `src/tests/test_scan_summary_fields.py`：扫描摘要字段对齐回归（comic 计入新增、别名键、冲突 `incoming_path`）。
- `src/tests/test_image_folder_book_import.py`：总书库图片文件夹书籍回归；覆盖深度与资格边界、八类图片扩展、自然序首图、内部单文件抑制、同名冲突、目录快照跳过、手动封面、失效/不可访问根清理、旧库迁移及缩略图重建。
- `src/tests/test_text_encoding.py`：TXT 编码探测回归（GBK/GB18030、UTF-8 BOM、简/繁偏好、低置信双候选、规则预览 `detectedEncoding`）。
- `src/tests/test_missed_cleanup.py`：启动时清理遗留 `is_missing=1` 行；确认无 Missed 恢复 API；扫描缺失清理遇 `PermissionError` 时保留记录并记日志、真正删除的文件仍被清理。
- `src/tests/test_comic_preview_pipeline.py`：漫画快扫占位与后台并行补图回归测试（占位复制、压缩替换、原图删除、超大图降采样、排序顺序、GIF/BMP/TIFF 入库与 GIF 首帧封面）。
- `src/tests/test_comic_video_scan.py`：实验性漫画视频扫描回归；覆盖开关开/关、任意层级与纯视频文件夹入库、标题重名补父目录名且重扫稳定、未变跳过与改文件后清封面、关闭时冻结不删除、重新开启后恢复缺失清理、视频不参与漫画同名冲突、`count_catalog` 拆分 `videos`、视频独立排序（含 `duration_asc`/`duration_desc` 持久化与非法值回退 `folder_name_asc`）与 `update_comic_video_metadata` 往返、旧 CBZ 行回填 `media_kind`、漫画排序归一化拒绝时长档。
- `src/tests/test_video_frame_fallback.py`：首帧提取降级回归；源缺失/路径为空/目录/无 Qt 应用时返回 `ok=False` 而不抛异常，输出强制 `.webp`；真实解码依赖媒体样本，走本地手动验收。
- `src/tests/js/test_comic_video_segment.js`：以 Node `vm` 与最小 DOM 假件执行生产 `app.js`；覆盖视频时长/分辨率格式化、16:9 网格度量、开关关闭时无分段按钮、漫画页分段计数与切换、视频分段专属排序档位（时长两档置首、默认仍文件名 A-Z、时长请求只走 `setComicVideoSort`）、合集详情不出现分段、合集混排网格仅视频卡带 `VIDEO` 角标（漫画卡片无角标、不泄漏 `COMIC_FOLDER`/`COMIC_VIDEO` 合成类型名）、视频卡占位/角标/时长/双击路由、详情面板时长与分辨率、侧栏 `videos` 计数文案。
- `src/tests/qa_comic_video_webengine.py`：独立离屏 Qt WebEngine 验收；临时库含 1 漫画 + 3 视频（12:34 / 1:32 / 无时长），检查开关关闭时无分段、开启后双皮肤 1100/740/600px 的 16:9 卡片比例、时长角标、补帧占位、横向溢出、文件名排序与时长升降序（无时长行固定垫底）、设置页实验性拓展（真实开关 + 两张即将推出 + 冻结提示），以及漫画合集混排网格中仅视频卡带 `VIDEO` 角标且不出现分段按钮；可用 `--shots` 导出截图。
- `src/tests/test_cover_grid_settings.py`：封面选中边框归一化（颜色默认空字符串表示跟随皮肤）与 Repository 偏好持久化；`ui_defaults_migration_v1` 只改旧默认值且只跑一次（含 Text Novel Grid/List、Text 规则预览高度/窗口尺寸/预设、随机推荐密度，以及原八项空绑定和新增五项默认快捷键的合法值、冲突、清除、旧配置兼容与重启持久化）；已不再依赖旧 Widgets 页。
- `src/tests/test_web_bridge_smoke.py`：漫画规则扩展覆盖无预览保存与成员重算、旧令牌不阻塞最新配置、空条件/关闭方式校验及书籍/小说预览要求隔离；Web Bridge / scheme / Text Rules CRUD 冒烟；`NAV_ITEMS` 含图书馆/书籍合集/文本小说/小说合集/漫画/漫画合集/随机推荐/标签管理；验证 Library/Text Novel 排序与系列 payload、持久化、搜索保序及 sort 事件，以及推荐、标签高亮与忽略名单、Quick Add、目录策略、更新、资源格式、合集、漫画、`.imgfolder` 打开路径/角标和 UI 皮肤热切换入口；`saveTextRules` 的 `scanned` 如实反映宿主是否接受扫描；标签/收藏/合集 CRUD 只推受影响资源族且 `partial: true`、网格载荷不含 `info`、详情仍带预览；调用 Node 夹具 `test_interaction_refresh.js`。
- `src/tests/test_collection_rules.py`：集合规则来源原名与元数据字段匹配、漫画来源文件路径子树匹配、v1/v2 兼容、旧库系列/标签迁移、三类隔离、空值/逐项标签语义、手动/规则双来源、排除生命周期、两种关闭方式、手动/批量标签即时重算及原子回滚、扫描后重算/失败隔离回归。
- `src/tests/test_author_archive.py`：临时 SQLite 作者归档回归；覆盖跨路径、单本、空作者、复用与两类冲突、作者变更和扫描范围、手动成员与排除、关闭两种方式、受管操作保护、预览过期、Bridge 定向缓存及写入失败整批回滚。
- `src/tests/qa_author_archive_webengine.py`：独立离屏 Qt WebEngine 验收；用临时库检查 Glass/Vaporwave 1100/740/600px 的配置入口、键盘可达性、横向溢出和预览，可选导出截图，不连接真实书库。
- `src/tests/qa_tag_scroll_webengine.py`：独立离屏 Qt WebEngine 验收；以临时书库检查 Glass/Vaporwave 标签目录在返回按钮、后退快捷键、侧栏切页后的滚动恢复，以及排序与资源范围变化后的复位。
- `src/tests/qa_tag_highlight_webengine.py`：独立离屏 Qt WebEngine 验收；以临时书库检查标签高亮的取色预览、写入/回滚、复用/删除、键盘焦点，以及 Glass/Vaporwave 在 1100/740/600px 的卡片与菜单布局。
- `src/tests/qa_search_shortcuts_webengine.py`：独立离屏 Qt WebEngine 验收；以临时书库在 Glass/Vaporwave 中发送真实按键，验证搜索聚焦全选、清空、三类资源主页切换及不可搜索页静默无效果。
- `src/tests/test_tag_management.py`：标签 Repository 回归；覆盖旧漫画表迁移、漫画扫描保留标签、三类范围组合、缺失资源排除、资源内标签去重、非法 JSON、中文拼音与英文大小写排序、`#` 置尾、正逆序和漫画标签增删。
  - 高亮扩展覆盖旧库默认空配置、标签原名精确匹配、颜色跨启动保存、暂时消失的标签、色块去重/删除和非法输入。
  - 忽略名单覆盖精确原名只从目录隐藏、大小写不同的标签仍在、详情和全量标签不受影响、高亮保留、重复忽略不改顺序，以及非法输入不写库。
- `src/tests/test_text_thumbnail_tasks.py`：Text Novel 设置页缩略图任务回归；覆盖清空受控 sidecar 缓存、清除封面状态、从当前同名图重建，以及有效 manual 封面不被重建覆盖。
- `src/tests/js/test_random_recommendations.js`：以 Node 内置 `vm` 和最小 DOM 假件真实执行生产 `app.js`；覆盖图书/小说/漫画推荐交互、缓存与响应式密度，以及 Library/Text Novel 的 Grid/List、排序下拉、可访问表头、小说主页系列列、封面列差异和书籍合集加入时间选项。
- `src/tests/js/test_cover_grid_metrics.js`：以 Node 内置 `vm` 执行生产 `app.js` 的网格度量；覆盖 1920/2560/3840 内容宽度下自动列数卡宽区间、固定列数封顶、最小卡宽限列、间距与带元信息行高、非法值回落自动，以及 `devicePixelRatio` 2 时卡宽不超过 360 设备像素和缩放百分比格式化。
- `src/tests/js/test_tag_management.js`：以 Node 内置 `vm` 和最小 DOM 假件执行生产 `app.js`；覆盖目录请求去重与旧响应丢弃、目录 click 调用 `openTag`、直接 `loadTagResources` 不发事件、标签详情、三类来源卡片、键盘/双击/右键路由、搜索禁用、范围至少一项（假 Bridge 先发 `settingsChanged` 再回调，贴合真实时序）、标签页前进/后退，以及目录滚动恢复与列表变化复位。忽略项覆盖右键菜单、失败不改目录、成功后保留滚动并聚焦相邻标签、打开中的其他详情不被重载，以及设置页取消忽略。
- `src/tests/js/test_shortcuts.js`：以 Node 内置 `vm` 执行生产 `app.js`；覆盖按键规范化/保留键、侧键录入与去重、统一动作路由、跨来源资源上下文、输入/模态/长按屏蔽、冲突录入与系列导航，以及新增搜索聚焦全选、清空防抖和旧回包拦截、不可搜索页静默处理、三类主页切换。
- `src/tests/js/test_quick_add.js`：以 Node 内置 `vm` 和最小 DOM 假件执行生产 `app.js`；覆盖单项快捷创建/Unicode casefold/成员调整，以及多资源多合集多 Tag payload、右键已选/未选分流、全控件提交锁、失败留窗、成功清选、滚动保持、显式表单标签和定向缓存回写。
- `src/tests/js/test_multi_select.js`：以 Node 内置 `vm` 执行生产多选状态机；覆盖单击、Ctrl、Shift、Ctrl+Shift、Ctrl+A、Ctrl+D、Ctrl+Space、Shift+Space、混合来源同 ID、同范围保留、排序换范围清空，以及退出详情后旧范围不可被快捷键重新选中。
- `src/tests/js/test_interaction_refresh.js`：阶段 D 交互与刷新；以 Node 内置 `vm` 和带 `getBoundingClientRect` 的 DOM 假件执行生产 `app.js`；覆盖部分推送合并、未触及当前页只刷新详情、当前页单选/多选保留与离页剔除、重挂载滚动恢复不被清空区夹零、漫画封面回退、标签范围切换回调/信号两种先后与快速连切、搜索/建议防抖与方向键/Enter/Esc/IME、Toast 上限与同文合并、列表实测行距与列类、网格设置即时重排。
- `src/tests/js/test_collection_rules.js`：漫画扩展覆盖无预览直接保存、预览后修改仍可保存、延迟旧预览、空条件禁用、关闭方式及失败重试；以 Node 内置 `vm` 和最小 DOM 假件执行生产编辑器；覆盖 v2 字段选择、字段变更后 token 失效、预览前禁存、分页载荷、关闭方式选择和取消排除，以及作者归档预览令牌与小说集合页定向缓存。
- `src/tests/js/test_ui_skin_hot_swap.js`：以 Node 内置 `vm` 和可控 stylesheet load/error 假件执行生产 `app.js`；覆盖 Glass/Vaporwave 预加载与原子双向切换、CSS 缓存、昼夜背景同步、路由/滚动/搜索/选择/弹窗保持及失败不持久化。
- `src/tests/test_comic_search.py`：漫画顶栏搜索回归（ViewModel title/path/info_text 过滤；UiBridge comic 与 comic_collections 总览 context 路由，PySide6 可用时跑 Bridge 集成）。
- `src/tests/test_collection_kinds.py`：合集 kind 隔离（book/text_novel/comic 互不混装）、跨类加入拒绝、小说成员从书籍合集剥离、收藏星标迁入默认「收藏」合集、删漫画清 `collection_comics`；覆盖单项成员事务及混合资源批量合集/Tag 的同名复用、幂等、预校验和真实 SQLite 异常整批回滚。
- `src/tests/test_library_viewmodel_search.py`：Library/Text 搜索与字段前缀建议回归。
- `src/tests/test_update_checker.py`：GitHub 更新检查回归（版本 normalize/compare、mock API 成功/404/有更新/已最新/网络错误）。
- `src/tests/test_app_paths.py`：运行时路径回归（dev 态 repo 根路径 vs Nuitka frozen 态 exe 同级 `img_preview`/`sql`/`Scan_error_logs`）。
- `src/tests/test_preview_cache_dir.py`：缩略图缓存目录解析、设置覆盖、migrate/rewire/switch、URI 改写边界与 cleanup 路径守卫。
- `src/tests/test_new_formats_import.py`：Library HTML/MD/FB2/DOCX 元数据与缩略图、zip 安全上限、CBZ 漫画扫描/失踪清理，以及读取缓存同源淘汰、30 天 TTL、旧 marker 升级和异常降级。
- `src/sql/.gitkeep`：运行数据目录占位，实际运行时生成 `library.db`、`scan_report.json`。

### 3.2 bookhub 包根
- `src/bookhub/__init__.py`：包标记与顶层命名空间；导出 `__version__`。
- `src/bookhub/app_paths.py`：运行时根目录与默认数据路径（`is_frozen`/`app_root`）；开发态 `{repo}/img_preview`、`src/sql`、`src/Scan_error_logs`；打包态 exe 同级 `img_preview/`、`sql/`、`Scan_error_logs/`。
- `src/bookhub/version.py`：应用 semver（`APP_VERSION`）与 GitHub Releases/API 常量（`Larliers/Simple-Book-library`）；已同步远端 `f821d35` 的 `v2.6.0` 版本，Git 交付记录见 `Agent-rule/logs/history/2026-10-04.md`。

### 3.3 国际化组件（bookhub/i18n）
- `src/bookhub/i18n/__init__.py`：国际化导出入口。
- `src/bookhub/i18n/language.py`：语言切换、词典加载、回退策略。
- `src/bookhub/i18n/locales/zh-cn.json`：中文文案键值表；含自动列数、描边颜色留空提示、页面缩放与重置文案；含随机推荐、标签管理、快捷键、单项/批量 Quick Add、集合规则字段选择与标签回滚提示；设置导航将路径与扫描合并命名；含 `text_novel.sort.*` 系列排序、`text.rules.step.loop_inline` 与 `sidebar.catalog_count` 全库收录计数、`sidebar.rename_title` 书架改名文案。

### 3.4 书库后端组件（bookhub/library）
- `src/bookhub/library/__init__.py`：后端模块导出入口。
- `src/bookhub/library/repository.py`：SQLite 读写中心；设置、书籍、合集、收藏、标签操作；`books.series` 与导入/手动保留/手动排除标签列由旧库启动迁移，既有文本标签作为保留基线，`tags_json` 始终为有效合并值；`upsert_book` 在载荷未带 `tags_json`/`status` 时于同一连接内沿用库中旧值，书籍重扫不再清空手动标签；`get_book_row_by_resource_id` / `get_comic_row_by_resource_id` 按索引单行读取，与 `list_books` / `list_comics` 共用列清单和行转换；网格列数 0 表示自动（默认）、视口缓冲 1-6 默认 2、卡片间距默认 18、选中描边颜色空字符串表示跟随皮肤，`_migrate_ui_defaults_v1` 一次性把恰好等于旧默认的四项改为新默认；合集成员/书籍所属合集查询只捕获 `sqlite3.Error`，写扫描日志后返回空列表；手动/批量标签写入与受影响资源规则成员变化同事务；文本小说作者预设按作者键批量归档并保留双来源和排除；Library/Text Novel 共用文件日期、标题、作者、标签、路径的稳定 SQL 排序，小说另支持系列，主页/合集分别持久化；快捷键持久化保留旧绑定并仅为缺失的新动作填默认键位；`count_catalog()` 一次聚合返回图书馆、文本小说和漫画的可见主页总数，三类都排除已标记缺失的记录；`sidebar_title` 缺省空字符串，`set_sidebar_title()` 去掉首尾空白和换行，超过 32 字拒绝且不写库；实验性视频排序走独立白名单 `COMIC_VIDEO_SORT_ORDERS`（含 `duration_asc`/`duration_desc`）与 `_normalize_comic_video_sort_order`，非法值回退 `folder_name_asc`，漫画排序仍只接受 mtime/name 四档；其余包含 Quick Add、缩略图、推荐、扫描策略和 UI 偏好。
  - 标签高亮以 `app_settings.tag_highlights` 存储原名到颜色的映射与当前书库自定义色列表，四种更新操作在单次事务内读写；隐藏标签记录保留，无需表迁移。
  - 标签目录忽略名单以 `app_settings.ignored_tags` 存储精确原名数组，缺省为空且不建表；`ignore` / `restore` 在单次事务内读写。该名单只过滤 `get_tag_catalog`，不改 `tags_json`，也不写入文本小说每本的 `hidden_tags_json`。
- `src/bookhub/library/scanner.py`：目录扫描与文件过滤；Library 单次 `os.walk` 同时入库 PDF/EPUB/HTML/MD/FB2/DOCX 与 `.imgfolder` 图片书，文件书载荷不携带 `tags_json`/`status` 以保留用户标签与阅读状态，候选限定根下 1～`scan_depth` 层、无子目录、至少 3 图且图片严格多于其他文件，目录快照采用直接文件名/size/mtime_ns，自然序首图写 `cover_image_path`，失去资格删除记录与关联，根遍历失败不清理；三类缺失清理经 `_source_missing` 只把 `FileNotFoundError`/`NotADirectoryError` 视为丢失，其余 IO 错误记日志并保留记录；Comic 入库叶子图片文件夹与 CBZ（分别写 `media_kind=image_folder|cbz`）；Text 为 TXT 并复用 `text_cover.py` 完成同名 sidecar 选择、指纹和缓存，有效 manual 优先、损坏图 warning 降级；每次扫 TXT 都用当前根 `rules_json` 重抽 title/author/series/tag，系列独立写库，文件+封面未变只窄更新元数据，指纹或封面变了才整本 upsert；导入标签与手动意图合并，不把 `series:` 写入 `tags_json`；文本入库写入 `file_mtime`；其余包含目录策略、漫画快照/full、同名冲突、失踪清理、文本编码和进度语义。实验性视频：`include_videos` 开启时 `_scan_videos_for_root()` 在漫画根下 ≤`max_depth` 收集视频文件、每个文件一行（`media_kind=video`、无 `cover_image_path`、`image_count=0`），标题取文件名 stem、同根重名补父目录名（`01 · 第01话`）再退序号，且按路径复用已存标题保证重扫稳定；`size:mtime` 快照未变且封面有效时跳过，文件变化清空旧封面并计入 `comic_thumbnail_enqueued_count`；关闭开关时 `_remove_missing_comics_in_scope` 跳过视频行（冻结语义），重新开启才恢复缺失清理。
- `src/bookhub/library/text_cover.py`：Text Novel 同名封面的共享服务；按 `.webp/.png/.jpg/.jpeg` 选择同 stem 图片，计算路径+size+mtime_ns 指纹，并生成 360×540 以内 WebP 缓存，供扫描与设置页重建任务复用。
- `src/bookhub/library/text_encoding.py`：TXT 统一读入；`DecodeResult` / `detect_and_decode`；UTF-8 优先，64KB 样本经 charset-normalizer 按 `text_encoding_preference`（简/繁/自动）排名；简体永不选 Big5，繁体优先 Big5；低置信时 GB18030↔UTF-8 双候选回退。
- `src/bookhub/library/data_paths.py`：缩略图缓存目录解析；默认经 `app_paths.default_preview_dir()`（dev：`img_preview/`，打包：exe 同级）；空/相对/不可写路径回退默认；`preview_cache` 模式枚举。
- `src/bookhub/library/formats/`：新格式解析与封面提取；`registry.py` 是 Library 格式支持、元数据提取与缩略图生成的单一注册入口（延迟导入）；其余 `html_md`/`fb2`/`docx_fmt`/`cbz`/`zip_safety`/`common` 提供具体实现。Library 用内嵌图或标题占位卡；Comic CBZ 取包内首图，`prepare_cbz_for_external_viewer` 将全部页解压到 `preview/comic/read/` 供外部看图，并以不含明文源路径的 v2 marker 记录来源/mtime/最近访问：当前缓存成功后立即淘汰同源旧 token，其他直接子目录按 30 天 TTL 清理，兼容旧纯 mtime marker；docx/fb2.zip/cbz 经成员数与未压缩体积上限防 zip bomb。
- `src/bookhub/library/preview_paths.py`：预览图目录结构与路径构建服务（`resource_type + variant`）。
- `src/bookhub/library/preview_cache_migrate.py`：缓存目录 migrate（先 staging 复制、碰撞校验、再 URI 改写）/ rewire_only / switch_only；拒绝迁移到旧缓存的子目录；`safe_unlink_under_preview` 供所有 cleanup 守卫。
- `src/bookhub/library/preview_cache_worker.py`：后台线程执行缓存目录变更，避免大目录复制卡 UI。
- `src/bookhub/library/update_checker.py`：GitHub `/releases/latest` 请求（stdlib urllib）、semver 归一化/比较、`check_for_update()` 返回 `update_available|up_to_date|error` JSON 形字段。
- `src/bookhub/library/update_check_worker.py`：`UpdateCheckWorker(QThread)` 后台执行更新检查并通过 `result_ready` 信号回传 JSON，避免阻塞 WebEngine UI 线程；不再覆盖 `QThread.finished`，宿主借原生 `finished` 执行 `deleteLater`。
- `src/bookhub/library/metadata.py`：元数据提取与缩略图生成（WebP，`file://` 路径）；`extract_metadata_by_extension` / `build_thumbnail_by_extension` 显式分派 PDF/EPUB/HTML/MD/FB2/DOCX；`extension_lower` 识别 `.fb2.zip`；`compute_fingerprints` 按策略分级读盘（`size_mtime` 仅 stat、`quick` 前 4MB、`sha256` 整文件）；`build_metadata_tags` 不再把 author/publisher/language 拼进 `tags_json`。
- `src/bookhub/library/collection_rules.py`：独立集合规则匹配器；v2 条件新增 `field`，v1 自动按来源原名读取；按 Book/Text/Comic kind 限定已存字段，支持五种操作符、逐条件大小写、空值拒绝和标签逐项匹配，不复用 Text Rules。漫画另有 `source_path`，对已入库 `path` 做现有操作符匹配，比较前把 `/` 与 `\` 视为同一分隔符；书籍和文本小说不能使用该字段。
- `src/bookhub/library/models.py`：扫描/任务的数据结构定义（含 `TaskCancelled`：由 worker 进度回调抛出、在文件之间停止后台任务；含 `LibraryScanRoot`/`ComicScanRoot`/`TextScanRoot` 可空 `scan_strategy`；`resolve_library_hash_strategy` / `resolve_comic_scan_strategy`——总开关关时忽略根覆盖、开时 NULL 继承全局）；`IMAGE_FOLDER_BOOK_EXTENSION=.imgfolder`；`ScanResult.to_summary()` 输出图片书识别/新增/更新/失效移除指标及历史别名键；`ComicScanRequest.scan_strategy` 全局默认 `snapshot`；`TextScanRequest.hash_strategy` 默认 `quick` 并携带 `encoding_preference`；`ComicScanRequest.title_conflict_policy` / `encoding_preference`；`COMIC_IMAGE_EXTENSIONS` 含 jpg/png/webp/gif/bmp/tif/tiff。实验性视频扫描：`COMIC_VIDEO_EXTENSIONS`（mp4/mkv/webm/mov/avi/m4v/wmv/flv，gif 仍按图片页）、`COMIC_MEDIA_KIND_IMAGE_FOLDER|CBZ|VIDEO` 与 `normalize_comic_media_kind()`（未知值回退 `image_folder`）、`format_media_duration()`（`12:34` / `1:00:12` / 未知 `--:--`）、`ComicScanRequest.include_videos`（默认关）与 `ScanResult.comic_video_detected_count` / `comic_video_added_count` / `comic_video_updated_count`。
- `src/bookhub/library/media_sanitizer.py`：封面图消毒；GIF/多帧图 `seek(0)` 后转 RGB PNG。
- `src/bookhub/library/text_rules/rule_models.py`：Text Novel 规则模型（`ImportRule`/`RuleStep`/`RuleContext`/`RuleResult`，含预览 warning 字段）。
- `src/bookhub/library/text_rules/rule_engine.py`：规则执行器与规则链回退（`apply_rule`、`apply_rule_chain`），透传步骤 warning。
- `src/bookhub/library/text_rules/source_resolver.py`：规则 source 解析（`filename`/`stem`/`txt_first_line`/`txt_head_text` 等）。
- `src/bookhub/library/text_rules/structure_parser.py`：Text 规则结构解析；支持嵌套括号块解析、括号范围过滤、括号外分隔符结构签名与多样本格式诊断分组。
- `src/bookhub/library/text_rules/step_handlers.py`：规则步骤处理（文本清洗、文本删除、split、多分隔符取段、分隔范围拼接、单行/范围行提取、删除前/后 N 行、分界线截取、按行循环提取 `loop_lines`、单行内循环提取 `loop_inline`、嵌套感知括号提取/删除、regex_extract 等）。
- `src/bookhub/library/text_rules/rule_preview.py`：Text 规则预览辅助；查找首个 TXT 样本、经 `text_encoding`（按偏好）读取首行/开头文本并复用规则链执行预览；样本载荷含 `detected_encoding` / `encoding_confidence`。
- `src/bookhub/library/text_rules/rule_examples.py`：默认规则链示例；无自定义 title 时注入的默认标题链先剥 `Title:`/`Title：`/`标题：`/`标题:`，否则完整首行 trim，再文件名 `《》` 与 stem，不再默认 `take_after_text("T")`。
- `src/bookhub/library/text_rules/rule_catalog.py`：Text Rules Web 元数据目录（fields/sources/step 分类与参数表单、内置模板、常用正则、帮助章节）；行处理含 `loop_lines` 与 `loop_inline`；`describe_step_catalog()` 供 Bridge 下发。
- `src/bookhub/library/worker.py`：扫描任务线程包装；汇总 Library/Comic/Text 后、写报告前按 scope 原子重算已启用集合规则并写 `collection_rules` 统计；规则失败保留扫描结果、回滚本轮规则成员变更并写 warning/错误日志；进度回调检查 `isInterruptionRequested`，被中断时抛 `TaskCancelled` 并静默结束，不写报告、不重算规则；其余负责根策略、扫描参数和进度透传。
- `src/bookhub/library/thumbnail_tasks.py`：Library/Comic/Text Novel 缩略图清理与重建任务实现；`.imgfolder` 首图先消毒为首帧再生成 420×620 边界 WebP，Library 重建保留有效 manual，否则只使用数据库 `cover_image_path`；cleanup 仅 `unlink` `preview_dir` 内路径；Text Novel 清空时清除封面来源/指纹，重建时保留有效 manual 并从当前 sidecar 恢复；漫画 `cover_fingerprint` 以 `manual:` 开头时跳过 regenerate；漫画重建线程池退出时 `cancel_futures`，取消后不再等待排队任务；`resolve_comic_open_path()` 解析漫画外部打开路径（`media_kind=video` 直接返回视频文件本身，不返回首帧图）。实验性视频分流：`media_kind=video` 的行走 `render_video_first_frame()`（QtMultimedia 取首帧并按需降采样存 WebP），在主线程串行执行、单条超时跳过，成功后写 `thumbnail_path` + `duration_ms`/分辨率，失败仍尽量写入时长分辨率并保留占位卡；`cleanup_comic_thumbnails` 对视频行按视频路径推导缓存名清理。
- `src/bookhub/library/video_frame.py`：实验性视频首帧提取；`extract_video_frame(video_path, output_path, timeout_ms=4000)` 用 `QMediaPlayer + QVideoSink + QEventLoop + QTimer` 抓首帧，长边压到 1280 内并保存 WebP（缺 WebP 写出时回退 PNG），同时返回 `duration_ms` 与源分辨率；无 Qt 应用、源缺失、损坏或不支持编码一律返回 `VideoFrameResult(ok=False, reason=...)`，绝不向上抛异常；`qt_multimedia_available()` 供降级判断。依赖 PySide6 自带 FFmpeg 后端插件，不新增运行时依赖。
- `src/bookhub/library/thumbnail_worker.py`：缩略图任务线程包装；构造时可注入 `preview_dir`，按 `library|comic|text_novel` scope 分派 cleanup/regenerate；进度回调支持中断取消。
- `src/bookhub/library/error_logs.py`：扫描/冲突日志读写；目录经 `app_paths.default_log_dir()`（dev：`src/Scan_error_logs/`，打包：exe 同级）。

### 3.5 UI 主组件（bookhub/ui）
- `src/bookhub/ui/__init__.py`：UI 包导出入口。
- `src/bookhub/ui/web_window.py`：当前主窗口 `WebAppWindow`；负责 WebEngine、主题底色/缩放、扫描/缩略图/缓存迁移/更新、原生目录与封面选择、资源删除及设置写库；扫描、缩略图、缓存迁移三类任务经 `_reject_if_busy` 互斥，`start_scan` 返回是否真正启动；`closeEvent` 隐藏窗口后中断运行中的 worker 并各等待最多 5 秒；`web_zoom_factor` / `reset_web_zoom` 供前端读取缩放并一键回到 100% 且立即持久化；`scanDepth`、`textPreviewChars`、`comicPageSize`、`viewportBufferScreens`、`gridColumns` 均把原值交给 Repository 单一归一化，不在 Qt slot 预先 `int()`；扫描、移除根目录和资源删除同时发出标签目录失效信号，添加根目录只使推荐失效（新根尚无资源，扫描完成后再失效标签）；漫画重载类设置只推漫画/漫画合集两页；手动编辑书籍/小说封面时标记 `cover_source=manual`；`ShortcutWebView` 统一转发鼠标 Back/Forward 并阻止网页历史导航。
- `src/bookhub/ui/web/js/app.js`：单一 SPA 壳；`handleResourcesChanged` 合并 `partial` 推送，未触及当前页时只刷新详情/标签页/推荐，触及时由 `reconcileSelectionAfterPartialPush` 保留单选与多选；`attachVirtualWindow` 恢复滚动前先同步一次撑开占位，避免清空区把滚动夹为 0；漫画封面 `coverFallback` 回退一次；标签范围刷新只由 `handleSettingsChanged` 负责，强制加载绕过 `tagLoading`；搜索 300ms / 建议 120ms 防抖，`handleSearchKeydown` 处理方向键、Enter、Esc 并跳过输入法组字；`showToast` 最多 3 条、同文合并为 ×N、按类型着色；列表 `measureTableRowStride` 实测行距并按皮肤缓存，单元格带 `col-*` 列类与悬浮全文；网格列数/间距/缓冲变更即时重排当前页；封面网格支持自动列数，最大卡宽为 `min(240, 360 / devicePixelRatio)`，固定列数同样封顶，间距读设置；`applyCardStyleVars` 注入间距与选中描边 CSS 变量；网格封面 lazy 加载、缓冲默认 2 屏；`devicePixelRatio` 变化时显示右上角缩放百分比与重置，设置页显示当前缩放，Ctrl+0 重置为 100%；集合规则设置页与右键弹窗共用逐条件字段编辑器，变更字段使旧预览失效；漫画规则预览可选，有效配置可直接保存并提示建议预览，书籍/小说仍先预览；小说集合目录与设置页共用作者自动归档组件，提供分页预览、冲突和关闭方式，并引导受管集合操作；标签目录与详情分别记忆滚动位置，返回目录及侧栏切页恢复，列表变化后复位；文本小说主页 List 第四列为系列、小说合集保留路径；Glass/Vaporwave 通过目标 CSS 预加载和原子启用实现无刷新热切换；侧栏 `#brandCatalog` 在启动和资源推送时用 `catalogCounts` 渲染全库收录句，推送缺该字段时保留上次数字，搜索不触发重算；`#brandTitle` 点击打开改名窗口，`sidebarTitle` 非空时覆盖默认文案，空白恢复 `sidebar.title`；实验性视频分段用专属排序选项（时长两档置首、默认仍文件名 A-Z，切换只调 `setComicVideoSort`），`formatBadgeLabel` 优先按 `mediaKind=video` 返回 `VIDEO` 并让带 `mediaKind` 的漫画行提前返回空，`buildCoverSlot` 第三参数可传布尔或现成标签字符串，`renderGrid` 借此给合集混排网格中的视频卡补角标；其余含 Library/Text/Comic 页面、排序、多选、Quick Add、标签、快捷键、推荐、搜索、主题和任务交互。
  - 搜索与导航快捷键复用现有动作分发器；Ctrl+F 聚焦并全选当前页搜索，Ctrl+Shift+F 清空并刷新，Alt+1/2/3 进入三类资源主页。搜索请求和建议使用序号拒绝旧回包，切页取消待执行防抖；设置中均可重新绑定。
  - 标签目录复用右键菜单进行预设/自定义文字卡片高亮；原位更新、失败回滚、菜单内预览/色块删除与 Shift+F10/Esc 焦点管理均不重载目录。同一菜单可忽略精确原名；成功后重拉目录并保留滚动，焦点落到相邻标签。设置侧栏在自动归档后提供忽略名单，只支持取消忽略。
- `src/bookhub/ui/web/js/text_rules.js`：Text Rules 宽屏遮罩三栏编辑器（字段/规则链/步骤/预览）；防抖单样本预览、多样本预览、内置模板、用户预设、常用正则与帮助抽屉；经 Bridge 读写 `rules_json`。`renderTextRulesPanel()` 仅在 `openTextRulesPanel` 打开时构建一次性外壳（`.tr-overlay`/`.tr-host`/header/footer，带入场动画）；此后所有编辑（字段切换、规则/步骤增删移动、source/类别/类型 change、模板/预设）改调用 `renderTrBody()` 仅重建 `.tr-body` 三栏内容并保存/恢复各栏 `scrollTop`，不再重播入场动画；`installTrWheelGuard` 在 host 上拦截落在 `<select>` 的滚轮事件（Windows 悬停滚轮会静默改变原生 select 值并触发 change），`preventDefault` 后手动转发 `deltaY` 给 `.tr-col`/`.tr-drawer-body`，修复滚动时误触发全量重建导致的「白屏/像整页重载」；预览 diag 展示 `detectedEncoding` 与置信度。
- `src/bookhub/ui/web_bridge.py`：`UiBridge(QObject)` 前后端桥；`push_resources(pages=...)` 按 `RESOURCE_PAGE_FAMILIES`（书库+书籍合集、文本小说+小说合集、漫画+漫画合集）定向推送并标记 `partial`，标签/收藏/合集 CRUD 均走 `_family_pages` / `_collection_push_pages`，`setPageSort` 不推送；网格载荷不含 `info`（`include_info` 仅详情），封面不逐项 `is_file`（合集卡片保留），漫画给 `cover`+`coverFallback`；`_find_book_row` / `_find_comic_row` 走 Repository 单行查询；`getZoomFactor` / `resetZoom` 转发宿主页面缩放；`getCollectionRule` 另返回 `availableFields`，预览/保存接口承载 v2 条件，漫画按数据库 kind 允许无令牌直接保存当前配置并重算，书籍/小说仍用 canonical + preview token 拒绝过期保存；作者归档增 `getArchivePresets/previewArchivePreset/saveArchivePreset` 并以令牌和数据库快照校验、定向回写小说集合页；集合卡片摘要、人数和封面候选批量读取；资源 payload 含小说系列，单项标签失败时提示事务回滚；`getBootstrap` 与每次 `push_resources`（含 partial）附带 `catalogCounts`，搜索筛选不改写该全库计数；设置载荷含 `sidebarTitle`，`setSidebarTitle` 成功后推送 settings；其余包括批量/单项 Quick Add、推荐、设置/扫描、资源 CRUD 与 Text Rules。
  - `updateTagHighlight(payloadJson)` 返回 `{ok,error,config}`；成功发出包含 `tagHighlights` 的 settings 更新，SQLite 失败返回 `save_failed`，标签目录按原位状态回写。
  - `updateIgnoredTags(payloadJson)` 返回 `{ok,error,tags}`；成功发出包含 `ignoredTags` 的 settings 更新。空白标签返回 `invalid_tag`，无法解析的 JSON 返回 `invalid_action`，SQLite 失败返回 `save_failed`。
- `src/bookhub/library/repository.py`：集合表增量迁移规则列及作者预设 `archive_preset/archive_key` 唯一归属；成员表记录 manual/rule 双来源并维护 Book/Comic 排除表；预览、保存、成员重算、关闭转换和排除恢复均走 SQLite 事务；作者预设在文本扫描批量重算、单独作者字段写入时即时重算，启用期间保护受管操作，关闭保留排除；Quick Add/批量加入固定记为手动来源并清同合集排除。
- `src/bookhub/ui/web_scheme.py`：`app://` 自定义 URL scheme；`register_app_scheme()`（须在 QApplication 前调用）、`to_local_path()`（`file://`/裸路径归一化）、`AppSchemeHandler`（`app://app/*` 服务 `web/` 静态资源含 woff2 字体；`app://img/x?p=` 仅服务白名单封面图，越权拒绝）。
- `src/bookhub/ui/web/index.html`：玻璃拟态 UI 骨架（侧栏含 Import Books、可点击的 `#brandTitle` 与品牌区 `#brandCatalog` 收录计数、顶栏/主区/详情栏/遮罩/toast/右键菜单挂载点）；公共 `base.css` 常驻，初始 Glass link 以 `data-skin-link/data-skin` 标记并由 `app.js` 与 Vaporwave 缓存原子切换；`data-ui-skin` + `data-theme` 双轴，`#vwSceneMount` 供蒸汽波背景层。
- `src/bookhub/ui/web/fonts/`：蒸汽波 Web 字体（Sora/Space Mono woff2 + OFL.txt）；`skins/vaporwave/fonts.css` 以从皮肤目录返回三级的相对 URL 解析为 `app://app/fonts/*`，不依赖 CDN。
- `src/bookhub/ui/web/css/base.css`：布局/结构/动画（无 skin 色板）；`.app-shell` 侧栏与详情栏宽度用 `clamp()` 随屏宽放大；缩放百分比提示（底部居中，`zoomIndicatorIn` 动画保留水平居中）与设置页缩放行的结构样式；集合规则五控件条件行在 740px/600px 逐级降为单列，设置双栏降单栏；作者归档控制、分页预览和集合角标共用结构，窄屏降栏；Glass/Vaporwave 由各皮肤色板提供视觉变量。实验性视频分段结构：`.video-grid` / `.video-card` / `.video-frame`（`aspect-ratio: 16/9` + `object-fit: contain`）/ `.video-badge` / `.video-duration` / `.video-play` / 补帧与失败占位、`.comic-segment`、设置页 `.experimental-card`、`.experimental-soon-badge` 与 `.experimental-freeze-note`。
  - 标签名称卡片与右键色盘的共享结构在此定义；高亮底色混合当前皮肤背景，卡片不绘制边框或内阴影，名称文字沿用原色，圆点与数量不变。忽略名单行与名称共用同一基础样式，长标签名可换行，取消按钮不把设置卡撑出横向滚动。
- `src/bookhub/ui/web/css/app.css`：legacy 入口，`@import` glass bundle（兼容旧引用）。
- `src/bookhub/ui/web/css/skins/glass/tokens.css`：玻璃拟态 day/night CSS 变量。
- `src/bookhub/ui/web/css/skins/glass/components.css`：玻璃拟态组件样式；`.main-stage.glass` 实色底不做实时模糊；网格间距与选中描边读 CSS 变量（缺省为皮肤蓝）；详情封面与文字 `clamp()`，2560 断点放大导航；列表 `table-layout: fixed` 与单行省略、建议项 `.active` 高亮、Toast 类型色与 ×N 徽标；含资源多选勾选标识、批量面板/分组弹窗/选中合集态，以及标签、推荐、快捷键和焦点样式；`.brand-catalog` 沿用副标题弱色与 12px，行高 1.45 并允许换行；`.brand-title` 作为按钮时去掉默认边框、内边距和底色。
- `src/bookhub/ui/web/css/skins/vaporwave/fonts.css`：蒸汽波 @font-face，五个 `../../../fonts/` URL 从 `css/skins/vaporwave/` 正确解析到 `web/fonts/` 本地 woff2。
- `src/bookhub/ui/web/css/skins/vaporwave/tokens.css`：蒸汽波 day/night token（Sora/Space Mono 语义变量）。
- `src/bookhub/ui/web/css/skins/vaporwave/background.css`：vw-scene 大气渐变 + CRT 扫描线（已移除太阳/动态透视网格）；night 子选择器微调。
- `src/bookhub/ui/web/css/skins/vaporwave/layout.css`：蒸汽波 z-index 层叠（不改生产 grid）。顶栏单独为 6，搜索建议因此画在主区和详情栏之上；侧栏、主区、详情栏仍为 1。
- `src/bookhub/ui/web/css/skins/vaporwave/components.css`：蒸汽波组件重皮肤；与 Glass 同步网格间距/选中描边变量（缺省为霓虹青）、详情区 `clamp()` 与 2560 断点，以及列表固定布局/单行省略、建议项高亮、Toast 类型色与徽标；搜索建议面板使用 `--bg-1` 实色底，页头不会透出，且不启用 backdrop-filter；与 Glass 保持资源多选勾选标识、批量弹窗/分组/选中合集、标签、推荐及快捷键结构一致，使用霓虹焦点描边与 Space Mono；`.brand-catalog` 沿用副标题的等宽弱色，行高 1.45 并允许换行；`.brand-title` 作为按钮时只清底色，保留标题渐变。
- `src/bookhub/ui/web/js/qwebchannel.js`：Qt 官方 `qwebchannel.js` 原样内置（从 Qt 资源导出）。
- `requirements-dev.txt`：开发/测试依赖（`pytest==8.3.5`）；运行依赖仍见根目录 `requirements.txt`。

### 3.6 UI 数据模型（bookhub/ui/models）
- `src/bookhub/ui/models/__init__.py`：模型包入口。
- `src/bookhub/ui/models/resource.py`：UI 层 `ResourceItem` 资源模型，包含文本小说系列以贯通主列表 ViewModel 与 Bridge payload。

### 3.7 UI 资源组件（bookhub/ui/resources）
- `src/bookhub/ui/resources/__init__.py`：资源包入口。
- `src/assets/app_icon_bookcase.svg`：书柜主题应用图标源文件。
- `src/assets/app_icon_bookcase.ico`：Nuitka/Windows exe 使用的应用图标。
- `src/bookhub/ui/resources/assets.py`：图标/资源加载，支持 icons 子目录与顶层资产图标。
- `src/bookhub/ui/resources/font_runtime.py`：运行时字体服务；扫描并注册 `src/fonts` 字体文件、解析有效字体与回退策略。
- `src/bookhub/ui/resources/layout_config.py`：布局尺寸与间距配置；包含 cover-only 选中边框宽度/颜色的归一化与运行时状态；卡片间距默认 18，颜色空字符串表示跟随皮肤。
- `src/bookhub/ui/resources/styles.py`：仅保留 `DEFAULT_FONT_STACK`，供 `WebAppWindow` 字体回退；旧全局 QSS/`build_app_style` 已随 Widgets UI 清理移除。

### 3.8 视图模型组件（bookhub/ui/viewmodels）
- `src/bookhub/ui/viewmodels/__init__.py`：视图模型包入口。
- `src/bookhub/ui/viewmodels/library_viewmodel.py`：Library/Text/Comic 资源查询过滤、字段前缀搜索（`title:`/`author:`/`tag:`）、普通 query 匹配 title/author/tags/path/info_text、视图模式、搜索建议状态。

## 4. 当前关键实现（简要）
- 2026-12-12 实验性拓展 · 漫画视频识别（main，未发布）：`comics` 表新增 `media_kind`（`image_folder`/`cbz`/`video`）与 `duration_ms`/`media_width`/`media_height`；实验开关 `comic_video_scan_enabled` 默认关，开启后漫画扫描把根下 ≤5 层的视频按文件入库（纯视频文件夹也能入库），关闭时扫描跳过且不删已入库行（冻结）；首帧由后台缩略图任务用 QtMultimedia 抓取并压成 WebP，失败保留占位卡；漫画页顶栏新增「漫画 | 视频」分段（仅开关开启时出现），视频分段用 16:9 横卡、默认文件名排序、双击交给系统播放器；视频可加入漫画合集并在详情混排；侧栏与副标题分开统计漫画/视频数。
- 2026-12-12 实验性拓展优化（main，未发布）：视频分段新增「按时长（短-长）/（长-短）」两档排序，排序键为 `_video_duration_key`，未取到 `duration_ms` 的行无论升降序都排在末尾（首帧任务未完成时不抢占首位）；视频排序改用独立白名单 `COMIC_VIDEO_SORT_ORDERS` 与 `_normalize_comic_video_sort_order`，非法值回退 `folder_name_asc`（修正旧实现因复用漫画归一化而回退到 `folder_mtime_desc` 的缺陷），漫画排序仍拒绝时长档；合集混排网格中的视频卡补 `VIDEO` 角标，`formatBadgeLabel` 优先按 `mediaKind=video` 返回、并让带 `mediaKind` 的漫画行提前返回空，避免把 `comic_video`/`comic_folder` 合成类型泄漏成 `COMIC_VIDEO`/`COMIC_FOLDER`。
- 2026-11-15 阶段 D 交互与刷新（main，未发布）：标签/收藏/合集改动只推受影响页面，当前页滚动与选中保持；资源推送去掉预览全文与逐项文件检查，载荷约降 70%；详情/打开文件夹改单行查询；标签范围切换只发一次请求，添加根目录不再刷新标签页；搜索与建议防抖、建议框支持方向键/Enter/Esc；Toast 最多 3 条并合并重复；列表单行省略且虚拟行距按实测；修复同页重渲染滚动归零；网格设置即时生效；缩放提示移到底部居中。
- 2026-11-15 阶段 B 4K 大屏优化（main，未发布）：自动列数并按像素比限制卡宽（4K 200% 下封面不再放大）；缓冲默认 2 屏、封面 lazy；Glass 主区不再实时模糊；侧栏/详情区随屏宽放大；卡片间距与选中描边设置生效并一次性迁移旧默认；Ctrl+滚轮显示缩放百分比，Ctrl+0 重置。
- 2026-11-15 阶段 A 修复（main，未发布）：缺失清理只把「确实不存在」当丢失；合集查询错误写日志；三类后台任务统一互斥；关窗时协作取消扫描与缩略图任务；更新检查线程不再泄漏。A-2 路径大小写问题经实验证伪。
- 2026-11-15 性能审查与 DATA-1 修复（main，未发布）：书籍重扫（文件变化或缩略图缺失）不再清空手动标签、重置阅读状态；全项目审查结论按 A～E 阶段写入 `bugissue.md`，FTS5 等大书库改造暂缓。
- 2026-09-26 集合规则元数据扩展（main，未发布）：规则 v2 每条条件可选字段，旧 v1 保持来源原名语义；小说系列独立保存并在主列表替换路径列，旧小说下次扫描补齐；导入/手动标签分存，旧标签优先保留，单项和批量标签改动同事务重算对应规则。
- 2026-09-26 文本小说按作者自动归档（main，未发布）：仅文本小说，默认关闭；双入口共用配置、先预览再确认，跨路径按非空作者建或复用集合；同名冲突仅跳过作者，扫描持续同步，旧空集合及手动成员和排除保留；增量迁移后如需回退旧版须恢复升级前数据库备份。
- 2026-09-23 远程 minor Release：近期 main 的标签管理、无刷新/批量 Quick Add、Library/Text Novel 排序、图片文件夹书籍、集合规则与稳定性修复已通过 GitHub Actions 发布为 `v2.5.0`；产物 `Simple-Book-library-v2.5.0-win64.zip`，Release 页面含新增功能与升级说明。发布前 Python 329 passed / 70 subtests passed，六组 Node 行为测试和生产 JS 语法检查通过。
- 2026-09-23 集合规则自动归档：三类合集独立、默认关闭；按来源原名执行 all/any 五类条件，手动/规则成员来源与排除生命周期完整持久化；保存先预览并原子应用，扫描后按 scope 自动重算；右键模态与 Settings 双栏共用编辑器，Glass/Vaporwave 支持 740/600px。
- 2026-09-19 远程同步：将 Codex 已提交的 Library 排序 `dde2105` 与当日 P1 修复推送到 `origin/main`；安装包版本仍为 v2.4.0，本轮未触发 Release。
- 2026-09-19 Library 排序：总书库新增十档字段排序并默认标题 A-Z；书籍合集详情新增同款十档及加入时间新旧两档并默认最新加入。主页/合集分键持久化；List 保留封面列，四个文本表头与下拉共享 `setPageSort`、方向箭头和 `aria-sort`；搜索在排序结果上继续过滤，Text Novel/Comic 不受影响。
- 2026-09-15 Quick Add 收尾：`scan_depth`/`text_preview_chars` 非法字符串回退默认；真实 WebEngine 补齐图书/小说/漫画创建与加入已有合集，全量测试 270 passed。
- 2026-09-15 Quick Add 合集无刷新与快捷创建：`setCollectionMembership` 不再触发全页资源广播；三类资源统一通过 `applyCollectionQuickAdd` 批量提交，Repository 单事务校验 kind/ID 并支持 trim+casefold 同名复用。搜索无同名时可直接“创建并添加”；成功只替换目标合集页缓存与当前详情，普通列表保持 DOM 和滚动位置，仅从当前合集移除可见资源时保存滚动后重绘。
- 2026-09-13 Text Novel 排序：主页与小说合集详情的标题/作者/标签/路径表头可点击切换升降序，活动列显示方向并提供 `aria-sort`；右上角下拉提供文件日期及四字段共十档并共享 `setPageSort` 状态，主页/合集继续分键持久化，默认文件日期新到旧；空作者/空标签按普通文本顺序，重复值以标题和路径稳定兜底；`books.file_mtime` 由扫描写入并在启动时从 `fingerprint_size_mtime` 或文件 stat 回填；Library 与漫画排序不变。
- 2026-09-11 远程 minor Release：Codex 文本小说 Grid/同名封面与缩略图维护已发布为 `v2.3.0`（Actions `Release` bump=minor，产物 `Simple-Book-library-v2.3.0-win64.zip`），叠在当天 `v2.2.0` 快捷键之上。
- 2026-09-11 Text Novel 缩略图维护：Settings 补齐清空/重建两个入口，经既有 `runThumbnailTask` 通道使用 `scope=text_novel`；清空只删除受控缓存并清除封面状态，重建保留有效 manual，否则按当前同名 sidecar 恢复，缺失时维持标题占位。
- 2026-09-11 Text Novel Grid 与同名封面：首次默认 Grid，并通过 `textNovelViewMode` 独立持久化；Grid 展示封面+标题，Text List 移除封面列。TXT 扫描按 WebP/PNG/JPG/JPEG 优先级匹配同目录同 stem 图片，缓存 360×540 内 WebP；路径+size+mtime_ns 封面指纹独立检测增删改，有效 manual 封面优先，坏图 warning 降级。
- 2026-09-11 可自定义快捷键：八个固定动作通过 `executeAction` 统一右键菜单与快捷键路径；绑定默认空并持久化，支持稳定键盘组合及鼠标 Back/Forward，拒绝冲突和保留键；输入/模态/Text Rules 屏蔽；合集导航拆成退出当前系列与进入最近系列，三类合集页各自只记本页最近一次成功打开项；Glass/Vaporwave 设置页同步。`openResource` 成功解析到可打开目标后发出 `open_external` 交互事件，关闭审查遗留的可追踪缺口。
- 2026-09-10 随机推荐响应式密度：每类推荐数量 3/6/9/12（默认 6）和内部最大列数 1/2/3（默认 2）持久化到 `app_settings`；三类外层列不变，内部按行优先并以单个 `ResizeObserver` 在 120–260px 目标卡宽内自动降列；数量变化重抽、列数变化仅重排，Glass/Vaporwave 同步。
- 2026-09-09 随机推荐页：侧栏在漫画合集后新增 `random_recommendations`；Bridge 的 `getRandomRecommendations()` 从未缺失且不受搜索条件影响的图书/文本小说/漫画三类来源各自无重复抽取，抽样上限现由 2026-09-10 的每类数量设置驱动；前端会话缓存推荐结果，外层固定三类列、内部使用响应式网格，支持整组重新推荐，并通过列级 `sourcePage` 复用正确的详情、双击打开、右键与 Quick Add 交互；仅扫描/资源增删显式使缓存失效，request id 阻止旧响应写回；Glass/Vaporwave 双皮肤同步。
- 2026-09-09 分支更名：默认产品线 `2.0_glass_ui` → `main`；旧主干 `main` → `GUI`（史料，不当开发基线）。
- 2026-09-09 发布线收敛：工作分支改动并入当时的 `2.0_glass_ui`（现已更名为 `main`）；删除本地 `cursor/fix-bugs-1-4` 与 `20260410`；经 Actions `Release` workflow patch bump 打包 win64 zip。BUG-5：Library 扫描 `total=0` 走 busy 条纹进度；BUG-6：整型设置 repository 层容错。
- 2026-08-18 三类合集互相独立：侧栏为图书馆 / 书籍合集 / 文本小说 / 小说合集 / 漫画 / 漫画合集；`collections.kind` 隔离成员；漫画合集为可新建命名列表（详情走 comic_grid）；独立「收藏」「漫画收藏」页退出侧栏，既有星标迁入默认「收藏」合集；见 `decision-20260818-001`。
- 2026-07-28 发布自动化与便携路径：`app_paths.py` 统一 dev/打包态数据目录；`scripts/pack_release.ps1` 将 `main.dist` 改名为 `Simple-Book-library-v{APP_VERSION}`、预建空 `img_preview`/`sql`/`Scan_error_logs` 并打 win64 zip；`.github/workflows/release.yml` 支持 workflow_dispatch 一键 bump（patch/minor/major）→ commit/tag → Nuitka build → pack → GitHub Release；用户数据不进入 zip。
- 2026-07-28 漫画顶栏搜索对接：`comics.title` 扫描入库已有，补齐前后端搜索链路；Bridge `_library_vm`/`_text_vm`/`_comic_vm`/`_comic_collection_vm` + `_search_vm_for_context`，`search`/`getSuggestions` 支持 comic 与漫画合集详情；前端 `searchContext`/`State.searchQueries` 按页独立 query 与 placeholder；匹配 title/path/info_text；合集总览仍无搜索。
- 2026-09-21 总书库图片文件夹书籍：现有 Library 根扫描在一次遍历中识别第 1～`scan_depth` 层的合格纯图片目录并以 `.imgfolder` 普通书籍入库；持久化自然序首图、目录快照和图片书指标，支持失效关联清理、缩略图重建、总书库/书籍合集 `IMG` 左上角角标及首图外部打开；真实 Qt WebEngine 双皮肤 1400/760/390px 验收通过。
- 2026-07-25 书籍格式角标：图书馆/书籍与小说合集详情封面网格左上角显示格式 pill（PDF/EPUB/FB2 等）；Bridge `_record_to_item`/`_item_payload`/`_book_payload` 下发 `extension`；`app.js` 白名单启用 `buildCoverSlot`+`formatBadgeLabel`；漫画页不显示；Glass/Vaporwave 双皮肤 `.cover-wrap`/`.format-badge`。
- 2026-07-24 蒸汽波排版崩坏修复（P0）：`skins/vaporwave/components.css` 由原型逐字节复制版（1090 行，选择器对不上真实 DOM，四大面板丢失 grid 落位导致主区被挤进 320px 窄列）重写为与 glass 逐选择器对齐的 613 行版本；布局声明照抄 glass、视觉层保留蒸汽波语言；新增 `Changable_vaporwave_ui/real-dom-preview.html` 真实 DOM 镜像验证页，浏览器截图验收 Library/Settings/Modal/Toast/TextRules 与 day/night 全部正常。
- 2026-07-24 蒸汽波背景精简：移除 vw-sun 条纹太阳与 vw-grid 动态透视网格，保留 atmosphere 渐变 + scanlines，减轻主内容区视觉干扰。
- 2026-09-23 UI 皮肤无刷新热切换：`setUiSkin` 在目标 CSS 全部加载后原子切换并缓存两套 stylesheet，原位同步 active/ARIA、Vaporwave scene 和当前昼夜 Qt 背景，再持久化；不 reload WebView、不重跑 bootstrap、不重绘 Settings，失败保留原皮肤和完整页面状态。
- 2026-07-24 UI 皮肤切换按钮反馈（历史，已被 2026-09-23 热切换替代）：当时仅持久化 `ui_skin` 并重绘 Settings active 态，当前 session 仍需重启才应用 CSS。
- 2026-07-24 UI 皮肤切换（重启生效）：Settings Appearance Glass/Vaporwave 切换后 `setUiSkin` 持久化并 Toast 提示重启软件（不再 WebView 热重载）；蒸汽波字体内嵌于 `web/fonts/` + `skins/vaporwave/fonts.css`，离线可用。
- 2026-07-24 UI 皮肤切换：Settings Appearance 增加 Glass/Vaporwave 分段切换；`ui_skin` 持久化至 `app_settings`；CSS 拆为 `base.css` + `skins/glass/*` + `skins/vaporwave/*` 独立 bundle；`data-ui-skin` 与 `data-theme` 正交；蒸汽波含 day/night token 与 vw-scene 背景层。
- 2026-07-24 蒸汽波 UI 静态预览：新增 `Simple-Book-library-Dev_Document/UI/Changable_vaporwave_ui/`，DOM 结构与 `glassmorphism-ui.html` 对等，样式完全独立（Sora + Space Mono、霓虹硬阴影、透视网格背景）；含 Settings/Dialogs/Component States 底部预览区与 Text Rules 假交互；Night mode 控件仅静态展示；本次不涉及 `src/` 运行时皮肤切换。
- 2026-07-18 目录级扫描策略：`per_root_scan_strategy_enabled`（默认关）；三表可空 `scan_strategy`；开时 Library/Text 覆盖 `hash_strategy`、Comic 覆盖 `snapshot|full`；关时全局 `hash_strategy` / `comic_scan_strategy`（默认 snapshot）生效且保留 DB 覆盖值；`full` 禁用漫画 `folder_size_mtime` 短路并重读旁注；UI 路径页开关 + 各根策略弹窗 + General 漫画全局下拉；见 `decision-20260718-002`。
- 2026-07-18 Quick 默认与设置合并：新装/`hash_strategy` 非法回退改为 `quick`；Settings 指纹字段增加 Fast 漏检提示；「路径」与「扫描与任务」合并为「路径与扫描」（保留 `paths` ID，旧 `tasks` 归一）；旧用户已持久化 Fast 不强制迁移；见 `decision-20260718-001`。
- 2026-07-17 TXT 编码偏好：`text_encoding_preference`（simplified|traditional|auto，默认简体）；64KB 探测 + 简/繁排名 + 双候选回退；规则预览 diag 显示 `detectedEncoding`/置信度；见 `decision-20260717-002`。
- 2026-07-17 Text 指纹跳过 / 漫画同名策略：`scan_text_roots` 与 Library 共用 Settings `hash_strategy` 跳过未变更 TXT（无 thumb 要求）；同 `comic_root` 同标题按 `comic_title_conflict_policy`（默认 `skip_incoming`）分支；Settings 下拉可配。
- 2026-07-16 漫画格式 / Missed 清理 / indexer 契约靠拢：COMIC 扩展 gif/bmp/tiff（GIF 首帧封面）；删除 Missed 恢复 API 与文案，启动 purge `is_missing=1`；indexer-contract/agent 改为描述全量遍历+局部跳过。
- 2026-07-16 TXT 编码 / 忙时 Scan / README 漫画边界：`text_encoding` 统一探测；忙碌态禁用全部 Scan/缩略图按钮并 Toast；README 标明文件夹漫画预期、不支持 CBZ/CBR。
- 2026-07-16 扫描反馈对齐：Toast/摘要计入 `comic_added_count`；`to_summary` 输出历史别名键；冲突日志优先 `incoming_path`；Settings 展示 skipped / comic added。
- 2026-07-16 Library 增量扫描：`compute_fingerprints` 按 `hash_strategy` 分级读盘；`scan_roots` 对指纹未变且缩略图仍在的书跳过元数据/封面；`map_library_books_for_scan` + upsert 指纹 COALESCE；摘要字段 `skipped_unchanged_count`。
- 2026-07-14 旧 Widgets UI 清理：删除已无运行时入口的 `app_window.py`、`pages/`、`widgets/`、`dialogs/`；删除仅测旧 UI 的 `test_text_rule_dialog.py`/`test_comic_page_cache.py`；`test_cover_grid_settings.py` 仅保留 Repository/`layout_config` 断言；`styles.py` 瘦身为 `DEFAULT_FONT_STACK`。设计史料仍在 `Dev_Document/UI/旧UI-*`，与源码清理解耦。
- 2026-07-11 UI 重写（WebEngine 玻璃拟态）：UI 层从纯 QSS 迁移为 `QWebEngineView` 加载 `src/bookhub/ui/web/` 前端，`QWebChannel` 经 `UiBridge` 与后端双向通信；`app://` 自定义 scheme 服务前端资源并以白名单方式代理封面图；内建完整日/夜主题引擎与 Web 化设置页。`main.py` 入口为 `WebAppWindow`；Text Rules 走 Web 三栏面板。`library/` 后端与数据结构未改动；`build_nuitka.ps1` 携带 `web/` 与 QtWebEngine；`src/tests/test_web_bridge_smoke.py` 覆盖桥接与 scheme。- 运行依赖：`requirements.txt` 采用固定版本策略；在 Python 3.10.6 环境锁定 `PySide6==6.6.1` 以规避 `libshiboken/signature` 初始化崩溃。
- 打包准备：新增书柜主题应用图标，`scripts/build_nuitka.ps1` 使用 `Nuitka==4.1.2` 构建 exe，从 `version.py` 读取 `APP_VERSION` 写入 `--product-version`/`--file-version`，并显式打包 `src/assets`、i18n locales、`fitz` 与 `pymupdf` 原始包目录；PyMuPDF 采用预编译 `.pyd/.dll` 随包携带并关闭 Nuitka excluded-module 运行时阻断；`scripts/pack_release.ps1` 负责发行目录改名与 zip；`scripts/`、`src/tests/`、运行数据库、扫描日志、缩略图缓存不进入发行包。
- 2026-05-29 外部工具链注释：本次仅完成 Hue 离线落地与本地 MCP 集成（`F:\Coding_Dev\UI\hue*`、全局 `mcp.json`），`src/` 代码与目录结构未发生变更。
- 2026-05-30 外部工具链注释：Hue MCP 相关目录已统一迁移到 `F:\MCP\hue-mcp-server` 与 `F:\MCP\hue`；本次仍不涉及 `src/` 代码变更。
- 2026-06-11 UI 范本注释：新增 `Simple-Book-library-Dev_Document\UI\新UI\glassmorphism-ui.html` 作为 Glassmorphism 交互画板；设置、弹窗、组件状态已拆到底部独立预览区，便于后续拖拽/缩放窗口设计；页面内新增中文/英文 i18n 浮动预览按钮，且注释标明不进入后续正式开发；左侧侧栏删除“导入书籍”入口；Library 总页面主区采用 cover-only 封面网格，标题/作者/tag 等信息交由右侧详情栏承载；范本新增日间/夜间主题变量、按本地时间 `22:00-07:00` 自动切换的夜间模式设置区、检查频率与自动过渡时长预览控件；手动 Day/Night/Auto 预览使用快速切换，避免分钟级过渡造成白天样式灰化残留；本次不涉及 `src/` 代码与目录结构变更。
- 缩略图：WebP 落盘，DB 保存 `file://` URL。
- 数据能力：三类独立命名合集（书籍/小说/漫画）已接入；Tags 仍走书籍；独立 Favorites 页已退出侧栏。
- Library 展示：主区双栏，右侧详情栏常驻且可拖拽宽度。
- 合集详情展示：书籍/小说合集详情支持与 Library 一致的 grid/list 切换并接入右侧详情栏；漫画合集详情仅 comic_grid。
- 封面网格视觉：Library、Comic、三类合集详情统一使用“背景 + 封面直陈列”无壳层样式；仅在选中时显示可配置边框（全局设置）。
- Settings 导航：常规、外观与主题、快捷键、路径与扫描、错误日志；路径与任务已合并，快捷键页为十三项固定动作提供录入/清除，不恢复旧占位管理页。
- Text Novel：新增独立侧栏入口与独立列表页；TXT 不进入 Library 主列表；右侧详情栏可展示 `info_text` 预览。
- 详情面板语义统一：`info_text` 仅作为“文本预览”渲染一次；「所属合集」按资源 kind 显示（图书/小说 `bookCollections`，漫画 `comicCollections`）。
- Text 规则：规则弹窗新增“使用文档”入口、三步引导区、一键模板（标题/作者/兜底）与当前字段规则链预览；source 与 step type 显示文案与内部 code 分离（`userData` 持久化 code），在不改 JSON 协议前提下增强可读性。
- Text 规则 i18n：补齐规则弹窗内参数字段名、source/step 文案、规则/步骤列表格式与帮助文档文案键，减少硬编码英文暴露。
- i18n 治理基线：新增 `scripts/i18n_hardcoded_scan.py`，用于扫描 UI 常见硬编码文案候选并输出清单（仅报告，不阻断）。
- 扫描容错：当 PyMuPDF（`fitz`）不可用时，PDF 扫描自动降级为“仅入库+标题兜底”，跳过元数据/缩略图并输出单条聚合 warning，避免错误风暴弹窗。
- 缺失记录治理：扫描按 scope 检查已入库源路径；缺失项写入 `src/Scan_error_logs` 后硬删除；无 Missed 指纹恢复；启动时 purge 遗留 `is_missing=1` 行；重名冲突遇到陈旧路径会先清理再导入。
- 任务触发：启动扫描支持配置开关（默认关闭）；路径变更自动扫描支持独立开关（默认开启）。
- 缩略图任务：Library、Comic 与 Text Novel 分 scope 清理/重建；结果摘要包含 `scope + task_kind + total/succeeded/skipped/failed`。
- Reading Now 与 Tools 占位页已下线：主窗口不再注册对应页面，侧栏仅保留可用功能入口；底层 `status` 字段与数据结构保持不变。
- TopBar：移除右侧 IMPORT/NEW LIST/刷新/菜单占位区，搜索栏填充顶部可用宽度。
- TopBar：搜索框支持最小高度与字号放大；搜索输入与建议下拉字号可在 Settings 调节并持久化（默认 15px）。
- 本地启动：根目录可放置被 `.gitignore` 忽略的 `启动 简易图书馆.lnk`，双击后通过 `.venv\Scripts\pythonw.exe` 启动 `src\main.py`。
- 网格布局：Library/Favorites/CollectionDetail 的书籍网格统一左内边距 12px，避免左侧贴边溢出观感。
- 交互规则：单击看详情（无门控延迟）、双击外部打开。
- 字体重载：`Reload Fonts` 现在执行完整链路（重扫 `src/fonts` -> 注册字体 -> 解析回退 -> `QApplication.setFont` + 动态 QSS 立即生效 -> 持久化设置）；目录不存在时自动创建并通过右下角 Toast 提示。
- 漫画性能：扫描阶段改为“快扫入库+可选首图占位复制”，压缩缩略图改为后台并行补全；预览图目录升级为 `img_preview/<resource_type>/<original|compressed>`。
- 漫画性能（本轮）：Comic/漫画合集详情页显示模式改为 Settings 全局二选一（瀑布流/分页），分页容量可配（24/48/72/96）；扫描侧排序字段改为 `folder_modified_at`（目录 mtime）并保留 `folder_size_mtime` 仅作增量判定；超大封面占位自动降采样以规避 Qt 256MB 解码限制。
- 页面渲染性能（本轮）：Comic/漫画合集详情增加“事件驱动失效 + 双层缓存（数据索引缓存 + 卡片复用缓存）”；Library/三类合集网格改为“布局重排优先复用卡片、按需重建单卡”，减少切页和重排时的全量 widget 销毁与封面重复解码。

## 5. 边界与约束
- 当前导入粒度：目录导入（不支持单文件导入）。
- 当前支持格式：Library 支持 PDF/EPUB/HTML/Markdown/FB2/DOCX，以及符合门槛并以 `.imgfolder` 标识的图片文件夹书籍；Comic 支持目录封面提取与 CBZ；Text Novel 支持 TXT（含预览、规则导入、同名 sidecar 封面）。
- 实验性视频（默认关闭）：只识别漫画根目录内 ≤5 层的 `mp4/mkv/webm/mov/avi/m4v/wmv/flv`（`.gif` 仍按漫画图片页处理），不进总书库；首帧依赖 PySide6 自带 QtMultimedia 后端，编码不受支持时仅降级为占位卡，不影响条目播放；未开开关时不扫描也不清理视频行。
- 外部打开：依赖系统默认关联程序。

## 6. 维护要求
- 每次 `src/` 结构变化后，必须更新本文件。
- 每次开发后，必须在 `Agent-rule/logs/history/YYYY-MM-DD.md` 追加留档。
- 文档保持“当前事实”，历史细节放 `logs/history`，不在本文件堆叠。
