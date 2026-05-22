# 右侧四个标签页使用逻辑梳理优化 Spec

## Why
右侧四个标签页（Editor / Diff / Terminal Output / Activity）的自动切换逻辑存在冲突：Terminal Output 每次追加输出都会自动切过去，打断用户在 Activity 中查看步骤进度；Editor 的 Reload 按钮实际使用场景极少。需要梳理各标签页的使用逻辑，优化自动切换策略，确保每个标签页都切实有用。

## What Changes
- 优化 Terminal Output 的自动切换策略：不再每次 `append_output` 都强制切换
- 移除 Editor 标签页中极少使用的 Reload 按钮
- 添加 Activity 到 Terminal Output 的快捷切换按钮

## Impact
- 受影响模块: `deepseek_tui/ui/right_panel.py`、`deepseek_tui/ui/main_window.py`
- 受影响流程: 命令执行输出展示、Activity 步骤查看

## ADDED Requirements

### Requirement: Terminal Output 按需切换
The system SHALL only switch to Terminal Output tab when the user is not actively viewing Activity or Editor.

#### Scenario: 命令执行时用户在 Activity 查看步骤
- **WHEN** 用户正在 Activity 标签页查看步骤
- **THEN** `append_output` 不应自动切换到 Terminal Output

### Requirement: 快捷切换 Terminal
The system SHALL provide a quick toggle button in Activity to switch to Terminal Output.

#### Scenario: 用户查看 Terminal 输出
- **WHEN** 用户点击 Activity 中的 "Terminal" 按钮
- **THEN** 切换到 Terminal Output 标签页

## MODIFIED Requirements

### Requirement: Editor 标签页按钮
**修改内容**: 移除 Editor 标签页中极少使用的 "Reload" 按钮，保留 "Save" 和 "Preview Change"。

**Reason**: 用户手动 Reload 场景极少，AI 打开文件时已是最新内容。

### Requirement: append_output 自动切换行为
**修改内容**: `append_output` 不再无条件强制切换到 Terminal Output 标签页，改为仅追加内容。当命令开始时 (`command_start`) 切换到 Terminal Output。

**Reason**: 避免命令输出过程中频繁打断用户当前查看的标签页。

## REMOVED Requirements
无
