# Tasks

## Phase 1: Slash 命令扩展与 Plan 模式

- [x] Task 1: 扩展 slash_commands.py 命令字典
  - [x] 1.1: 新增 `/plan` 命令（plan 模式对话）
  - [x] 1.2: 新增 `/discard` 命令（丢弃 pending patch）
  - [x] 1.3: 新增 `/model` 命令（切换模型）
  - [x] 1.4: 新增 `/theme` 命令（切换主题）
  - [x] 1.5: 新增 `/compact` 命令（压缩对话历史）

- [x] Task 2: Core 端实现 plan 模式与新增命令处理
  - [x] 2.1: 在 core.py 的 `_slash_command` 中处理 `/plan`：使用 plan-only 系统提示词调用 LLM
  - [x] 2.2: 在 llm.py 中添加 `PLAN_SYSTEM_PROMPT` 常量（禁止工具调用的提示词）
  - [x] 2.3: 实现 `/discard` — 调用 `self.patches.discard()`，友好处理无 patch 情况
  - [x] 2.4: 实现 `/model` — 切换 `self.config.model` 并广播状态
  - [x] 2.5: 实现 `/compact` — 截断 `self.messages` 仅保留最近 N 轮
  - [x] 2.6: 修复 `/apply` 无 pending patch 时发送友好提示而非 error（`_apply_patch` 方法）
  - [x] 2.7: 修复 `/clear` 导致 GUI 端重复 `chat cleared` 问题

## Phase 2: 布局重构 — 右侧标签页

- [x] Task 3: 重构 ActivityPanel 为右侧多标签容器（RightPanel）
  - [x] 3.1: 创建 `deepseek_tui/ui/right_panel.py`，包含 QTabWidget（Editor / Diff / Terminal / Activity 四个标签页）
  - [x] 3.2: 将 EditorPanel 的 editor/diff_view/output 拆分为独立 widget 嵌入各标签页
  - [x] 3.3: Activity 标签页内保留审批控件 + patch 按钮 + 活动日志
  - [x] 3.4: 暴露与 MainWindow 相同的信号接口（save/reload/preview/approve/apply/discard）

- [x] Task 4: 更新 MainWindow 布局
  - [x] 4.1: 中央区域移除 EditorPanel 和垂直分割器，改为 Toolbar + ChatPanel 纯对话布局
  - [x] 4.2: 右侧区域替换为新的 RightPanel
  - [x] 4.3: 更新 `_handle_event` 中的事件分派，适配新的组件结构
  - [x] 4.4: 更新快捷键和菜单项，确保功能正常

## Phase 3: Patch 流程健壮性修复

- [x] Task 5: 修复 Patch 审批 UI 状态管理
  - [x] 5.1: Apply Diff / Discard 按钮默认禁用，仅在收到 `patch_preview` 事件时启用
  - [x] 5.2: 在 `patch_applied` / `patch_discarded` 事件后重新禁用按钮
  - [x] 5.3: `/apply` 和 `/discard` 在无 pending patch 时发送 `status` 事件（友好提示）而非 `error`

- [x] Task 6: 修复重复事件问题
  - [x] 6.1: 检查 `/clear` 命令在 Core 端和 GUI 端是否各触发一次清空，去除重复
  - [x] 6.2: 确保 `chat cleared` 活动日志只出现一次

## Phase 4: GUI 端 /plan 命令支持与 /theme 命令支持

- [x] Task 7: MainWindow 处理 plan 和 theme 相关事件
  - [x] 7.1: 在 `_handle_event` 中处理 `plan_mode` 事件——在聊天区以 `[Plan]` 标签显示
  - [x] 7.2: 处理 `/theme` slash 命令——Core 端发送 `theme_changed` 事件，GUI 端切换主题
  - [x] 7.3: 处理 `/model` slash 命令——Core 端发送 `status` 事件，GUI 端更新 toolbar 和状态栏

## Phase 5: 集成验证

- [x] Task 8: 集成测试与验证
  - [x] 8.1: 验证布局：左侧文件树、中央对话、右侧四标签页
  - [x] 8.2: 验证 `/plan` 命令：进入 plan 模式，AI 不执行工具
  - [x] 8.3: 验证 `/apply` 和 `/discard` 无 patch 时友好提示
  - [x] 8.4: 验证 Patch 审批按钮状态管理正确
  - [x] 8.5: 验证 `/clear` 不再产生重复 `chat cleared`
  - [x] 8.6: 验证所有原有功能正常（文件树、编辑器、diff、审批、slash 命令等）

# Task Dependencies
- Task 2 依赖 Task 1（Core 需引用新命令名）
- Task 3 独立（UI 组件重构）
- Task 4 依赖 Task 3（MainWindow 引用新 RightPanel）
- Task 5 依赖 Task 4（按钮状态在新的布局中管理）
- Task 6 独立
- Task 7 依赖 Task 2（需 Core 端先实现新事件）
- Task 8 依赖所有前置 Task
