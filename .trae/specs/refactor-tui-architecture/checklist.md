# 重构验收检查清单

## 架构与模块化
- [x] `deepseek_tui/theme.py` 存在且包含 `get_stylesheet()` 函数，支持 "dark" 和 "light" 两种主题
- [x] `deepseek_tui/ui/` 目录结构正确，包含 `__init__.py`、`main_window.py`、`project_panel.py`、`chat_panel.py`、`editor_panel.py`、`activity_panel.py`、`approval_widget.py`、`settings_dialog.py`
- [x] `deepseek_tui/app.py` 已简化为启动入口，实际 UI 逻辑由 `ui/` 目录承载
- [x] 各 UI 组件类职责单一，无循环依赖

## CLI 命令行工具
- [x] `deepseek_tui/cli.py` 存在且包含 `cli_main()` 入口函数
- [x] `python main.py chat` 能进入终端交互式对话模式
- [x] `python main.py files` 能列出当前目录文件
- [x] `python main.py search <query>` 能搜索文件内容并输出结果
- [x] `python main.py config` 能显示当前配置信息（API key来源、模型、Base URL）
- [x] `python main.py status` 能显示工作区状态

## 入口点
- [x] `python main.py`（无参数）正常启动 GUI 桌面应用
- [x] `python main.py --core` 正常启动 Core 管道进程
- [x] CLI 子命令不启动 GUI，直接在终端输出结果

## 视觉设计
- [x] 暗色主题配色经过优化，对比度和层次感良好
- [x] 亮色主题完整可用
- [x] SettingsDialog 中包含主题切换选项
- [x] 主题切换后界面实时更新

## 用户交互
- [x] Ctrl+Enter 在输入框中能发送消息
- [x] Ctrl+L 能清空对话区域
- [x] Ctrl+O 能打开文件夹选择对话框
- [x] Ctrl+, 能打开设置对话框
- [x] "新建对话"操作能清空对话区域和重置 LLM 消息历史
- [x] Slash 命令自动补全面板视觉效果良好

## 功能完整性（原有功能保持）
- [x] 文件树浏览正常工作
- [x] 双击文件能在编辑器中打开
- [x] 编辑器保存/重载功能正常
- [x] Preview Change 生成 diff 预览正常
- [x] Apply Diff / Discard 功能正常
- [x] 命令审批流程（approve/reject）正常
- [x] 所有 slash 命令（/help /open /files /search /run /edit /diff /apply /clear /status）正常
- [x] 模型选择切换正常
- [x] 设置保存与加载正常
- [x] Core 进程启停正常，异常时有错误提示

## 代码质量
- [x] 所有新增文件包含文件级注释（文件名、功能描述等）
- [x] 所有新增类包含类级注释（类名、功能描述等）
- [x] 所有新增函数包含函数级注释（参数、返回值、功能描述等）
- [x] 无硬编码的样式字符串散落在组件文件中（统一由 theme.py 管理）
