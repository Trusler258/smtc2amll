# -*- coding: utf-8 -*-
"""进程内日志总线：写 latency.log 的同时保留最近日志供控制台「日志模式」显示。"""
import collections
import threading
import time

_MAX_LINES = 400
_lines = collections.deque(maxlen=_MAX_LINES)
_lock = threading.Lock()
_subscribers = []


def add(line):
    """追加一条日志（自动加 HH:MM:SS 时间戳，仅用于控制台显示，不影响 latency.log 原格式）。"""
    text = str(line or "").replace("\r", " ").replace("\n", " ").rstrip()
    if not text:
        return
    stamped = f"{time.strftime('%H:%M:%S')} {text}"
    with _lock:
        _lines.append(stamped)
        subs = list(_subscribers)
    for fn in subs:
        try:
            fn()
        except Exception:
            pass


def subscribe(fn):
    if fn not in _subscribers:
        _subscribers.append(fn)


def tail(n=30):
    try:
        n = max(1, int(n))
    except Exception:
        n = 30
    with _lock:
        return list(_lines)[-n:]
