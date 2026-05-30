"""
文件名: events.py
模块名: code_whale.events
作者: Code Whale Team
版本号: 1.1.0
创建日期: 2024
修改日期: 2026-05-26
功能描述: GUI-Core 双向通信协议辅助函数。
         write_event() 将事件字典序列化为 JSONL 一行写入 stdout，含安全序列化降级。
         read_request() 从 stdin 读取的一行反序列化为请求字典。
"""

from __future__ import annotations

import json
import sys
import threading
import traceback
from typing import Any

_write_lock = threading.Lock()


def _safe_default(obj: Any) -> str:
    """
    函数名: _safe_default
    参数:
        obj (Any): JSON 标准编码器无法处理的对象。
    返回值:
        str: 对象的安全字符串表示。
    功能描述: 作为 json.dumps 的 default 回调，将不可序列化的对象
             转换为 repr() 字符串，避免序列化过程抛出异常。
    """
    try:
        return repr(obj)
    except Exception:
        return f"<unserializable:{type(obj).__name__}>"


def write_event(event_type: str, **payload: Any) -> None:
    """
    将事件字典序列化为 JSONL 一行写入 stdout。

    使用模块级 threading.Lock 保护 stdout 写入，
    防止多线程并发写入导致 JSONL 行交错/损坏。
    对不可序列化对象使用 _safe_default 降级处理，
    若降级后仍失败则写入错误事件并输出堆栈到 stderr。

    参数:
        event_type: 事件类型标识字符串。
        **payload: 事件附带的任意关键字参数。

    返回值:
        None
    """
    event = {"type": event_type, **payload}
    try:
        line = json.dumps(event, ensure_ascii=False, default=_safe_default)
    except (TypeError, ValueError, OverflowError) as exc:
        fallback = {"type": "error", "message": f"Event serialization failed: {exc}"}
        line = json.dumps(fallback, ensure_ascii=False)
        traceback.print_exc(file=sys.stderr)
    with _write_lock:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()


def read_request(line: str) -> dict[str, Any] | None:
    """
    函数名: read_request
    参数:
        line (str): 从 stdin 读取的一行文本。
    返回值:
        dict[str, Any] | None: 解析后的请求字典；空行返回 None；
                                解析失败返回 {"type": "invalid", "raw": ...}。
    功能描述: 将一行 JSONL 文本反序列化为请求字典，对 JSON 解析错误
             和非字典类型进行安全降级处理，不抛出异常。
    """
    line = line.strip()
    if not line:
        return None
    try:
        data = json.loads(line)
    except (json.JSONDecodeError, ValueError):
        return {"type": "invalid", "raw": line}
    if not isinstance(data, dict):
        return {"type": "invalid", "raw": line}
    return data
