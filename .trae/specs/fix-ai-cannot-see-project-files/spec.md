# 修复 AI 助手无法看到项目文件 + Plan 模式快速进入状态 Spec

## Why
AI 助手在对话中声称"无法看到项目文件夹文件内容"，原因有三层：
1. GUI 启动 Core 子进程后从不主动发送 `set_cwd`，导致 Core 初始工作区为 Python 进程的 cwd 而非用户打开的项目目录
2. System Prompt 只注入路径字符串，不包含项目文件概览，AI 不知道项目里有什么
3. Plan 模式完全禁用所有工具（包括只读的 list_project_files），导致 AI 在 Plan 模式下完全盲视，只能说"我无法读取文件"

## What Changes
- **GUI 启动时自动同步 cwd**：`_start_core` 在发送 `set_config` 后，自动发送 `set_cwd` 将当前工作区路径同步到 Core
- **Core 在 System Prompt 中注入项目文件摘要**：新对话开始时自动列出工作区顶层文件/目录，使 AI 无需先调用工具就能了解项目概况
- **Plan 模式允许只读工具**：Plan 模式下保留 `list_project_files`、`read_project_file`、`search_project_files` 三个只读工具，仅禁用 `run_shell_command` 和 `propose_file_change`
- **`_execute_pending_plan` 自动同步 cwd**：执行计划前确保 Core 的工作区与 GUI 一致

## Impact
- Affected specs: streamline-plan-execute-and-activity-panel（Plan 模式工具策略变更）
- Affected code:
  - `deepseek_tui/ui/main_window.py` — `_start_core` 增加 `set_cwd` 发送
  - `deepseek_tui/core.py` — `_chat_worker` 中 Plan 模式使用只读工具子集；新对话首轮自动注入文件摘要
  - `deepseek_tui/llm.py` — 新增 `READONLY_TOOLS` 常量；修改 `PLAN_SYSTEM_PROMPT` 允许使用只读工具

## MODIFIED Requirements

### Requirement: GUI Auto-Sync Workspace Path
GUI SHALL 在启动 Core 子进程后立即将当前工作区路径同步给 Core。

#### Scenario: Startup with workspace
- **WHEN** GUI 启动 Core 子进程
- **THEN** 在发送 `set_config` 之后自动发送 `set_cwd` 事件，携带用户打开的项目目录路径
- **AND** Core 收到后正确设置 workspace.root

#### Scenario: No workspace at startup
- **WHEN** GUI 启动但用户尚未选择项目目录（current_cwd 为空）
- **THEN** 不发送 `set_cwd`，等待用户后续通过 Open Folder 选择

### Requirement: Plan Mode Read-Only Tools
Plan 模式 SHALL 允许 AI 使用只读工具（list_project_files、read_project_file、search_project_files）来了解项目上下文，仅禁止修改性工具（run_shell_command、propose_file_change）。

#### Scenario: Plan mode with file inspection
- **WHEN** 用户在 Plan 模式下发送请求
- **THEN** AI 可以调用 list_project_files、read_project_file、search_project_files
- **AND** AI 不能调用 run_shell_command 和 propose_file_change

#### Scenario: Plan mode produces informed plan
- **WHEN** AI 在 Plan 模式下分析用户请求
- **THEN** AI 先通过只读工具了解项目结构和代码内容
- **AND** 基于实际文件内容产出计划，而非凭空猜测

### Requirement: Project Overview in System Prompt
Core SHALL 在 System Prompt 中注入工作区顶层文件/目录概览，使 AI 在首轮对话即具备项目上下文感知。

#### Scenario: New conversation with workspace
- **WHEN** 新对话开始（messages 为空或仅有当前 user message）
- **THEN** System Prompt 末尾附带工作区顶层文件列表（最多 50 项）
- **AND** AI 无需先调用工具即可回答关于项目结构的问题

#### Scenario: Empty workspace
- **WHEN** 工作区目录为空或无文件
- **THEN** System Prompt 中标注"Workspace appears empty"
