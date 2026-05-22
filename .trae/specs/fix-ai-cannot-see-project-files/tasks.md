# Tasks

## Phase 1: GUI 启动时自动同步 cwd

- [x] Task 1: 修改 `_start_core` 自动发送 `set_cwd`
  - [x] 1.1: 在 `main_window.py` 的 `_start_core` 方法中，`set_config` 之后检查 `self.current_cwd` 是否非空
  - [x] 1.2: 若非空，发送 `{"type": "set_cwd", "cwd": self.current_cwd}`

- [x] Task 2: 确认 `_cwd_entered` 流程正确
  - [x] 2.1: 验证用户通过 toolbar 输入路径或 Open Folder 时 `_cwd_entered` 正确发送 `set_cwd`
  - [x] 2.2: 验证 Core 的 `_set_cwd` 正确更新 `workspace.root`

## Phase 2: Plan 模式允许只读工具

- [x] Task 3: 在 `llm.py` 中新增 `READONLY_TOOLS` 常量
  - [x] 3.1: 从 `TOOLS` 中过滤出 `list_project_files`、`read_project_file`、`search_project_files` 三个工具定义

- [x] Task 4: 修改 `core.py` 的 `_chat_worker` 使用只读工具子集
  - [x] 4.1: 将 `tools_param = [] if is_plan else TOOLS` 改为 `tools_param = READONLY_TOOLS if is_plan else TOOLS`
  - [x] 4.2: 更新 import 语句引入 `READONLY_TOOLS`

- [x] Task 5: 修改 `PLAN_SYSTEM_PROMPT` 允许使用只读工具
  - [x] 5.1: 移除"不使用任何工具"的表述
  - [x] 5.2: 明确说明可以使用只读工具了解项目上下文，禁止修改性操作
  - [x] 5.3: 要求 AI 先通过只读工具了解项目再制定计划

## Phase 3: System Prompt 注入项目文件概览

- [x] Task 6-7: 在 Core 中实现项目文件概览注入
  - [x] 6.1: 新增 `_build_workspace_summary(self) -> str` 方法
  - [x] 6.2: 扫描工作区根目录顶层条目（sorted，跳过 .git 等隐藏目录）
  - [x] 6.3: 限制最多 50 项，超出显示 "... and N more items"
  - [x] 6.4: 空目录时标注 "Workspace appears empty"
  - [x] 6.5: 在 `_chat_worker` 中将 summary 追加到 base_prompt 末尾

## Phase 4: 测试验证

- [x] Task 8: 运行现有测试确保无回归
  - [x] 8.1: `python -m pytest tests/ -v` 全部 32 项通过
  - [x] 8.2: `python -m py_compile` 语法检查通过

# Task Dependencies
- Task 1 独立
- Task 3 独立
- Task 4 依赖 Task 3
- Task 5 与 Task 4 并行
- Task 6-7 独立
- Task 8 依赖所有前置 Task
