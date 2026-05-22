# DeepSeek TUI 工作流梳理优化 Spec

## Why
运行记录暴露了 DeepSeek TUI 在"计划-执行-活动面板"工作流中的多个薄弱环节：计划执行触发机制不可靠、活动面板步骤跟踪信息不足、错误恢复流程不完整、以及 GUI 与 Core 之间的数据同步存在断点。需要从运行记录中吸取经验教训，对 TUI 自身的 workflow 进行查漏补缺。

## What Changes
- 增强计划执行（Plan Execute）流程的可靠性和可追踪性
- 完善活动面板（Activity Panel）的步骤状态追踪
- 改进 Core 子进程异常恢复和状态同步
- 修复 `_chat_worker` 中 unreachable code 和冗余逻辑
- 优化 `right_panel.add_step` 的步骤树管理，支持更新已有步骤状态

## Impact
- 受影响模块: `deepseek_tui/ui/main_window.py`、`deepseek_tui/ui/right_panel.py`、`deepseek_tui/core.py`、`deepseek_tui/ui/chat_panel.py`
- 受影响流程: Plan 模式触发、步骤树状态追踪、Core 错误恢复

## ADDED Requirements

### Requirement: 步骤状态可更新
The system SHALL allow updating the status of existing step tree items without adding new entries.

#### Scenario: 步骤状态从 running 更新为 done
- **WHEN** Core 发送 `message_done` 事件
- **THEN** 最后一个 "running" 状态的步骤应更新为 "done"

### Requirement: 计划执行可追踪
The system SHALL provide detailed progress tracking during plan execution.

#### Scenario: 计划执行过程中
- **WHEN** 用户执行计划
- **THEN** 活动面板应显示 "Plan execution started" 步骤，并在每个工具调用完成后更新步骤树

### Requirement: Core 崩溃后可恢复
The system SHALL handle Core process crashes gracefully and provide recovery options.

#### Scenario: Core 非正常退出
- **WHEN** Core 子进程异常退出（exit code != 0）
- **THEN** UI 应清空 busy 状态，显示错误信息，并提示用户可重启 Core

## MODIFIED Requirements

### Requirement: _chat_worker 中的 unreachable code
**修改内容**: `_chat_worker` 方法中第 378-379 行的 `if is_plan: self.plan_mode = False` 为 unreachable code（因为在第 336-351 行已经 return），应移除或正确放置。

**Reason**: 冗余死代码，永远不会执行，增加维护困惑。

### Requirement: right_panel.add_step 步骤管理
**修改内容**: `add_step` 方法应支持可选的 `update_last` 参数，当为 True 时将最后一个状态匹配的步骤更新为新状态而非追加新条目。

**Reason**: 运行记录显示大量步骤被重复添加（如 "running" → "done" 应更新而非新增），导致活动面板信息膨胀。

### Requirement: _execute_pending_plan 触发词检测
**修改内容**: `_is_execute_trigger` 方法应支持更灵活的触发词匹配（如子字符串匹配、模糊匹配），而非仅精确匹配。

**Reason**: 运行记录中用户输入 "Execute the approved plan." 能触发，但如果输入 "execute plan" 也能触发，而类似 "ok let's execute" 无法触发，用户体验不一致。

## REMOVED Requirements
无
