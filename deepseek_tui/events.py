"""
文件名: events.py
模块名: deepseek_tui.events
作者: DeepSeek TUI Team
版本号: 1.0.0
创建日期: 2024
修改日期: 2026-05-17
功能描述: GUI-Core 双向通信协议辅助函数。
         write_event() 将事件字典序列化为 JSONL 一行写入 stdout。
         read_request() 从 stdin 读取的一行反序列化为请求字典。
"""

from __future__ import annotations

import json
import sys
from typing import Any


def write_event(event_type: str, **payload: Any) -> None:
    event = {"type": event_type, **payload}
    sys.stdout.write(json.dumps(event, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def read_request(line: str) -> dict[str, Any] | None:
    line = line.strip()
    if not line:
        return None
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return {"type": "invalid", "raw": line}
    if not isinstance(data, dict):
        return {"type": "invalid", "raw": line}
    return data
