# -*- coding: utf-8 -*-
"""酷狗音乐真实播放进度探针（移植自 G:/py/pc_status_reporter/kugou.py 的进度读取部分）

背景：酷狗桌面版向 Windows SMTC 上报的 Position / EndTime 恒为 0（只有标题、歌手、
封面、播放状态是准的）。smtc2amll 靠本机 perf 外推时钟虽然能跟歌词，但：
  · 暂停→恢复时锚点会被 SMTC 的 0 拉回开头，歌词跳回第一句且和真实进度脱节；
  · 拖动进度条 / 播到一半启动时拿不到真实位置（SMTC 永远 0）；
  · 总时长恒为 0（界面显示 0:00）。

这里用 Windows UI Automation 只读酷狗窗口里的进度条 RangeValue（单位厘秒 ×10=毫秒，
首次按增量自动判定），独立后台线程 ~1s 刷新一份快照；smtc_source 只消费廉价快照
（不跨线程碰 COM，不会阻塞 SMTC 线程）。只读，不写酷狗、不注入。
seek：酷狗不响应 SMTC 的 seek，UIA RangeValuePattern.SetValue 也返回 True 但进度不动；
改为按进度条 UIA 坐标向酷狗窗口 PostMessage 鼠标消息（不移动真实光标、不抢焦点、不改内存），
由探针线程执行（UIA 控件线程亲和），入口 seek_ms()。
依赖（可选）：pip install uiautomation （没装/读不到时探针静默失能，退回本地时钟兜底）
"""
import ctypes
import threading
import time

_LOCK = threading.RLock()
_PROG = {"valid": False, "pos_ms": 0, "dur_ms": 0, "ts": 0.0}
_THREAD = None
_START_LOCK = threading.Lock()
_REFRESH = threading.Event()
_HWND = 0
_SLIDER = None
_FAILS = 0
_RAW_V = -1.0
_RAW_TS = 0.0
_UNIT = None            # 10=厘秒(默认); 1=毫秒
_DISABLED = False
_LOGGED_VALID = False
_LOGGED_NOUI = False
# seek 请求：酷狗不响应 SMTC seek，也不吃 RangeValuePattern.SetValue（实测返回 True 但进度不动），
# 只能在探针线程（UIA 控件线程亲和）里用真实鼠标点击酷狗进度条。SMTC 线程投递请求 → 探针线程执行。
_SEEK_LOCK = threading.Lock()
_PENDING_SEEK = {"ms": None, "result": None}
_SEEK_DONE = threading.Event()


def _log(msg):
    try:
        import logbus
        logbus.add(msg)
    except Exception:
        pass


def _proc_exe(pid):
    try:
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, int(pid))
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = ctypes.wintypes.DWORD(1024)
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                import os
                return os.path.basename(buf.value)
        finally:
            k32.CloseHandle(h)
    except Exception:
        pass
    return ""


def find_hwnds():
    """枚举所有可见的 kugou / kgmusic / kglow 顶层窗口（酷狗常有一个空壳窗口 + 真窗口）。"""
    try:
        import win32gui
        import win32process
    except Exception:
        return []
    target = ("kugou", "kgmusic", "kglow")
    out = []

    def _cb(hwnd, _acc):
        try:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            name = _proc_exe(pid).lower()
            try:
                cls = (win32gui.GetClassName(hwnd) or "").lower()
            except Exception:
                cls = ""
        except Exception:
            return True
        if any(t in name for t in target) or "kgmusic" in cls:
            out.append(hwnd)
        return True

    try:
        win32gui.EnumWindows(_cb, None)
    except Exception:
        return []
    return out


# 酷狗常见进度条/轨道条控件类（Win32 原生 Trackbar 毫秒级可定位，无需 UIA 全树遍历）
_TRACKBAR_CLASSES = ("msctls_trackbar32", "TrackBar20W", "UIProgressBar", "ComctlSlider")


def _apply_fast():
    """降低 uiautomation 全局搜索超时/等待，避免慢查询（默认 10s）拖住首次遍历。"""
    try:
        import uiautomation as _auto
        _auto.SetGlobalSearchTimeout(0.8)
    except Exception:
        pass


def _find_slider_fast():
    """毫秒级快路径：EnumChildWindows 找标准 Trackbar 类子窗口 → 转 uiautomation Control。"""
    try:
        import win32gui
        import uiautomation as _auto
    except Exception:
        return 0, None
    for top in find_hwnds():
        found = []

        def _cb(hwnd, acc):
            try:
                if not win32gui.IsChild(top, hwnd):
                    return True
                cls = (win32gui.GetClassName(hwnd) or "")
            except Exception:
                return True
            if any(c in cls for c in _TRACKBAR_CLASSES):
                try:
                    ctrl = _auto.ControlFromHandle(hwnd)
                    if ctrl is not None:
                        acc.append((hwnd, ctrl))
                except Exception:
                    pass
            return True

        try:
            win32gui.EnumChildWindows(top, _cb, found)
        except Exception:
            pass
        if found:
            return found[0]
    return 0, None


