import asyncio
import datetime
import os
import re
import threading
import time

from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as SessionManager,
)
from winrt.windows.storage.streams import DataReader

from supertimer import supertimer
import cover
import logbus
import kugou_probe

PLAYBACK_PLAYING = 4
DEADZONE_MS = 65.0      # 旧阈值（保留兼容，不再用于停止校准）
SOFT_MIN_MS = 15.0      # 平滑校准死区：误差缩到 ±15ms 以内就停，避免追 SMTC 自身抖动
SEEK_MS = 250.0
MAX_SLEW_MS = 6.0      # 非 seek 的校准每次最多平滑推进 6ms（每 100ms 一次），避免 ±50ms 抖动
                       # 让已唱高亮来回回缩闪烁
POLL_S = 0.1
MEDIA_TIMEOUT_S = 0.4
COVER_TIMEOUT_S = 2.0
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "latency.log")


def log_sync(msg):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass
    try:
        logbus.add(msg)
    except Exception:
        pass


_BAD_TITLE_RE = re.compile(
    r"^(?:app|file|chrome|devtools|edge|about|data|blob|https?)://"
    r"|renderer/index\.html|webcontentsid=|processgroupns=|\.html(?:[?#/]|$)",
    re.I)
_GENERIC_TITLES = {
    "qq", "qq音乐", "qqmusic", "微信", "weixin", "wechat", "网易云音乐",
    "cloudmusic", "酷狗音乐", "kugou", "spotify", "spotify free", "spotify premium",
    "音乐", "music", "loading", "加载中",
}
_WIN_SUFFIXES = (
    " - QQ音乐", " - QQMusic", " - 网易云音乐", " - 酷狗音乐", " - 酷我音乐",
    " - Spotify", " - Spotify Free", " - Spotify Premium", " - Apple Music",
)


def valid_track_title(title):
    t = (title or "").strip()
    if not t or len(t) > 120:
        return False
    if _BAD_TITLE_RE.search(t):
        return False
    if t.lower() in _GENERIC_TITLES:
        return False
    return True


def _proc_exe(pid):
    try:
        import ctypes
        import ctypes.wintypes as wt
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, int(pid))
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wt.DWORD(1024)
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return os.path.basename(buf.value)
        finally:
            k32.CloseHandle(h)
    except Exception:
        pass
    return ""


def _visible_window_titles(exe_name=""):
    if os.name != "nt":
        return []
    try:
        import ctypes
        import ctypes.wintypes as wt
        user32 = ctypes.windll.user32
        target = os.path.basename(exe_name or "").lower()
        out = []
        proc_type = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

        def cb(hwnd, _lp):
            try:
                if not user32.IsWindowVisible(hwnd):
                    return True
                n = user32.GetWindowTextLengthW(hwnd)
                if n <= 0:
                    return True
                pid = wt.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if target and _proc_exe(pid.value).lower() != target:
                    return True
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                title = buf.value.strip()
                if title:
                    out.append(title)
            except Exception:
                pass
            return True

        user32.EnumWindows(proc_type(cb), 0)
        return out
    except Exception:
        return []


def track_from_window_titles(app_id):
    raw = (app_id or "").strip()
    if not raw:
        return None
    exe = os.path.basename(raw)
    if not exe.lower().endswith(".exe"):
        exe += ".exe"
    for win_title in _visible_window_titles(exe):
        t = win_title
        for suffix in _WIN_SUFFIXES:
            if t.lower().endswith(suffix.lower()):
                t = t[:-len(suffix)].strip()
                break
        if not valid_track_title(t):
            continue
        parts = [p.strip() for p in re.split(r"\s+-\s+", t) if p.strip()]
        if len(parts) >= 2:
            return parts[0], parts[1]
    return None


def player_name(app_id):
    raw = (app_id or "").strip()
    low = raw.lower()
    rules = (
        ("spotify", "Spotify"), ("qqmusic", "QQ音乐"), ("qq音乐", "QQ音乐"),
        ("kugou", "酷狗音乐"), ("kgmusic", "酷狗音乐"),
        ("cloudmusic", "网易云音乐"), ("netease", "网易云音乐"),
        ("applemusic", "Apple Music"), ("itunes", "Apple Music"),
        ("foobar2000", "foobar2000"), ("lyricify", "Lyricify"),
        ("musicfox", "MusicFox"), ("lx-music", "LX Music"),
    )
    for key, name in rules:
        if key in low:
            return name
    if not raw:
        return "未知播放器"
    if low.endswith(".exe"):
        return raw[:-4]
    return raw.split("!")[-1][:24]


