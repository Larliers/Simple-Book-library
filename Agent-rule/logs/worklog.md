# Worklog

## 最新记录

```json
{"log_id":"worklog-20261209-002","timestamp":"2026-12-09T11:00:00+08:00","actor":"ui-agent","task":"漫画集合规则增加来源文件路径","changes":["漫画规则字段增加 source_path，匹配已入库 path，斜杠统一","下拉文案为来源文件路径，书籍和文本小说不提供该字段","补充子树命中与跨类型拒绝测试"],"affected_files":["src/bookhub/library/collection_rules.py","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web_bridge.py","src/bookhub/i18n/locales/zh-cn.json","src/tests/test_collection_rules.py","Agent-rule/contracts/ui-contract.md","src_construction.md","Agent-rule/logs/history/2026-12-09.md","Agent-rule/logs/decision-log.md","Agent-rule/logs/worklog.md"],"outputs":["test_comic_source_path_matches_directory_subtree 与漫画标题标签测试通过"],"risks":["包括仍是子串，dfeg 也会命中 dfeg_old","未做 Qt WebEngine 下拉点击"],"rollback":"回退本次代码与文案；已保存的 source_path 条件在旧版本会因未知字段被拒绝","next_actions":[]}
```

```json
{"log_id":"worklog-20261209-001","timestamp":"2026-12-09T10:45:00+08:00","actor":"ui-agent","task":"修复蒸汽波搜索建议被页头盖住","changes":["蒸汽波顶栏层叠改回 6，侧栏、主区和详情栏保持 1","搜索建议面板改用 --bg-1 实色底，不恢复 backdrop-filter","在结构说明原位置补上这两句"],"affected_files":["src/bookhub/ui/web/css/skins/vaporwave/layout.css","src/bookhub/ui/web/css/skins/vaporwave/components.css","src_construction.md","Agent-rule/logs/history/2026-12-09.md","Agent-rule/logs/decision-log.md","Agent-rule/logs/worklog.md"],"outputs":["real-dom-preview：修复前顶栏与主区 z-index 同为 1，页标题画在建议行之上，底色 alpha 0.72","修复后蒸汽波日间底色 rgb(48, 34, 77)、夜间 rgb(33, 19, 62)，alpha 为 1，建议行盖住页标题","玻璃主题仍为顶栏 z-index 6、底色 rgba(255,255,255,0.58) 加 blur(24px)"],"risks":["未做 Qt WebEngine 实机点击；预览页加载的是同一份生产 CSS"],"rollback":"回退这两处 CSS 即可，无数据变更","next_actions":[]}
```

```json
{"log_id":"worklog-20261120-001","timestamp":"2026-11-20T21:30:00+08:00","actor":"ui-agent","task":"侧栏书架标题可点击改名","changes":["app_settings.sidebar_title 保存自定义标题，空白恢复默认，超过 32 字拒绝","setSidebarTitle 成功后推送 settings，启动载荷带 sidebarTitle","侧栏大标题改为按钮，点击沿用现有改名窗口，Enter 确认","同步 UI 合同、角色说明与结构说明"],"affected_files":["src/bookhub/library/repository.py","src/bookhub/ui/web_bridge.py","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web/index.html","src/bookhub/ui/web/css/skins/glass/components.css","src/bookhub/ui/web/css/skins/vaporwave/components.css","src/bookhub/i18n/locales/zh-cn.json","src/tests/test_web_bridge_smoke.py","Agent-rule/agents/ui-agent.md","Agent-rule/contracts/ui-contract.md","src_construction.md","Agent-rule/logs/history/2026-11-20.md","Agent-rule/logs/decision-log.md","Agent-rule/logs/worklog.md"],"outputs":["test_sidebar_title_persists_and_rejects_overlong_text 与 bootstrap 冒烟通过","node --check app.js 与 test_interaction_refresh.js 通过"],"risks":["未做 Qt WebEngine 实机点击验收","自定义名称只改侧栏大标题，不改窗口标题"],"rollback":"回退本次代码与文案即可；已保存的 sidebar_title 留在 app_settings，旧版本会忽略该键","next_actions":[]}
```

```json
{"log_id":"worklog-20261119-001","timestamp":"2026-11-19T20:20:00+08:00","actor":"ui-agent","task":"侧栏展示全库收录数量","changes":["Repository.count_catalog 按三个主页可见口径统计未缺失的图书、纯文本小说和漫画","Bootstrap 与每次 push_resources（含 partial）附带 catalogCounts","侧栏「本地数据库」下渲染「已收录 {books} 本图书，{novels} 本纯文本小说，{comics} 本漫画书」，搜索不改写","同步 UI 合同、角色说明与结构说明"],"affected_files":["src/bookhub/library/repository.py","src/bookhub/ui/web_bridge.py","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web/index.html","src/bookhub/ui/web/css/skins/glass/components.css","src/bookhub/ui/web/css/skins/vaporwave/components.css","src/bookhub/i18n/locales/zh-cn.json","src/tests/test_web_bridge_smoke.py","Agent-rule/agents/ui-agent.md","Agent-rule/contracts/ui-contract.md","src_construction.md","Agent-rule/logs/history/2026-11-19.md","Agent-rule/logs/decision-log.md","Agent-rule/logs/worklog.md"],"outputs":["test_catalog_counts_follow_homepage_totals 与三条相关 Bridge 冒烟通过","node --check app.js 与 test_interaction_refresh.js 通过"],"risks":["未做 Qt WebEngine 双皮肤实机验收；窄侧栏会把这句话折成两到三行","缺失资源不计入，与主页可见列表一致"],"rollback":"回退本次代码与文案即可，无 schema 变更","next_actions":[]}
```

```json
{"log_id":"worklog-20261020-001","timestamp":"2026-10-20T14:29:36+08:00","actor":"ui-agent","task":"漫画合集规则取消强制预览并修改提示","changes":["仅漫画编辑器按有效配置开放直接保存，保留可选预览、提交锁与关闭方式选择","Bridge 从数据库确认 kind，仅漫画跳过预览令牌校验并复用原子保存及定向回写","漫画提示改为建议先预览当前配置，再确认保存；修改配置后仅建议重新预览","同步双语 README、合同、角色、注册表与 src_construction 原位置说明"],"affected_files":["src/bookhub/ui/web/js/app.js","src/bookhub/ui/web_bridge.py","src/bookhub/i18n/locales/zh-cn.json","src/tests/js/test_collection_rules.js","src/tests/test_web_bridge_smoke.py","README.md","README.en.md","Agent-rule/agents/ui-agent.md","Agent-rule/contracts/ui-contract.md","Agent-rule/registry/module-registry.md","Agent-rule/logs/worklog.md","Agent-rule/logs/decision-log.md","Agent-rule/logs/history/2026-10-20.md","Agent-rule/logs/evidence/2026-10-20-comic-optional-preview.md","src_construction.md"],"outputs":["修复前 Node 在漫画无预览保存断言失败，Bridge 返回 preview_required","118 项相关 Python 测试通过","合集规则 Node 行为测试与 app.js 语法检查通过","临时 SQLite + Qt WebEngine：Glass/Vaporwave 在 1100/740/600px 的模态直接保存、Settings 预览后修改保存及成员回读通过"],"risks":["修改限于当前源码；书籍/小说集合规则及作者归档仍要求预览","直接保存会立即按当前配置重算漫画合集，操作前可选预览影响"],"rollback":"仅回退本次修改的代码和文案，不涉及 schema；已保存的规则和成员需在应用中重新配置恢复，不覆盖既有未提交改动","next_actions":[]}
```

```json
{"log_id":"worklog-20261012-001","timestamp":"2026-10-12T16:20:00+08:00","actor":"ui-agent","task":"为标签目录增加可在设置中取消的忽略名单","changes":["app_settings.ignored_tags 按精确原名保存忽略名单，新名字插到开头，重复忽略不改顺序","get_tag_catalog 过滤忽略名；资源标签、详情、搜索建议、Quick Add 和集合规则保持原样","标签目录右键增加忽略此标签，成功后重拉目录并保留滚动，焦点落到相邻标签","设置侧栏在自动归档后提供忽略名单，只支持取消忽略","同步 UI agent、UI contract、模块登记与结构说明"],"affected_files":["src/bookhub/library/repository.py","src/bookhub/ui/web_bridge.py","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web/css/base.css","src/bookhub/i18n/locales/zh-cn.json","src/tests/test_tag_management.py","src/tests/test_web_bridge_smoke.py","src/tests/js/test_tag_management.js","Agent-rule/agents/ui-agent.md","Agent-rule/contracts/ui-contract.md","Agent-rule/registry/module-registry.md","src_construction.md","Agent-rule/logs/history/2026-10-12.md","Agent-rule/logs/worklog.md"],"outputs":["src/tests/test_tag_management.py 10 项通过","src/tests/test_web_bridge_smoke.py 69 项通过","node src/tests/js/test_tag_management.js 输出 TAG_MANAGEMENT_BEHAVIOR_OK"],"risks":["忽略只影响标签目录；列表、详情、搜索和 Quick Add 仍显示这些标签","未做 Qt WebEngine 双皮肤真实界面验收","设置左栏在内容更高时仍会留下空白，本次不改变高度策略"],"next_actions":["在临时书库里右键忽略一个标签，确认目录消失、书上的标签仍在，再到设置里取消忽略"]}
```

```json
{"log_id":"worklog-20261009-001","timestamp":"2026-10-09T19:20:00+08:00","actor":"ui-agent","task":"为资源多选补上 Ctrl+D 取消全部选择","changes":["在与 Ctrl+A 同级的固定手势中拦截 Ctrl+KeyD","有可选范围时吃掉按键，有选中项时清空选择、同步 aria-selected 并回到空详情，保留有序范围","清空按钮补充 aria-keyshortcuts","同步 UI agent、UI contract、结构说明与多选行为测试"],"affected_files":["src/bookhub/ui/web/js/app.js","src/tests/js/test_multi_select.js","Agent-rule/agents/ui-agent.md","Agent-rule/contracts/ui-contract.md","src_construction.md","Agent-rule/logs/history/2026-10-09.md","Agent-rule/logs/worklog.md"],"outputs":["node src/tests/js/test_multi_select.js 通过，输出 MULTI_SELECT_BEHAVIOR_OK"],"risks":["可多选页上的 Ctrl+D 优先于用户自行绑定的同一按键，并抑制 WebEngine 添加书签；输入框和弹窗中不触发","未做 Qt WebEngine 真实按键验收"],"next_actions":["若需要确认书签弹窗被抑制，再在临时书库里用真实按键验收"]}
```