def _slider_in_hwnd(hwnd):
    """UIA 全树遍历找「进度条」SliderControl（Name 含 进度/播放/时间 才算命中）。"""
    try:
        import uiautomation as _auto
        root = _auto.ControlFromHandle(hwnd)
    except Exception:
        return None
    found = [None]
    want = ("进度", "播放", "时间")

    class _Stop(Exception):
        pass

    def _walk(ctrl, depth):
        if depth > 30 or ctrl is None:
            return
        try:
            ct = (ctrl.ControlTypeName or "") or ""
            name = (ctrl.Name or "").strip()
        except Exception:
            return
        if ct and ("slider" in ct.lower() or "progress" in ct.lower()) and any(w in name for w in want):
            found[0] = ctrl
            raise _Stop()
        try:
            child = ctrl.GetFirstChildControl()
            n = 0
            while child is not None and n < 2500:
                _walk(child, depth + 1)
                try:
                    child = child.GetNextSiblingControl()
                except Exception:
                    break
                n += 1
        except _Stop:
            raise
        except Exception:
            pass

    try:
        _walk(root, 0)
    except _Stop:
        pass
    except Exception:
        pass
    return found[0]


def _find_slider():
    try:
        hwnd, slider = _find_slider_fast()
        if slider is not None:
            return hwnd, slider
    except Exception:
        pass
    for hwnd in find_hwnds():
        try:
            slider = _slider_in_hwnd(hwnd)
        except Exception:
            continue
        if slider is not None:
            return hwnd, slider
    return 0, None


def read_window_title():
    """读酷狗主窗口标题（如「TFBOYS - 大梦想家 - 酷狗音乐」），跳过「桌面歌词」窗口。"""
    try:
        user32 = ctypes.windll.user32
    except Exception:
        return ""

    def _gt(h):
        if not h:
            return ""
        try:
            n = user32.GetWindowTextLengthW(h)
            if n <= 0:
                return ""
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(h, buf, n + 1)
            return (buf.value or "").strip()[:200]
        except Exception:
            return ""

    t = _gt(_HWND)
    if t and "酷狗" in t and "桌面歌词" not in t:
        return t
    try:
        for h in find_hwnds():
            t = _gt(h)
            if t and "酷狗" in t and "桌面歌词" not in t:
                return t
    except Exception:
        pass
    return ""


def title_song():
    """从酷狗窗口标题解析 (歌手, 歌名)。酷狗格式为「歌手 - 歌名 - 酷狗音乐」，
    多歌手用「、」连接保留原样。SMTC 歌名/歌手缺失或滞后时用它兜底，失败返回 ("", "")。"""
    raw = read_window_title()
    if not raw:
        return "", ""
    try:
        t = raw.replace("酷狗音乐", "").replace("KuGou", "").replace("kuGou", "")
        t = t.strip(" \u2014\u2502|\u00b7\uff1a://uff0d//t//r//n")
        t = (t.replace("\uff0d", " - ").replace("\u2014", " - ")
             .replace("\u2502", " - ").replace("|", " - "))
        parts = [p.strip(" \uff0d-\u2014\u2502|") for p in t.split(" - ")]
        parts = [p for p in parts if p]
        if len(parts) >= 2:
            return parts[0], parts[1]
    except Exception:
        pass
    return "", ""


def _reset():
    with _LOCK:
        _PROG["valid"] = False