def _is_kugou_session(sess):
    """当前会话是不是酷狗音乐（酷狗 SMTC 位置/总时长恒为 0，需要探针覆盖）。"""
    try:
        app = (sess.source_app_user_model_id or "").lower()
    except Exception:
        app = ""
    return ("kugou" in app) or ("kgmusic" in app) or ("kglow" in app)


class SmtcSource:
    def __init__(self, state, on_track_change=None):
        self.state = state
        self.on_track_change = on_track_change
        self._loop = None
        self._queue = None
        self._mgr = None
        self._session = None
        self._bound_session = None
        self._sub_tokens = []
        self._keepalive = []
        self._mgr_listeners = 0
        self._read_lock = None
        self._last_key = None
        self._track_change_wall = 0.0   # 最近一次切歌确认的墙钟时刻（过滤酷狗探针上一首残留快照）
        self._thread = threading.Thread(
            target=self._thread_main, name="smtc", daemon=True)
        self.state.control = self.control

    def start(self):
        self._thread.start()

    def control(self, action, ms=None):
        loop = self._loop
        if loop is None or not loop.is_running():
            return False

        async def _do():
            sess = self._session
            if sess is None:
                return False
            if action == "next":
                return bool(await sess.try_skip_next_async())
            if action == "prev":
                return bool(await sess.try_skip_previous_async())
            if action == "toggle":
                return bool(await sess.try_toggle_play_pause_async())
            if action == "seek" and ms is not None:
                target = max(0.0, float(ms))
                ok = False
                # 酷狗：不响应 SMTC 的 seek（TryChangePlaybackPositionAsync 无效），
                # 改由 UIA 探针向酷狗窗口投递鼠标消息点击进度条（无感：不动真实光标/不抢焦点；探针线程内执行）
                if _is_kugou_session(sess):
                    try:
                        ok = bool(await asyncio.to_thread(kugou_probe.seek_ms, target))
                    except Exception:
                        ok = False
                if not ok:
                    try:
                        ok = bool(await sess.try_change_playback_position_async(
                            int(target * 10000)))
                    except Exception:
                        ok = False
                if ok:
                    with self.state.lock:
                        st = self.state
                        st.anchored = True
                        st.anchor_pos_ms = target
                        st.anchor_perf = supertimer()
                        st.sync_diff_ms = 0.0
                    self.state.wake()
                return ok
            return False

        try:
            fut = asyncio.run_coroutine_threadsafe(_do(), loop)
            return bool(fut.result(timeout=2.0))
        except Exception:
            return False

    def _post(self, kind, t=None):
        if self._loop is None or self._queue is None:
            return
        try:
            now = t if t is not None else supertimer()
            self._loop.call_soon_threadsafe(
                self._queue.put_nowait, (kind, now))
        except Exception:
            pass

    def _thread_main(self):
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._main())
        except Exception as exc:
            print(f"[smtc] 线程退出: {exc!r}")

    async def _main(self):
        self._queue = asyncio.Queue()
        self._read_lock = asyncio.Lock()
        self._mgr = await SessionManager.request_async()

        def on_sessions(*_a):
            self._post("sessions")

        self._keepalive.append(on_sessions)
        self._mgr_listeners = len(self._keepalive)
        try:
            self._mgr.add_sessions_changed(on_sessions)
        except Exception:
            pass

        self._bind_current()
        async with self._read_lock:
            await self._read_all()
        await asyncio.gather(self._event_loop(), self._poll_loop())

    def _bind_current(self):
        try:
            sess = self._mgr.get_current_session()
        except Exception:
            sess = None

        if sess is None:
            try:
                for cand in self._mgr.get_sessions():
                    info = cand.get_playback_info()
                    if int(info.playback_status) == PLAYBACK_PLAYING:
                        sess = cand
                        break
            except Exception:
                pass

        # 注意：PyWinRT 每次 get_current_session() 都返回新的 Python 包装对象，
        # 同一会话 `is` 为 False、但 `==` 为 True；必须用 == 判断，否则每 100ms
        # 轮询都会重复 add_*_changed，事件处理器累积成灾把 CPU 打满。
        if sess is None or (self._bound_session is not None and sess == self._bound_session):
            return
        self._bind_session(sess)

    def _unbind_session(self):
        old = self._bound_session
        for kind, tok in self._sub_tokens:
            if old is None or tok is None:
                continue
            try:
                getattr(old, "remove_" + kind)(tok)
            except Exception:
                pass
        self._sub_tokens.clear()
        if old is not None:
            # 只保留 manager 的 sessions 监听，丢弃旧会话的事件回调引用
            self._keepalive = self._keepalive[:self._mgr_listeners]
        self._bound_session = None

    def _bind_session(self, sess):
        if sess is None:
            return
        if self._bound_session is not None and sess == self._bound_session:
            return
        self._unbind_session()
        self._session = sess
        self._bound_session = sess

        try:
            self.state.player = player_name(sess.source_app_user_model_id)
        except Exception:
            self.state.player = "未知播放器"
        self.state.wake()
        # 酷狗：启动 UI Automation 真实进度探针（幂等；没装 uiautomation 时线程自行静默失能）
        try:
            if _is_kugou_session(sess):
                kugou_probe.ensure_started()
        except Exception:
            pass

        try:
            def on_props(*_a):
                self._post("props")

            def on_playback(*_a):
                self._post("playback")

            def on_timeline(*_a):
                self._post("timeline")

            self._keepalive += [on_props, on_playback, on_timeline]
            self._sub_tokens += [
                ("media_properties_changed", sess.add_media_properties_changed(on_props)),
                ("playback_info_changed", sess.add_playback_info_changed(on_playback)),
                ("timeline_properties_changed", sess.add_timeline_properties_changed(on_timeline)),
            ]
        except Exception:
            pass

    async def _event_loop(self):
        while True:
            kind, event_t = await self._queue.get()
            try:
                if kind in ("sessions", "props"):
                    async with self._read_lock:
                        if kind == "sessions":
                            self._bind_current()
                        await self._read_all(event_t=event_t)
                else:
                    self._apply_position()
            except Exception:
                pass

    async def _poll_loop(self):
        while True:
            await asyncio.sleep(POLL_S)
            try:
                if self._session is None:
                    self._bind_current()
                    if self._session is None:
                        continue
                async with self._read_lock:
                    self._bind_current()
                    await self._read_all()
            except Exception:
                pass

    async def _read_all(self, event_t=None):
        sess = self._session
        if sess is None:
            return

        try:
            mp = await asyncio.wait_for(
                sess.try_get_media_properties_async(), MEDIA_TIMEOUT_S)
        except Exception:
            mp = None
        if mp is None:
            # 媒体属性超时/失败时仍用现有时间轴刷新进度，下一轮继续重读全部
            self._apply_position()
            return

        title = (mp.title or "").strip()
        artist = (mp.artist or "").strip()
        album = (mp.album_title or "").strip()
        # 酷狗 SMTC 的 artist 有时为空（如「琵琶曲 (DJ筱轩版)」没有歌手串）、标题也可能滞后：
        # 用酷狗窗口标题「歌手 - 歌名 - 酷狗音乐」补齐缺失的歌手 / 无效标题（标题有效时不动）
        if _is_kugou_session(sess) and (not artist or not valid_track_title(title)):
            try:
                k_artist, k_title = kugou_probe.title_song()
            except Exception:
                k_artist, k_title = "", ""
            if not artist and k_artist:
                artist = k_artist
            if not valid_track_title(title) and valid_track_title(k_title):
                title = k_title
                if not artist and k_artist:
                    artist = k_artist
        if not valid_track_title(title):
            # Electron/QQNT 等页面标题（app://…/renderer/index.html…）不是歌名：
            # 先看有没有其他正在播放的有效会话（如 Spotify），再尝试读播放器窗口标题；
            # 都不行就清空为等待状态，绝不能拿 URL 去搜歌词。
            if await self._switch_to_playing_valid():
                sess = self._session
                if sess is None:
                    return
                try:
                    mp = await asyncio.wait_for(
                        sess.try_get_media_properties_async(), MEDIA_TIMEOUT_S)
                except Exception:
                    return
                title = (mp.title or "").strip()
                artist = (mp.artist or "").strip()
                album = (mp.album_title or "").strip()
            if not valid_track_title(title):
                fb = track_from_window_titles(sess.source_app_user_model_id)
                if fb:
                    title, artist = fb[0], fb[1]
                    album = album if not _BAD_TITLE_RE.search(album or "") else ""
                else:
                    self._clear_invalid(sess)
                    return
        if not title:
            self._apply_position()
            return

        key = f"{artist} - {title}"
        with self.state.lock:
            changed = key != self.state.key
            if changed:
                st = self.state
                st.gen += 1
                st.key = key
                st.title = title
                st.artist = artist
                st.album = album
                st.cover = b""
                st.cover_mime = ""
                st.cover_ver += 1
                st.anchored = False
                st.playing = False
                st.lyric_gen = -1
                st.lyric_status = "none"
                st.lyric_doc = None
                st.lyric_meta = ""
                st.lyric_ready_perf = 0.0
                st.event_perf = event_t or 0.0
                st.detect_perf = 0.0
                st.first_render_perf = 0.0
                st.live_bias = None
                st.latch_hold = False

        if changed:
            self._last_key = None
            # 同一首歌之前抓过/补过封面就直接用磁盘缓存，先显示再等 SMTC 新图
            try:
                player = player_name(sess.source_app_user_model_id)
            except Exception:
                player = ""
            cached = cover.load_cache(artist, title, player)
            if cached:
                with self.state.lock:
                    if self.state.key == key and not self.state.cover:
                        self.state.cover = cached[0]
                        self.state.cover_mime = cached[1]
                        self.state.cover_ver += 1

        if changed:
            self._track_change_wall = time.time()
            try:
                if _is_kugou_session(sess):
                    kugou_probe.request_refresh()   # 让探针尽快采到新歌真实位置
            except Exception:
                pass
        self._apply_position(force=changed)

        if changed:
            with self.state.lock:
                self.state.detect_perf = supertimer()
                gen = self.state.gen
                dur_s = self.state.duration_ms / 1000.0
                if not self.state.anchored:
                    self.state.anchored = True
                    self.state.anchor_perf = supertimer()
            self.state.wake()
            if self.on_track_change:
                try:
                    self.on_track_change(gen, artist, title, dur_s)
                except Exception:
                    pass
            # 酷狗 SMTC 的 thumbnail 会滞后一首（切歌瞬间拿到的还是上一首封面：第一首没有、
            # 第二首显示第一首的、第三首显示第二首的）→ 酷狗不走 SMTC 缩略图，统一交给
            # on_track_change 的封面兜底按 歌名/歌手 从酷狗专辑/QQ/网易云/iTunes 重新取
            if not _is_kugou_session(sess):
                asyncio.create_task(self._grab_cover(mp, gen, artist, title))

    async def _switch_to_playing_valid(self):
        try:
            sessions = list(self._mgr.get_sessions())
        except Exception:
            return False
        cur = self._session
        for s in sessions:
            if s is cur:
                continue
            try:
                if int(s.get_playback_info().playback_status) != PLAYBACK_PLAYING:
                    continue
                mp = await s.try_get_media_properties_async()
            except Exception:
                continue
            if mp and valid_track_title(mp.title):
                self._bind_session(s)
                return True
        return False

    def _clear_invalid(self, sess=None):
        changed = False
        with self.state.lock:
            st = self.state
            if st.title or st.key:
                st.gen += 1
                st.key = ""
                st.title = ""
                st.artist = ""
                st.album = ""
                st.cover = b""
                st.cover_mime = ""
                st.cover_ver += 1
                st.anchored = False
                st.playing = False
                st.duration_ms = 0.0
                st.live_bias = None
                st.latch_hold = False
                st.lyric_gen = -1
                st.lyric_status = "none"
                st.lyric_doc = None
                st.lyric_meta = ""
                st.lyric_ready_perf = 0.0
                st.event_perf = 0.0
                st.detect_perf = 0.0
                st.first_render_perf = 0.0
                changed = True
            elif st.playing:
                st.playing = False
                changed = True
            try:
                if sess is not None:
                    st.player = player_name(sess.source_app_user_model_id)
            except Exception:
                pass
        if changed:
            self.state.wake()

    async def _grab_cover(self, mp, gen, artist="", title=""):
        try:
            th = mp.thumbnail
            if th is None:
                return
            stream = await asyncio.wait_for(th.open_read_async(), COVER_TIMEOUT_S)
            size = int(stream.size)
            if size <= 0 or size > 8_000_000:
                return
            reader = DataReader(stream)
            await asyncio.wait_for(reader.load_async(size), COVER_TIMEOUT_S)
            buf = bytearray(size)
            reader.read_bytes(buf)
            reader.close()
            stream.close()
            data = bytes(buf)
            if data.startswith(b"\x89PNG"):
                mime = "image/png"
            elif data.startswith(b"\xff\xd8"):
                mime = "image/jpeg"
            elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
                mime = "image/webp"
            else:
                return
            ext = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}[mime]
            saved = False
            player = ""
            with self.state.lock:
                if self.state.gen == gen:
                    self.state.cover = data
                    self.state.cover_mime = mime
                    self.state.cover_ver += 1
                    player = self.state.player
                    saved = True
            if saved and (artist or title):
                cover.save_cache(artist, title, data, ext, player)
        except Exception:
            pass

    def _read_tl(self, sess):
        pi = sess.get_playback_info()
        tp = sess.get_timeline_properties()
        t = supertimer()

        start_ms = tp.start_time.total_seconds() * 1000.0
        end_ms = tp.end_time.total_seconds() * 1000.0
        dur_ms = max(0.0, end_ms - start_ms)

        raw = max(0.0, tp.position.total_seconds() * 1000.0 - start_ms)
        if dur_ms > 0:
            raw = min(raw, dur_ms)

        playing = int(pi.playback_status) == PLAYBACK_PLAYING
        rate = 1.0
        try:
            if pi.playback_rate:
                rate = float(pi.playback_rate)
        except Exception:
            pass

        live = raw
        age_ok = False
        lu = tp.last_updated_time
        if playing and lu is not None:
            try:
                now = datetime.datetime.now(datetime.timezone.utc)
                age = (now - lu).total_seconds()
                if 0.0 < age < 30.0:
                    live = raw + age * 1000.0 * rate
                    if dur_ms > 0:
                        live = min(live, dur_ms)
                    age_ok = True
            except Exception:
                pass

        # ── 酷狗适配（移植自 pc_status_reporter/kugou.py）──
        # 酷狗 SMTC 的 Position / EndTime 恒为 0（只有标题/歌手/封面/播放状态准），单靠本机外推
        # 时钟时暂停→恢复会把锚点拉回 0（歌词跳回开头并与真实进度脱节），拖进度/播到一半启动
        # 也拿不到真实位置。这里用 UI Automation 探针读到的进度条 RangeValue 覆盖：
        #   · 探针快照带采样时刻 kp_ts，按年龄外推到此刻（播放中 live = pos + age；暂停 live = pos）；
        #   · 总时长用探针真实值补上（修 SMTC 0:00）；
        #   · 切歌后 2.5s 内只认换歌之后采到的样本（过滤上一首残留读数）；
        #   · 探针不可用/未装 uiautomation → 保持原值，由 _apply_position 的「无时间线」模式兜底。
        if _is_kugou_session(sess):
            try:
                kugou_probe.ensure_started()
                snap = kugou_probe.read_ex()
            except Exception:
                snap = None
            if snap is not None:
                kp_pos, kp_dur, kp_ts = snap
                now_wall = time.time()
                kp_age = now_wall - kp_ts
                chg = self._track_change_wall
                stale = (chg > 0.0 and kp_ts < chg - 0.05 and (now_wall - chg) < 2.5)
                if 0.0 <= kp_age <= 5.0 and not stale:
                    raw = float(kp_pos)
                    if playing:
                        live = raw + kp_age * 1000.0 * rate
                        age_ok = True
                    else:
                        live = raw
                        age_ok = False
                    if kp_dur > 0:
                        dur_ms = float(kp_dur)
                        if playing:
                            live = min(live, dur_ms)
                    else:
                        dur_ms = 0.0

        return live, raw, dur_ms, playing, rate, t, age_ok, round(raw, 1)

    def _set_anchor(self, st, pos, t):
        st.anchor_pos_ms = pos
        st.anchor_perf = t
        st.sync_diff_ms = 0.0

    def _anchor_init(self, st, playing, age_ok, live, raw, t):
        pos = live if (playing and age_ok) else raw
        st.anchored = True
        self._set_anchor(st, pos, t)
        return True

    def _reanchor_state(self, st, playing, was_playing, age_ok,
                        live, raw, t, pred, fresh):
        resumed = playing and not was_playing

        if not playing:
            pos = raw
        elif resumed:
            # 恢复地板（移植自 pc_status_reporter v7.42）：暂停期本地时钟冻结在 pred；
            # 恢复瞬间部分播放器 SMTC/探针可能瞬时给 0 或旧值，位置只允许前进/原地，不允许倒退
            pos = raw if raw >= pred else pred
        else:
            pos = live

        self._set_anchor(st, pos, t)

        why = "resume" if resumed else ("pause" if not playing else "rate")
        msg = (
            f"[sync] gen={st.gen} 重锚 {why} "
            f"delta={pos - pred:+.0f}ms fresh={fresh} age_ok={age_ok}"
        )
        return True, msg

    def _reanchor_drift(self, st, playing, age_ok, live, raw,
                        t, pred, fresh):
        pos = live if playing else raw
        diff = pos - pred
        # 播放时 live 已用 last_updated_time 外推到“此刻”的位置，每 100ms 轮询都可校准；
        # 暂停时 raw 就是冻结位置。age_ok=False 时 live 退化成可能很旧的 raw，不能拿来校准。
        trusted = age_ok if playing else True
        wake = False
        msg = ""

        if not trusted:
            st.sync_diff_ms = diff
        elif abs(diff) > SEEK_MS:
            self._set_anchor(st, pos, t)
            wake = True
            msg = (
                f"[sync] gen={st.gen} 重锚 seek "
                f"delta={diff:+.0f}ms fresh={fresh} trusted={trusted}"
            )
        elif abs(diff) > SOFT_MIN_MS:
            # 慢速平滑校准：Spotify 的 raw / last_updated_time 约 4~5s 才推一次（fresh 大部分轮询
            # 都是 False），旧逻辑只在 fresh 时挪 6ms，导致 100ms+ 的偏差永远降不下来。
            # 现在每轮都按残余误差比例最多挪 6ms，逐步收敛到 ±SOFT_MIN_MS 内，不会硬跳。
            step = max(-MAX_SLEW_MS, min(MAX_SLEW_MS, diff * 0.1))
            st.anchor_pos_ms = pred + step
            st.anchor_perf = t
            st.sync_diff_ms = diff - step
            wake = True
            msg = (
                f"[sync] gen={st.gen} 平滑校准 "
                f"delta={diff:+.0f}ms step={step:+.1f}ms fresh={fresh} age_ok={age_ok}"
            )
        else:
            st.sync_diff_ms = diff

        return wake, msg

    def _apply_no_timeline(self, st, t, playing, was_playing, live,
                           age_ok, fresh, force):
        """无时间线播放器（酷狗 SMTC 的 position / 总时长恒为 0，且探针不可用）的保底模式。

        这类播放器的 SMTC 只有 last_updated_time 在走：playing 时 live(=0+age) 等于
        「距上次播放/拖动/恢复过了多久」。原项目 pc_status_reporter 的做法是：
          · 暂停→恢复时取 max(SMTC, 冻结的本地位置) 作为恢复地板，绝不让恢复瞬间的 0 把进度拽回开头；
          · SMTC 位置恒 0/卡死时视为不可信，进度完全由本地 perf 时钟积分驱动。
        这里等价实现：暂停冻结在当前外推位置 pred；恢复从冻结位置继续并把 player 时钟
        相对本地外推的固定偏移锁存起来（live 与 pred 同速，差值恒定就不重锚）；
        只有差值突变 >1.2s（用户拖回开头 live 重新从 0 计时，或时间线恢复可信）才按 live 重锚。
        """
        pred = st.eff_ms(t) if st.anchored else 0.0
        if not st.anchored or force:
            pos = live if (playing and age_ok) else 0.0
            st.anchored = True
            self._set_anchor(st, pos, t)
            st.live_bias = None
            st.latch_hold = False
            return True, ""
        if playing != was_playing:
            if not playing:
                # 暂停：冻结在当前外推位置（不采信 raw=0）
                self._set_anchor(st, pred, t)
                st.live_bias = None
                st.latch_hold = False
                return True, (f"[sync] gen={st.gen} 重锚 pause(无时间线) "
                              f"保持pos={pred:.0f}ms fresh={fresh} age_ok={age_ok}")
            # 恢复：从冻结位置继续；player 时钟会从 0 重新计时 → 锁存偏移
            self._set_anchor(st, pred, t)
            if age_ok:
                st.live_bias = live - pred
                st.latch_hold = False
            else:
                st.live_bias = None
                st.latch_hold = True
            return True, (f"[sync] gen={st.gen} 重锚 resume(无时间线) "
                          f"保持pos={pred:.0f}ms age_ok={age_ok}")
        if not playing:
            # 暂停中：SMTC 位置恒 0/冻结，不采信；保持冻结位置
            st.sync_diff_ms = 0.0
            return False, ""
        if st.latch_hold:
            if not age_ok:
                st.sync_diff_ms = 0.0
                return False, ""
            # 恢复后第一个可信样本：只记偏移基线，不重锚（此时 live 可能还是从 0 起算）
            st.live_bias = live - pred
            st.latch_hold = False
            st.sync_diff_ms = 0.0
            return False, ""
        if not age_ok:
            st.sync_diff_ms = 0.0
            return False, ""
        diff = live - pred
        if st.live_bias is not None:
            if abs(diff - st.live_bias) <= 1200.0:
                st.sync_diff_ms = diff - st.live_bias
                return False, ""
            st.live_bias = None   # 差值变了：真 seek（如拖回开头）或时间线恢复，按 live 重锚
        if abs(diff) > SEEK_MS:
            self._set_anchor(st, live, t)
            return True, (f"[sync] gen={st.gen} 重锚 seek(无时间线) "
                          f"delta={diff:+.0f}ms fresh={fresh}")
        if abs(diff) > SOFT_MIN_MS:
            step = max(-MAX_SLEW_MS, min(MAX_SLEW_MS, diff * 0.1))
            st.anchor_pos_ms = pred + step
            st.anchor_perf = t
            st.sync_diff_ms = diff - step
            return True, (f"[sync] gen={st.gen} 平滑校准(无时间线) "
                          f"delta={diff:+.0f}ms step={step:+.1f}ms fresh={fresh} age_ok={age_ok}")
        st.sync_diff_ms = diff
        return False, ""

    def _apply_position(self, force=False):
        sess = self._session
        if sess is None:
            return
        try:
            sample = self._read_tl(sess)
        except Exception:
            return

        live, raw, dur_ms, playing, rate, t, age_ok, key = sample
        # 无时间线播放器（酷狗且探针不可用）：SMTC 位置/总时长恒为 0
        notl = (dur_ms <= 0.0 and raw <= 1.0)

        wake = False
        msg = ""

        with self.state.lock:
            st = self.state
            if not st.title:
                return

            fresh = self._last_key != key
            was_playing = st.playing

            if notl:
                wake, msg = self._apply_no_timeline(
                    st, t, playing, was_playing, live, age_ok, fresh, force)
            elif not st.anchored or force:
                st.live_bias = None
                st.latch_hold = False
                wake = self._anchor_init(st, playing, age_ok, live, raw, t)
            elif playing != was_playing or abs(rate - st.rate) > 0.02:
                st.live_bias = None
                st.latch_hold = False
                pred = st.eff_ms(t)
                wake, msg = self._reanchor_state(
                    st, playing, was_playing, age_ok,
                    live, raw, t, pred, fresh)
            else:
                st.live_bias = None
                st.latch_hold = False
                pred = st.eff_ms(t)
                wake, msg = self._reanchor_drift(
                    st, playing, age_ok, live, raw,
                    t, pred, fresh)

            st.playing = playing
            st.rate = rate if rate > 0 else 1.0
            if dur_ms > 0 and abs(dur_ms - st.duration_ms) >= 1.0:
                st.duration_ms = dur_ms
                wake = True

            self._last_key = key

        if wake:
            self.state.wake()
        if msg:
            log_sync(msg)