```json
{"log_id":"worklog-20261004-001","timestamp":"2026-10-04","actor":"maintenance-agent","task":"按本地开发记录提交并推送标签高亮与搜索快捷键","changes":["安全快进同步远端 f821d35 的 v2.6.0 版本与 README","核对并合并交付 2026-09-27 标签高亮、2026-09-28 搜索导航快捷键及配套原型和文档","补充开发交付记录与结构说明，排除既有 Python 字节码缓存"],"affected_files":["src/bookhub/library/repository.py","src/bookhub/ui/web_bridge.py","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web/css/base.css","src/bookhub/i18n/locales/zh-cn.json","src/tests","collection-rules-prototype.html","Agent-rule/contracts/ui-contract.md","Agent-rule/registry/module-registry.md","Agent-rule/logs/history/2026-09-27.md","Agent-rule/logs/history/2026-09-28.md","Agent-rule/logs/history/2026-10-04.md","Agent-rule/logs/worklog.md","src_construction.md"],"outputs":["Python 全量 353 passed, 70 subtests passed","七组 Node 行为测试及两份生产 JS 语法检查通过","标签高亮与搜索快捷键 Glass/Vaporwave Qt WebEngine 临时书库验收通过"],"risks":["既有 resource.cpython-310.pyc 缓存改动保持未提交；本次不触发 Release"],"next_actions":["以 Git 输出核验最终提交与 origin/main 同步结果"]}
```

```json
{"log_id":"worklog-20260928-001","timestamp":"2026-09-28T20:16:19+08:00","actor":"ui-agent","task":"当前页搜索与高频快捷键","changes":["新增聚焦搜索、清空搜索和三类资源主页导航五项可配置动作及默认键位","旧绑定优先、明确清除持久化，搜索框自身允许两项搜索动作","清空和切页取消待执行搜索，并拒绝过期搜索及建议回包","补充中英文文案、UI 合同、模块登记与结构说明"],"affected_files":["src/bookhub/library/repository.py","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web_bridge.py","src/bookhub/i18n/locales/zh-cn.json","src/tests/test_cover_grid_settings.py","src/tests/test_web_bridge_smoke.py","src/tests/js/test_shortcuts.js","src/tests/qa_search_shortcuts_webengine.py","Agent-rule/contracts/ui-contract.md","Agent-rule/registry/module-registry.md","Agent-rule/logs/history/2026-09-28.md","src_construction.md"],"outputs":["Python 全套 353 tests 通过","七组 Node 行为测试通过","临时书库 Qt WebEngine Glass/Vaporwave 真实按键验收通过"],"risks":["快捷键只在应用聚焦时生效；不可搜索页的搜索动作静默无效果"],"next_actions":[]}
```

```json
{"log_id":"worklog-20260927-003","timestamp":"2026-09-27T18:25:10+08:00","actor":"ui-agent","task":"移除标签高亮卡片边缘描边","changes":["移除名称高亮卡片的 1px inset box-shadow，保留圆角底色与原文字颜色","Qt WebEngine 验收加入无 border/box-shadow 的计算样式检查","插入更新 src_construction 说明"],"affected_files":["src/bookhub/ui/web/css/base.css","src/tests/qa_tag_highlight_webengine.py","src_construction.md","Agent-rule/logs/history/2026-09-27.md","Agent-rule/logs/worklog.md"],"outputs":["Glass/Vaporwave 1100/740/600px Qt WebEngine 验收通过","git diff --check 通过"],"risks":[],"next_actions":[]}
```

```json
{"log_id":"worklog-20260927-002","timestamp":"2026-09-27T18:20:13+08:00","actor":"ui-agent","task":"将标签文字高亮接入正式标签目录","changes":["app_settings 保存精确标签名颜色映射和当前书库去重自定义色块，四种更新操作单事务执行","Bridge 增 updateTagHighlight 并在成功后推送最新配置；中英文文案同步","目录名称卡片高亮复用右键菜单，支持取色预览、确认留菜单、删除色块、Shift+F10 和失败回滚","修复删除色块后旧 DOM 按钮脱离导致外部点击误关菜单，并允许菜单内部滚动","同步 UI contract、模块注册表和 src_construction"],"affected_files":["src/bookhub/library/repository.py","src/bookhub/ui/web_bridge.py","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web/css/base.css","src/bookhub/i18n/locales/zh-cn.json","src/tests/test_tag_management.py","src/tests/test_web_bridge_smoke.py","src/tests/js/test_tag_management.js","src/tests/qa_tag_highlight_webengine.py","Agent-rule/contracts/ui-contract.md","Agent-rule/registry/module-registry.md","Agent-rule/logs/history/2026-09-27.md","Agent-rule/logs/worklog.md","src_construction.md"],"outputs":["Python 352 tests 通过","标签、快捷键、合集规则 Node 行为测试与 JS 语法检查通过","临时书库 Qt WebEngine 双皮肤 1100/740/600px 高亮验收通过，既有标签滚动验收通过"],"risks":["原生系统取色弹窗本身未自动化点击；Qt 中通过真实页面的 input/change 事件验证预览和确认路径"],"next_actions":[]}
```

```json
{"log_id":"worklog-20260927-001","timestamp":"2026-09-27T11:19:59+08:00","actor":"ui-agent","task":"修复标签管理目录返回后丢失滚动位置","changes":["标签目录单独保存会话滚动位置，打开详情或切页前记录并在目录渲染后恢复","排序、资源范围及目录失效后复位，详情虚拟网格滚动保持独立","新增 Node 回归和临时书库 Qt WebEngine 双皮肤验收"],"affected_files":["src/bookhub/ui/web/js/app.js","src/tests/js/test_tag_management.js","src/tests/qa_tag_scroll_webengine.py","bugissue.md","src_construction.md","Agent-rule/logs/history/2026-09-27.md","Agent-rule/logs/worklog.md"],"outputs":["修复前 Node 断言失败：undefined !== 600；修复后标签、快捷键、Quick Add 三组 Node 测试通过","Glass/Vaporwave Qt WebEngine 标签滚动验收通过"],"risks":[],"next_actions":[]}
```
```json
{"log_id":"worklog-20260926-001","timestamp":"2026-09-26T11:07:27+08:00","actor":"parser-agent + indexer-agent + ui-agent + maintenance-agent","task":"集合规则扩展为按元数据字段自动归档","changes":["集合规则 v2 每条件增加 field，v1 规则保持来源原名语义，按合集 kind 校验字段与空值/逐项标签匹配","books 增加系列与文本小说导入/手动保留/手动排除标签来源列，旧标签迁移为保留基线；扫描独立保存系列","单项和批量标签变更同事务定向重算已启用合集，失败回滚；Text Novel 主列表显示可排序系列，详情保留路径","右键弹窗与设置页共用字段选择器，字段变更使预览失效；同步双语文案、参考 HTML、合同、角色、注册表、README 和结构说明"],"affected_files":["src/bookhub/library/collection_rules.py","src/bookhub/library/repository.py","src/bookhub/library/scanner.py","src/bookhub/ui/models/resource.py","src/bookhub/ui/web_bridge.py","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web/css/base.css","src/bookhub/i18n/locales/zh-cn.json","src/tests/test_collection_rules.py","src/tests/test_text_scan_incremental.py","src/tests/test_text_novel_sort.py","src/tests/test_web_bridge_smoke.py","src/tests/js/test_collection_rules.js","src/tests/js/test_random_recommendations.js","README.md","README.en.md","Agent-rule/agents","Agent-rule/contracts","Agent-rule/registry/module-registry.md","Agent-rule/project-context.md","src_construction.md"],"outputs":["Python 全量 340 tests 通过","七组 Node 行为测试与两份生产 JS 语法检查通过","Glass/Vaporwave 在 1200/740/600px 真实 Qt WebEngine 中无横向溢出或脚本错误，系列列显示成功","新增双语键值校验通过"],"risks":["旧标签来源不可逆推，迁移后全部保留；过时导入标签需用户手动清理","旧小说系列等下次文本扫描才会补齐","v2.5.0 发行包不包含本次 main 新能力"],"next_actions":[]}
```

```json
{"log_id":"worklog-20260923-003","timestamp":"2026-09-23T19:48:03+08:00","actor":"ui-agent + maintenance-agent","task":"实现 Glass / Vaporwave 无刷新热切换","changes":["将 base.css 改为常驻并为皮肤 stylesheet 标记所属皮肤","首次切换预加载目标皮肤全部 CSS，成功后原子切换 media，后续复用缓存","原位同步 State、body dataset、Vaporwave 背景层、Qt 页面背景和设置分段按钮","视觉切换成功后才通过既有 Bridge 持久化，失败时保持旧皮肤并显示本地化警告","删除重启提示并补充生产 app.js Node 行为测试、结构测试与真实 Qt WebEngine 证据","同步 UI agent、UI contract、module registry 和 src_construction"],"affected_files":["src/bookhub/ui/web/index.html","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web_bridge.py","src/bookhub/i18n/locales/zh-cn.json","src/tests/js/test_ui_skin_hot_swap.js","src/tests/test_web_bridge_smoke.py","Agent-rule/agents/ui-agent.md","Agent-rule/contracts/ui-contract.md","Agent-rule/registry/module-registry.md","Agent-rule/logs/evidence/2026-09-23-ui-skin-hot-swap.md","Agent-rule/logs/history/2026-09-23.md","src_construction.md"],"outputs":["Python 全量 330 tests 通过","七组 Node 行为测试和两份生产 JS 语法检查通过","1400/760/390px 双皮肤双向 Qt WebEngine 验收通过并保存 6 张匿名截图","JSON 校验与 git diff --check 通过"],"risks":["首次切换依赖目标 CSS 能成功从 app scheme 加载；失败时会保留原皮肤并允许重试"],"next_actions":[]}
```

