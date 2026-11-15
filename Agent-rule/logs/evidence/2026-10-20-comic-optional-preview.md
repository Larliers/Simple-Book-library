# 漫画合集可选预览验收（2026-10-20）

- 环境：项目 `.venv`，本地 Node 22，隔离临时 SQLite、虚构漫画路径，实际生产 `app.js` + `UiBridge` + Qt WebEngine。
- 修复前：Node 报 `comic rules must allow saving without preview`；Bridge 返回 `preview_required`。
- Python：`.venv/Scripts/python.exe -B -m unittest src.tests.test_web_bridge_smoke src.tests.test_collection_rules src.tests.test_collection_kinds src.tests.test_author_archive` → `Ran 118 tests ... OK`。
- Node：`node src/tests/js/test_collection_rules.js src/bookhub/ui/web/js/app.js` → `COLLECTION_RULES_BEHAVIOR_OK`；`node --check src/bookhub/ui/web/js/app.js` 通过。
- Qt：Glass/Vaporwave × 1100/740/600px，共 6 个场景。漫画右键编辑弹窗未预览时可保存；开启规则后空条件不可保存；输入 Japanese 后直接保存，回读自动成员为 1。
- Settings 中可选运行预览，修改关键词为 No match 后无需再次预览即可保存；回读条件为最新值，自动成员为 0。提示、晚到预览、提交锁、失败重试另由 Node 回归覆盖。
- DOM 检查：编辑器、模态及设置管理区无横向溢出，脚本 error/unhandledrejection 为 0。关闭已启用规则仍需选择 remove/convert；书籍和小说仍校验预览。
- 本轮未跑完整 Python/Node 仓库测试；不连接或写入用户书库，不安装依赖，不构建发行包。
- 使用本轮临时 QA 脚本驱动实际 Qt 页面与 Bridge；不属于产品运行时。
