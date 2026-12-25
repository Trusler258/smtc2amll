import math
import threading
import time
import warnings

import numpy as np

from supertimer import supertimer

try:
    import soundcard as sc
    warnings.filterwarnings("ignore")
except Exception:
    sc = None

SR = 48000
BLOCK = 1024   # FFT 分析窗（保持 46.9Hz 频率分辨率、24 频段）
HOP = 480      # 480 样本(10ms，对齐 Windows 默认 10ms 音频周期)推进/出帧一次，与上一窗重叠，降低延迟
BANDS = 24
BARS = 40      # 唱片下方频谱线：40 根对数频段柱（只取柱顶连线，不画柱子）
BAR_FMIN = 20.0     # 20Hz
BAR_FCENTER = 1000.0 # 1kHz：对数轴中心（低频半轴 20Hz–1kHz、高频半轴 1kHz–20kHz 各 20 段）
BAR_FMAX = 20000.0  # 20kHz
BAR_BLOCK = 4096    # 频谱线独立用 4096 点窗（85ms，11.7Hz 分辨率），才能把 20Hz 低段分开；不影响闪动用的 1024 窗延迟
BAR_FLOOR_DB = 98.0 # dB 对数刻度下限：放到 -98dB 保证 20Hz–20kHz 高段也有层次
BAR_RANGE_DB = 74.0 # -98dB ~ -24dB 映射到 0~1，重低音有峰值余量不顶成平头
FMIN = 40.0
FMAX = 14000.0
SILENT = {
    "type": "spectrum", "seq": 0, "active": False,
    "bands": [0] * BANDS, "bars": [0] * BARS, "low": 0.0, "mid": 0.0, "high": 0.0,
    "rms": 0.0, "onset": 0.0, "pulse": 0.0, "impact": 0.0, "tension": 0.0,
    "brightness": 0.0, "centroid": 0.0, "rolloff": 0.0, "bpm": 0.0,
    "beat_phase": None,
    "bass_rel": 1.0, "bass_att": 1.0, "mid_att": 1.0, "treb_att": 1.0,
}

FPS = SR / float(HOP)            # 每 10ms 一帧，100 帧/秒
TEMPO_MIN = 55.0
TEMPO_MAX = 190.0
TEMPO_EVERY = max(1, int(round(0.5 * FPS)))   # 每 ~0.5s 重新评估一次速度
TEMPO_LOCK_RATIO = 0.045         # 连续两次候选相差 ≤4.5% 才锁定
TEMPO_SWITCH_RATIO = 0.10        # 锁定后差异 >10% 才视为可疑变速
PHASE_LEAD_BLOCKS = 0.75         # 抵消包络衰减/分块带来的拍点滞后（约 32ms）


def _estimate_tempo(env, fps=FPS):
    """从 onset 包络估计 BPM：补零自相关 + 谐波求和 + 120BPM 先验。

    只用最近 9 秒、有效滞后限制在窗口一半以内，避免边角噪声把速度拉到半速；
    返回 0 表示样本不足/无稳定节拍。
    """
    x = np.asarray(env, dtype=np.float64)
    if len(x) < int(4.0 * fps):
        return 0.0
    x = x[-int(9.0 * fps):]
    x = x - float(np.mean(x))
    if float(np.max(np.abs(x))) < 1e-9:
        return 0.0
    N = len(x)
    w = np.hanning(N)
    xw = x * w
    nfft = 1
    while nfft < 2 * N:
        nfft <<= 1
    ac = np.fft.irfft(np.abs(np.fft.rfft(xw, nfft)) ** 2, nfft)[:N]
    w2 = np.fft.irfft(np.abs(np.fft.rfft(w * w, nfft)) ** 2, nfft)[:N]
    ac = ac / np.maximum(w2, 1e-6)
    if ac[0] <= 1e-12:
        return 0.0
    ac = ac / ac[0]
    lim = int(N * 0.5)

    def at(lag):
        if lag <= 1.0 or lag >= lim - 1:
            return 0.0
        i = int(lag)
        f = lag - i
        return float(ac[i] * (1.0 - f) + ac[i + 1] * f)

    cands = np.arange(TEMPO_MIN, TEMPO_MAX + 0.001, 0.25)
    scores = np.empty(len(cands), dtype=np.float64)
    for j, bpm in enumerate(cands):
        lag = fps * 60.0 / bpm
        s = at(lag) + 0.5 * at(2 * lag) + 0.28 * at(3 * lag) + 0.15 * at(4 * lag)
        scores[j] = s * math.exp(-0.5 * (math.log2(bpm / 120.0) / 0.9) ** 2)
    idx = int(np.argmax(scores))
    if scores[idx] < 0.2:
        return 0.0
    bpm = float(cands[idx])
    if 0 < idx < len(scores) - 1:
        y0, y1, y2 = scores[idx - 1], scores[idx], scores[idx + 1]
        den = y0 - 2.0 * y1 + y2
        if abs(den) > 1e-12:
            d = 0.5 * (y0 - y2) / den
            if abs(d) <= 1.0:
                bpm = float(cands[idx] + d * 0.25)
    return round(bpm, 1)


