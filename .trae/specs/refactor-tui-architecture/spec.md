# DeepSeek TUI 系统性重构 Spec

## Why
当前项目存在多个架构与体验问题：GUI 层全部挤在 `app.py` 单文件中（~650行），样式硬编码为字符串常量，UI 组件缺乏分层和复用，命令行 CLI 入口缺失（仅有 `--core` 管道模式），整体视觉设计粗糙，用户交互流程不够流畅。需要系统性重构以提升模块化、可维护性和用户体验。

## What Changes
- **拆分 `app.py` 为多文件组件架构**：将 SettingsDialog、CommandApproval、MainWindow、Composer、ProjectPanel、ActivityPanel、EditorTabs 等拆分为独立模块
- **提取样式到独立主题系统**：将 STYLE 常量抽取为独立的主题模块，支持亮/暗主题切换
- **新增独立 CLI 命令行入口**：实现 `deepseek` 命令行工具，支持 `chat`、`files`、`search`、`run`、`config` 等子命令，与 TUI 桌面程序共享核心逻辑
- **增强 GUI 功能完整性**：确保桌面程序完整覆盖命令行工具的所有功能点
- **优化视觉设计**：改进配色方案、间距、圆角、hover 效果、图标、状态指示等
- **增强用户交互**：添加快捷键支持、Markdown 渲染、对话历史管理、更好的错误提示

## Impact
- 受影响模块: `deepseek_tui/app.py`(重构拆分), `main.py`(入口增强), `deepseek_tui/config.py`(主题配置)
- 受影响系统: GUI 层全面重构、新增 CLI 层、主题系统、快捷键系统
- 新增文件: `deepseek_tui/ui/` 目录(组件), `deepseek_tui/cli.py`(CLI入口), `deepseek_tui/theme.py`(主题)

## ADDED Requirements

### Requirement: CLI 命令行工具
系统应提供独立的命令行工具入口，支持以下子命令：
- `deepseek chat` - 交互式终端对话
- `deepseek files` - 列出工作区文件
- `deepseek search <query>` - 搜索文件内容
- `deepseek run <command>` - 执行 Shell 命令
- `deepseek config` - 查看/修改配置
- `deepseek status` - 查看当前状态

#### Scenario: CLI 交互式对话
- **WHEN** 用户执行 `python main.py chat`
- **THEN** 系统进入终端交互模式，支持逐行输入与流式输出

#### Scenario: CLI 查看配置
- **WHEN** 用户执行 `python main.py config`
- **THEN** 系统显示当前 API key 来源、模型、Base URL 等配置信息

### Requirement: 模块化 UI 组件架构
系统应将 GUI 组件拆分为独立模块，每个组件职责单一：
- `ui/main_window.py` - 主窗口框架
- `ui/project_panel.py` - 项目浏览面板
- `ui/chat_panel.py` - 对话面板
- `ui/editor_panel.py` - 编辑器面板
- `ui/activity_panel.py` - 活动/审批面板
- `ui/composer.py` - 输入组合器
- `ui/settings_dialog.py` - 设置对话框
- `ui/toolbar.py` - 工具栏

#### Scenario: 组件独立加载
- **WHEN** 启动桌面应用
- **THEN** 各组件从独立模块加载，主窗口负责组合与布局

### Requirement: 主题系统
系统应支持亮色/暗色主题切换，通过独立 `theme.py` 模块管理。

#### Scenario: 切换主题
- **WHEN** 用户在设置中选择"亮色"主题
- **THEN** 界面实时切换到亮色配色方案

### Requirement: 增强视觉设计
系统应改进视觉设计以符合现代 UI/UX 标准。

#### Scenario: 改进后的界面
- **WHEN** 用户启动应用
- **THEN** 界面展示更精致的配色、更好的间距、圆角、hover 效果和清晰的功能分区

### Requirement: 快捷键支持
系统应支持常用快捷键：Ctrl+Enter 发送、Ctrl+L 清屏、Ctrl+O 打开文件夹、Ctrl+, 设置。

#### Scenario: 快捷键发送消息
- **WHEN** 用户在输入框中按 Ctrl+Enter
- **THEN** 当前输入内容被发送

### Requirement: 对话历史管理
系统应支持新建对话和清空历史。

#### Scenario: 新建对话
- **WHEN** 用户点击"新建对话"按钮或执行 /clear
- **THEN** 清空对话区域并重置 LLM 消息历史

## MODIFIED Requirements

### Requirement: 入口点统一管理
`main.py` 应同时支持三种运行模式：
1. 无参数 → 启动 GUI 桌面应用
2. `--core` → 启动 Core 管道进程（GUI 内部使用）
3. `chat/files/search/run/config/status` → CLI 命令行模式

### Requirement: 配置增强
`AppConfig` 应新增以下字段支持主题系统：
- `theme: str` → 支持 "dark"/"light"/"system" 三个值
- 已有字段保持不变

## REMOVED Requirements
无。所有现有功能均保留。
