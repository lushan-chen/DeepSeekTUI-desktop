# 系统梳理与完善 DeepSeek TUI 桌面应用 Spec

## Why
上一轮重构引入 Plan 模式、右侧标签页布局、多轮工具调用等新特性后，部分模块的代码注释、接口一致性、边界处理尚不完善。需要通过系统性梳理，补全缺失的文档注释、修复已知问题、增强健壮性。

## What Changes
1. **补充缺失的文件级/类级/函数级注释** — llm.py、core.py、events.py、shell.py、workspace.py、chat_panel.py、right_panel.py 中多个函数无 docstring
2. **修复 `_on_new_chat` 不清空 step_tree** — 新建对话后步骤列表残留旧记录
3. **修复 `show_activity` 脆弱的父控件查找** — `self.tabs.indexOf(self.step_tree.parentWidget())` 改用直接引用
4. **增强 `set_busy` 按钮禁用覆盖** — busy 时同时禁用 Execute Plan / Revise Plan 按钮
5. **修复 `/clear` 命令未重置 plan 模式** — Core 端 `_slash_command` 的 clear 分支应重置 `self.plan_mode`
6. **增强 Core 进程崩溃后 GUI 端状态恢复** — Core finished 信号应清除 busy 状态并通知用户可重启
7. **统一注释风格** — 所有无 docstring 的公开方法补全中文注释

## Impact
- Affected specs: refactor-tui-architecture, gui-plan-mode-layout-fix（增量增强）
- Affected code:
  - `deepseek_tui/llm.py` — 补充文件级/类级/函数级注释
  - `deepseek_tui/core.py` — 补充注释 + 修复 `/clear` 重置 plan_mode
  - `deepseek_tui/events.py` — 补充文件级注释
  - `deepseek_tui/shell.py` — 补充文件级注释
  - `deepseek_tui/workspace.py` — 补充文件级注释
  - `deepseek_tui/ui/chat_panel.py` — 补充缺失的函数 docstring + set_busy 扩展
  - `deepseek_tui/ui/right_panel.py` — 补充 docstring + 修复 show_activity
  - `deepseek_tui/ui/main_window.py` — _on_new_chat 清除 step_tree + Core 崩溃恢复

## ADDED Requirements

### Requirement: 代码文档完整性
所有 Python 模块 SHALL 包含完整的文件级、类级、函数级中文注释。

#### Scenario: 模块文件开头
- **WHEN** 阅读任意 deepseek_tui/ 下的 .py 文件
- **THEN** 文件开头包含模块功能描述的多行注释

#### Scenario: 公开方法文档
- **WHEN** 查看任意类的公开方法
- **THEN** 方法包含函数名、参数、返回值、功能描述的四段式 docstring

### Requirement: 新建对话时彻底清理状态
当用户触发 `/clear` 或新建对话时，系统 SHALL 清除所有相关状态。

#### Scenario: New chat with plan mode active
- **WHEN** 用户在 Plan 模式执行期间点击 New Chat 或输入 `/clear`
- **THEN** Plan 模式被重置、步骤树被清空、对话区被清空、Execute Plan / Revise Plan 按钮被禁用

### Requirement: Core 进程崩溃后界面友好恢复
当 Core 进程异常退出时，GUI 端 SHALL 显示提示并提供重启入口。

#### Scenario: Core process crashes
- **WHEN** Core 进程非正常退出
- **THEN** 聊天区显示 "Core process stopped unexpectedly. Restart the app or check logs."，Send/Stop 按钮禁用，状态栏更新

## MODIFIED Requirements

### Requirement: RightPanel show_activity 可靠性
`show_activity()` 方法不再依赖 `step_tree.parentWidget()` 间接查找，改为直接持有 Activity 标签页的引用。

### Requirement: ChatPanel set_busy 按钮覆盖范围
`set_busy(True)` 同时禁用 execute_plan、revise_plan、plan_btn、execute_btn；
`set_busy(False)` 仅恢复 send 启用，execute_plan/revise_plan 由 `set_plan_ready` 管理。
