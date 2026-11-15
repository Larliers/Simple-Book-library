# 2026-11-15 性能审查证据摘要

基线：`main` / `a4e836c` + 未提交工作树。审查方式：四个只读子代理分域审查 + 主 Agent 抽查。除标注外均为静态证据，未读写真实书库。

## 主 Agent 抽查确认

| 条目 | 抽查方式 | 结论 |
|---|---|---|
| DATA-1 | 读 `scanner._build_payload`、`repository.upsert_book`、`_set_resource_tag`；临时库对照脚本 | 确认并已修复 |
| B-3 主区模糊 | `glass/components.css` 1-24、125-128；`index.html:41` | `.main-stage.glass` 继承 24px 模糊，未被覆盖 |
| A-1 缺失判定 | `scanner.py` 243-258 | 仅 `exists()` + `is_file/is_dir` |
| A-3 吞错 | `repository.py` grep `except Exception:` | 3908、4068、4094、4343 返回 `[]` |
| 行号刷新 | grep `_find_book_row`/`_comic_page_payload`/`saveTextRules`/`push_resources`/`const key = [` | 1153、818、2085、1039、app.js 1425/1706 |

## 分域审查要点

### 扫描链路
- 每文件 `connect + commit + close`，无 `executemany`；Worker 构造 `LibraryRepository` 重跑启动迁移。
- quick 指纹先读 4MB 再判跳过；sha256 先整文件哈希。
- TXT：`read_bytes()` 整文件 ×2（首行、开头文本），每次跑 charset-normalizer 与规则链。
- 进度：每文件 `to_summary()` 复制列表并 emit；Library `total=0`。
- 漫画：两次 `os.walk`；snapshot 未变仍 `upsert_comic`。
- PDF/EPUB/FB2/HTML 元数据与缩略图各打开一次文件；Library/TXT 缩略图串行；无取消。

### 数据库
- 无 WAL/synchronous/cache 设置；无 FTS5；搜索为 Python 子串匹配。
- 缺失索引：`books.resource_type`、`collection_books.book_id`、`collection_comics.comic_id`、`comics.comic_root`。
- `idx_comics_title` 因查询用 `lower(title)` 基本无效。
- 无 VACUUM/ANALYZE/optimize/迁移前备份；`scan_events` 只增。
- `backfill_book_file_mtime` 对不可 stat 行每次启动重试。

### Bridge / 窗口
- `push_resources` 序列化全部页面；网格 item 含 `info` 预览文本；`_cover_url` 逐项 `is_file()`。
- `app://` scheme 主线程 `read_bytes()`，无缓存头。
- 无 `closeEvent`；缓存迁移不与扫描互斥；`UpdateCheckWorker` 不 `deleteLater`。
- 槽内异常基本无日志。

### 前端
- 虚拟网格已用 rAF；`resourcesChanged` 仍整页 teardown + 重挂。
- 缓冲 3-6 屏 + eager 封面；4K 6 列单卡约 520px > 420px 缩略图。
- 无大屏媒体查询；`cardSpacing`/选中描边设置不生效。
- 搜索 160ms 防抖，建议每键请求；Toast 无上限；列表行高 64 与实际不符。
- 死代码 `selectResource`、`selectTaggedResource`。

## 未做
- 20k 级或 5000 本真实计时、4K 真机截图、关窗时数据库损坏复现、NAS/UNC 测试。