```json
{"log_id":"worklog-20260923-002","timestamp":"2026-09-23T17:45:00+08:00","actor":"maintenance-agent","task":"核对近期 Codex 与 Git 提交并远程发布 v2.5.0","changes":["确认 v2.4.0 后新增标签管理、Quick Add 与批量多选、Library/Text Novel 排序、图片文件夹书籍、集合规则及稳定性修复","推送本地领先的 6 个提交到 origin/main","触发 GitHub Actions Release workflow minor bump，远程完成 Nuitka 构建、压缩和 Release","补充 Release 新功能与升级说明","同步中英文 README 的 v2.5.0 稳定版事实"],"affected_files":["README.md","README.en.md","src/bookhub/version.py","src_construction.md","Agent-rule/logs/history/2026-09-23.md","Agent-rule/logs/worklog.md"],"outputs":["v2.5.0 Release","Simple-Book-library-v2.5.0-win64.zip，200941443 bytes","SHA-256 092d1c3d169b06130ca934728582fa52b4794dc142e467057d1718e3be51ee59","Python 329 passed、70 subtests passed；六组 Node 行为测试和两份生产 JS 语法检查通过"],"risks":["GitHub Actions 报告 actions/cache@v4、checkout@v4、setup-python@v5、softprops/action-gh-release@v2 的 Node.js 20 兼容警告，当前由 Node 24 强制运行"],"next_actions":["升级发布 workflow 中仍以 Node.js 20 为目标的 action 主版本，并重新验证发布链路"]}
```

## 2026-09-20 - README TXT Rules 目标用户说明
```json
{"log_id":"worklog-20260920-003","timestamp":"2026-09-20T16:05:00+08:00","actor":"maintenance-agent","task":"补充 README 的 TXT Rules 目标用户说明及英文翻译","changes":["中文 README 说明 Rules 面向使用自动化下载程序、浏览器插件或油猴脚本收集 TXT 图书后进行分类的用户","英文 README 增加对应的 download automation、browser extensions 和 Tampermonkey/Greasemonkey userscripts 说明","明确 Rules 只负责本地文件识别与分类，不负责下载内容","src_construction 更新公开文档资产说明"],"affected_files":["README.md","README.en.md","src_construction.md","Agent-rule/logs/worklog.md","Agent-rule/logs/history/2026-09-20.md"],"outputs":["中英文新增说明均位于 TXT Rules 小节","英文新增段落保持单段不超过 240 字符","git diff --check 通过"],"risks":["Rules 的实际能力仍限于导入后的本地文件识别与分类，不应被描述为下载器"],"next_actions":[]}
```

## 2026-09-20 - 三类资源多选与原子批量 Quick Add

```json
{
  "log_id": "worklog-20260920-001",
  "timestamp": "2026-09-20T09:30:00+08:00",
  "actor": "library-agent + ui-agent",
  "task": "为图书、文本小说和漫画增加跨视图多选及多合集、多 Tag 批量添加",
  "changes": [
    "Repository 新增混合资源单事务 apply_batch_quick_add，先全量校验再创建合集、写成员和 Tag",
    "Bridge 新增严格 applyBatchQuickAdd JSON interface，返回定向来源页/合集页缓存和 Tag 失效标记",
    "Web UI 新增完整有序数据多选状态机、键盘/右键/ARIA 交互、批量详情面板与分 kind 弹窗",
    "Glass/Vaporwave 补齐选中标记、批量分组和窄窗口样式",
    "同步中英文文案、UI agent/contract、结构说明、行为测试和 GUI 证据"
  ],
  "affected_files": [
    "src/bookhub/library/repository.py",
    "src/bookhub/ui/web_bridge.py",
    "src/bookhub/ui/web/js/app.js",
    "src/bookhub/ui/web/css/skins/glass/components.css",
    "src/bookhub/ui/web/css/skins/vaporwave/components.css",
    "src/bookhub/i18n/locales/zh-cn.json",
    "src/tests/test_collection_kinds.py",
    "src/tests/test_web_bridge_smoke.py",
    "src/tests/js/test_quick_add.js",
    "src/tests/js/test_multi_select.js",
    "Agent-rule/agents/ui-agent.md",
    "Agent-rule/contracts/ui-contract.md",
    "src_construction.md"
  ],
  "outputs": [
    "Python 全量 292 passed, 70 subtests passed",
    "五组 Node 行为测试和两组 JS 语法检查通过",
    "Glass/Vaporwave 在 1400、1120、520px 的 Qt WebEngine 验收通过",
    "Agent-rule/logs/evidence/2026-09-20-batch-quick-add-gui.md"
  ],
  "risks": [
    "本次只增加批量添加；批量移除、删除、打开和封面编辑仍保持单项语义",
    "窄窗口批量弹窗依赖内部纵向滚动查看全部分组和提交按钮"
  ],
  "next_actions": []
}
```

## 记录规则
- 每次任务执行后必须追加一条记录,该记录存放到logs文件夹下的history文件夹中，文件名以年-月-日进行命名，保存为md文档，本文件下方的内容仅为模板和实际参考
- 记录必须包含任务来源、影响范围、产出与风险。
- 字段名保持稳定，便于后续自动检索。

## 每次工作记录模板
```json
{
  "log_id": "worklog-YYYYMMDD-XXX",
  "timestamp": "ISO-8601",
  "actor": "master-agent|maintenance-agent|indexer-agent|parser-agent|thumbnail-agent|ui-agent",
  "task": "string",
  "changes": ["string"],
  "affected_files": ["string"],
  "outputs": ["string"],
  "risks": ["string"],
  "next_actions": ["string"]
}
```

## 2026-09-19 - 发布总书库排序到 origin

完整记录见 `logs/history/2026-09-19.md`。今日 Codex 会话「为总书库增加排列功能」已由 Codex 提交 `dde2105`，本轮只做发布与留档。

```json
{"log_id":"worklog-20260919-003","timestamp":"2026-09-19T16:20:00+08:00","actor":"maintenance-agent","task":"根据今日 Codex 对话将总书库排序功能推送到 origin/main","changes":["确认工作树干净且 feat 已由 Codex 提交为 dde2105","补齐发布留档并将本地领先提交推送到 origin/main"],"affected_files":["Agent-rule/logs/history/2026-09-19.md","Agent-rule/logs/worklog.md","src_construction.md"],"outputs":["origin/main 包含 dde2105 feat: add persistent library sorting","顺带发布当日 P1：c060b72 / 2193f1d / 78e7885 / 31395c5"],"risks":["未触发 Release，安装包仍停在 v2.4.0","不能单独推送 feat 而不带上其之前的 4 个 P1 提交"],"next_actions":["等待用户确认是否 workflow_dispatch 打新 Release"]}
```

## 2026-09-19 - P1 三项缺陷修复

完整记录见 `logs/history/2026-09-19.md`，GUI 与红绿灯证据见 `logs/evidence/2026-09-19-p1-bug-fixes.md`。

```json
{"log_id":"worklog-20260919-001","timestamp":"2026-09-19T18:30:00+08:00","actor":"maintenance-agent","task":"修复并归档 BUG-6、BUG-8、BUG-9","changes":["Qt slot 整型设置统一交给 Repository normalizer","修复 Vaporwave 五个字体资源路径","CBZ v2 匿名 marker 与同源即时/30 天 TTL 两层淘汰","同步主清单、结构说明和日志"],"affected_files":["src/bookhub/ui/web_window.py","src/bookhub/ui/web/css/skins/vaporwave/fonts.css","src/bookhub/library/formats/cbz.py","src/tests/test_repository_orphan_cleanup.py","src/tests/test_web_bridge_smoke.py","src/tests/test_new_formats_import.py","bugissue.md","src_construction.md","Agent-rule/logs/history/2026-09-19.md","Agent-rule/logs/evidence/2026-09-19-p1-bug-fixes.md","Agent-rule/logs/decision-log.md","Agent-rule/logs/worklog.md"],"outputs":["BUG-6/8/9 已归档，主待办剩 8 项","全量 279 passed, 54 subtests passed","四组 Node 与 JS 语法检查通过","双皮肤三视口 GUI 通过"],"risks":["390px Library 保持既有固定双栏压缩布局","BUG-7 未改，仍需真实负载基准"],"next_actions":["按 bugissue.md 处理低-3 与失效范围优化"]}
```

## 2026-09-18 - 启动 Cursor My Machines worker

完整记录见 `logs/history/2026-09-18.md`。

```json
{"log_id":"worklog-20260918-001","timestamp":"2026-09-18T16:35:00+08:00","actor":"master-agent","task":"为本仓库启动 Cursor Agent CLI 的 My Machines worker（agent worker start）","changes":["安装 Cursor Agent CLI 2026.09.15-d2fe57e 并写入用户 PATH","agent login 登录 dr.kenliers@gmail.com","补齐 better-sqlite3 ABI 137 后启动常驻 worker simple-book-library"],"affected_files":["Agent-rule/logs/history/2026-09-18.md","Agent-rule/logs/worklog.md"],"outputs":["worker 已连接，Cursor 可见 1 台机器","workerId=924c5fb2-14f4-47a0-939a-396249fca493","repo=Larliers/Simple-Book-library","入口 https://cursor.com/agents#workerId=924c5fb2-14f4-47a0-939a-396249fca493"],"risks":["关闭 worker 终端即断开","agent update 可能覆盖 ABI 修复","脏工作区与领先 origin 的 4 个提交会被 Cloud Agent 看到","Windows 无 computer use"],"next_actions":["在 cursor.com/agents 选择 simple-book-library 后下发任务","保持 worker 进程不退出"]}
```

## 2026-09-16 - 本地遗留 Issue 全量核验

完整记录见 `logs/history/2026-09-16.md`，动态与 GUI 证据见 `logs/evidence/2026-09-16-known-issues-audit.md`，唯一主清单见仓库根目录 `bugissue.md`。

