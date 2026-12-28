"""酷狗客户端内部网页桥（SuperCall）的 CDP 控制模块。

原理：酷狗桌面版内嵌网页（pc.service.kugou.com/yueku/…）里有
`external.SuperCall(cmd, json)` 桥，可直接读状态 / 读收藏歌单 / 播放歌单第 N 首。
只有酷狗以 `--remote_debug_port=9225 --remote-debugging-address=127.0.0.1` 启动时，
才会在 127.0.0.1:9225 开 CEF 的 CDP 端口；普通方式启动的实例没有这个端口。

用到的桥命令（来自官方 supercall 接口与 kugou-native-mcp 的验证）：
  864  getPlayInfo    当前播放状态（filename / hash / play_status / duration / QueueSource）
  681  getSongList    我的歌单列表（云收藏）
  872  getSongByList  歌单歌曲（我喜欢）
  45   play           播放列表：Files + QueueInfo{Play,Index,Clear,Force,...} + QueueSource
  841  controlPlay    暂停 / 继续 / 上一首 / 下一首（{"status": "play"|"pause"|...}）

依赖：websocket-client（pip install websocket-client）
"""

import json
import os
import threading
import time
import urllib.request
from urllib.parse import urlparse

PORT = int(os.environ.get("KUGOU_CDP_PORT", "9225"))
_DEFAULT_LIST = "我喜欢"
_CACHE_TTL = 90.0

_lock = threading.RLock()
_cache = {}     # name -> {"ts": float, "listid": str, "songs": list}


def _base_url():
    return "http://127.0.0.1:%d" % PORT