def _probe_once():
    """读一次酷狗进度条真实位置/时长写快照。失败/无酷狗 → 快照 invalid。"""
    global _HWND, _SLIDER, _FAILS, _RAW_V, _RAW_TS, _UNIT, _DISABLED, \
        _LOGGED_VALID, _LOGGED_NOUI
    try:
        if _DISABLED:
            return
        try:
            import uiautomation  # noqa: F401
        except Exception:
            _DISABLED = True
            _reset()
            if not _LOGGED_NOUI:
                _LOGGED_NOUI = True
                _log("[KUGOU_PROBE] 未安装 uiautomation，酷狗真实进度探针停用（退回本地时钟兜底）")
            return
        hwnd, slider = _HWND, _SLIDER
        if slider is None:
            hwnd, slider = _find_slider()
            if slider is None and hwnd == 0 and not find_hwnds():
                _reset()
                return
            _HWND, _SLIDER = hwnd, slider
        if slider is None:
            _FAILS += 1
            if _FAILS >= 6:
                _HWND, _SLIDER, _FAILS = 0, None, 0
                _log("[KUGOU_PROBE] 连续找不到酷狗进度条，重找窗口")
            _reset()
            return
        _FAILS = 0
        rv = slider.GetRangeValuePattern()
        # 采样时刻必须在 UIA 读取**开始**时取（GetRangeValuePattern 耗时可达几十~上百 ms），
        # 否则快照显得比实际内容"新鲜"，消费方按当前位置用会恒滞后一个读取时长
        snap_ts = time.time()
        v = float(rv.Value)
        m = float(rv.Maximum)
        if m <= 0 or v < 0 or v > m:
            _reset()
            return
        now = time.monotonic()
        # 单位判定：隔 ≥0.5s 对比 RangeValue 增量，≈100/s=厘秒，≈1000/s=毫秒
        if _RAW_V >= 0 and (now - _RAW_TS) >= 0.5:
            dt = now - _RAW_TS
            dv = v - _RAW_V
            ups = (dv / dt) if dt > 0 else 0
            if _UNIT is None:
                # 只在正常播放速率窗口内判定（厘秒≈100/s，毫秒≈1000/s）；
                # 拖动/seek 造成的跳变速率不在任何窗口里，忽略，避免把单位误判成 1
                if 40 <= ups <= 160:
                    _UNIT = 10
                    _log(f"[KUGOU_PROBE] 进度单位判定 hwnd=0x{hwnd:X} unit=10 (rate={ups:.1f} unit/s)")
                elif 400 <= ups <= 1600:
                    _UNIT = 1
                    _log(f"[KUGOU_PROBE] 进度单位判定 hwnd=0x{hwnd:X} unit=1 (rate={ups:.1f} unit/s)")
        _RAW_V, _RAW_TS = v, now
        unit = _UNIT if _UNIT else 10
        pos_ms = max(0, int(v * unit))
        dur_ms = max(0, int(m * unit))
        was_valid = _PROG.get("valid", False)
        with _LOCK:
            _PROG["valid"] = True
            _PROG["pos_ms"] = pos_ms
            _PROG["dur_ms"] = dur_ms
            _PROG["ts"] = snap_ts
        if not was_valid and not _LOGGED_VALID:
            _LOGGED_VALID = True
            _log(f"[KUGOU_PROBE] 获取真实进度 hwnd=0x{hwnd:X} "
                 f"pos={pos_ms / 1000:.1f}s/{dur_ms / 1000:.1f}s → 覆盖 SMTC 的 0")
    except Exception:
        try:
            _reset()
        except Exception:
            pass


def _coinit():
    try:
        ctypes.windll.ole32.CoInitializeEx(None, 2)
    except Exception:
        pass


def _kugou_main_hwnd():
    """酷狗主窗口（标题含「酷狗」且不是「桌面歌词」浮窗）。"""
    try:
        import win32gui
        for h in find_hwnds():
            t = win32gui.GetWindowText(h) or ""
            if "酷狗" in t and "桌面歌词" not in t:
                return h
    except Exception:
        pass
    return 0


def _rect_ok(r):
    try:
        return r is not None and r.left > -2000 and r.right - r.left > 20 and r.bottom - r.top > 2
    except Exception:
        return False