```json
{"log_id":"worklog-20260916-001","timestamp":"2026-09-16T10:15:00+08:00","actor":"maintenance-agent","task":"全量核验本地遗留 Issue，并整合为唯一主清单","changes":["复核 bugissue、Agent 日志、Text Rules 交接、旧规格、测试输出和崩溃报告","完成临时运行时与双皮肤 GUI 复现","重构 bugissue.md 并新增审计证据和结构说明定位"],"affected_files":["bugissue.md","Agent-rule/logs/evidence/2026-09-16-known-issues-audit.md","Agent-rule/logs/history/2026-09-16.md","Agent-rule/logs/worklog.md","src_construction.md"],"outputs":["主待办 11 项：7 项确认存在、4 项部分存在","全量 270 passed, 43 subtests passed","四组 Node 行为测试和 JS 语法检查通过","git diff --check 通过，临时审计 fixture 已删除"],"risks":["本轮未修复主待办","高 DPI 与 Nuitka 打包保持无法验证","BUG-7 尚需真实重负载基准"],"next_actions":["按 bugissue.md 建议顺序实施","等待用户确认提交和 push 边界"]}
```

## 2026-09-15 - Quick Add 收尾

完整记录见 `logs/history/2026-09-15.md`，GUI 证据见 `logs/evidence/2026-09-15-quick-add-gui.md`。

```json
{"log_id":"worklog-20260915-002","timestamp":"2026-09-15T11:58:00+08:00","actor":"ui-agent","task":"接力 Quick Add 收尾：复核审查项、修 settings 非法字符串、补三类 GUI 与日志","changes":["set_scan_depth 与 set_text_preview_chars 与 getter 共用容错归一化","apply_setting 不再对这两项预先 int()","真实 WebEngine 补齐图书/小说/漫画创建与加入已有合集验收"],"affected_files":["src/bookhub/library/repository.py","src/bookhub/ui/web_window.py","src_construction.md","Agent-rule/logs/worklog.md","Agent-rule/logs/decision-log.md","Agent-rule/logs/history/2026-09-15.md","Agent-rule/logs/evidence/2026-09-15-quick-add-gui.md"],"outputs":["全量 270 passed, 43 subtests passed","双皮肤三类资源 GUI 证据"],"risks":["Vaporwave 600 Text Novel 的 contentArea 未形成内部滚动，scrollTop 保持 0 但写入仍不重绘","Quick Add 改标签仍可能整页重绘","本地 main 领先 origin 4 个提交，未 push"],"next_actions":["等待确认是否提交收尾改动","等待确认是否 push 以及是否包含 09-12/09-13 提交"]}
```

```json
{"log_id":"worklog-20260915-001","timestamp":"2026-09-15T11:17:18+08:00","actor":"ui-agent","task":"Quick Add 合集无刷新与快捷创建","changes":["Repository 新增 apply_collection_membership_changes 单事务校验 kind/ID、同名复用、创建与增删","Bridge 新增 applyCollectionQuickAdd，成功不广播 resourcesChanged","搜索无 Unicode casefold 同名时显示创建并添加；提交期锁定关闭/遮罩/标签/合集","SQLite 异常转为 storage_error；失败留窗，成功只回写合集页缓存与当前详情"],"affected_files":["src/bookhub/library/repository.py","src/bookhub/ui/web_bridge.py","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web/css/base.css","src/bookhub/i18n/locales/zh-cn.json","src/tests/js/test_quick_add.js","src/tests/test_collection_kinds.py","src/tests/test_web_bridge_smoke.py","Agent-rule/contracts/ui-contract.md","Agent-rule/agents/ui-agent.md","src_construction.md"],"outputs":["三类资源 Quick Add 合集无整页重绘","快捷创建与批量确认","提交锁与 storage_error 回归"],"risks":["Quick Add 改标签仍走 addResourceTag 并可能整页重绘","createCollection/renameCollection/deleteCollection 仍全量广播","兼容性：无数据库迁移；旧 setCollectionMembership 改走同一事务且不再广播","回滚方案：回退 3ef3ee1 与 b17a34b"],"next_actions":[]}
```

## 2026-09-13 - 文本小说列表表头排序

完整记录见 `logs/history/2026-09-13.md`，GUI 证据见 `logs/evidence/2026-09-13-text-novel-column-sort-gui.md`。

```json
{"log_id":"worklog-20260913-001","timestamp":"2026-09-13T13:30:05+08:00","actor":"ui-agent","task":"文本小说主页与小说合集 List 表头排序","changes":["Repository 扩展为文件日期及四列表头十档排序","表头原生按钮与下拉共享 setPageSort 和持久化状态","Glass/Vaporwave 增加方向、焦点和窄屏样式"],"affected_files":["src/bookhub/library/repository.py","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web_bridge.py","src/bookhub/ui/web/css/base.css","src/bookhub/ui/web/css/skins/glass/components.css","src/bookhub/ui/web/css/skins/vaporwave/components.css"],"outputs":["主页与合集四列表头升降序","双皮肤 1440/749/390 Qt WebEngine 验收"],"risks":["全量测试仍有两个既有非法整型设置失败","兼容性：旧四档设置继续有效，非法值仍回退 file_mtime_desc；无数据库或资源 payload 迁移","回滚方案：回退本功能提交即可；旧版本读到新增枚举时会回退 file_mtime_desc，无需数据库回滚"],"next_actions":[]}
```

## 2026-09-12 - 截掉字段标签并接入标签前进后退

完整记录见 `logs/history/2026-09-12.md`。

```json
{"log_id":"worklog-20260912-003","timestamp":"2026-09-12T10:45:00+08:00","actor":"ui-agent","task":"截掉字段前缀标签并为标签页接入前进后退","changes":["目录与 get_all_tags 截掉 author/publisher/language/series 前缀","build_metadata_tags 不再写入字段标签","exit_collection/reopen_recent_collection 在标签页退出或重开最近标签"],"affected_files":["src/bookhub/library/metadata.py","src/bookhub/library/repository.py","src/bookhub/ui/web/js/app.js","src/bookhub/ui/web_bridge.py","src/bookhub/i18n/locales/zh-cn.json"],"outputs":["字段标签不再出现在标签目录","同一后退/前进绑定可用于标签详情"],"risks":["存量 tags_json 需重扫才从书本详情清掉","图书详情仍可能显示旧字段标签"],"next_actions":["等待确认是否提交（排除 pycache）"]}
```

## 2026-09-12 - 补齐 open_tag 交互事件

完整记录见 `logs/history/2026-09-12.md`。

```json
{"log_id":"worklog-20260912-002","timestamp":"2026-09-12T10:30:00+08:00","actor":"ui-agent","task":"补齐标签目录 open_tag 可追踪事件","changes":["Bridge.openTag 仅在用户点目录标签时发出 open_tag","目录 click 先 openTag 再拉详情，刷新路径不发","同步 UI contract 与 ui-agent 输出枚举"],"affected_files":["src/bookhub/ui/web_bridge.py","src/bookhub/ui/web/js/app.js","src/tests/test_web_bridge_smoke.py","src/tests/js/test_tag_management.js","Agent-rule/contracts/ui-contract.md","Agent-rule/agents/ui-agent.md"],"outputs":["open_tag 合同闭环","标签专项与 Bridge 冒烟覆盖发出/不发出"],"risks":["loading 硬锁与改范围双请求仍在","add_root 可能过宽置位 tagCatalogInvalidated","未提交且勿带 pycache"],"next_actions":["等待确认是否提交（排除 pycache）"]}
```

## 2026-09-12 - 标签管理目录与混合资源详情

完整记录见 `logs/history/2026-09-12.md`，GUI 证据见 `logs/evidence/2026-09-12-tag-management-gui.md`。

```json
{"log_id":"worklog-20260912-001","timestamp":"2026-09-12T10:08:29+08:00","actor":"ui-agent","task":"新增标签管理目录、混合资源详情与三类范围设置","changes":["漫画标签持久化与三类 Repository 汇总","Bridge 标签接口和独立失效信号","双皮肤目录/详情/设置与请求竞态保护"],"affected_files":["requirements.txt","src/bookhub/library/repository.py","src/bookhub/ui/web_bridge.py","src/bookhub/ui/web_window.py","src/bookhub/ui/web/js/app.js"],"outputs":["标签管理功能","50 项专项测试","真实 Qt WebEngine GUI 验收"],"risks":["两个既有非法整型设置测试仍失败","既有 Vaporwave 字体 404"],"next_actions":[]}
```

## 2026-09-11 - 提交并触发 minor Release

```json
{
  "log_id": "worklog-20260911-012",
  "timestamp": "2026-09-11T19:15:00+08:00",
  "actor": "maintenance-agent",
  "task": "提交文本小说排序与规则扫描改动并触发远程 minor Release",
  "changes": [
    "提交功能改动并 push origin/main",
    "workflow_dispatch bump=minor，从 latest GitHub Release v2.3.0 递增为预期 v2.4.0"
  ],
  "affected_files": [
    ".github/workflows/release.yml"
  ],
  "outputs": [
    "origin/main 功能提交",
    "workflow_dispatch Release"
  ],
  "risks": [
    "工作流另提 chore: release 提交",
    "Nuitka 远程构建可能超过一小时"
  ],
  "next_actions": []
}
```

## 2026-09-11 - 文本标签不再拼入 series

```json
{
  "log_id": "worklog-20260911-011",
  "timestamp": "2026-09-11T19:25:00+08:00",
  "actor": "parser-agent",
  "task": "文本标签不再拼入 series",
  "changes": [
    "scan_text_roots 标签只取 tag 字段拆分结果",
    "去掉 series: 前缀拼凑"
  ],
  "affected_files": [
    "src/bookhub/library/scanner.py",
    "src/tests/test_text_scan_incremental.py",
    "src_construction.md"
  ],
  "outputs": ["详情标签只显示 tag 规则结果"],
  "risks": [
    "Text Rules 的 series 字段仍可配置但扫描结果无处落库",
    "下次扫描会清掉已入库的 series: 标签"
  ],
  "next_actions": []
}
```

## 2026-09-11 - 单行内循环提取与扫描字段刷新

