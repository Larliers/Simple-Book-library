# Indexer Contract

## Purpose
- 规范**当前实现**的目录扫描、资源识别与索引更新行为。
- 实现入口：`ScanWorker` → `scanner.scan_roots` / `scan_comic_roots` / `scan_text_roots` → `LibraryRepository`。

## Current Architecture (fact)
```text
scan_roots / comic_roots / text_roots
        → ScanWorker (QThread)
            → scan_roots        # 单文件书 + Library 图片文件夹书；文件指纹/目录快照跳过
            → scan_comic_roots  # 叶子图片文件夹 + CBZ；folder/file snapshot 跳过；同 comic_root 标题冲突按策略
            → scan_text_roots   # TXT + 规则链 + 同名封面；文本/封面指纹共同决定跳过
        → SQLite upsert / 失踪则删除
        → 对本次 scope 的已启用集合规则做一次原子重算
        → scan_report.json + Scan_error_logs
```

## Scan Semantics
- **遍历模式**：每次扫描对配置根目录做**全量遍历**。
- **局部跳过（非 checkpoint API）**：
  - Library：按有效 `hash_strategy`（`size_mtime` / `quick` / `sha256`）比对已存指纹；未变且缩略图仍在则跳过元数据/封面。支持扩展：`.pdf .epub .html .htm .md .markdown .fb2 .fb2.zip .docx`。封面优先内嵌图，否则标题占位卡（HTML 不做浏览器整页渲染）。docx/fb2.zip 经 zip 安全上限校验。
  - Library 图片文件夹书：与普通文件共用一次 `os.walk`。候选必须位于根目录第 1～`scan_depth` 层，根本身不入库；必须无子目录，直接含至少 3 张 `jpg/jpeg/png/webp/gif/bmp/tif/tiff`，且图片数严格多于其他直接文件。符合后整目录作为普通 `book` 入库，`extension=.imgfolder`，内部支持格式文件不再单独入库；标题和 `file_name` 均为目录名。直接文件名、size、mtime_ns 组成快照；快照与自然序首图未变且缓存有效时跳过。失踪或失去资格时删除记录及外键关联，两种情况均计入 `removed_ineligible_image_book_count`，失踪另计 `removed_missing_*`；根遍历失败时该根不做清理。
  - Comic：叶子图片文件夹用 `folder_size_mtime`；**CBZ** 用文件 `size:mtime` 快照与封面成员指纹；`full` 禁用快照短路（文件夹另重读旁注 TXT）；同一 `comic_root` 下同标题冲突按 `comic_title_conflict_policy` 处理。失踪清理同时接受目录或文件源。
  - Comic 视频（实验性，Settings `comic_video_scan_enabled`，默认关）：开启时在漫画根下 ≤`max_depth`（5）收集 `mp4/mkv/webm/mov/avi/m4v/wmv/flv`，**每个视频文件一行** `comics` 记录（`media_kind=video`、`image_count=0`、无 `cover_image_path`）。标题取文件名 stem，同根重名补父目录名（`01 · 第01话`）再退 ` (n)`；重扫按路径复用已存标题以保证稳定。跳过判定用文件 `size:mtime` 快照与封面缓存有效性，文件变化时清空 `thumbnail_path`/`duration_ms` 并要求重取首帧。视频**不参与**漫画同名冲突策略，也不与 `image_folder`/`cbz` 行互判重名。关闭开关时该 scope 的缺失清理**跳过**视频行（冻结：文件暂不可用不会丢数据），重新开启后恢复常规失踪删除，并在错误日志中记 `type=comic_video`。
  - Text：按与 Library 相同的有效 `hash_strategy` 比对文本指纹；同目录同 stem 封面按 `.webp` → `.png` → `.jpg` → `.jpeg` 选择，封面路径+size+mtime_ns 指纹决定是否重建封面。**每次扫描都用该根当前 `rules_json` 重抽 title/author/series/tag**（无自定义 title 时注入默认标题链），并持久化 `series`。文件+封面都未变：只窄更新元数据，不改 `status`、不重生封面；字段未变计 `skipped_unchanged_count`，字段变了计 `text_updated_count`。指纹或封面变了：保持整本 upsert（含封面）。扫描仅替换导入标签，最终 `tags_json` 合并手动保留与排除意图；旧标签迁移为保留基线，旧系列等下次扫描补齐。自动封面新增、变更、删除均触发整本更新；`cover_source=manual` 且文件有效时不被自动封面覆盖。TXT 正文经 `text_encoding` 按偏好读入。
- **目录级策略覆盖**（Settings `per_root_scan_strategy_enabled`，默认关）：
  - **关**：Library/Text 统一用全局 `hash_strategy`；Comic 统一用全局 `comic_scan_strategy`；各根表 `scan_strategy` 列仍持久化覆盖值但不生效。
  - **开**：`library_roots` / `comic_roots` / `text_roots` 可空列 `scan_strategy`；`NULL` 或空串 = 继承对应全局策略。
  - Library/Text 覆盖值：`size_mtime` | `quick` | `sha256`（非法值回退全局）。
  - Comic 覆盖值：`snapshot` | `full`（非法值回退全局）。
  - 解析入口：`models.resolve_library_hash_strategy` / `models.resolve_comic_scan_strategy`；`scanner` 按根调用。
