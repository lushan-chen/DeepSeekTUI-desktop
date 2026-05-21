# Tasks

## Phase 1: 补充后端模块注释

- [x] Task 1: 补充 deepseek_tui/llm.py 文件级/类级/函数级注释
  - [x] 1.1: 添加文件级 docstring（文件名、作者、版本、功能描述）
  - [x] 1.2: 为 Token、ToolRequest、AssistantDone、DeepSeekClient 类添加完整类级注释（属性、方法、功能描述）
  - [x] 1.3: 为 DeepSeekClient.__init__ 和 stream_chat 添加完整函数级注释

- [x] Task 2: 补充 deepseek_tui/core.py 注释 + 修复 /clear 重置 plan_mode
  - [x] 2.1: 添加文件级 docstring
  - [x] 2.2: 为 CoreSession 类补充缺失的方法 docstring（handle、_run_model_round、_handle_tool_call 及各 _tool_* 方法）
  - [x] 2.3: 在 `_slash_command` 的 `clear` 分支中新增 `self.plan_mode = False`

- [x] Task 3: 补充 deepseek_tui/events.py 文件级注释
  - [x] 3.1: 添加文件级 docstring，说明 JSONL 事件读写的协议

- [x] Task 4: 补充 deepseek_tui/shell.py 文件级/函数级注释
  - [x] 4.1: 添加文件级 docstring
  - [x] 4.2: 为 ShellRunner 的公开方法补充 docstring（run、prepare、approve）
  - [x] 4.3: 为 classify_command、_powershell_executable 补充 docstring

- [x] Task 5: 补充 deepseek_tui/workspace.py 文件级/方法级注释
  - [x] 5.1: 添加文件级 docstring
  - [x] 5.2: 为 Workspace 的公开方法补充 docstring（list_files、read_text、write_text、search、set_root、resolve）
  - [x] 5.3: 为 FileInfo、is_text_file 补充 docstring

## Phase 2: 修复已知问题

- [x] Task 6: 修复 GUI 端状态清理与 Core 崩溃恢复
  - [x] 6.1: 在 main_window.py 的 `_on_new_chat` 中调用 `self.right_panel.step_tree.clear()` 清空步骤树
  - [x] 6.2: 在 main_window.py 的 `_on_new_chat` 中调用 `self.right_panel.set_patch_enabled(False)` 重置 patch 按钮
  - [x] 6.3: 在 `_core_finished` 中检查退出码，非 0 时在聊天区追加 "Core process stopped unexpectedly" 提示
  - [x] 6.4: 在 `_handle_event` 的 `clear` 事件分支中新增 `self.right_panel.step_tree.clear()` 和 `self.chat_panel.set_plan_ready(False)`

- [x] Task 7: 修复 RightPanel 脆弱的 show_activity 方法
  - [x] 7.1: 在 `_build_activity_tab` 中保存 activity 标签页引用为 `self._activity_tab`
  - [x] 7.2: 修改 `show_activity` 为 `self.tabs.setCurrentWidget(self._activity_tab)`

- [x] Task 8: 增强 ChatPanel set_busy 按钮覆盖
  - [x] 8.1: `set_busy(True)` 中新增禁用 execute_plan、revise_plan
  - [x] 8.2: 为 begin_stream、end_stream、set_plan_ready、current_mode、set_mode、_mode_changed、_revise_plan 补充 docstring

## Phase 3: 集成验证

- [x] Task 9: 集成测试与验证
  - [x] 9.1: 验证所有文件 py_compile 语法检查通过
  - [x] 9.2: 验证 Plan 模式 + New Chat 后步骤树被清空
  - [x] 9.3: 验证 /clear 命令后 plan 模式被重置
  - [x] 9.4: 验证所有文件均包含文件级 docstring
  - [x] 9.5: 验证所有公开方法均包含函数级 docstring
  - [x] 9.6: 验证 busy 时 Execute Plan / Revise Plan 被禁用

# Task Dependencies
- Task 2 依赖 Task 1（注释风格统一后，core.py 参照 llm.py 的注释格式）
- Task 6 独立（GUI 改动不依赖后端注释）
- Task 7 独立
- Task 8 独立
- Task 9 依赖所有前置 Task
