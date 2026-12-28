# -*- coding: utf-8 -*-
"""smtc2amll：SMTC 事件驱动切歌 + 多源歌词竞速/热替换 + 终端逐字渲染。

用法：
    python main.py
    Ctrl+C 退出；切歌/歌词就绪毫秒数写入 latency.log
"""
import os
import shutil
import sys
import threading
import time
from supertimer import supertimer

from state import AppState
from smtc_source import SmtcSource
from render import build_frame, build_log_frame
import webserver
import config as cfg
import cover
import lyrics as lyr
import logbus

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LATENCY_LOG = os.path.join(BASE_DIR, "latency.log")


def _log_line(line):
    try:
        with open(LATENCY_LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    try:
        logbus.add(line)
    except Exception:
        pass


def _enable_vt():
    if os.name != "nt":
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        for std in (-11, -12):
            h = k32.GetStdHandle(std)
            mode = ctypes.c_uint32()
            if k32.GetConsoleMode(h, ctypes.byref(mode)):
                k32.SetConsoleMode(h, mode.value | 0x0004)
        h_in = k32.GetStdHandle(-10)
        mode = ctypes.c_uint32()
        if k32.GetConsoleMode(h_in, ctypes.byref(mode)):
            new_mode = (mode.value & ~0x0040 & ~0x0010) | 0x0080
            k32.SetConsoleMode(h_in, new_mode)
    except Exception:
        pass


def _cover_worker(state, gen, artist, title, duration_s):
    """SMTC 没给封面时，从 QQ音乐 / 网易云 / iTunes 并发找封面补上。"""
    time.sleep(0.5)
    with state.lock:
        if state.gen != gen or state.cover:
            return
        player = state.player
    t0 = supertimer()
    res = cover.find_cover(artist, title, duration_s, player=player)
    if not res:
        # 网络抖动/接口超时：隔一会儿再试一次（仍先检查曲目没换、封面仍为空）
        time.sleep(1.5)
        with state.lock:
            if state.gen != gen or state.cover:
                return
        res = cover.find_cover(artist, title, duration_s, player=player)
    if not res:
        return
    data, mime, src = res
    with state.lock:
        if state.gen != gen or state.cover:
            return
        state.cover = data
        state.cover_mime = mime
        state.cover_ver += 1
    state.wake()
    _log_line(f"[cover] gen={gen} 播放器={player} 来源={src} {len(data)}B "
              f"耗时={(supertimer() - t0) * 1000.0:.0f}ms | {artist} - {title}")


def _lyric_worker(state, gen, artist, title, duration_s):
    """并发多源取词：先到的先显示；后续逐字结果到达时热替换。"""
    t0 = supertimer()
    tag = f"{artist} - {title}"
    first_done = {"v": False}

    def accept():
        with state.lock:
            return state.gen == gen

    def on_doc(doc, upgraded):
        now = supertimer()
        new_site = cfg.doc_site(doc)
        new_ver = lyr.version_key(doc)
        stored_off = cfg.get_offset(artist, title, site=new_site, version=new_ver)
        with state.lock:
            if state.gen != gen:
                return
            if new_ver != state.lyric_offset_version or new_site != state.lyric_offset_site:
                # 换了歌词文件（不同版本/来源/导入文件）：读这个版本自己的微调，
                # 没有记录就回来源基础量，不再沿用上一份歌词的偏移
                state.lyric_offset_site = new_site
                state.lyric_offset_version = new_ver
                state.set_lyric_offset(stored_off, cfg.base_offset_for_site(new_site))
            state.lyric_gen = gen
            state.lyric_doc = doc
            state.lyric_status = "ready"
            state.lyric_meta = ("手动" if doc.get("chosen")
                                else ("缓存" if doc.get("hit") else "在线"))
            state.lyric_ready_perf = now
            detect = state.detect_perf
        state.wake()                         # 歌词到达/热替换 → 立即重画
        kind = doc.get("kind", "lrc")
        mode = "逐字" if kind in ("qrc", "yrc", "krc", "ttml") else "行级"
        src = doc.get("source", "?")
        nlines = len(doc.get("lines") or [])
        delay_ms = (now - detect) * 1000.0 if detect else -1.0
        if upgraded:
            _log_line(f"[lyric] gen={gen} 热替换 {src}({mode}) {nlines}行 "
                      f"切歌确认→升级={delay_ms:.0f}ms | {tag}")
        elif not first_done["v"]:
            first_done["v"] = True
            how = "缓存命中" if doc.get("hit") else "在线"
            _log_line(f"[lyric] gen={gen} 首显 {src}({mode}) {nlines}行 {how} "
                      f"总耗时={(now - t0) * 1000.0:.0f}ms 切歌确认→首显={delay_ms:.0f}ms | {tag}")

    def on_done(any_ok):
        if any_ok:
            return
        now = supertimer()
        with state.lock:
            if state.gen != gen:
                return
            state.lyric_gen = gen
            state.lyric_doc = None
            state.lyric_status = "miss"
            state.lyric_ready_perf = now
            detect = state.detect_perf
        state.wake()                         # 判定无歌词 → 立即把"加载中"换成"未找到"
        delay_ms = (now - detect) * 1000.0 if detect else -1.0
        _log_line(f"[lyric] gen={gen} 全部源未命中 耗时={(now - t0) * 1000.0:.0f}ms "
                  f"切歌确认→放弃={delay_ms:.0f}ms | {tag}")

    with state.lock:
        player = getattr(state, "player", "") or ""
    kg_hash = ""
    if lyr._is_kugou_player(player):
        kg_hash, kg_dur = lyr.kg_queue_info(artist, title)
        if not duration_s and kg_dur:
            # 酷狗探针首帧还没到位时 SMTC 时长是 0：用队列里的真实时长，避免 hash 候选被选错版本
            duration_s = kg_dur
    lyr.fetch_lyrics_race(artist, title, duration_s, accept, on_doc, on_done,
                          player=player, kg_hash=kg_hash)


def _adjust_offset(state, delta):
    with state.lock:
        site = state.lyric_offset_site
        base = cfg.base_offset_for_site(site)
        val = max(-60000, min(60000, int(state.lyric_offset_ms) + int(delta)))
        state.set_lyric_offset(val, base)
        artist, title = state.artist, state.title
        ver = state.lyric_offset_version
    state.wake()
    if artist or title:
        cfg.set_offset(artist, title, val, base_ms=base, version=ver)


def _reset_offset(state):
    with state.lock:
        artist, title = state.artist, state.title
        site = state.lyric_offset_site
        ver = state.lyric_offset_version
    if not (artist or title):
        return
    base = cfg.base_offset_for_site(site)
    val = cfg.reset_offset(artist, title, base_ms=base, version=ver)
    with state.lock:
        if state.artist == artist and state.title == title:
            state.set_lyric_offset(val, base)
    state.wake()


def _shift_down():
    """读 Shift 是否按下（msvcrt.getwch 不携带修饰键，用 GetAsyncKeyState）。"""
    try:
        import ctypes
        u = ctypes.windll.user32
        vk_shift, vk_lshift, vk_rshift = 0x10, 0xA0, 0xA1
        return bool((u.GetAsyncKeyState(vk_shift) & 0x8000) or
                    (u.GetAsyncKeyState(vk_lshift) & 0x8000) or
                    (u.GetAsyncKeyState(vk_rshift) & 0x8000))
    except Exception:
        return False


def _start_key_listener(state):
    """独立线程读方向键：←/→ ±100ms，↑/↓ ±500ms；Shift 按住变精细 ±10ms/±50ms；0/r 归零。"""
    if os.name != "nt":
        return None

    def run():
        try:
            import msvcrt
        except Exception:
            return
        while True:
            try:
                ch = msvcrt.getwch()
            except Exception:
                return
            if ch == "\x03":
                state.stop = True
                state.wake()
                return
            if ch in ("\x00", "\xe0"):
                try:
                    scan = msvcrt.getwch()
                except Exception:
                    return
                step = {"K": -100, "M": 100, "H": 500, "P": -500}.get(scan)
                if step is None:
                    continue
                if _shift_down():
                    step = step // 10        # Shift 精细：←/→ ±10ms，↑/↓ ±50ms
                _adjust_offset(state, step)
            elif ch in ("0", "r", "R"):
                _reset_offset(state)

    t = threading.Thread(target=run, name="keys", daemon=True)
    t.start()
    return t


def _next_change_ms(snap, eff):
    """下一个会让画面发生变化的毫秒点：歌词词段起止/换行，以及顶栏时钟跳秒。"""
    if not (snap.get("anchored") and snap.get("playing")):
        return None
    cands = [float((int(eff // 1000) + 1) * 1000)]      # 顶栏 mm:ss 下一秒
    off = int(snap.get("lyric_offset_ms") or 0)
    lyric_eff = eff + off                                # 歌词时间 = 播放时间 + offset（正=提前）
    doc = snap.get("lyric_doc")
    if snap.get("lyric_gen") == snap.get("gen") and snap.get("lyric_status") == "ready" and doc:
        lines = doc.get("lines") or []
        if lines:
            idx = lyr.current_line_index(lines, lyric_eff)
            if idx < 0:
                cands.append(float(lines[0]["start"]) - off)
            else:
                if idx + 1 < len(lines):
                    cands.append(float(lines[idx + 1]["start"]) - off)
                if doc.get("kind") in ("qrc", "yrc", "krc", "ttml"):
                    for u in lines[idx].get("units") or []:
                        cands.append(float(u["start"]) - off)
                        cands.append(float(u["end"]) - off)
    nxt = [c for c in cands if c > eff + 0.01]
    return min(nxt) if nxt else None


def _wait_timeout(state, snap):
    """睡到下一个真实变化点；没有则 None（阻塞等唤醒事件）。没有固定帧率。"""
    if not (snap.get("anchored") and snap.get("playing")):
        return None
    eff = state.eff_ms()
    nxt = _next_change_ms(snap, eff)
    if nxt is None:
        return None
    rate = snap.get("rate") or 1.0
    return max(0.0, (nxt - eff) / 1000.0 / rate)


def main():
    _enable_vt()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    state = AppState()
    cfg.ensure()
    # 日志模式时，新日志写入立刻唤醒控制台重绘；歌词模式不因日志打断事件驱动刷新
    logbus.subscribe(lambda: state.wake() if cfg.console_mode() == "log" else None)
    lyr.set_log_hook(_log_line)
    web_srv, web_port = webserver.start(state)
    if web_srv is not None:
        if cfg.webui_enabled():
            urls = webserver.local_urls(web_port)
            for url in urls:
                print(f"[web] {url}")
            _log_line(f"[web] {' '.join(urls)}")
        else:
            # WebUI 关闭：HTTP 服务仍启动但只开放 /api 接口，控制台强制显示歌词
            api_urls = [u.rstrip("/") + "/api/state" for u in webserver.local_urls(web_port)]
            for u in api_urls:
                print(f"[api] {u}  (WebUI 已关闭，仅开放 API)")
            _log_line(f"[api] WebUI 已关闭（webui_enabled=false），仅开放 API，终端仅显示歌词: {' '.join(api_urls)}")

    def on_track_change(gen, artist, title, duration_s):
        with state.lock:
            state.lyric_gen = gen
            state.lyric_status = "loading"
            state.lyric_doc = None
            state.lyric_meta = ""
        threading.Thread(target=_lyric_worker,
                         args=(state, gen, artist, title, duration_s),
                         name=f"lyrics-{gen}", daemon=True).start()
        threading.Thread(target=_cover_worker,
                         args=(state, gen, artist, title, duration_s),
                         name=f"cover-{gen}", daemon=True).start()

    source = SmtcSource(state, on_track_change=on_track_change)
    source.start()
    _start_key_listener(state)

    out = sys.stdout
    out.write("\x1b[?1049h\x1b[?25l\x1b[?1000l\x1b[?1002l\x1b[?1003l"
              "\x1b[?1006l\x1b[?1007l\x1b[2J\x1b[H")
    out.flush()
    logged_gen = -1
    offset_gen = -1
    try:
        while True:
            if state.stop:
                break
            t_frame = supertimer()
            snap = state.snapshot()
            gen = snap["gen"]
            if gen != offset_gen and gen > 0 and snap["title"]:
                # 新曲目：载入该曲上次手动保存的对齐偏移
                offset_gen = gen
                with state.lock:
                    if state.gen == gen:
                        doc = state.lyric_doc if state.lyric_gen == gen else None
                        if doc:
                            site = cfg.doc_site(doc)
                            ver = lyr.version_key(doc)
                            off = cfg.get_offset(snap["artist"], snap["title"], site=site, version=ver)
                        else:
                            site, ver = "", ""
                            off = cfg.get_offset(snap["artist"], snap["title"])
                        state.lyric_offset_site = site
                        state.lyric_offset_version = ver
                        base = cfg.base_offset_for_site(site)
                        state.set_lyric_offset(off, base)
                        delta = state.lyric_offset_delta_ms
                        snap["lyric_offset_ms"] = state.lyric_offset_ms
                        snap["lyric_offset_delta_ms"] = delta
                        snap["lyric_offset_site"] = site
                        snap["lyric_offset_version"] = ver
            with state.lock:
                if state.gen == gen and gen > 0 and state.first_render_perf == 0:
                    state.first_render_perf = t_frame
                    snap["first_render_perf"] = t_frame
                    detect = state.detect_perf
                    event = state.event_perf
                    if gen != logged_gen:
                        logged_gen = gen
                        ev_ms = (detect - event) * 1000.0 if event else None
                        ev_txt = (f"事件→确认={ev_ms:.0f}ms"
                                  if ev_ms is not None and ev_ms >= 0 else "启动/兜底确认")
                        _log_line(f"[track] gen={gen} 确认→首帧={(t_frame - detect) * 1000.0:.0f}ms "
                                  f"{ev_txt} | {snap['artist']} - {snap['title']}")
            size = shutil.get_terminal_size((100, 30))
            width = max(20, size.columns)
            if cfg.console_mode() == "log":
                # 控制台显示滚动日志（最近事件）：与歌词界面互斥，WebUI「来源与终端」可切换
                rows = max(4, int(size.lines) - 4)
                frame = build_log_frame(logbus.tail(rows), width)
                painted = "\x1b[H" + "\r\n".join("\x1b[2K" + ln for ln in frame.split("\n")) + "\x1b[J"
                out.write(painted)
                out.flush()
                # 日志模式没有字形级定时点；0.5s 兜底适配窗口尺寸变化，新日志/配置变化会立即唤醒
                state.wake_event.wait(0.5)
                state.wake_event.clear()
            else:
                frame = build_frame(snap, width)
                # 整帧重画：每行先 2K 清除，行间 CRLF，末尾清到屏幕底，避免残留与错位
                painted = "\x1b[H" + "\r\n".join("\x1b[2K" + ln for ln in frame.split("\n")) + "\x1b[J"
                out.write(painted)
                out.flush()
                # 事件驱动：睡到下一个字形边界/跳秒点，期间任何数据变化都会立刻唤醒；
                # 不等固定帧间隔（歌词/时钟/状态一变就重画，实时无上限）。
                wait_s = _wait_timeout(state, snap)
                if wait_s is None:
                    state.wake_event.wait()
                else:
                    state.wake_event.wait(wait_s)
                state.wake_event.clear()
    except KeyboardInterrupt:
        pass
    finally:
        out.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        out.flush()


if __name__ == "__main__":
    main()
