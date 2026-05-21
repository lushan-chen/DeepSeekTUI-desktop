# 验收检查清单

## 代码注释完整性
- [x] llm.py 包含文件级 docstring
- [x] core.py 包含文件级 docstring
- [x] events.py 包含文件级 docstring
- [x] shell.py 包含文件级 docstring
- [x] workspace.py 包含文件级 docstring
- [x] llm.py 的 Token、ToolRequest、AssistantDone、DeepSeekClient 类包含完整的类级注释
- [x] core.py 的 CoreSession 类所有公开方法包含函数级注释
- [x] chat_panel.py 的 begin_stream、end_stream、set_plan_ready、current_mode、set_mode、_mode_changed、_revise_plan 包含 docstring
- [x] right_panel.py 的 add_step、show_activity、show_terminal 包含 docstring
- [x] shell.py 的 ShellRunner.run、prepare、approve 包含 docstring

## 功能修复
- [x] /clear 命令后 Core 端 plan_mode 被重置为 False
- [x] 新建对话时 step_tree 被清空
- [x] 新建对话时 patch 按钮被禁用
- [x] Core 非正常退出时聊天区显示 "Core process stopped unexpectedly" 提示
- [x] show_activity() 使用直接引用而非脆弱的父控件查找
- [x] set_busy(True) 时 Execute Plan 和 Revise Plan 按钮被禁用

## 回归验证
- [x] 所有文件 py_compile 语法检查通过
- [x] Plan 模式正常工作（/plan 触发、plan_ready 事件、Execute Plan 流程）
- [x] Execute 模式正常工作（Enter 发送、Shift+Enter 换行）
- [x] 主题切换正常
- [x] 文件树浏览正常
- [x] 编辑器保存/重载/Preview Change 正常
- [x] Diff 预览和 Apply/Discard 正常
- [x] 命令审批流程正常
- [x] CLI 子命令正常