def _seek_now(ms):
    """探针线程内执行：给酷狗主窗口（kugou_ui）PostMessage 鼠标按下/抬起，点在进度条对应位置。

    实测：酷狗的 UIA 进度条 RangeValuePattern.SetValue 返回 True 但进度不动（不处理设置）；
    往酷狗窗口投递 WM_MOUSEMOVE/WM_LBUTTONDOWN/WM_LBUTTONUP（窗口客户区坐标）却能真实跳转，
    而且**不移动真实光标、不抢前台焦点、不改内存**，酷狗被别的窗口挡住也能点。
    窗口最小化时 UIA 给的坐标是 -32000 哨兵：用 SW_SHOWNOACTIVATE 还原量完再点，点完恢复最小化。
    """
    global _HWND, _SLIDER
    try:
        import win32gui
        import win32con
    except Exception:
        return False

    def _geom():
        global _HWND, _SLIDER
        nonlocal slider
        slider = _SLIDER
        if slider is None:
            _HWND, _SLIDER = _find_slider()
            slider = _SLIDER
        if slider is None:
            return None
        try:
            rv = slider.GetRangeValuePattern()
            mx = float(rv.Maximum)
            mn = float(rv.Minimum or 0.0)
        except Exception:
            return None
        if mx <= mn:
            return None
        r = slider.BoundingRectangle
        if not _rect_ok(r):
            return None
        unit = float(_UNIT or 10)
        tv = min(mx - 1.0, max(mn, float(ms) / unit))
        frac = (tv - mn) / (mx - mn)
        w = float(r.right - r.left)
        h = float(r.bottom - r.top)
        margin = 5.0          # 滑块 thumb 半径（按轨道内缩 5px，实测落点误差 <0.5s）
        x = int(round(r.left + margin + frac * max(1.0, w - 2.0 * margin)))
        y = int(round(r.top + h / 2.0))
        return slider, int(round(tv)), x, y, unit

    def _click_and_check(top, g):
        slider, tv, x, y, unit = g
        try:
            cx, cy = win32gui.ScreenToClient(top, (x, y))
            lparam = ((cy & 0xffff) << 16) | (cx & 0xffff)
            win32gui.PostMessage(top, win32con.WM_MOUSEMOVE, 0, lparam)
            time.sleep(0.02)
            win32gui.PostMessage(top, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lparam)
            time.sleep(0.04)
            win32gui.PostMessage(top, win32con.WM_LBUTTONUP, 0, lparam)
        except Exception:
            return None
        time.sleep(0.22)
        try:
            v = float(slider.GetRangeValuePattern().Value)
        except Exception:
            return None
        # 点完过了 ~0.28s（播放中进度继续前进 ~280ms），落点在目标 ±3s 内算成功
        expect = tv + 280.0 / unit
        return v if abs(v - expect) <= max(120.0, 3000.0 / unit) else None

    slider = None
    top = _kugou_main_hwnd()
    if not top:
        return False
    try:
        was_iconic = bool(win32gui.IsIconic(top))
    except Exception:
        was_iconic = False
    g = _geom()
    if g is None and was_iconic:
        try:
            win32gui.ShowWindow(top, 4)   # SW_SHOWNOACTIVATE：还原但不抢焦点
            time.sleep(0.22)
            _HWND, _SLIDER = 0, None
            g = _geom()
        except Exception:
            g = None
    landed = _click_and_check(top, g) if g is not None else None
    if was_iconic:
        try:
            win32gui.ShowWindow(top, 6)   # SW_MINIMIZE 恢复原来的最小化状态
        except Exception:
            pass
    if landed is None:
        return False
    # 用点击后读到的真实值刷新快照，避免下一次轮询拿旧位置把时钟拽回去
    try:
        global _RAW_V, _RAW_TS
        slider, tv, x, y, unit = g
        _RAW_V, _RAW_TS = float(landed), time.monotonic()
        with _LOCK:
            if _PROG.get("valid"):
                _PROG["pos_ms"] = int(round(landed * unit))
                _PROG["ts"] = time.time()
    except Exception:
        pass
    return True


def _probe_loop():
    """后台 ~1s 刷新一次快照（daemon）；_REFRESH 置位可让它立刻多探一轮。"""
    _coinit()
    _apply_fast()
    while True:
        with _SEEK_LOCK:
            pend = _PENDING_SEEK["ms"]
            _PENDING_SEEK["ms"] = None
        if pend is not None:
            ok = False
            try:
                ok = _seek_now(pend)
            except Exception:
                ok = False
            with _SEEK_LOCK:
                _PENDING_SEEK["result"] = ok
            _SEEK_DONE.set()
        try:
            _probe_once()
        except Exception:
            try:
                _reset()
            except Exception:
                pass
        _REFRESH.clear()
        _REFRESH.wait(1.0)


def seek_ms(ms, timeout=1.4):
    """请求跳转到 ms（毫秒）：投递给探针线程用真实鼠标点击酷狗进度条，返回是否成功。
    跨线程调用安全（只投递请求，不直接碰 UIA 控件）。"""
    ensure_started()
    try:
        with _SEEK_LOCK:
            _PENDING_SEEK["ms"] = float(ms)
            _PENDING_SEEK["result"] = None
            _SEEK_DONE.clear()
        _REFRESH.set()
        if _SEEK_DONE.wait(timeout):
            with _SEEK_LOCK:
                return bool(_PENDING_SEEK["result"])
    except Exception:
        pass
    return False


def ensure_started():
    """确保后台探针线程已启动（幂等）。"""
    global _THREAD
    if _THREAD is not None and _THREAD.is_alive():
        return
    with _START_LOCK:
        if _THREAD is not None and _THREAD.is_alive():
            return
        t = threading.Thread(target=_probe_loop, name="kugou_probe", daemon=True)
        _THREAD = t
        t.start()


def request_refresh():
    """请求探针线程立刻多探一轮（切歌后尽快拿到新歌真实位置）。"""
    try:
        _REFRESH.set()
    except Exception:
        pass


def read_ex():
    """廉价读快照：有效且新鲜(<5s)返回 (pos_ms, dur_ms, 采样时刻 wall_ts)，否则 None。"""
    try:
        with _LOCK:
            if _PROG["valid"] and (time.time() - _PROG["ts"]) < 5.0:
                return int(_PROG["pos_ms"]), int(_PROG["dur_ms"]), float(_PROG["ts"])
    except Exception:
        pass
    return None
