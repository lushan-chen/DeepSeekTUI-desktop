# Tasks

## Phase 1: 基础架构重构

- [x] Task 1: 创建主题系统模块 `deepseek_tui/theme.py`
  - [x] 1.1: 从 `app.py` 的 STYLE 常量中提取暗色主题样式表
  - [x] 1.2: 创建亮色主题样式表
  - [x] 1.3: 实现 `get_stylesheet(theme_name: str) -> str` 函数，支持 "dark"/"light" 切换
  - [x] 1.4: 定义颜色常量字典供 UI 组件引用（如 chat 中的角色颜色）

- [x] Task 2: 拆分 `app.py` 为模块化 UI 组件目录 `deepseek_tui/ui/`
  - [x] 2.1: 创建 `deepseek_tui/ui/__init__.py`，导出 `run_app`
  - [x] 2.2: 创建 `deepseek_tui/ui/settings_dialog.py`，迁移 SettingsDialog 类
  - [x] 2.3: 创建 `deepseek_tui/ui/approval_widget.py`，迁移 CommandApproval 类
  - [x] 2.4: 创建 `deepseek_tui/ui/project_panel.py`，提取 `_build_project_panel` 为独立 ProjectPanel 类
  - [x] 2.5: 创建 `deepseek_tui/ui/editor_panel.py`，提取编辑器 tab 和相关操作为 EditorPanel 类
  - [x] 2.6: 创建 `deepseek_tui/ui/chat_panel.py`，提取 chat 显示与 Composer 输入区为 ChatPanel 类
  - [x] 2.7: 创建 `deepseek_tui/ui/activity_panel.py`，提取活动面板为 ActivityPanel 类
  - [x] 2.8: 创建 `deepseek_tui/ui/main_window.py`，重写 MainWindow 为组件组合器
  - [x] 2.9: 更新 `deepseek_tui/app.py`，使其仅作为启动入口调用新的 `ui/main_window.py`

## Phase 2: CLI 命令行入口

- [x] Task 3: 创建 CLI 命令行模块 `deepseek_tui/cli.py`
  - [x] 3.1: 实现 `cli_main()` 入口函数，解析子命令（chat/files/search/run/config/status）
  - [x] 3.2: 实现 `cmd_chat()` - 交互式终端对话，复用 `DeepSeekClient` 流式输出
  - [x] 3.3: 实现 `cmd_files()` - 列出当前工作区文件
  - [x] 3.4: 实现 `cmd_search(query)` - 搜索文件内容
  - [x] 3.5: 实现 `cmd_run(command)` - 通过审批策略执行 shell 命令
  - [x] 3.6: 实现 `cmd_config()` - 显示当前配置信息
  - [x] 3.7: 实现 `cmd_status()` - 显示工作区状态

- [x] Task 4: 更新 `main.py` 入口点
  - [x] 4.1: 修改 `main()` 函数，支持三种运行模式：无参数(GUI)、--core(管道)、子命令(CLI)
  - [x] 4.2: 确保向后兼容：无参数仍启动 GUI，`--core` 仍启动管道进程

## Phase 3: 视觉与交互增强

- [x] Task 5: 增强视觉设计
  - [x] 5.1: 优化暗色主题配色方案：改进对比度、添加渐变色、优化 hover/pressed 效果
  - [x] 5.2: 添加亮色主题完整样式表
  - [x] 5.3: 改进组件间距、圆角、阴影等细节
  - [x] 5.4: 在 SettingsDialog 中添加主题切换选项

- [x] Task 6: 增强用户交互
  - [x] 6.1: 实现快捷键支持：Ctrl+Enter 发送、Ctrl+L 清屏、Ctrl+O 打开文件夹、Ctrl+, 设置
  - [x] 6.2: 实现对话历史管理：新建对话按钮，/clear 重置消息历史
  - [x] 6.3: 改进 slash 命令自动补全面板的视觉效果和交互体验
  - [x] 6.4: 在状态栏显示更丰富的状态信息（连接状态、token 消耗等）

## Phase 4: 集成验证

- [x] Task 7: 集成测试与验证
  - [x] 7.1: 确认 GUI 启动正常，所有拆分后的组件正确加载
  - [x] 7.2: 确认 CLI 所有子命令可正常工作
  - [x] 7.3: 确认 `--core` 管道模式不受影响
  - [x] 7.4: 确认主题切换功能正常
  - [x] 7.5: 确认所有快捷键功能正常
  - [x] 7.6: 确认所有原有功能未丢失（文件树、编辑器、diff、审批、slash命令等）

# Task Dependencies
- Task 2 依赖 Task 1（UI 组件需引用主题模块的颜色常量）
- Task 3 独立于 Task 1、Task 2（CLI 不依赖 GUI）
- Task 4 依赖 Task 3（入口点需引用 CLI 模块）
- Task 5 依赖 Task 1、Task 2（视觉增强基于主题系统和新组件架构）
- Task 6 依赖 Task 2（交互增强基于新组件架构）
- Task 7 依赖所有前置 Task