```json
{
  "log_id": "worklog-20260911-010",
  "timestamp": "2026-09-11T19:20:00+08:00",
  "actor": "parser-agent",
  "task": "单行内循环提取与扫描字段刷新",
  "changes": [
    "新增 loop_inline：按行 finditer 取出全部捕获，默认 #([^#\\s]+)、join=newline",
    "scan_text_roots 无论指纹是否变化都跑当前 rules；未变走 update_text_novel_metadata",
    "默认标题链先剥 Title:/标题：再完整首行，去掉 take_after_text(T)"
  ],
  "affected_files": [
    "src/bookhub/library/text_rules/step_handlers.py",
    "src/bookhub/library/text_rules/rule_catalog.py",
    "src/bookhub/library/text_rules/rule_examples.py",
    "src/bookhub/library/scanner.py",
    "src/bookhub/library/repository.py",
    "src/bookhub/i18n/locales/zh-cn.json",
    "src/bookhub/ui/web_bridge.py",
    "src/tests/test_rule_engine.py",
    "src/tests/test_text_scan_incremental.py",
    "src/tests/test_text_novel_sort.py",
    "src_construction.md",
    "Agent-rule/agents/parser-agent.md",
    "Agent-rule/agents/indexer-agent.md",
    "Agent-rule/contracts/indexer-contract.md"
  ],
  "outputs": [
    "一行多个 #tag 可入库为多个标签",
    "改规则后点一次扫描即可刷新字段，不重置 status"
  ],
  "risks": [
    "无自定义 title 时标题变成 TXT 首行",
    "每次扫描用规则覆盖库内 title/author/tags/info_text"
  ],
  "next_actions": []
}
```

## 初始启动记录
```json
{
  "log_id": "worklog-20260411-001",
  "timestamp": "2026-04-11T13:00:00Z",
  "actor": "maintenance-agent",
  "task": "初始化 Agent-rule 规则系统",
  "changes": [
    "创建标准目录结构",
    "初始化核心规则文件",
    "建立 agents/contracts/registry/logs 基线"
  ],
  "affected_files": [
    "Agent-rule/project-context.md",
    "Agent-rule/shared-rules.md",
    "Agent-rule/master-agent.md",
    "Agent-rule/maintenance-agent.md",
    "Agent-rule/handoff-spec.md"
  ],
  "outputs": ["v0.1.0 基线规则可用"],
  "risks": ["后续模块扩展需严格遵守字段稳定性"],
  "next_actions": ["执行首轮模块任务拆分并登记 registry"]
}
```

## 2026-09-11 - 文本小说主页与合集详情排序

```json
{
  "log_id": "worklog-20260911-009",
  "timestamp": "2026-09-11T18:40:00+08:00",
  "actor": "ui-agent",
  "task": "为文本小说区域增加与漫画同形态的排序选项",
  "changes": [
    "books 增加 file_mtime，扫描写入，启动时从指纹或 stat 回填",
    "新增 text_novel_sort_order_main / text_novel_sort_order_fav，默认 file_mtime_desc",
    "Text Novel 主页与小说合集详情标题栏增加四档下拉，合集详情真正按所选排序",
    "图书馆缺省仍按标题，随机推荐与漫画合集缺口不改"
  ],
  "affected_files": [
    "src/bookhub/library/repository.py",
    "src/bookhub/library/scanner.py",
    "src/bookhub/ui/web_bridge.py",
    "src/bookhub/ui/web/js/app.js",
    "src/bookhub/i18n/locales/zh-cn.json",
    "src/tests/test_text_novel_sort.py",
    "src/tests/test_web_bridge_smoke.py",
    "src/tests/test_comic_search.py",
    "Agent-rule/contracts/ui-contract.md",
    "Agent-rule/agents/ui-agent.md",
    "src_construction.md"
  ],
  "outputs": [
    "小说列表可按文件日期或标题正逆序排列并跨重启保持",
    "合集详情排序与主页分键持久化"
  ],
  "risks": [
    "已有小说库首次打开默认从标题 A-Z 变为文件日期新到旧",
    "file_mtime=0 且文件缺失的行每次启动仍会尝试回填"
  ],
  "next_actions": []
}
```

## 2026-09-11 - 推送 Codex 文本小说改动并远程 minor Release

```json
{
  "log_id": "worklog-20260911-008",
  "timestamp": "2026-09-11T17:45:00+08:00",
  "actor": "master-agent",
  "task": "扫描最近一次 Codex 对话后推送未发布提交并触发远程 minor Release",
  "changes": [
    "确认 Codex 会话 01a08f8b 已完成本地提交：文本小说 Grid/同名封面与设置页缩略图清空/重建",
    "rebase origin/main，接入已发布的 chore: release v2.2.0，避免漏功能空 bump",
    "不提交已跟踪的 library_viewmodel pycache",
    "workflow_dispatch bump=minor，从 latest GitHub Release v2.2.0 递增为预期 v2.3.0"
  ],
  "affected_files": [
    "Agent-rule/logs/worklog.md",
    "Agent-rule/logs/history/2026-09-11.md",
    "Agent-rule/logs/decision-log.md",
    "src_construction.md"
  ],
  "outputs": [
    "main 含 Codex 两个功能提交",
    "远程 Nuitka 打包 GitHub Release v2.3.0"
  ],
  "risks": [
    "工作流先改 version.py 再 Nuitka，构建失败时 tag 已存在",
    "Nuitka 超时上限 120 分钟"
  ],
  "next_actions": []
}
```

## 2026-09-11 - 文本小说缩略图清空与重建

```json
{
  "log_id": "worklog-20260911-007",
  "timestamp": "2026-09-11T17:29:42+08:00",
  "actor": "thumbnail-agent",
  "task": "补齐设置页文本小说缩略图清空与重建",
  "changes": [
    "Settings 缩略图任务增加 text_novel scope 的 cleanup/regenerate 两个入口",
    "抽取 text_cover 共享服务供扫描和设置页重建复用",
    "清空仅删除受控缓存并清除封面状态；重建保留有效 manual，否则读取当前 sidecar",
    "Settings 在 390px 使用单列外壳，长按钮可换行并提供键盘焦点样式"
  ],
  "affected_files": [
    "src/bookhub/library/text_cover.py",
    "src/bookhub/library/repository.py",
    "src/bookhub/library/scanner.py",
    "src/bookhub/library/thumbnail_tasks.py",
    "src/bookhub/library/thumbnail_worker.py",
    "src/bookhub/ui/web/js/app.js",
    "src/bookhub/ui/web/css/base.css",
    "src/bookhub/ui/web_bridge.py",
    "src/bookhub/i18n/locales/zh-cn.json",
    "src/tests/test_text_thumbnail_tasks.py",
    "src/tests/test_web_bridge_smoke.py"
  ],
  "outputs": [
    "设置页六个分 scope 缩略图维护按钮",
    "59 项专项 Python 测试与 4 个 subtests 通过",
    "Glass/Vaporwave 在 1440/749/390 无页面横向溢出"
  ],
  "risks": [
    "Vaporwave 既有 Sora/SpaceMono 字体文件 404，不由本功能引入",
    "全量测试仍有两个既有 Repository 非法整型设置失败"
  ],
  "next_actions": []
}
```

## 2026-09-11 - 文本小说 Grid 与同名封面优化

```json
{
  "log_id": "worklog-20260911-006",
  "timestamp": "2026-09-11T16:55:06+08:00",
  "actor": "ui-agent",
  "task": "文本小说 Grid 与同名封面优化",
  "changes": [
    "Text Novel 独立持久化 Grid/List，首次默认 Grid，List 仅保留标题、作者、标签、路径",
    "扫描同目录同 stem 的 webp/png/jpg/jpeg，按固定优先级生成 360x540 内 WebP 缓存",
    "新增 cover_source 与 cover_fingerprint，旧 Text Novel 非空封面迁移 manual，sidecar 增删改随重扫更新",
    "Grid 保留详情、双击打开、右键、搜索、选中、虚拟化与键盘选择",
    "修复 390px 下三列外壳裁掉搜索和视图按钮的问题"
  ],
  "affected_files": [
    "src/bookhub/library/repository.py",
    "src/bookhub/library/scanner.py",
    "src/bookhub/ui/web_bridge.py",
    "src/bookhub/ui/web_window.py",
    "src/bookhub/ui/web/js/app.js",
    "src/bookhub/ui/web/css/base.css",
    "src/bookhub/ui/web/css/skins/glass/components.css",
    "src/bookhub/ui/web/css/skins/vaporwave/components.css",
    "Agent-rule/registry/module-registry.md",
    "src/tests/test_text_scan_incremental.py",
    "src/tests/test_cover_grid_settings.py",
    "src/tests/test_web_bridge_smoke.py",
    "src/tests/js/test_random_recommendations.js"
  ],
  "outputs": [
    "同名封面自动缓存、刷新和删除回退",
    "Text Novel Grid/List 独立视图",
    "双皮肤多视口 GUI 验收证据"
  ],
  "risks": [
    "Vaporwave 既有 Sora/SpaceMono 字体文件 404，不由本功能引入",
    "全量测试仍有两个既有 Repository 非法整型设置失败"
  ],
  "next_actions": []
}
```

## 2026-09-11 - 提交并触发远程 Release

```json
{
  "log_id": "worklog-20260911-005",
  "timestamp": "2026-09-11T13:05:00+08:00",
  "actor": "ui-agent",
  "task": "提交快捷键改动并触发远程 minor Release",
  "changes": [
    "提交快捷键、合集分键与侧键识别，排除 pyc",
    "触发 GitHub Actions Release bump=minor"
  ],
  "affected_files": [".github/workflows/release.yml"],
  "outputs": ["origin/main 功能提交", "workflow_dispatch Release"],
  "risks": ["工作流会再提交 chore: release 并打 tag", "Nuitka 远程构建可能超过一小时"],
  "next_actions": []
}
```

## 2026-09-11 - 快捷键绑定识别鼠标侧键

```json
{
  "log_id": "worklog-20260911-004",
  "timestamp": "2026-09-11T13:10:00+08:00",
  "actor": "ui-agent",
  "task": "修复快捷键绑定无法识别鼠标侧键",
  "changes": [
    "JS 识别 button/which/buttons、BrowserBack 与 keyCode 166/167，并在 pointerdown/mousedown/mouseup/auxclick 去重录入",
    "ShortcutWebView 过滤 Chromium 子控件上的 Back/Forward",
    "Windows 原生过滤 WM_XBUTTONDOWN 与 WM_APPCOMMAND"
  ],
  "affected_files": [
    "src/bookhub/ui/web/js/app.js",
    "src/bookhub/ui/web_window.py",
    "src/tests/js/test_shortcuts.js",
    "src/tests/test_web_bridge_smoke.py",
    "Agent-rule/contracts/ui-contract.md",
    "Agent-rule/registry/module-registry.md"
  ],
  "outputs": [
    "侧键三条通道归一为 MouseBack/MouseForward",
    "专项测试覆盖映射、子控件与 auxclick 去重"
  ],
  "risks": [
    "Chromium 独立 HWND 仍可能不进 Qt 消息泵",
    "应用内未绑定的侧键不再触发网页前进/后退"
  ],
  "next_actions": []
}
```