def _http_json(path, timeout=2.5):
    with urllib.request.urlopen(_base_url() + path, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def available():
    """CDP 端口是否在线（酷狗是否带调试端口启动）。"""
    try:
        _http_json("/json/version", timeout=1.2)
        return True
    except Exception:
        return False


def _find_page_ws():
    try:
        targets = _http_json("/json/list", timeout=2.5)
    except Exception:
        return ""
    for t in targets or []:
        if t.get("type") != "page":
            continue
        u = urlparse(t.get("url") or "")
        if u.hostname != "pc.service.kugou.com":
            continue
        if u.path.startswith("/yueku/") or u.path.startswith("/search/2024/"):
            return str(t.get("webSocketDebuggerUrl") or "")
    return ""


def _ws_eval(expression, timeout=12):
    """在酷狗内嵌页面里执行一段 JS 表达式，返回值（returnByValue）。"""
    import websocket  # 延迟导入：没装时只影响本功能

    ws_url = _find_page_ws()
    if not ws_url:
        raise RuntimeError("没有找到酷狗内嵌页面（请在酷狗打开「推荐」页）")
    ws = websocket.create_connection(ws_url, timeout=timeout, suppress_origin=True)
    try:
        msg = {"id": 1, "method": "Runtime.evaluate",
               "params": {"expression": expression, "returnByValue": True,
                          "awaitPromise": True}}
        ws.send(json.dumps(msg))
        end = time.time() + timeout
        while time.time() < end:
            raw = ws.recv()
            if not raw:
                continue
            r = json.loads(raw)
            if r.get("id") != 1:
                continue
            if "error" in r:
                raise RuntimeError(str(r["error"])[:200])
            res = r.get("result") or {}
            if "exceptionDetails" in res:
                ex = res["exceptionDetails"]
                desc = (ex.get("exception") or {}).get("description") or ex.get("text") or "js error"
                raise RuntimeError(str(desc)[:300])
            return (res.get("result") or {}).get("value")
        raise RuntimeError("CDP evaluate timeout")
    finally:
        try:
            ws.close()
        except Exception:
            pass


_CALL_PRELUDE = r"""
  const call = (cmd, args) => new Promise((resolve, reject) => {
    const name = '__kg_' + Math.random().toString(36).slice(2);
    const timer = setTimeout(() => { delete window[name]; reject(new Error('timeout ' + cmd)); }, 8000);
    window[name] = (v) => {
      clearTimeout(timer); delete window[name];
      try { resolve(typeof v === 'string' ? JSON.parse(v) : v); } catch (e) { resolve(v); }
    };
    try { external.SuperCall(cmd, JSON.stringify(Object.assign({}, args || {}, { callback: name }))); }
    catch (e) { clearTimeout(timer); reject(e); }
  });
"""


def call(cmd, args=None, timeout=12):
    """调一个会通过 callback 回包的 SuperCall 命令，返回解析后的对象。"""
    js = "(async () => {" + _CALL_PRELUDE + "  return await call(" + str(int(cmd)) + ", " + json.dumps(args or {}, ensure_ascii=True) + "); })()"
    with _lock:
        val = _ws_eval(js, timeout=timeout)
    if isinstance(val, str):
        try:
            val = json.loads(val)
        except Exception:
            pass
    return val


def send(cmd, payload):
    """调一个不回包的命令（如 45 播放）；只执行，不等回调。"""
    js = "(() => { external.SuperCall(" + str(int(cmd)) + ", " + json.dumps(json.dumps(payload or {}, ensure_ascii=False), ensure_ascii=True) + "); return true; })()"
    with _lock:
        _ws_eval(js, timeout=8)


def status():
    """当前播放状态（864）。"""
    s = call(864) or {}
    try:
        dur = int(float(s.get("duration") or 0))
    except Exception:
        dur = 0
    return {
        "playing": str(s.get("play_status") or "") == "playing",
        "playback": str(s.get("play_status") or ""),
        "title": str(s.get("filename") or ""),
        "hash": str(s.get("hash") or ""),
        "mixsongid": str(s.get("mix_song_id") or ""),
        "duration_ms": dur,
        "source": str(s.get("QueueSource") or ""),
    }


def _norm_name(s):
    return "".join(str(s or "").split()).lower()


def favorites(name=_DEFAULT_LIST, force=False):
    """读收藏歌单（默认 我喜欢）：返回 (listid, songs_raw)。带 90s 缓存。"""
    now = time.time()
    with _lock:
        c = _cache.get(name)
        if c and not force and now - c["ts"] < _CACHE_TTL:
            return c["listid"], c["songs"]
    lists = call(681) or {}
    arr = lists.get("data") or []
    found = None
    for l in arr:
        if isinstance(l, dict) and l.get("listname") == name:
            found = l
            break
    if not found:
        raise RuntimeError("未找到歌单：" + name)
    listid = str(int(found.get("listId") or 0) & 0xFFFFFFFF)
    r = call(872, {"listid": listid, "listtype": "cloud_list"}, timeout=15) or {}
    if str(r.get("status")) != "1" or not isinstance(r.get("data"), list):
        raise RuntimeError("读取歌单失败：" + name)
    songs = r["data"]
    with _lock:
        _cache[name] = {"ts": now, "listid": listid, "songs": songs}
    return listid, songs


def _item_public(i, s):
    filename = str(s.get("filename") or s.get("titlename") or "")
    artist, title = "", filename
    if " - " in filename:
        artist, title = filename.split(" - ", 1)
    try:
        dur = int(float(s.get("duration") or 0))
    except Exception:
        dur = 0
    return {
        "index": i,
        "title": title.strip(),
        "artist": artist.strip(),
        "name": filename,
        "duration_ms": dur,
        "hash": str(s.get("hash") or ""),
    }


def queue_payload(name=_DEFAULT_LIST, force=False, playing_probe=True):
    """歌单面板数据：{ok, name, total, current_index, playing, items:[...]}"""
    listid, songs = favorites(name, force=force)
    items = [_item_public(i, s) for i, s in enumerate(songs)]
    cur = None
    st = None
    if playing_probe:
        try:
            st = status()
        except Exception:
            st = None
        if st:
            want_n = _norm_name(st.get("title"))
            want_h = str(st.get("hash") or "").lower()
            if want_n:
                for i, s in enumerate(songs):
                    if _norm_name(s.get("filename") or s.get("titlename")) == want_n:
                        cur = i
                        break
            if cur is None and want_h:
                for i, s in enumerate(songs):
                    if str(s.get("hash") or "").lower() == want_h:
                        cur = i
                        break
    return {
        "ok": True,
        "name": name,
        "listid": listid,
        "total": len(items),
        "current_index": cur,
        "playing": bool(st and st.get("playing")),
        "title": (st or {}).get("title") or "",
        "items": items,
    }


def play_index(index, name=_DEFAULT_LIST, timeout=12.0):
    """播放歌单里第 index 首（0 起）。按酷狗原生播放列表的 45 号命令提交，再轮询 864 校验。"""
    idx = int(index)
    listid, songs = favorites(name)
    if idx < 0 or idx >= len(songs):
        raise ValueError("index out of range")
    expect = _norm_name(songs[idx].get("filename") or songs[idx].get("titlename"))
    payload = {
        "Source": "0",
        "SourceFile": name,
        "SourcePath": "我的收藏\\" + name,
        "op_source": "我的收藏",
        "ChargePath": "",
        "ClassName": "",
        "Files": songs,
        "QueueInfo": {
            "Play": "1", "PlayAll": "1" if len(songs) > 1 else "0",
            "Clear": "1", "Force": "1", "IsMV": "0", "Insert": "0",
            "Index": str(idx), "AddToDefaultList": "0",
        },
        "QueueSource": {"type": name, "info": {
            "name": name, "listid": listid, "listtype": "cloud_list", "path": ""}},
    }
    with _lock:
        send(45, payload)
    end = time.time() + timeout
    last = None
    while time.time() < end:
        time.sleep(0.3)
        try:
            st = status()
        except Exception:
            continue
        last = st
        if st.get("playing") and _norm_name(st.get("title")) == expect:
            return {"ok": True, "index": idx, "playing": True,
                    "title": st.get("title") or "", "actual": st}
    err = "未确认切换成功"
    if last:
        err += "（当前：" + str(last.get("title") or "?") + "）"
    return {"ok": False, "index": idx, "error": err, "actual": last}
