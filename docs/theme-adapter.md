# ThemeAdapter 与主题验证（第 7 轮）

## 实际检测到的容器信号

空间运行在 Muse 的 iframe/WebView 内（页面可测
window.self !== window.top）。页面能观察的信号只有：
prefers-color-scheme 媒体查询、html/body 的 class/data-theme/style
变化（MutationObserver）、window postMessage、same-origin storage
事件。@hatch/space-sdk 不提供宿主主题 API 或主题 CSS 变量（已核查
其声明，仅 color-scheme: light dark）。因此不推定
prefers-color-scheme 一定与 Muse 同步：ThemeAdapter 按优先级
实际监听全部信号，谁先给出明确主题用谁，并把检测结果写到
<html> dataset（themeResolved/themeSource/themeSignals），实时进度
页「资源概况与主题信号」可见。

优先级：自动化测试预览（?theme-test=light|dark，仅测试）>
宿主 postMessage 主题事件 > 宿主 DOM class/data-theme >
prefers-color-scheme > 同源 storage 事件。映射结果 light/dark
统一驱动同一套语义变量：导航、卡片、表格、文档/Markdown、代码
高亮、diff、进度条、表单、弹窗、滚动条、原生控件（color-scheme
同步）。不用像素取色、不注入、不改系统全局主题。

## 自动化模拟测试（与真实切换分开）

?theme-test=light 与 ?theme-test=dark 分别渲染全部标签页；页面
顶部显示「主题测试预览（自动化模拟，不等于真实 Muse 切换）」。
审计探针以两种模式截图并断言背景/文字/边框计算样式与布局，
结果记入测试记录「主题双模式自动化预览（模拟）」。

## 真实 Muse 切换（人工端到端，待确认）

真实切换是否产生可观察信号，只能在真实 Muse 中验证，构建环境
无法代替。清单：Muse 浅色→深色→浅色，不刷新页面，逐个检查
十个模块、当前打开面板、代码片段、消息输入框是否即时变化、数据
是否丢失，并看实时进度页主题信号行（来源是否变化）。结果回报后
更新测试记录「真实 Muse 深浅色切换端到端确认」（当前待验证）。
若真实切换无任何信号，宿主桥接方案：Muse 宿主在切换时向 iframe
postMessage {theme:"dark"|"light"}（ThemeAdapter 已监听），或给
html/body 打 data-theme/class（已监听）；独立壳方案为把空间装入
自有 WebView 壳并由壳注入 data-theme。限制仅缩小为：Muse 最
外层原生标题栏由宿主所有，页面无法控制；空间内部全部跟随。