## 2026-09-11 - 合集退出/进入拆分与按页记忆

```json
{
  "log_id": "worklog-20260911-003",
  "timestamp": "2026-09-11T12:55:00+08:00",
  "actor": "ui-agent",
  "task": "把合集导航从单一切换拆成退出与进入最近系列，并按合集页独立记忆",
  "changes": [
    "新增 exit_collection 与 reopen_recent_collection，移除 toggle_recent_collection",
    "State.recentCollections 按 collections/novel_collections/comic_collections 分记",
    "非合集页、列表态退出、详情态进入分别提示"
  ],
  "affected_files": [
    "src/bookhub/library/repository.py",
    "src/bookhub/ui/web/js/app.js",
    "src/bookhub/ui/web_bridge.py",
    "src/bookhub/i18n/locales/zh-cn.json",
    "src/tests/js/test_shortcuts.js",
    "src/tests/test_web_bridge_smoke.py",
    "src/tests/test_cover_grid_settings.py"
  ],
  "outputs": [
    "设置导航组显示进入最近系列与退出当前系列",
    "专项测试覆盖三类独立记忆与删除失效"
  ],
  "risks": [
    "已保存的 toggle_recent_collection 绑定不会迁移",
    "全量测试仍有两个既有非法整型失败"
  ],
  "next_actions": []
}
```

## 2026-09-11 - 关闭 open_resource 可追踪交互事件

```json
{
  "log_id": "worklog-20260911-002",
  "timestamp": "2026-09-11T12:45:00+08:00",
  "actor": "ui-agent",
  "task": "接管 Codex 快捷键 WIP 并补齐审查未结案的外部打开事件",
  "changes": [
    "openResource 成功解析到存在的目标后发出 event/resource_id/timestamp",
    "缺失资源或缺失文件不发出成功事件，仍走原有 toast",
    "同步 Shortcut 合同、shortcut_action_dispatcher 输出与 Bridge 冒烟断言"
  ],
  "affected_files": [
    "src/bookhub/ui/web_bridge.py",
    "src/tests/test_web_bridge_smoke.py",
    "Agent-rule/contracts/ui-contract.md",
    "Agent-rule/registry/module-registry.md"
  ],
  "outputs": [
    "interactionEvent 信号可被测试连接断言",
    "Repository/Bridge 专项 47 项通过"
  ],
  "risks": [
    "全量测试仍有 2 个既有非法整型设置容错失败",
    "Vaporwave 仍有 2 个既有 SpaceMono 字体 404"
  ],
  "next_actions": []
}
```

## 2026-09-09 - 新增随机推荐页面

```json
{
  "log_id": "worklog-20260909-003",
  "timestamp": "2026-09-09T13:10:10+08:00",
  "actor": "ui-agent",
  "task": "新增图书、小说、漫画三列随机推荐页面及会话缓存",
  "changes": [
    "新增 random_recommendations 导航、只读 Bridge 接口与三列推荐视图",
    "推荐卡所有详情和资源动作继承列级 sourcePage",
    "仅扫描、资源新增/删除使缓存失效，并用 request id 阻止旧回调写回",
    "补齐 Glass/Vaporwave 样式、中文文案、行为测试与实际 GUI 验收"
  ],
  "affected_files": [
    "src/bookhub/ui/web_bridge.py",
    "src/bookhub/ui/web_window.py",
    "src/bookhub/ui/web/js/app.js",
    "src/bookhub/ui/web/css/base.css",
    "src/bookhub/ui/web/css/skins/glass/components.css",
    "src/bookhub/ui/web/css/skins/vaporwave/components.css",
    "src/bookhub/i18n/locales/zh-cn.json",
    "src/tests/test_web_bridge_smoke.py",
    "src/tests/js/test_random_recommendations.js"
  ],
  "outputs": [
    "每类最多 3 项且来源隔离的会话级推荐",
    "可执行的前端缓存、重抽、并发与来源路由行为测试",
    "Agent-rule/logs/evidence/2026-09-09-random-recommendations-gui.md"
  ],
  "risks": [
    "全量测试仍有 2 个既有非法整型设置容错失败",
    "Vaporwave 仍有 2 个既有 SpaceMono 字体 404"
  ],
  "next_actions": []
}
```


---

## 2026-04-13 - Collections & Favorites 模块实现

### 任务
完善 Collections 和 Favorites 模块（自定义书单），以及配套的右键菜单功能。

### 实现内容

**新增文件**:
1. `src/bookhub/ui/pages/collections_page.py`
   - `CollectionsPage` - 主书单列表页，网格展示，支持增删改
   - `CollectionCard` - 书单卡片（彩色首字母封面）
   - `CollectionDetailPage` - 书单内书籍列表

2. `src/bookhub/ui/pages/favorites_page.py`
   - `FavoritesPage` - 收藏书籍展示页
   - `FavoriteBookCard` - 收藏书籍卡片

3. `src/bookhub/ui/dialogs/add_to_collection_dialog.py`
   - `AddToCollectionDialog` - 添加到书单对话框
   - 支持搜索书单、复选框批量选择、新建书单

**修改文件**:
4. `src/bookhub/library/repository.py`
   - 新增 SQLite 表：collections, collection_books, favorite_books
   - 新增 15 个 CRUD 方法支持书单和收藏功能

5. `src/bookhub/ui/widgets/book_card.py`
   - 新增 `install_book_context_menu()` 函数
   - 右键菜单：添加/移除收藏、添加到书单

6. `src/bookhub/ui/app_window.py`
   - 将 Collections 和 Favorites PlaceholderPage 替换为真实页面

### 技术栈
- PySide6 (UI framework)
- SQLite (通过现有 LibraryRepository._connection() 扩展)
- hashlib (书单封面颜色哈希)

### 设计决策
- 书单封面使用书单名称的 MD5 哈希选取颜色，显示首字母缩写（类似 Google Material Design）
- 右键菜单通过 `install_book_context_menu()` 函数在外部安装，不侵入 BookCardWidget 原有结构
- 收藏和书单使用独立 SQLite 表，与现有 books 表通过 book_id 关联
- 懒初始化 DB 表（首次调用时创建），不修改 _init_db 方法

### 后续
- 在 library_page.py 中调用 `install_book_context_menu(card, repository)` 后，右键菜单即可生效

---

## 2026-04-23 - QuickAddDialog 顶部白色层问题留档（仅记录）

### 任务
用户反馈右键弹窗中“添加标签”文字下方仍有白色层，本次仅做问题留档，不继续改代码。

### 现象
- 已移除书名条样式层与书单左侧 LIST 列后，顶部区域仍存在层级感（白色/浅色层视觉）。

### 初步判断
- 问题更可能来自 `titleBar` 容器样式而非 `bookLabel` 文本自身。
- 重点关注：
  - `QWidget#titleBar` 的 `background-color`
  - `QWidget#titleBar` 的 `border-bottom`

### 影响文件（观察范围）
- `src/bookhub/ui/dialogs/quick_add_dialog.py`
- `src/bookhub/ui/resources/styles.py`（如需排查全局样式覆盖）

### 风险
- 若直接调整标题栏样式，可能影响弹窗边界层次感与关闭按钮可见性，需要视觉回归确认。

### 后续建议
1. 将 `titleBar` 背景与 `dialogBody` 统一；
2. 去除 `titleBar` 下边框分割线；
3. 若问题仍在，排查全局 QSS 通配规则优先级。

---

## 2026-05-03 - Settings 路径删除按钮遮挡修复

### 任务
修复 Settings 页面中 Library/Comic 路径列表右侧 Delete 按钮被遮挡的问题。

### 实现内容

**修改文件**:
1. `src/bookhub/ui/pages/settings_page.py`
   - 引入 `Qt` 与 `QAbstractItemView`。
   - `folders` 与 `comic_folders` 统一设置滚动策略：
     - 关闭横向滚动条 `ScrollBarAlwaysOff`
     - 垂直滚动模式 `ScrollPerPixel`
     - 垂直滚动条 `ScrollBarAsNeeded`
   - 路径行构建重构为共享方法 `_append_root_row(...)`，避免 Library/Comic 两套逻辑漂移。
   - 路径标签改为单行显示（`setWordWrap(False)`），并保留文本可选中与 tooltip。
   - Delete 按钮设置最小宽度 `72` 且右对齐，行右侧内边距增加到 `12`，保证窄宽度下不被遮挡。

2. `src_construction.md`
   - 在 `settings_page.py` 条目中插入本次修复说明，更新当前事实文档。

### 风险与验证
- 风险较低：仅调整设置页路径行布局与列表滚动策略，不涉及扫描/存储逻辑。
- 验证标准：窄窗口宽度下 Delete 按钮完整可见且可点击；Library/Comic 两个列表行为一致。

---

## 2026-09-19 - 总书库与书籍合集持久化排序

### 任务
为总书库和已打开的书籍合集详情增加持久化排序，并复用 Text Novel 的下拉与 List 表头交互。

### 实现内容
- Repository 新增 `library_sort_order_main`、`library_sort_order_fav`：总书库支持 10 档字段排序，书籍合集再增加加入时间升/降序；非法值分别回退到 `title_asc`、`added_desc`。
- Bridge 为两类 payload 增加 `sort`，扩展 `setPageSort(page, order)`，保持主页与合集状态独立，并在排序后的资源上继续搜索过滤。
- Web UI 为总书库显示 10 档下拉、合集详情显示 12 档下拉；List 保留封面列，标题/作者/标签/路径使用原生按钮并同步箭头与 `aria-sort`。
- 600px 以下为总书库和书籍合集详情启用现有单列响应式布局，保证 390px 下返回按钮、排序下拉及表格无横向溢出。
- 同步 UI contract、UI agent、module registry 与 `src_construction.md`。

