# Plan→Execute 流程验证与 Activity 面板按钮优化 Spec

## Why
用户在 Plan 模式下制定计划后，点击「Execute Plan」按钮应自动切换到执行模式并按计划执行。当前代码实现了此流程的基本骨架，但存在状态清理遗漏和体验缺失（缺少加载反馈）。此外，Activity 面板的「Apply Diff / Discard」按钮放置于 Activity 标签页内，用户需在 Diff 标签页查看变更后切换到 Activity 标签页才能操作，体验割裂——应直接放在 Diff 标签页内。

## What Changes
- **Plan→Execute 流程修复**：执行后清理 `pending_plan` 和 `pending_plan_request`；增加执行中和执行完成的步骤反馈
- **Activity 面板按钮重组**：将 Apply Diff / Discard 按钮从 Activity 标签页移至 Diff 标签页，紧邻 diff 预览区域
- **移除冗余元素**：Activity 标签页内底部的活动日志 `activity_log` 与 step_tree 功能重叠（step_tree 已有每步详情），考虑移除或缩小

## Impact
- Affected specs: gui-plan-mode-layout-fix（本次是对其 Plan 模式的补充优化）
- Affected code:
  - `deepseek_tui/ui/right_panel.py` — Diff 标签页增加按钮、Activity 标签页移除 patch 按钮、activity_log 精简
  - `deepseek_tui/ui/main_window.py` — `_execute_pending_plan` 增加状态清理与反馈
  - `deepseek_tui/ui/chat_panel.py` — 可能需要同步更新 set_plan_ready 的行为

## MODIFIED Requirements

### Requirement: Plan→Execute Flow Completeness
系统 SHALL 确保 Plan 模式→执行模式切换流程完整且无状态泄漏。

#### Scenario: Plan mode execution triggers
- **WHEN** 用户点击「Execute Plan」按钮
- **THEN** 系统发送 Plan 内容给 Core 进入执行模式
- **AND** `pending_plan` 和 `pending_plan_request` 状态被清理
- **AND** Activity step_tree 中追加 "Plan execution started" 步骤 (status=running)
- **AND** 执行完成后 step_tree 中追加 "Plan execution completed" 步骤 (status=done)

#### Scenario: Plan→Execute traceability
- **WHEN** Plan 执行过程中产生 patch_preview 或 command_pending
- **THEN** step_tree 中的步骤能正确反映执行进度

#### Scenario: No plan to execute
- **WHEN** 用户点击「Execute Plan」但 `pending_plan` 为空
- **THEN** Activity 中显示 "No plan to execute" 错误步骤

### Requirement: Diff Tab Patch Buttons
Diff 标签页 SHALL 包含 Apply Diff 和 Discard 按钮，置于 diff 预览内容下方。

#### Scenario: Patch preview with inline buttons
- **WHEN** Core 发送 patch_preview 事件
- **THEN** Diff 标签页自动切换到前台
- **AND** diff 预览下方显示 Apply Diff（Primary）和 Discard 按钮
- **AND** 按钮状态与 pending patch 是否存在联动（无 patch 时禁用）

#### Scenario: Apply Diff from Diff tab
- **WHEN** 用户在 Diff 标签页点击 Apply Diff
- **THEN** 与原有行为一致：发送 apply_patch 事件给 Core

#### Scenario: Discard from Diff tab
- **WHEN** 用户在 Diff 标签页点击 Discard
- **THEN** 与原有行为一致：发送 discard_patch 事件给 Core，清空 diff 视图

### Requirement: Activity Tab Content Streamlining
Activity 标签页 SHALL 仅保留命令审批控件和 step_tree，移除 Apply Diff / Discard 按钮。

#### Scenario: Activity tab layout
- **WHEN** 用户切换到 Activity 标签页
- **THEN** 仅显示 Command Approval 区域 + step_tree（进度树）+ 精简后的 activity_log

#### Scenario: Activity log vs step tree
- **WHEN** 查看 Activity 标签页
- **THEN** activity_log 高度缩小为最多 60px（仅显示最近 1-2 条最新消息作为快捷提示）
- **AND** step_tree 获取更多垂直空间展示执行历史和详情

## REMOVED Requirements

### Requirement: Patch Buttons in Activity Tab
**Reason**: Apply Diff / Discard 按钮应紧邻 diff 预览内容，而非跨标签页操作。
**Migration**: 按钮移至 Diff 标签页，MainWindow 的信号连接路径从 `self.right_panel.apply_patch_requested` 保持不变。
