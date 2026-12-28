# -*- coding: utf-8 -*-
"""共享状态：SMTC 线程写，渲染/歌词线程读。

进度不靠轮询值，而是“锚点 + 单调时钟外推”：
    eff_ms = anchor_pos_ms + (perf_counter - anchor_perf) * 1000 * rate
切歌时 state 先被替换（旧歌词同帧失效），首个新采样直接成为锚点。
"""
import threading
from supertimer import supertimer


class AppState:
    def __init__(self):
        self.lock = threading.RLock()
        self.wake_event = threading.Event()   # 任何可见状态变化都立即唤醒渲染线程（无帧率上限）
        self._change_listeners = []           # 状态变化回调（WebSocket 实时推送用，事件驱动不再轮询）
        self.stop = False
        self.control = None
        self.gen = 0                 # 曲目代号：每次切歌 +1，旧歌词结果按它丢弃
        self.key = ""
        self.title = ""
        self.artist = ""
        self.album = ""
        self.player = ""              # 当前播放器（由 SMTC source_app_user_model_id 映射）
        self.cover = b""
        self.cover_mime = ""
        self.cover_ver = 0
        self.playing = False
        self.rate = 1.0
        self.duration_ms = 0.0
        # 播放时钟锚点
        self.anchored = False
        self.anchor_pos_ms = 0.0
        self.anchor_perf = 0.0
        self.sync_diff_ms = 0.0       # 最近一次 SMTC 采样 − 本地推算（负=本地超前）
        # 无时间线播放器（酷狗 SMTC 位置/时长恒为 0）恢复后的偏移锁存：
        # live_bias = player 时钟(live) − 本地外推(pred) 的固定偏移；latch_hold = 等首个可信样本建基线
        self.live_bias = None
        self.latch_hold = False
        # 歌词
        self.lyric_gen = -1
        self.lyric_status = "none"   # none | loading | ready | miss
        self.lyric_doc = None
        self.lyric_meta = ""
        self.lyric_ready_perf = 0.0
        self.lyric_offset_ms = 0     # 当前生效偏移（正=歌词提前；含来源基础量+曲目微调，按曲目存在 config.json）
        self.lyric_offset_delta_ms = 0  # 实际偏移 − 来源基础量（界面只显示这段微调，未调时为 0）
        self.lyric_offset_site = ""  # 当前歌词来源站点（kg=酷狗 180ms；amll=TTML 50ms；其余 100ms）
        self.lyric_offset_version = ""  # 当前歌词版本标识（按歌词文件分别保存微调）
        # 埋点
        self.event_perf = 0.0        # 切歌事件到达时刻
        self.detect_perf = 0.0       # 新曲目信息确认时刻
        self.first_render_perf = 0.0

    def add_change_listener(self, fn):
        """注册状态变化回调（在 wake() 时同步调用，回调里只做 notify 等极轻操作）。"""
        if fn not in self._change_listeners:
            self._change_listeners.append(fn)

    def wake(self):
        """状态已变：立刻唤醒渲染线程重画当前帧，并通知实时通道推送。"""
        self.wake_event.set()
        if self._change_listeners:
            for fn in tuple(self._change_listeners):
                try:
                    fn()
                except Exception:
                    pass

    def eff_ms(self, now_perf=None):
        """当前播放位置（毫秒）。暂停时冻结在锚点位置。"""
        if not self.anchored or self.anchor_perf <= 0:
            return 0.0
        if not self.playing:
            return self.anchor_pos_ms
        if now_perf is None:
            now_perf = supertimer()
        dt = max(0.0, now_perf - self.anchor_perf)
        return self.anchor_pos_ms + dt * 1000.0 * (self.rate or 1.0)

    def snapshot(self):
        """给渲染线程的一帧只读快照。"""
        with self.lock:
            return {
                "gen": self.gen, "title": self.title, "artist": self.artist,
                "album": self.album, "player": self.player,
                "playing": self.playing,
                "duration_ms": self.duration_ms, "anchored": self.anchored,
                "anchor_pos_ms": self.anchor_pos_ms, "anchor_perf": self.anchor_perf,
                "sync_diff_ms": self.sync_diff_ms,
                "rate": self.rate, "lyric_gen": self.lyric_gen,
                "lyric_status": self.lyric_status, "lyric_doc": self.lyric_doc,
                "lyric_meta": self.lyric_meta,
                "lyric_offset_ms": self.lyric_offset_ms,
                "lyric_offset_delta_ms": self.lyric_offset_delta_ms,
                "lyric_offset_site": self.lyric_offset_site,
                "lyric_offset_version": self.lyric_offset_version,
                "event_perf": self.event_perf, "detect_perf": self.detect_perf,
                "lyric_ready_perf": self.lyric_ready_perf,
                "first_render_perf": self.first_render_perf,
            }

    def set_lyric_offset(self, offset_ms, base_ms):
        """写入实际偏移（含来源基础量），并记录相对基础量的微调用于界面显示。

        仅做赋值，调用方需已持有 state.lock。基础量只参与计时，不作为“偏移”展示。
        """
        val = max(-60000, min(60000, int(offset_ms)))
        self.lyric_offset_ms = val
        self.lyric_offset_delta_ms = val - int(base_ms)

    def clear_track(self):
        with self.lock:
            self.key = self.title = self.artist = self.album = ""
            self.cover = b""
            self.cover_mime = ""
            self.cover_ver += 1
            self.playing = False
            self.anchored = False
            self.anchor_perf = 0.0
            self.anchor_pos_ms = 0.0
            self.live_bias = None
            self.latch_hold = False
            self.duration_ms = 0.0
            self.lyric_status = "none"
            self.lyric_doc = None
            self.lyric_meta = ""
            self.lyric_offset_ms = 0
            self.lyric_offset_delta_ms = 0
            self.lyric_offset_site = ""
            self.lyric_offset_version = ""