### 影响、兼容性与回滚
- 影响仅限 Library 主页和已打开的书籍合集详情；合集总览、Text Novel、Comic、搜索范围及 Grid/List 切换规则不变。
- 无数据库 schema 迁移；旧库自动补默认设置。旧版本会忽略新增设置键，新版本遇到非法值会分别回退到 `title_asc` / `added_desc`。
- 回滚时可直接回退本功能代码；`app_settings` 中遗留的两个新增键可安全保留，无需清库或数据迁移。

### 验证结果
- Python 全套：`283` 项通过。
- Node 行为测试：random recommendations、tag management、shortcuts、quick add 共 4 组通过。
- Qt WebEngine GUI：Glass/Vaporwave 两套皮肤，Library/合集详情的 1440、749、390px 均通过；下拉数量、选中态、表头双向切换、箭头、`aria-sort`、封面列、返回按钮、持久化和横向溢出均已检查，控制台脚本错误为空。

---

## 2026-09-22 - 集合规则独立交互原型

### 任务
在正式实现搁置期间，先提供可双击检查的单文件 HTML 原型，用虚构数据确认合集右键入口、设置页统一管理和规则编辑流程。

### 实现内容
- 根目录新增 `collection-rules-prototype.html`，全部 CSS/JavaScript 内联，不依赖网络、运行时 Bridge、数据库或真实书库。
- 使用书籍、Text Novel、Comic 三类虚构合集，模拟合集右键“编辑集合规则…”与“设置 → 集合规则”双入口，两处复用同一规则状态和编辑器语义。
- 条件编辑支持全部/任一、包含/不包含/开头/结尾/完全等于和逐条件大小写开关；模拟影响预览、关闭规则两种处置、手动排除与取消排除。
- 增加 Glass/Vaporwave 和桌面/740px/600px 预览切换；窄屏将规则列表与编辑器纵向排列，600px 主导航只保留图标。
- 仅同步 `src_construction.md`、worklog、decision-log 与当日 history；正式 UI、Repository、Bridge、扫描、contracts、README 均未修改。

### 影响、兼容性与回滚
- 原型位于项目根目录且不被应用加载；直接双击即可检查，刷新页面恢复初始演示数据。
- 不新增依赖、配置、持久化或 schema，不能作为已实现产品能力对外声明。
- 回滚只需移除该 HTML 及本次文档留档，不影响运行时和用户数据。

### 验证结果
- 内嵌 JavaScript 语法与 DOM 行为契约通过。
- 离屏 Qt WebEngine 验证 7 个合集、三类规则列表、右键菜单键盘焦点、共享编辑器、条件增删、命中列表、弹窗返回和关闭规则分支。
- Glass desktop、Glass 740px、Vaporwave 600px 均无 body/stage 横向溢出，窄屏弹窗限制在模拟视口内；人工截图检查后修正 600px 主导航文字竖排。
- 全量 313 个 Python 测试和 5 组既有 Node 行为测试通过；双轨审查发现的弹窗栈、焦点恢复、ARIA 状态和预览明细问题已修正并复验。

---

## 2026-09-21 - 总书库图片文件夹书籍导入

### 任务
沿用总书库根目录扫描，在单次遍历中把符合门槛的图片目录作为普通书籍导入，并贯通封面、缓存、合集和外部打开。

### 实现内容
- 候选限定根下第 1～`scan_depth` 层、无子目录、直接图片至少 3 张且严格多于其他文件；支持 JPG/JPEG/PNG/WebP/GIF/BMP/TIF/TIFF，合格目录内部文件不再单独入库。
- 图片书以 `.imgfolder` / `book` 入库；直接文件名、size、mtime_ns 形成快照，自然序首图持久化到新增的 `books.cover_image_path`，旧数据库自动迁移。
- 扫描根完整可读后才执行缺失/失格清理；失格删除记录及收藏/合集关联，摘要增加图片书识别、新增、更新与失效移除指标。
- Library 缩略图任务可从保存的首图重建 `book/compressed` WebP；手动封面有效时保留，损坏首图以结构化 warning 降级。
- Bridge 下发 `coverImage`；双击打开首图，右键打开目录；总书库与书籍合集复用左上角 `.format-badge` 显示 `IMG`。
- 同步 Indexer/Thumbnail/UI agent 与 contract、module registry、project context、中英文 README 和 `src_construction.md`。

### 影响、兼容性与回滚
- `books.cover_image_path` 为可空追加列；旧数据库启动时原位迁移，普通书记录保持 `NULL`。旧版本会忽略该列，回滚代码后可安全保留，无需清库。
- 新资源仍是 `resource_type=book`，搜索、排序、Tag、推荐和书籍合集沿用现有接口；不新增导航、设置或依赖。
- 扫描只读取用户书库；失踪/失格删除沿用现有数据库关联清理。代码回滚不会删除源图片，已生成的受控缩略图可由现有 Library 清理任务移除。
- 用户样本仅做只读资格核验；实现和 GUI 验收均使用临时数据库、缓存与虚构图片。

### 验证结果
- 新增专项覆盖资格边界、八类图片扩展、自然排序、冲突、增量、手动封面、失效/不可访问及重叠根、迁移、重建和 Bridge 交互；双轴审查修复后 Python 全量 313 项通过。
- 五组 Node 行为测试、`app.js` / `text_rules.js` 语法检查和 `git diff --check` 通过。
- Glass/Vaporwave 的总书库与书籍合集在 1400/760/390px 真实 Qt WebEngine 验收通过，无脚本错误或横向溢出。
- 用户 `E:/DL book/设定集` 仅只读核验，识别 1 个合格目录（80 JPG、0 其他文件、0 子目录）。

---

## 2026-09-20 - 双语 README 用户向重写与公开主截图

### 任务
将中英文 README 重组为面向个人藏书用户的产品入口，并用匿名演示数据生成当前 Web UI 的 1920×1080 Glass 主截图。

### 实现内容
- `README.md` / `README.en.md` 改为“定位与下载 → 截图 → 目标用户 → 核心能力 → 稳定版/main → 上手 → 格式 → 隐私与限制 → 开发与帮助”的用户向顺序。
- 保留两份 README 各一个 `**v2.4.0**` 标记，稳定版与 main 未发布能力分开描述，避免 Release 安装包承诺源码独有功能。
- 新增 `docs/assets/screenshots/simple-book-library-glass-1920x1080.png`：真实 Qt WebEngine、Glass 日间、隔离临时数据库、虚构书名与程序生成封面。
- `shared-rules.md` 增加对外文档维护规则，`project-context.md` 规则版本升级为 `v0.1.1`；业务 agent、contract 与 registry 不变。
- `src_construction.md` 插入公开文档资产路径，保持当前事实结构。

### 影响、兼容性与回滚
- 仅修改公开文档、截图资产和规则说明，不改变运行时代码、数据库、CLI、模块接口或依赖。
- 现有 Release workflow 仍可通过粗体版本标记同步两个 README。
- 回滚时可恢复两份 README 与规则文档并删除新增截图；用户数据和运行时无需迁移。

### 验证结果
- 远端 tags、本地 tag 与 `APP_VERSION` 均确认最新稳定版本为 `v2.4.0`。
- 截图尺寸为 1920×1080、492557 bytes；真实页面 `scrollWidth == clientWidth == 1920`，脚本错误为空。
- 截图正文仅出现 `C:\DemoLibrary\...` 演示路径，不含用户目录或工作区路径；人工目检封面、详情、排序与导航清晰可见。
- 中英文 README 本地链接完整，各有一个 Release workflow 可识别的版本标记；`git diff --check` 通过。

---

## 2026-09-20 - README TXT Rules 目标用户补充

### 任务
补充文本小说 Rules 面向的实际用户场景，并提供自然的英文翻译。

### 实现内容
- 中文 README 说明：使用自动化程序、浏览器插件或油猴脚本从网站收集 TXT 图书后，可用 Rules 提取标题、作者和标签并分类，避免逐本手动打 Tag。
- 英文 README 对应说明 download automation、browser extensions 和 Tampermonkey/Greasemonkey userscripts 用户。
- 中英文均明确 Rules 只负责本地文件识别与分类，不负责下载内容。
- 更新 `src_construction.md` 的公开文档资产说明。

### 验证结果
- 英文新增说明的每个段落均不超过 240 个字符。
- `git diff --check` 通过。

---

## 2026-09-23 - 三类合集的集合规则自动归档

### 任务
把已批准的集合规则原型实现为 Book、Text Novel、Comic 共用的正式功能，并保持旧库、手动合集成员和扫描结果兼容。

### 实现内容
- 新增独立 `collection_rules.py`，按来源原名执行 all/any、五种字符串操作符和逐条件大小写。
- SQLite 自动迁移合集规则字段、成员 manual/rule 双来源与 Book/Comic 排除表；预览、保存、关闭转换、排除恢复和扫描重算均保持事务边界。
- `ScanWorker` 在报告写入前按 scope 重算；规则失败只回滚该轮成员变化，保留已完成扫描并写 warning/错误日志。
- Bridge 新增五个稳定接口与预览 token；前端实现合集右键模态、Settings 双栏共享编辑器、关闭选择、分页预览、排除管理、焦点恢复和定向页面回写。
- Glass/Vaporwave 共用结构并分别补视觉层；740px/600px 分级降栏。同步双语 README、UI 参考、角色/合同、模块注册表与结构说明。

### 验证结果
- 实施中完整 Python/Node 门禁：329 tests passed。
- 真实 Qt WebEngine、多宽度双皮肤门禁和最终审查结果见当日 history/evidence。
- Standards/Spec 双轴审查发现并修复：空合集重复加载、空白草稿条件前后端不一致、右键模态焦点返回隐藏菜单项，以及零自动成员规则绕过关闭方式；均补入回归测试。

---

## 2026-09-26 - 文本小说按作者自动归档预设

### 任务
将已审核的 HTML 示例实现为文本小说专用归档预设，含双入口、预览确认、扫描持续更新、冲突跳过和关闭方式。

### 实现内容
- 增量迁移预设归属列与作者键索引；批量分组及成员重算与现有扫描规则共用事务，手动成员、排除记录和空集合保留。
- Bridge 使用预览令牌和数据库快照防止过期保存；集合页与设置页共用配置组件，受管集合的危险操作被 UI 与 Repository 双重阻止。
- 集合规则摘要、卡片成员数及封面候选批量读取；同步中英文文案、HTML 示例、合同、角色、模块登记和结构说明。