def _fold_phase(hist, period_f, block_count, fps=FPS):
    """把最近 8 秒的 onset 包络按拍长折叠，找出拍点在一个周期内的相位位置（帧）。"""
    if period_f <= 2.0 or len(hist) < max(20, int(period_f * 1.6)):
        return None
    arr = np.asarray(hist[-int(8.0 * fps):], dtype=np.float64)
    env = np.maximum(arr, 0.0)
    if float(np.max(env)) <= 1e-9:
        return None
    start = block_count - len(env)
    bins = 64
    phases = ((start + np.arange(len(env))) % period_f) / period_f
    b = np.floor(phases * bins).astype(np.int64) % bins
    sums = np.bincount(b, weights=env, minlength=bins)
    sm = sums + 0.5 * np.roll(sums, 1) + 0.5 * np.roll(sums, -1)
    k = int(np.argmax(sm))
    return (k + 0.5) / bins * period_f


def _silent_frame(seq=0, active=False):
    frame = dict(SILENT)
    frame["bands"] = [0] * BANDS
    frame["bars"] = [0] * BARS
    frame["seq"] = seq
    frame["active"] = active
    return frame


def _db_norm(amp, floor_db=58.0, range_db=46.0):
    if amp <= 1e-6:
        return 0.0
    db = 20.0 * math.log10(amp)
    return max(0.0, min(1.0, (db + floor_db) / range_db))


