"""从酷狗播放服务进程（KuGou.exe --type=kgservice）内存读取当前播放队列。

背景：酷狗桌面版把「播放队列 / 接下来播放」维护成一份 `temp_playlist`（服务端按页下发，
每页 50 首，免费用户 20 页共 ~990 首），kgservice 进程会保留最近一次下发的原始 JSON
文本（形如 `<< {"_t":2,"message":[{"cmd":4,"connid":"...","data":"{\\"data\\":{...}}"}]}`）。
本模块只读扫描该进程的已提交私有内存，把这些页解析出来、按页号拼回有序队列。

用法：
    import kugou_queue
    q = kugou_queue.read_queue(current_title="草蜢 - 失恋阵线联盟")
    q["items"]          # [{title, audio_name, artist, hash, duration, album_id, ...}]
    q["current_index"]  # 当前歌在队列里的下标（找不到为 None）
    q["upcoming"]       # 当前之后的曲目（截到 limit 首）

注意：纯内存扫描，不改酷狗任何状态；酷狗重启 / 换队列后重新调用即可（不缓存地址）。
"""

import ctypes
import ctypes.wintypes as wt
import json
import re

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class _MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_ulonglong), ("AllocationBase", ctypes.c_ulonglong),
                ("AllocationProtect", wt.DWORD), ("PartitionId", wt.WORD), ("pad", wt.WORD),
                ("RegionSize", ctypes.c_ulonglong), ("State", wt.DWORD), ("Protect", wt.DWORD),
                ("Type", wt.DWORD)]


_k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
_k32.OpenProcess.restype = wt.HANDLE
_k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                   ctypes.POINTER(ctypes.c_size_t)]
_k32.ReadProcessMemory.restype = wt.BOOL
_k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
_k32.VirtualQueryEx.restype = ctypes.c_size_t
_k32.CloseHandle.argtypes = [wt.HANDLE]
_k32.OpenProcess.restype = wt.HANDLE

_NEEDLE = b"temp_playlist"
_MSG_PREFIX = b'<< {"_t":'
_MAX_REGION_READ = 96 * 1024 * 1024   # 单块最多读 96MB（主进程大块可跳过：kgservice 只有 ~26MB）


def _enum_kugou_pids():
    """枚举所有 KuGou.exe 进程 PID（只取名字匹配的）。"""
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    k32.OpenProcess.restype = wt.HANDLE
    k32.CloseHandle.argtypes = [wt.HANDLE]
    psapi.EnumProcesses.argtypes = [ctypes.POINTER(wt.DWORD), wt.DWORD, ctypes.POINTER(wt.DWORD)]
    psapi.EnumProcesses.restype = wt.BOOL
    psapi.GetModuleBaseNameW.argtypes = [wt.HANDLE, wt.HMODULE, wt.LPWSTR, wt.DWORD]
    psapi.GetModuleBaseNameW.restype = wt.DWORD
    arr = (wt.DWORD * 2048)()
    needed = wt.DWORD()
    if not psapi.EnumProcesses(arr, ctypes.sizeof(arr), ctypes.byref(needed)):
        return []
    out = []
    for i in range(needed.value // ctypes.sizeof(wt.DWORD)):
        pid = int(arr[i])
        if pid <= 4 or pid == k32.GetCurrentProcessId():
            continue
        h = k32.OpenProcess(0x0410, False, pid)   # QUERY_INFORMATION | VM_READ
        if not h:
            continue
        try:
            buf = ctypes.create_unicode_buffer(260)
            if psapi.GetModuleBaseNameW(h, None, buf, 260) and buf.value.lower() == "kugou.exe":
                out.append(pid)
        finally:
            k32.CloseHandle(h)
    return out


def _regions(h):
    out = []
    addr = 0
    while True:
        mbi = _MBI()
        if not _k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            break
        if (mbi.State == 0x1000 and mbi.Type == 0x20000
                and (mbi.Protect & 0xff) in (0x04, 0x02, 0x20, 0x08, 0x40)
                and mbi.RegionSize <= _MAX_REGION_READ):
            out.append((mbi.BaseAddress, mbi.RegionSize))
        addr = mbi.BaseAddress + mbi.RegionSize
        if addr > 0x7fffffffffff:
            break
    return out


def _read(h, base, size):
    buf = ctypes.create_string_buffer(size)
    got = ctypes.c_size_t(0)
    if not _k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size, ctypes.byref(got)):
        return b""
    return buf.raw[:got.value]