- **文本编码偏好**（Settings `text_encoding_preference`，默认 `simplified`）：
  - `simplified`：简体优先；normalizer 排名偏向 GB 族，**从不**选用 Big5 族。
  - `traditional`：繁体优先；Big5 族可胜出。
  - `auto`：不偏简繁，按 normalizer 置信/混乱度择优；低置信时 GB18030↔UTF-8 双候选回退。
  - 探测样本前 64KB；规则预览 diag 可带 `detectedEncoding` / `encodingConfidence`。
- **漫画同名冲突策略**（Settings `comic_title_conflict_policy`，默认 `skip_incoming`）：
  - `keep_both`：同标题不同路径都入库；仍记冲突日志/摘要。
  - `skip_incoming`：已存在同 `comic_root`+`title` → 跳过新人，记 `name_conflicts` + 错误日志。
  - `prefer_newer`：比较文件夹 mtime，保留较新者（可删旧 path 记录）。
- **非目标**：`last_checkpoint` / `next_checkpoint` 时间线检查点引擎；独立 `incremental_scan_engine` 模块（未实现，不作为交付承诺）。

## Logical Input (mapped to code)
```json
{
  "roots": [{"path": "string", "scan_strategy": "size_mtime|quick|sha256|null"}],
  "comic_roots": [{"path": "string", "scan_strategy": "snapshot|full|null"}],
  "text_roots": [{"path": "string", "rules_json": "string", "scan_strategy": "size_mtime|quick|sha256|null"}],
  "scan_depth": "1-3 for library",
  "comic_max_depth": "1-5 (worker currently fixed at 5)",
  "hash_strategy": "size_mtime|quick|sha256 (default: quick)",
  "comic_scan_strategy": "snapshot|full (default: snapshot)",
  "per_root_scan_strategy_enabled": "boolean (default: false)",
  "text_encoding_preference": "simplified|traditional|auto",
  "comic_title_conflict_policy": "keep_both|skip_incoming|prefer_newer",
  "comic_video_scan_enabled": "boolean (default: false, experimental)",
  "scope": "all|library|comic|text",
  "trigger": "string"
}
```

## Logical Output (mapped to code)
- 持久化：`books` / `comics` 表 upsert；失踪源文件/文件夹 → 删除记录 + `append_scan_log`。
- 摘要：`ScanResult.to_summary()` → `scan_report.json` / `scan_events`。
- 「变更集」语义由 upsert（added/updated）与失踪删除体现，**不**单独输出 `resource_index_delta` JSON 数组。
- 指标字段示例：`scanned_files`、`image_book_detected_folders`、`image_book_added_count`、`image_book_updated_count`、`comic_detected_folders`、`comic_video_detected_count`、`comic_video_added_count`、`comic_video_updated_count`、`skipped_unchanged_count`、`removed_missing_*`、`removed_ineligible_image_book_count`。

## Guarantees
- 扫描错误进入 `ScanResult.errors` / `comic_errors` / `text_errors` 或错误日志，不静默吞掉关键失败。
- `comic_folder` 单元可追踪 `path`、`comic_root`、`cover_image_path`、`image_count`、`info_text`。
- `comics.media_kind` 三态（`image_folder` / `cbz` / `video`）在扫描、冲突判定、计数与缩略图任务中一致区分；`count_catalog()` 的 `comics` 只计非视频行，`videos` 单列。
- `comic_video` 单元额外可追踪 `duration_ms`、`media_width`、`media_height`（首帧生成后写入）与 `thumbnail_path`（首帧 WebP 缓存 URI）；扫描阶段这三项为空/0，由缩略图任务补写。
- `.imgfolder` 以目录路径为 `path`，自然序首图稳定写入 `books.cover_image_path`；同名同扩展冲突复用 Library 既有策略。
- 同名同扩展冲突（书籍/TXT）写入 `name_conflicts` 与错误日志。
- Text 同名封面损坏时继续入库 TXT，在 `warnings` 写入 `text_cover_generation_failed` 并返回无封面状态。
- 漫画同 `comic_root` 同标题冲突按 `comic_title_conflict_policy` 分支，并写入 `name_conflicts` / 错误日志（跨根目录允许同名）。
- 集合规则在资源扫描完成、扫描报告写入前执行；成功统计写入 `collection_rules` 摘要。规则重算失败不撤销已完成扫描，但该轮规则成员变更整体回滚，并追加 `collection_rules_failed` warning 与错误日志。
- 文本小说按作者自动归档预设 `text_novel_author` 仅在 `text|all` 扫描的同一规则事务内批量重算；`library|comic` 不触发。扫描中的逐本元数据刷新延迟到该批次处理；单独修改作者字段则在其事务内立即同步。作者以 `trim + casefold` 分组，空作者跳过；旧集合即使没有自动成员也保留。预设重算失败同样整体回滚本轮规则成员变更。
- 手动或批量添加/移除标签时，同一 SQLite 事务内重算受影响资源的同类型已启用集合规则；失败时标签与成员变更一起回滚。

## Error Shape (implementation)
```json
{
  "code": "string|null",
  "message": "string",
  "resource_path": "string|null"
}
```
（警告也可出现在 `ScanResult.warnings`，例如 PDF 后端不可用、漫画大图降采样。）