class SpectrumHub:
    def __init__(self, state):
        self.state = state
        self.lock = threading.Lock()
        self.seq = 0
        self.frame = _silent_frame(0)
        self.thread = None
        self._prev = np.zeros(BANDS, dtype=np.float64)
        self._pulse = 0.0
        self._impact = 0.0
        self._prev_low = 0.0
        self._bpm = 0.0
        self._beats = []
        self._last_beat = 0.0
        self._last_t = 0.0
        self._gen = -1              # 当前曲目 gen：切歌时清空节拍/能量状态
        self._env_hist = []         # onset 强度包络历史（每块一个样本）
        self._tempo_cands = []      # 最近的 BPM 候选
        self._bpm_est = 0.0
        self._bpm_lock = 0.0        # 锁定后的曲目速度（全程稳定，不随段落乱跳）
        self._beat_period = 0.0     # 每拍多少块
        self._beat_anchor = 0.0     # 拍点相位锚点（块序号）
        self._phase_ready = False
        self._tempo_since = 0
        self._tempo_mismatch = 0
        self._block_count = 0
        edges = np.geomspace(FMIN, FMAX, BANDS + 1)
        self._freqs = np.fft.rfftfreq(BLOCK, 1.0 / SR)
        masks = []
        for i in range(BANDS):
            mask = (self._freqs >= edges[i]) & (self._freqs < edges[i + 1])
            if not mask.any():
                center = (edges[i] * edges[i + 1]) ** 0.5
                mask = np.zeros(len(self._freqs), dtype=bool)
                mask[int(np.argmin(np.abs(self._freqs - center)))] = True
            masks.append(mask)
        self._masks = masks
        self._low_mask = (self._freqs >= 40.0) & (self._freqs < 160.0)
        self._mid_mask = (self._freqs >= 500.0) & (self._freqs < 2500.0)
        self._high_mask = (self._freqs >= 2500.0) & (self._freqs < 12000.0)
        self._window = np.hanning(BLOCK)
        # 频谱线频段：20Hz–20kHz 对数轴、1kHz 为对数中心（x 正中间）：
        # 低频半轴 20Hz–1kHz 与高频半轴 1kHz–20kHz 各对数等分 BARS/2 段，两边各自等比
        low_n = BARS // 2
        high_n = BARS - low_n
        low_edges = np.geomspace(BAR_FMIN, BAR_FCENTER, low_n + 1)
        high_edges = np.geomspace(BAR_FCENTER, BAR_FMAX, high_n + 1)
        self._bar_edges = np.concatenate([low_edges, high_edges[1:]])
        self._bar_freqs = np.fft.rfftfreq(BAR_BLOCK, 1.0 / SR)
        self._bar_window = np.hanning(BAR_BLOCK)
        bar_masks = []
        for i in range(BARS):
            mask = (self._bar_freqs >= self._bar_edges[i]) & (self._bar_freqs < self._bar_edges[i + 1])
            if not mask.any():
                # 极低频段（<30Hz）窄于 11.7Hz bin 时取最近 bin，避免该段恒为 0
                center = math.sqrt(self._bar_edges[i] * self._bar_edges[i + 1])
                mask = np.zeros(len(self._bar_freqs), dtype=bool)
                idx = int(np.argmin(np.abs(self._bar_freqs - center)))
                if 0 < idx < len(self._bar_freqs):
                    mask[idx] = True
            bar_masks.append(mask)
        self._bar_masks = bar_masks
        # MilkDrop / projectM 同款频段（20–320 / 320–2800 / 2800–11025Hz），
        # 线性幅度求和后与 4s 长平均做比值，得到与音量无关、常态≈1.0 的相对能量
        self._lvl_masks = (
            (self._freqs >= 20.0) & (self._freqs < 320.0),
            (self._freqs >= 320.0) & (self._freqs < 2800.0),
            (self._freqs >= 2800.0) & (self._freqs < 11025.0),
        )
        self._lvl_imm = np.zeros(3, dtype=np.float64)
        self._lvl_avg = np.zeros(3, dtype=np.float64)
        self._lvl_long = np.zeros(3, dtype=np.float64)
        self._lvl_init = False
        self._lvl_elapsed = 0.0

    def _reset_levels(self):
        self._lvl_init = False
        self._lvl_elapsed = 0.0
        self._lvl_imm.fill(0.0)
        self._lvl_avg.fill(0.0)
        self._lvl_long.fill(0.0)

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.thread = threading.Thread(target=self._run, name="spectrum", daemon=True)
        self.thread.start()

    def latest(self):
        with self.lock:
            copy = dict(self.frame)
            copy["bands"] = list(self.frame["bands"])
            copy["bars"] = list(self.frame.get("bars") or [])
            return copy

    def _publish(self, frame):
        with self.lock:
            self.seq += 1
            frame["seq"] = self.seq
            self.frame = frame
        # 通知实时推送通道有新音频帧（无客户端时回调里直接返回，几乎零开销）
        with _hub_lock:
            listeners = tuple(_spec_listeners)
        for fn in listeners:
            try:
                fn()
            except Exception:
                pass

    def _reset_beat_state(self, full=True):
        self._env_hist.clear()
        self._tempo_since = 0
        self._tempo_mismatch = 0
        self._phase_ready = False
        self._block_count = 0
        if full:
            self._tempo_cands.clear()
            self._bpm_est = 0.0
            self._bpm_lock = 0.0
            self._beat_period = 0.0
            self._beat_anchor = 0.0

    def _push_onset(self, val):
        self._env_hist.append(float(max(0.0, val)))
        max_len = int(16.0 * FPS)
        if len(self._env_hist) > max_len:
            del self._env_hist[:len(self._env_hist) - max_len]
        self._block_count += 1
        self._tempo_since += 1
        if self._tempo_since >= TEMPO_EVERY:
            self._tempo_since = 0
            self._tempo_update()

    def _sync_phase(self, snap=False):
        period = self._beat_period
        if period <= 0:
            return
        ph = _fold_phase(self._env_hist, period, self._block_count)
        if ph is None:
            return
        want_res = (ph - PHASE_LEAD_BLOCKS) % period
        new_anchor = self._block_count - ((self._block_count - want_res) % period)
        if snap or not self._phase_ready:
            self._beat_anchor = new_anchor
            self._phase_ready = True
            return
        delta = ((new_anchor - self._beat_anchor + period * 0.5) % period) - period * 0.5
        lim = 0.05 * period
        delta = max(-lim, min(lim, delta))
        self._beat_anchor += delta * 0.5

    def _tempo_update(self):
        if len(self._env_hist) < int(4.0 * FPS):
            return
        c = _estimate_tempo(self._env_hist)
        if c <= 0:
            return
        self._tempo_cands.append(c)
        if len(self._tempo_cands) > 6:
            self._tempo_cands.pop(0)
        if not self._bpm_lock:
            last3 = self._tempo_cands[-3:]
            self._bpm_est = float(np.median(last3))
            # 连续 3 次候选一致（极差 ≤4%）才锁定，避免前面抖动把速度锁偏
            if len(last3) >= 3 and max(last3) - min(last3) <= 0.04 * max(last3):
                lock = float(np.median(last3))
                self._bpm_lock = lock
                self._bpm_est = lock
                self._beat_period = FPS * 60.0 / lock
                self._sync_phase(snap=True)
            return
        if abs(c - self._bpm_lock) / self._bpm_lock > TEMPO_SWITCH_RATIO:
            self._tempo_mismatch += 1
            if self._tempo_mismatch >= 8:
                recent = self._tempo_cands[-4:]
                if (len(recent) >= 3 and max(recent) - min(recent) < 0.06 * self._bpm_lock):
                    med = float(np.median(recent))
                    if abs(med - self._bpm_lock) / self._bpm_lock > 0.08:
                        self._bpm_lock = med
                        self._bpm_est = med
                        self._beat_period = FPS * 60.0 / med
                        self._sync_phase(snap=True)
                    self._tempo_mismatch = 0
        else:
            self._tempo_mismatch = 0
        self._sync_phase(snap=False)

    def _phase_now(self):
        if not self._phase_ready or self._beat_period <= 0:
            return None
        return round(float(((self._block_count - self._beat_anchor) / self._beat_period) % 1.0), 3)

    def _run(self):
        if sc is None:
            self._publish(_silent_frame(0))
            return
        mic = None
        speaker_name = None
        while True:
            try:
                speaker = sc.default_speaker()
                if speaker is None:
                    time.sleep(1.0)
                    continue
                if mic is None or speaker.name != speaker_name:
                    mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
                    speaker_name = speaker.name
                    self._prev.fill(0.0)
                    self._beats.clear()
                    self._pulse = 0.0
                    self._impact = 0.0
                    self._prev_low = 0.0
                channels = 2
                try:
                    channels = max(1, int(getattr(mic, "channels", 2)))
                except Exception:
                    channels = 2
                with mic.recorder(samplerate=SR, channels=channels, blocksize=HOP) as rec:
                    win_buf = None
                    bar_buf = np.zeros(BAR_BLOCK, dtype=np.float64)
                    while True:
                        data = rec.record(numframes=HOP)
                        now = supertimer()
                        dt = max(0.003, min(0.25, now - self._last_t))
                        self._last_t = now
                        with self.state.lock:
                            active = bool(self.state.playing and self.state.title)
                            rate = float(self.state.rate or 1.0)
                            gen = int(self.state.gen)
                        if gen != self._gen:
                            # 切歌：旧歌的 BPM/拍点/低音包络不能带到新歌
                            self._gen = gen
                            self._prev.fill(0.0)
                            self._pulse = 0.0
                            self._impact = 0.0
                            self._prev_low = 0.0
                            self._bpm = 0.0
                            self._reset_beat_state(full=True)
                            self._reset_levels()
                            # 切歌清掉滚动 FFT 缓冲，避免上一首的音频尾巴混进新歌频谱/闪动
                            if win_buf is not None:
                                win_buf.fill(0.0)
                            bar_buf.fill(0.0)
                            self._last_t = now
                        if not active or data is None or len(data) == 0:
                            self._pulse *= math.exp(-dt * 7.0)
                            self._impact *= math.exp(-dt * 8.0)
                            self._prev_low = 0.0
                            self._prev.fill(0.0)
                            self._reset_levels()
                            win_buf = None
                            bar_buf.fill(0.0)
                            if self._env_hist:
                                self._reset_beat_state(full=False)
                            self._publish(_silent_frame(0, False))
                            continue
                        arr = np.asarray(data)
                        if arr.ndim == 1:
                            arr = arr.reshape(-1, 1)
                        if win_buf is None or win_buf.shape[1] != arr.shape[1]:
                            win_buf = np.zeros((BLOCK, arr.shape[1]), dtype=np.float32)
                        n = min(len(arr), BLOCK)
                        if n > 0:
                            if n >= BLOCK:
                                win_buf[:] = arr[-BLOCK:]
                            else:
                                win_buf[:-n] = win_buf[n:]
                                win_buf[-n:] = arr[-n:]
                            # 频谱线专用 4096 点滚动窗（单声道，只用于 bars，不影响主 FFT 延迟）
                            mono_chunk = arr.mean(axis=1) if arr.ndim > 1 else arr
                            m = min(len(mono_chunk), BAR_BLOCK)
                            if m > 0:
                                bar_buf[:-m] = bar_buf[m:]
                                bar_buf[-m:] = mono_chunk[-m:]
                        frame, self._prev, self._pulse, self._bpm, self._beats, self._last_beat = self._analyse(
                            win_buf, dt, rate, self._prev, self._pulse, self._bpm,
                            self._beats, self._last_beat, bar_data=bar_buf)
                        self._publish(frame)
            except Exception:
                mic = None
                speaker_name = None
                time.sleep(0.8)

    def _band_value(self, power, mask, floor_db=58.0, range_db=46.0):
        if not mask.any():
            return 0.0
        amp = math.sqrt(float(np.mean(power[mask])))
        return _db_norm(amp, floor_db, range_db)

    def _analyse(self, data, dt, rate, prev, pulse, bpm, beats, last_beat, bar_data=None):
        arr = np.asarray(data, dtype=np.float64)
        mono = arr.mean(axis=1) if arr.ndim > 1 else arr
        n = min(BLOCK, len(mono))
        if n < 64:
            frame = _silent_frame(0, True)
            return frame, np.zeros(BANDS), 0.0, 0.0, [], 0.0
        if n < BLOCK:
            mono = np.pad(mono, (0, BLOCK - n))
        else:
            mono = mono[:BLOCK]
        mono = mono - float(np.mean(mono))
        win = self._window
        rms = float(np.sqrt(np.mean(mono * mono)))
        spec = np.fft.rfft(mono * win)
        amp = np.abs(spec) / (BLOCK * 0.5)
        power = amp * amp

        raw_bands = np.array([self._band_value(power, m) for m in self._masks], dtype=np.float64)
        # 频谱线：独立 4096 点窗做 20Hz–20kHz 对数轴（1kHz 居中，40 段等比频段）；
        # 每段内取 RMS 幅度再转 dB，纵轴是 dB 对数刻度
        if bar_data is not None and len(bar_data) >= BAR_BLOCK:
            b = np.asarray(bar_data[:BAR_BLOCK], dtype=np.float64)
        else:
            # 独立调用/测试兜底：用当前 1024 窗平铺填满 4096 窗
            b = np.tile(mono, int(math.ceil(BAR_BLOCK / max(1, len(mono)))))[:BAR_BLOCK]
        b = b - float(np.mean(b))
        bspec = np.fft.rfft(b * self._bar_window)
        bamp = np.abs(bspec) / (BAR_BLOCK * 0.5)
        # 段内 RMS 幅度再转 dB：长窗频段很宽（高频段上百个 bin），不能对空 bin 做对数平均，
        # 否则纯音/稀疏高频会被 1e-9 地板拉成 0；RMS 保留主瓣能量，再由 dB 刻度映射
        bar_vals = []
        for mask in self._bar_masks:
            if not mask.any():
                bar_vals.append(0.0)
                continue
            seg = bamp[mask]
            rms_amp = math.sqrt(float(np.mean(seg * seg)))
            db = 20.0 * math.log10(rms_amp) if rms_amp > 1e-9 else -180.0
            bar_vals.append(max(0.0, min(1.0, (db + BAR_FLOOR_DB) / BAR_RANGE_DB)))
        bars = bar_vals
        # MilkDrop / projectM 式相对能量：线性幅度按频段求和（低音 20–320Hz 覆盖底鼓与贝斯）
        lvl_imm = np.array([float(np.sum(amp[m])) for m in self._lvl_masks], dtype=np.float64)
        if not self._lvl_init:
            self._lvl_imm[:] = lvl_imm
            self._lvl_avg[:] = lvl_imm
            self._lvl_long[:] = lvl_imm
            self._lvl_init = True
        # 与帧率无关的指数平滑（基准 30fps：上升 0.08/帧、回落 0.5/帧；长平均 0.992/帧 ≈ 4.2s）
        # 曲目刚开始 1.6s 内长平均用 0.9/帧快速预热，避免开头几拍响应被初始值压住
        self._lvl_elapsed += dt
        k_up = 0.08 ** (30.0 * dt)
        k_dn = 0.5 ** (30.0 * dt)
        k_long = (0.9 if self._lvl_elapsed < 1.6 else 0.992) ** (30.0 * dt)
        for _i in range(3):
            if lvl_imm[_i] > self._lvl_avg[_i]:
                self._lvl_avg[_i] = self._lvl_avg[_i] * k_up + lvl_imm[_i] * (1.0 - k_up)
            else:
                self._lvl_avg[_i] = self._lvl_avg[_i] * k_dn + lvl_imm[_i] * (1.0 - k_dn)
            self._lvl_long[_i] = self._lvl_long[_i] * k_long + lvl_imm[_i] * (1.0 - k_long)
            self._lvl_imm[_i] = lvl_imm[_i]

        def _rel(a, b):
            return 1.0 if b < 1e-7 else max(0.0, min(5.0, a / b))

        bass_rel = _rel(self._lvl_imm[0], self._lvl_long[0])
        bass_att = _rel(self._lvl_avg[0], self._lvl_long[0])
        mid_att = _rel(self._lvl_avg[1], self._lvl_long[1])
        treb_att = _rel(self._lvl_avg[2], self._lvl_long[2])
        # 时基平滑：与旧版 42.7ms 帧 ×0.78 等效的时间常数 ~0.172s，减少重叠帧率变化影响
        smooth = np.maximum(raw_bands, prev * math.exp(-dt / 0.172))
        flux = float(np.mean(np.maximum(0.0, raw_bands - prev)))
        onset = max(0.0, min(1.0, flux * 3.8))
        pulse = max(onset, pulse * math.exp(-dt / 0.17))
        if onset > 0.12 and dt > 0.0:
            now_t = supertimer()
            if last_beat <= 0.0 or now_t - last_beat > 0.24:
                if last_beat > 0.0:
                    gap = now_t - last_beat
                    if 0.28 <= gap <= 1.1:
                        beats.append(gap)
                        if len(beats) > 12:
                            beats.pop(0)
                last_beat = now_t
        low = self._band_value(power, self._low_mask)
        mid = self._band_value(power, self._mid_mask)
        high = self._band_value(power, self._high_mask)
        impact_raw = max(0.0, low - self._prev_low)
        self._prev_low = low
        self._impact = max(min(1.0, impact_raw * 3.2), self._impact * math.exp(-dt / 0.11))
        impact = self._impact
        # 拍点强度包络：频带通量 + 低频能量突变（底鼓/贝斯）
        env_val = onset + min(1.0, impact_raw * 3.0)
        self._push_onset(env_val)
        bpm_val = self._bpm_lock or self._bpm_est
        bpm = bpm_val
        beat_phase = self._phase_now()
        rms_n = max(0.0, min(1.0, _db_norm(rms, 50.0, 34.0)))
        total_amp = float(np.sum(amp)) if amp.size else 0.0
        if total_amp > 1e-8:
            centroid = float(np.sum(self._freqs * amp) / total_amp)
            cumulative = np.cumsum(amp)
            roll_idx = int(np.searchsorted(cumulative, cumulative[-1] * 0.85))
            rolloff = float(self._freqs[min(roll_idx, len(self._freqs) - 1)])
        else:
            centroid = 0.0
            rolloff = 0.0
        brightness = 0.0
        if centroid > 1.0:
            brightness = max(0.0, min(1.0, math.log(centroid / 180.0) / math.log(8000.0 / 180.0)))
        tension = max(0.0, min(1.0, low * 0.52 + mid * 0.18 + rms_n * 0.14 + brightness * 0.1 + impact * 0.3))
        bpm_out = bpm * max(0.2, min(3.0, rate))
        frame = {
            "type": "spectrum",
            "seq": 0,
            "active": True,
            "bands": [int(round(max(0.0, min(1.0, v)) * 255.0)) for v in smooth],
            "bars": [int(round(max(0.0, min(1.0, v)) * 255.0)) for v in bars],
            "low": round(low, 3),
            "mid": round(mid, 3),
            "high": round(high, 3),
            "rms": round(rms_n, 3),
            "onset": round(onset, 3),
            "pulse": round(pulse, 3),
            "impact": round(impact, 3),
            "tension": round(tension, 3),
            "brightness": round(brightness, 3),
            "centroid": round(centroid, 1),
            "rolloff": round(rolloff, 1),
            "bpm": round(bpm_out, 1),
            "beat_phase": beat_phase,
            "bass_rel": round(bass_rel, 3),
            "bass_att": round(bass_att, 3),
            "mid_att": round(mid_att, 3),
            "treb_att": round(treb_att, 3),
        }
        return frame, raw_bands, pulse, bpm, beats, last_beat


_hub = None
_hub_lock = threading.Lock()
_spec_listeners = []


def add_listener(fn):
    """注册新音频帧发布回调（WebSocket 音频帧推送用，事件驱动而不是轮询 latest）。"""
    with _hub_lock:
        if fn not in _spec_listeners:
            _spec_listeners.append(fn)


def start(state):
    global _hub
    with _hub_lock:
        if _hub is None:
            _hub = SpectrumHub(state)
        _hub.start()
    return _hub


def latest():
    hub = _hub
    if hub is None:
        return _silent_frame(0)
    return hub.latest()


def current_seq():
    """只读当前帧序号（不复制 bands/bars），供 SSE 循环判断是否有新帧。"""
    hub = _hub
    if hub is None:
        return 0
    with hub.lock:
        return hub.seq
