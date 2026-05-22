# 验收检查清单

## Plan→Execute 流程完整性
- [x] Plan 模式下输入内容后，Core 端使用 PLAN_SYSTEM_PROMPT（不含工具）响应
- [x] Plan 响应完成后，「Execute Plan」和「Revise Plan」按钮启用
- [x] 点击「Execute Plan」后聊天区自动切换到 Execute 模式，发送计划内容给 Core
- [x] 执行完成后 `pending_plan` 和 `pending_plan_request` 被清空
- [x] step_tree 中显示 "Plan execution started" 和 "Plan execution completed" 步骤
- [x] 无 pending_plan 时点击 Execute Plan 显示 "No plan to execute" 错误提示
- [x] `_plan_executing` 标志在 New Chat 时被正确重置

## Diff 标签页 Patch 按钮
- [x] Diff 标签页内包含 Apply Diff（Primary 样式）和 Discard 按钮
- [x] 无 pending patch 时两个按钮处于禁用状态
- [x] patch_preview 事件后两个按钮自动启用
- [x] 点击 Apply Diff 正确发送 apply_patch 事件（通过已有信号 apply_patch_requested）
- [x] 点击 Discard 正确发送 discard_patch 事件并清空 diff 视图（clear_diff 同时禁用按钮）
- [x] patch_applied / patch_discarded 后按钮恢复禁用状态

## Activity 标签页布局
- [x] Activity 标签页不再包含 Apply Diff / Discard 按钮
- [x] 仅显示 Command Approval + step_tree + 精简后的 activity_log
- [x] activity_log 最大高度为 60px
- [x] step_tree 获得更多垂直空间（stretch=1 自动填充）

## 功能回归
- [x] 文件树浏览正常（未修改相关代码）
- [x] 编辑器打开/保存/重载正常（未修改相关代码）
- [x] 命令审批（Approve/Reject）正常（未修改相关代码）
- [x] Slash 命令 `/plan`, `/apply`, `/discard` 等正常（未修改核心逻辑）
- [x] 主题切换正常（未修改相关代码）
- [x] `python -m pytest tests/ -v` 全部 32 项通过
- [x] `python -m py_compile` 语法检查通过
