# 验收检查清单

## Slash 命令扩展
- [x] `/plan <instruction>` 触发 plan 模式，AI 只分析不执行工具
- [x] `/discard` 能丢弃当前 pending patch
- [x] `/model <name>` 能切换当前模型
- [x] `/theme <dark|light>` 能切换界面主题
- [x] `/compact` 能压缩对话历史
- [x] Slash 命令自动补全面板包含所有新增命令

## 布局重构
- [x] 程序启动后左侧为文件树、中央为对话区（Toolbar + Chat）、右侧为标签页
- [x] 右侧标签页包含 Editor / Diff / Terminal Output / Activity 四个标签
- [x] 双击文件树中的文件时右侧自动切到 Editor 标签并显示内容
- [x] 生成 patch 预览时右侧自动切到 Diff 标签
- [x] 命令执行输出在 Terminal Output 标签显示
- [x] Activity 标签包含审批控件、Patch 按钮、活动日志

## Patch 流程修复
- [x] 无 pending patch 时 Apply Diff 和 Discard 按钮处于禁用状态
- [x] 收到 patch_preview 事件后 Apply Diff 和 Discard 按钮启用
- [x] `/apply` 无 patch 时显示友好提示，不产生 error 级别事件
- [x] `/discard` 无 patch 时显示友好提示，不产生 error 级别事件

## 重复事件修复
- [x] `/clear` 或 Ctrl+N 只产生一次 `chat cleared` 日志
- [x] 聊天区不会在清空时闪烁或重复清空

## Plan 模式
- [x] `/plan` 命令触发的 AI 响应在聊天区以 `[Plan]` 标签显示
- [x] Plan 模式下 AI 不调用 run_shell_command / read_project_file / search_project_files 工具
- [x] Plan 模式后发送普通消息自动恢复到正常执行模式

## 功能完整性
- [x] 文件树浏览正常
- [x] 编辑器保存/重载功能正常
- [x] Preview Change 生成 diff 预览正常
- [x] Apply Diff / Discard 功能正常
- [x] 命令审批流程（approve/reject）正常
- [x] 模型选择切换正常
- [x] 主题切换正常
- [x] 快捷键（Ctrl+Enter/Ctrl+L/Ctrl+O/Ctrl+,）正常
- [x] 所有文件 py_compile 语法检查通过
