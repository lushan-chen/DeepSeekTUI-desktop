# 统一审批入口与自动接受更改 Spec

## Why
当前 Diff 标签页的 Apply/Discard 审批按钮与 Activity 的命令审批分散在不同页面，操作割裂。同时大部分场景下用户无需查看补丁详情即可直接应用修改，通过后续测试发现问题再迭代修订，而不是在代码审核环节找错。需要统一审批入口并提供"自动接受更改"选项。

## What Changes
- 将 Apply Diff / Discard 按钮从 Diff 标签页移至 Activity 快捷操作栏
- 在 Activity 中添加 "Auto Accept" 复选框，勾选后自动应用所有补丁，无需审批
- Diff 标签页改为纯预览视图（仅显示内容，无操作按钮）

## Impact
- 受影响模块: `deepseek_tui/ui/right_panel.py`、`deepseek_tui/ui/main_window.py`
- 受影响流程: 补丁审批流程、AI 生成 patch 时的自动切换行为

## ADDED Requirements

### Requirement: Auto Accept 复选框
The system SHALL provide an "Auto Accept" checkbox in Activity. When checked, all subsequent patch events shall be automatically applied without requiring user confirmation.

#### Scenario: 用户启用自动接受
- **WHEN** 用户勾选 "Auto Accept" 复选框
- **THEN** 后续所有 patch 事件自动执行 apply，不弹出预览、不等待审批

#### Scenario: 用户取消自动接受
- **WHEN** 用户取消勾选 "Auto Accept"
- **THEN** 后续 patch 事件恢复为正常的预览+审批流程

### Requirement: 统一审批按钮布局
The system SHALL place Apply Diff and Discard buttons in the Activity tab's quick action bar, not in the Diff tab.

## MODIFIED Requirements

### Requirement: Diff 标签页行为
**修改内容**: Diff 标签页改为纯预览模式，移除 Apply/Discard 按钮。

**Reason**: 审批操作统一归入 Activity，Diff 页面专注内容预览展示。

### Requirement: patch 事件处理逻辑
**修改内容**: `patch` 事件处理需检查 Auto Accept 状态：勾选时自动调用 apply_patch，未勾选时展示预览并等待审批。

## REMOVED Requirements
无
