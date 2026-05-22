# Tasks
- [x] Task 1: 将 Apply/Discard 按钮从 Diff 移至 Activity
  - [x] SubTask 1.1: 移除 Diff 标签页中的 Apply/Discard 按钮
  - [x] SubTask 1.2: 在 Activity 快捷操作栏添加 Apply Diff 和 Discard 按钮
- [x] Task 2: 添加 Auto Accept 复选框
  - [x] SubTask 2.1: 在 Activity 添加 "Auto Accept" 复选框
  - [x] SubTask 2.2: 添加 auto_accept_toggled 信号，传递布尔值
  - [x] SubTask 2.3: main_window 连接该信号，保存 auto_accept 状态
- [x] Task 3: patch 事件处理支持 Auto Accept
  - [x] SubTask 3.1: `patch` 事件处理中判断 auto_accept 状态
  - [x] SubTask 3.2: 勾选时自动执行 apply_patch，跳过预览切换

# Task Dependencies
- Task 3 依赖 Task 2（需要 auto_accept 状态）
- Task 1 和 Task 2 可并行