def _parse_region(base, data):
    """扫描一块内存里的所有 temp_playlist 消息，返回 [(page, timestamp, seq, items, meta), ...]。"""
    msgs = []
    st = 0
    while True:
        i = data.find(_NEEDLE, st)
        if i < 0:
            break
        st = i + 1
        j = data.rfind(_MSG_PREFIX, max(0, i - 0x8000), i)
        if j < 0:
            continue
        tail = data[j:j + 0x60000]
        try:
            txt = tail.decode("utf-8", "replace")
            obj, _ = json.JSONDecoder().raw_decode(txt[3:])
            m = (obj.get("message") or [None])[0]
            if not m or "data" not in m:
                continue
            inner = json.loads(m["data"])
            if inner.get("type") != "temp_playlist":
                continue
            d = inner.get("data") or {}
            pl = d.get("playlist")
            if not isinstance(pl, list) or not pl:
                continue
            tag = str(d.get("tag") or "")
            mt = re.match(r"(\d+)\s*/\s*(\d+)", tag)
            if mt:
                page = int(mt.group(1))
            else:
                page = 0
            msgs.append((page, int(inner.get("timestamp") or 0), int(inner.get("sequence_id") or 0),
                         pl, {"playlist_id": d.get("playlist_id"), "tag": tag,
                              "playlist_type": d.get("playlist_type"), "action": d.get("action")}))
        except Exception:
            continue
    return msgs


def _norm_item(x):
    """把一条原始 queue 歌曲 JSON 压成精简字典。"""
    if not isinstance(x, dict):
        return None
    title = str(x.get("title") or "").strip()
    name = str(x.get("audio_name") or "").strip()
    if not title and not name:
        return None
    artists = []
    for a in (x.get("author_infos") or []):
        if isinstance(a, dict) and a.get("author_name"):
            artists.append(str(a["author_name"]))
    dur = x.get("duration")
    try:
        dur = float(dur) if dur is not None else 0.0
    except Exception:
        dur = 0.0
    return {
        "title": title or (("、".join(artists) + " - " + name) if artists else name),
        "audio_name": name,
        "artist": "、".join(artists) or (title.split(" - ")[0] if " - " in title else ""),
        "hash": str(x.get("hash") or "").lower(),
        "duration": dur,                 # 秒（可能为 0：服务端没给）
        "album_id": str(x.get("album_id") or ""),
        "mix_song_id": str(x.get("mix_song_id") or ""),
    }


_CACHED_PID = None


def _scan_pid(pid):
    """读一个进程的全部可读私有内存，返回 {page: (ts, seq, playlist, meta)}（同页取 ts 最大）。"""
    h = _k32.OpenProcess(0x0410, False, pid)
    if not h:
        return None
    try:
        pages = {}
        for base, size in _regions(h):
            data = _read(h, base, size)
            if not data or _NEEDLE not in data:
                continue
            for page, ts, seq, pl, meta in _parse_region(base, data):
                old = pages.get(page)
                if old is None or ts >= old[0]:
                    pages[page] = (ts, seq, pl, meta)
        return pages
    finally:
        _k32.CloseHandle(h)


def _collect():
    """扫描 KuGou.exe 进程，返回 (pid, pages) —— pages 为按页号去重后的消息字典。
    优先试上次成功的 pid（kgservice），没有再枚举全部 KuGou.exe。"""
    global _CACHED_PID
    pids = []
    if _CACHED_PID:
        pids.append(_CACHED_PID)
    for p in _enum_kugou_pids():
        if p not in pids:
            pids.append(p)
    for pid in pids:
        pages = _scan_pid(pid)
        if pages:
            _CACHED_PID = pid
            return pid, pages
        if pid == _CACHED_PID:
            _CACHED_PID = None
    return None, {}


def read_queue(current_title="", limit=10):
    """读取酷狗当前播放队列（temp_playlist 拼接后的有序列表）。

    current_title: 当前播放歌名（"歌手 - 歌名"，与队列 title 同格式，大小写/空白不敏感），
                   用来定位 current_index / upcoming；空则只返回 items。
    返回 {"ok", "pid", "total", "current_index", "upcoming", "items"}；失败 ok=False。
    """
    pid, pages = _collect()
    if not pages:
        return {"ok": False, "pid": None, "total": 0, "current_index": None, "upcoming": [], "items": []}
    items = []
    seen_hash = set()
    order = sorted(pages.keys())
    # 旧队列残留防护：相邻页的更新时间断层过大（>30 分钟）说明后面是更早一批的残留页，截断
    used = []
    last_ts = None
    for pg in order:
        ts = pages[pg][0]
        if last_ts is not None and ts - last_ts > 30 * 60 * 1000:
            break
        last_ts = ts
        used.append(pg)
    for page in used:
        for x in pages[page][2]:
            it = _norm_item(x)
            if not it:
                continue
            if it["hash"] and it["hash"] in seen_hash:
                continue
            if it["hash"]:
                seen_hash.add(it["hash"])
            items.append(it)

    cur = None
    if current_title:
        def _key(s):
            return re.sub(r"\s+", "", str(s or "")).lower()

        want = _key(current_title)
        # 精确 title 优先；退回 audio_name / "名 - 歌" 包含
        for i, it in enumerate(items):
            if _key(it["title"]) == want:
                cur = i
                break
        if cur is None:
            for i, it in enumerate(items):
                if _key(it["audio_name"]) and (_key(it["audio_name"]) in want or want in _key(it["title"])):
                    cur = i
                    break
    upcoming = items[cur + 1: cur + 1 + max(0, limit)] if cur is not None else []
    return {"ok": True, "pid": pid, "total": len(items), "current_index": cur,
            "upcoming": upcoming, "items": items}
