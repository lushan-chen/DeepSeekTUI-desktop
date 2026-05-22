# 验收检查清单

## GUI 启动时自动同步 cwd
- [x] GUI 启动 Core 后自动发送 `set_cwd`（当 current_cwd 非空时）
- [x] Core 收到 `set_cwd` 后 workspace.root 被正确设置
- [x] current_cwd 为空时不发送 `set_cwd`，不产生错误

## Plan 模式只读工具
- [x] `READONLY_TOOLS` 常量包含 list_project_files、read_project_file、search_project_files
- [x] Plan 模式下 `_chat_worker` 使用 `READONLY_TOOLS`（非空列表）
- [x] PLAN_SYSTEM_PROMPT 明确允许使用只读工具了解项目
- [x] PLAN_SYSTEM_PROMPT 禁止执行修改性操作（shell、propose_file_change）

## 项目文件概览注入
- [x] `_build_workspace_summary` 方法扫描顶层条目并格式化
- [x] 概览格式清晰（条目列表，标注 dir/file）
- [x] 最多 50 项，超出显示 "... and N more items"
- [x] 空目录时显示 "Workspace appears empty"
- [x] `_chat_worker` 中将 summary 追加到 system_prompt
- [x] `{workspace_path}` 占位符仍被 `stream_chat` 正确替换

## 功能回归
- [x] Execute 模式下所有 5 个工具正常可用（TOOLS 未变更）
- [x] `python -m pytest tests/ -v` 全部 32 项通过
- [x] `python -m py_compile` 语法检查通过
