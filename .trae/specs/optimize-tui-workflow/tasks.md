# Tasks
- [x] Task 1: 修复 core.py 中 _chat_worker 的 unreachable code
  - [x] SubTask 1.1: 移除第 378-379 行 unreachable 的 `if is_plan: self.plan_mode = False`
- [x] Task 2: 增强 right_panel.py 的步骤状态更新能力
  - [x] SubTask 2.1: 修改 `add_step` 方法，增加 `update_last` 参数支持
  - [x] SubTask 2.2: 实现查找最后一个匹配状态步骤的逻辑
- [x] Task 3: 优化 main_window.py 中的 _is_execute_trigger 触发词检测
  - [x] SubTask 3.1: 增加子字符串匹配逻辑，支持更灵活的触发意图
  - [x] SubTask 3.2: 更新触发词列表，补充遗漏的常用执行指令
- [x] Task 4: 改进 main_window.py 事件处理中的步骤状态追踪
  - [x] SubTask 4.1: `message_done` 事件处理中更新最后一个 running 步骤为 done
  - [x] SubTask 4.2: `command_done` 事件处理中更新对应 running 步骤为 done
  - [x] SubTask 4.3: `error` 事件处理中将 running 步骤标记为 error
- [x] Task 5: 增强 Core 子进程异常恢复提示
  - [x] SubTask 5.1: `_core_finished` 中添加更详细的错误恢复指引
  - [x] SubTask 5.2: 状态栏中 Core 状态从 "stopped" 改为可重启的交互提示

# Task Dependencies
- [Task 4] depends on [Task 2]
- [Task 5] depends on [Task 1]
