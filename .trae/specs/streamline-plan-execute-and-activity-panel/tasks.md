# Tasks

## Phase 1: Plan→Execute 流程修复

- [x] Task 1: 修复 `_execute_pending_plan` 状态清理
  - [x] 1.1: 在发送执行消息后清理 `self.pending_plan = ""` 和 `self.pending_plan_request = ""`
  - [x] 1.2: 在 `_execute_pending_plan` 开始时增加 `add_step("Plan execution started", ..., "running")` 反馈
  - [x] 1.3: 新增 `_plan_executing` 标志，在 `message_done` 事件处理中检测并追加 "Plan execution completed" 步骤

- [x] Task 2: 验证 Plan→Execute 完整流程
  - [x] 2.1: 确认 Plan 按钮 → 发送 `/plan` → Core plan_mode → AI 不使用工具 → plan_ready → Execute Plan 按钮启用
  - [x] 2.2: 确认 Execute Plan → 发送 chat 消息 (非 slash_command) → Core execute 模式 → AI 使用工具正常执行
  - [x] 2.3: 确认 Plan→Execute 过程中 step_tree 显示 "Plan execution started" 和 "Plan execution completed"
  - [x] 2.4: 确认 `_on_new_chat` 时也清理 `pending_plan`、`pending_plan_request` 和 `_plan_executing`

## Phase 2: Diff 标签页按钮迁移

- [x] Task 3: 在 RightPanel 的 Diff 标签页中添加 Apply Diff / Discard 按钮
  - [x] 3.1: 修改 `_build_diff_tab` —— 将 diff_view 包装进 QWidget，下方添加 QHBoxLayout（Apply Diff + Discard）
  - [x] 3.2: 按钮初始化时禁用，通过 `set_patch_enabled` 同时控制 Diff 标签页按钮状态
  - [x] 3.3: 连接 Apply Diff / Discard 按钮到已有的 `apply_patch_requested` / `discard_patch_requested` 信号

- [x] Task 4: 从 Activity 标签页移除 Apply Diff / Discard 按钮
  - [x] 4.1: 在 `_build_activity_tab` 中删除 `patch_row`（Apply Diff / Discard 按钮行）
  - [x] 4.2: 替换 `apply_btn` / `discard_btn` 属性为 `diff_apply_btn` / `diff_discard_btn`
  - [x] 4.3: 更新 `set_patch_enabled` 方法，改为控制 diff 标签页内的按钮

- [x] Task 5: 精简 Activity 标签页布局
  - [x] 5.1: 将 `activity_log` 的 `setMaximumHeight` 从 120 改为 60
  - [x] 5.2: step_tree 自动填充剩余空间（已在 VBoxLayout 中使用 stretch=1）

## Phase 3: 事件处理适配

- [x] Task 6: 更新 MainWindow 的 patch 相关事件处理
  - [x] 6.1: 确认 `patch_preview` 事件已触发 `right_panel.show_diff()` 切换到 Diff 标签页
  - [x] 6.2: 确认 `patch_applied` 事件中 `set_patch_enabled(False)` 作用于 diff 标签页内按钮
  - [x] 6.3: 确认 `patch_discarded` 事件中 `set_patch_enabled(False)` + `clear_diff()` 正常（clear_diff 也会禁用按钮）

## Phase 4: 测试验证

- [x] Task 7: 运行现有测试确保无回归
  - [x] 7.1: 运行 `python -m pytest tests/ -v`，32 项测试全部通过
  - [x] 7.2: `python -m py_compile` 语法检查通过

# Task Dependencies
- Task 2 与 Task 1 并行验证
- Task 3-5 在同一文件 right_panel.py 中一起完成
- Task 6 在 Task 3-5 完成后验证
- Task 7 在所有前置 Task 完成后执行
