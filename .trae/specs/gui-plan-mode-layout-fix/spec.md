# GUI Plan 模式、Slash 命令补充、布局重构与 Patch 流程修复 Spec

## Why
GUI 桌面端缺少 CLI 已有的 plan（只读预览）模式，用户无法在不执行的前提下让 AI 规划方案；
slash 命令集不够完整，缺少 `/plan`、`/discard`、`/model` 等常用命令；
编辑器面板占据中央上侧空间导致对话区被压缩，应移至右侧与 Activity 合并为标签页；
Patch 审批流程存在 Bug——用户在无 pending patch 时点击 Apply/Discard 会产生重复 error 事件，命令审批后聊天区重复清空。

## What Changes
- 新增 `/plan` slash 命令（进入 plan-only 模式，AI 只分析不执行命令）
- 新增 `/discard`、`/model`、`/theme`、`/plan`、`/compact` 等 slash 命令
- 将 EditorPanel 从中央上侧移至右侧 ActivityPanel 区域，合并为多标签页（Editor / Diff / Terminal / Activity）
- 中央区域改为纯对话（Chat + Toolbar）
- 修复 Patch 审批流程：Apply/Discard 按钮在没有 pending patch 时禁用；`/apply` 在无 patch 时给出友好提示而非 error
- 修复 `/clear` 触发多次 `chat cleared` 的问题（Core 端 slash_command 的 clear 和 GUI 端重复清空）

## Impact
- Affected specs: refactor-tui-architecture（布局变更）
- Affected code:
  - `deepseek_tui/ui/main_window.py` — 布局重构（中央纯对话，右侧合并标签页）
  - `deepseek_tui/ui/activity_panel.py` — 改为多标签容器（内嵌 Editor/Diff/Terminal/Activity）
  - `deepseek_tui/ui/editor_panel.py` — 拆分为可独立嵌入的编辑器组件
  - `deepseek_tui/slash_commands.py` — 新增 /plan /discard /model /theme /compact
  - `deepseek_tui/core.py` — 新增 plan 模式处理、修复 /apply 无 patch 时的 error
  - `deepseek_tui/llm.py` — plan 模式下的 SYSTEM_PROMPT 切换

## ADDED Requirements

### Requirement: Plan Mode
GUI SHALL 支持 plan 模式——用户通过 `/plan <instruction>` 触发，AI 仅分析和规划而不执行任何命令或写入文件。

#### Scenario: User requests plan
- **WHEN** 用户输入 `/plan 重构数据库模块`
- **THEN** AI 使用 plan-only 系统提示词进行响应，不调用工具、不执行命令
- **AND** 聊天区显示 AI 的规划方案，标记为 `[Plan]`

#### Scenario: Exit plan mode
- **WHEN** 用户在 plan 模式后发送普通消息
- **THEN** 系统恢复到正常执行模式

### Requirement: Extended Slash Commands
系统 SHALL 支持以下新增 slash 命令：
- `/plan <instruction>` — Plan 模式对话
- `/discard` — 丢弃当前 pending patch
- `/model <name>` — 切换模型
- `/theme <dark|light>` — 切换主题
- `/compact` — 压缩对话历史（保留最近 N 轮）

#### Scenario: Slash command auto-complete
- **WHEN** 用户在输入框键入 `/`
- **THEN** 弹出补全面板列出所有可用命令（含新增命令）

### Requirement: Right-Side Tabbed Layout
编辑器面板 SHALL 从中央上侧移至右侧，与 Activity 合并为标签页容器。

#### Scenario: Default layout
- **WHEN** 程序启动
- **THEN** 左侧为文件树，中央为对话区（Toolbar + Chat），右侧为标签页（Editor / Diff / Terminal / Activity）

#### Scenario: File opened
- **WHEN** 用户双击文件树中的文件
- **THEN** 右侧标签页自动切换到 Editor 标签并显示文件内容

#### Scenario: Diff preview
- **WHEN** 生成 patch 预览
- **THEN** 右侧标签页自动切换到 Diff 标签

### Requirement: Patch Workflow Robustness
Patch 审批按钮 SHALL 在没有 pending patch 时自动禁用，避免用户误操作产生 error。

#### Scenario: No pending patch
- **WHEN** 没有 pending patch
- **THEN** Apply Diff 和 Discard 按钮处于禁用状态

#### Scenario: Patch available
- **WHEN** Core 发送 patch_preview 事件
- **THEN** Apply Diff 和 Discard 按钮启用

#### Scenario: Apply with no patch via slash
- **WHEN** 用户输入 `/apply` 但没有 pending patch
- **THEN** 系统显示友好提示 "No pending patch to apply"，不触发 error 级别事件

## MODIFIED Requirements

### Requirement: Chat Panel Layout
中央区域不再包含 EditorPanel，改为仅包含 Toolbar + ChatPanel 的纯对话布局。
EditorPanel 移入右侧标签页容器。

### Requirement: Activity Panel Layout
ActivityPanel 改为右侧标签页容器，包含四个标签：Editor / Diff / Terminal Output / Activity。
原 ActivityPanel 中的审批控件和 patch 按钮保留在 Activity 标签页内。

## REMOVED Requirements

### Requirement: Central Vertical Splitter
**Reason**: 编辑器面板移至右侧标签页后，中央不再需要垂直分割器。
**Migration**: 中央区域改为 Toolbar + ChatPanel 的垂直布局。