### 验证结果
- 临时 SQLite 回归、完整 Python 349 tests、七组 Node 行为测试和真实 Qt WebEngine 双皮肤 1100/740/600px 双入口/键盘/启停/溢出检查通过；未打开真实用户书库。

---

## 2026-11-15 - 全项目性能审查与重扫清空书籍标签修复

### 任务
按 README 检查代码结构与优化方向（扫描提速、数据库搜索与维护、交互体验、潜在缺陷、遗留清单），面向 1K 以上显示器（用户含 4K 100%）；同时修复审查中核实的数据丢失缺陷。

### 实现内容
- `scanner._build_payload` 不再携带 `tags_json`/`status`；`repository.upsert_book` 在字段缺省时保留库中旧值。
- 新增 `test_reprocess_keeps_manual_tags_and_status` 回归。
- `bugissue.md` 新增 DATA-1 归档、阶段 A～E 新条目、PRODUCT-3 暂缓项，刷新既有条目行号并重排实施顺序。
- 新增 `history/2026-11-15.md` 与 `evidence/2026-11-15-performance-audit.md`；更新 `src_construction.md`。

### 验证结果
- 全量 Python 360 passed / 72 subtests passed；对照脚本证明旧载荷清空标签、新载荷保留。

### 风险
- 已被旧版本清空的书籍标签无法恢复；审查新增条目多为静态证据，修复前需补运行时验证。

---

## 2026-11-15 - 阶段 A 缺陷修复（最小改动版）

### 任务
按 karpathy 原则修复审查阶段 A：缺失清理 IO 错误、合集查询吞错、任务互斥、更新检查线程泄漏、关窗协作取消、saveTextRules 返回值。

### 实现内容
- `scanner._source_missing` 替换缺失清理的 `exists()`；合集查询收窄为 `sqlite3.Error` 并记日志，删除 `get_favorite_books`。
- `web_window._reject_if_busy`、`start_scan` 返回 bool、`closeEvent`；`TaskCancelled` 经 worker 进度回调传播；漫画线程池 `cancel_futures`；`UpdateCheckWorker.result_ready` + `deleteLater`。
- A-2 经实验证伪关闭；新增 A-5 记录未处理的子目录遍历失败保护过宽问题。

### 验证结果
- 全量 Python 364 passed / 74 subtests passed；真实 ScanWorker 中断实测 0.00s 停止且不写报告。

### 风险
- 单个文件内部的长操作不可中断；四个 worker 逐个最多等 5 秒；未做真实窗口关闭的 GUI 验证。

---

## 2026-11-15 - 阶段 B：4K 大屏体验优化

### 任务
按 bugissue 阶段 B 修复网格放大发糊、大屏尺寸偏小、主区整块模糊、缓冲与解码过多、间距/描边设置失效；新增 B-6 缩放百分比提示。

### 实现内容
- 自动列数（默认）+ 按 devicePixelRatio 封顶卡宽；缓冲默认 2、封面 lazy；Glass 主区关闭模糊。
- 间距/描边 CSS 变量接通，颜色留空跟随皮肤；一次性迁移旧默认值。
- app-shell 与详情区 clamp()，2560 断点。
- 缩放提示、设置页缩放行、Ctrl+0 重置。

### 验证结果
- 全量 Python 367 passed / 74 subtests passed；4K 200% 与 2560 100% 真机 CDP 实测通过；测试后已恢复用户偏好。

### 风险
- 用户 4K 屏实为 200% 系统缩放；125%/150% 未实测；200% 下封面较小以换取清晰。

---

## 2026-11-15 - 阶段 D：交互与刷新

### 任务
按 bugissue 阶段 D 修复低-5、OPT-1 + D-1、OPT-2、OPT-3、D-2、D-3；用户追加网格设置即时重排、建议框 Enter/方向键/Esc、缩放提示避让。commit 与 push 由用户手动执行。

### 实现内容
- Repository 单行按 `resource_id` 查询；Bridge 详情/打开文件夹复用。
- `push_resources(pages=...)` 定向推送受影响资源族，`partial: true`；网格载荷去 `info`、去逐项 `is_file`，漫画封面前端回退。
- 前端 `handleResourcesChanged` 合并部分页；当前页被触及时保留单选/多选与滚动。
- 标签范围刷新唯一拥有者为 `settingsChanged`；强制刷新不被 `tagLoading` 吞掉。
- `add_root` 不再使标签目录失效。
- 搜索 300ms / 建议 120ms 防抖与键盘操作；Toast 上限 3、同文合并、按类型着色；列表固定布局 + 实测行距。
- 实机发现并修复 D-4：同页重渲染时滚动归零（恢复早于占位撑开）。

### 验证结果
- 全量 Python 374 passed / 74 subtests passed；新增 Node 夹具 `test_interaction_refresh.js`。
- 真实书库 CDP：全量载荷约 3.73 MB → 1.14 MB；标签增删定向推送约 125 KB，滚动/单选/多选保持；范围切换 1 次请求；双皮肤列表行距一致；测试标签零残留，偏好与快照一致。

### 风险
- 部分推送仍整页重挂载当前页（未做行级 diff）；未在 20k 级书库实测。
- 合集概览页收到部分推送时仍清空选择（概览无资源多选，符合旧行为）。

### 2026-12-12 实验性拓展 · 漫画视频识别

### 任务
按已确认计划落地「漫画目录视频识别」实验性拓展：设置新增实验性拓展页、漫画页顶栏分段切换、首帧 WebP 封面、双击播放。原型 `experimental-video-prototype.html` 先经用户审核通过。

### 实现内容
- `comics` 新增 `media_kind` / `duration_ms` / `media_width` / `media_height`，旧库迁移并把 `.cbz` 行回填为 `cbz`；索引移到迁移之后创建。
- 扫描新增 `include_videos`（设置 `comic_video_scan_enabled`，默认关）：漫画根 ≤5 层视频每文件一行，纯视频文件夹可入库；标题 stem + 同根重名补父目录名且重扫稳定；不与目录/CBZ 判定同名冲突。
- 关闭开关时缺失清理跳过视频行（冻结），重开才恢复删除并记 `type=comic_video`。
- 新增 `video_frame.py`：QtMultimedia 取首帧、长边 1280、存 WebP，回传时长与分辨率，失败不抛。
- `regenerate_comic_thumbnails` 视频行主线程串行取帧（4s 超时），图片漫画仍并行；失败写回时长并保留占位卡。
- Bridge 漫画页拆 `items` / `videoItems` + `comicCount`/`videoCount`/`videoSort`；`openResource` 视频直达源文件；`count_catalog` 增 `videos`。
- 前端：设置页实验性拓展（真实开关 + 2 张置灰卡 + 立即扫描 + 冻结提示）；漫画页分段按钮；16:9 视频虚拟网格、VIDEO 角标、时长、补帧/失败占位；视频独立排序（默认文件名 A-Z）；详情时长/分辨率；右键「播放视频」；侧栏与副标题双计数；双皮肤样式与中英文案。

### 验证结果
- 全量 pytest 403 passed / 74 subtests passed。
- 新增 `test_comic_video_scan.py`（17）、`test_video_frame_fallback.py`（7）、`src/tests/js/test_comic_video_segment.js`、`qa_comic_video_webengine.py`。
- 离屏 WebEngine：双皮肤 × 1100/740/600px 的 16:9（实测 1.78）、时长 `12:34`、占位卡、无横向溢出、视频排序、设置页 3 卡与冻结提示全部通过。
- 手动首帧验收：mp4/mkv/h265 均出帧并写 WebP；损坏文件优雅失败。

### 风险
- QtMultimedia 的 FFmpeg 插件不含全部编码，失败仅降级占位卡。
- 视频与漫画共表，排序/冲突/计数/缩略图四处已按 `media_kind` 分流，后续新增漫画查询需沿用该过滤。

### 2026-12-12 实验性拓展优化 · 视频时长排序 + 合集网格 VIDEO 角标

### 任务
用户反馈视频时长差异大、四档排序不够用；且漫画合集里视频标注只在侧边栏，陈列区网格无标注。确认决策：角标统一「VIDEO」字样；时长排序只在漫画页「视频」分段生效。

### 实现内容
- `repository.py`：新增 `COMIC_VIDEO_SORT_ORDERS`（四档 + `duration_asc`/`duration_desc`）与 `_normalize_comic_video_sort_order`，视频排序不再复用漫画归一化；修掉非法值回退到 `folder_mtime_desc` 的旧缺陷（应为 `folder_name_asc`）。
- `web_bridge.py`：`_comic_video_sort_order()` 改用共享白名单；`_sort_video_items()` 增时长分支，模块级 `_video_duration_key()` 让无 `duration_ms` 的行无论升降序都垫底。
- `app.js`：视频分段专属排序选项（时长两档置首、默认文件名 A-Z）；新增 `isVideoResource()`，`formatBadgeLabel` 优先返回 `VIDEO` 并让带 `mediaKind` 的漫画行提前返回空，避免 `COMIC_VIDEO`/`COMIC_FOLDER` 泄漏；`buildCoverSlot` 支持直接传标签；`renderGrid` 在漫画/合集页给视频卡补角标。
- 文案：`comic.sort.duration_asc`/`duration_desc`/`comic.video.badge` 双语键补齐。两套皮肤 `.format-badge` 已有合适配色，未改 CSS。

### 验证结果
- 全量 pytest **407 passed / 74 subtests passed**（新增 4 项：时长档持久化、漫画拒绝时长档、Bridge 时长升降序与垫底、未知排序值回退）。
- Node 行为测试 9 组全通过；`test_comic_video_segment.js` 新增时长档位与合集角标断言。
- WebEngine QA `COMIC_VIDEO_WEBENGINE_QA_OK`：双皮肤 × 1100/740/600px 的 16:9、时长角标、占位卡、无横向溢出、文件名排序、时长升降序（无时长垫底）、合集仅视频卡带 `VIDEO` 角标。

### 风险
- 未完成首帧的视频在时长排序下固定末尾，属刻意行为。
- `formatBadgeLabel` 的 `mediaKind` 分支仅影响漫画类资源，书籍/小说行为不变。
