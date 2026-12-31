import base64
import copy
import hashlib
import json
import mimetypes
import os
import socket
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config as cfg
import lyrics
import spectrum
import weblyrics
from supertimer import supertimer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(BASE_DIR, "webui", "dist")
DEFAULT_PORT = 17890
ACCESS_LOG = os.path.join(BASE_DIR, "webui_access.log")


def _trace(line):
    """轻量访问日志（排查平板/局域网加载问题用）：webui_access.log，超过 256KB 截半。"""
    try:
        if os.path.exists(ACCESS_LOG) and os.path.getsize(ACCESS_LOG) > 256 * 1024:
            with open(ACCESS_LOG, "rb") as f:
                tail = f.read()[-96 * 1024:]
            with open(ACCESS_LOG, "wb") as f:
                f.write(tail)
        with open(ACCESS_LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("[%m-%d %H:%M:%S] ") + line + "\n")
    except Exception:
        pass


def _apply_doc_site_offset(st, doc, artist, title, allow_legacy=False):
    """歌词文档切换后：按「曲目 + 歌词版本」读取该文件自己的偏移（无记录则回来源基础量）。

    手动选词/导入默认 allow_legacy=False：不继承旧版按曲目保存的偏移，避免把上一份
    歌词文件的延迟套到新文件上；自动竞速（恢复自动匹配）才允许沿用旧曲目调校。
    """
    site = cfg.doc_site(doc)
    ver = lyrics.version_key(doc)
    val = cfg.get_offset(artist, title, site=site, version=ver, allow_legacy=allow_legacy)
    st.set_lyric_offset(val, cfg.base_offset_for_site(site))
    st.lyric_offset_site = site
    st.lyric_offset_version = ver


def _build_full(state):
    with state.lock:
        snap = state.snapshot()
        pos = state.eff_ms()
        has_cover = bool(state.cover)
        cover_ver = state.cover_ver

    doc = snap.get("lyric_doc")
    ready = (snap.get("lyric_gen") == snap.get("gen")
             and snap.get("lyric_status") == "ready" and bool(doc))
    lines = []
    if ready:
        actors = [snap.get("artist") or ""]
        actors.extend((doc or {}).get("artists") or [])
        lines = weblyrics.build_amll_lines(doc, " / ".join(a for a in actors if a))
    has_duet = any(ln.get("isDuet") for ln in lines)
    has_bg = any(ln.get("isBG") for ln in lines)

    source = (doc or {}).get("source", "") if ready else ""
    kind = (doc or {}).get("kind", "") if ready else ""
    chosen = bool((doc or {}).get("chosen")) if ready else False
    choice_site = (doc or {}).get("choice_site", "") if ready else ""
    choice_id = str((doc or {}).get("choice_id", "") or "") if ready else ""
    active_key = ""
    if ready and doc:
        if chosen and choice_site and choice_id:
            active_key = f"{choice_site}:{choice_id}"
        elif source.startswith("QQ") and doc.get("qq_id"):
            active_key = f"qq:{doc.get('qq_id')}"
        elif source.startswith("网易云") and doc.get("source_id"):
            active_key = f"ne:{doc.get('source_id')}"
        elif source.startswith("酷狗") and doc.get("source_id"):
            active_key = f"kg:{doc.get('source_id')}"
        elif source.startswith("酷我") and doc.get("source_id"):
            active_key = f"kw:{doc.get('source_id')}"
        elif source.startswith("咪咕") and doc.get("source_id"):
            active_key = f"mg:{doc.get('source_id')}"
        elif source.startswith("LRCLIB") and doc.get("source_id"):
            active_key = f"lr:{doc.get('source_id')}"
    trans_n = sum(1 for ln in lines if ln["translatedLyric"])
    first_start = lines[0]["startTime"] if lines else -1
    lyric_rev = "|".join(str(x) for x in (
        snap.get("lyric_gen"), snap.get("lyric_status"), source, kind,
        (doc or {}).get("qq_id", ""), (doc or {}).get("source_id", ""),
        chosen, choice_site, choice_id,
        len(lines), trans_n, first_start, has_duet, has_bg))

    return {
        "type": "full",
        "title": snap.get("title") or "",
        "artist": snap.get("artist") or "",
        "album": snap.get("album") or "",
        "player": snap.get("player") or "",
        "gen": snap.get("gen") or 0,
        "playing": bool(snap.get("playing")),
        "rate": float(snap.get("rate") or 1.0),
        "duration_ms": float(snap.get("duration_ms") or 0.0),
        "position_ms": float(pos),
        "offset_ms": int(snap.get("lyric_offset_ms") or 0),
        "offset_delta_ms": int(snap.get("lyric_offset_delta_ms") or 0),
        "lyric_gen": snap.get("lyric_gen"),
        "lyric_status": snap.get("lyric_status") or "none",
        "lyric_source": source,
        "lyric_kind": kind,
        "lyric_meta": snap.get("lyric_meta") or "" if ready else "",
        "lyric_chosen": chosen,
        "lyric_choice": f"{choice_site}:{choice_id}" if chosen and choice_site else "",
        "lyric_active": active_key,
        "lyric_rev": lyric_rev,
        "lines": lines,
        "cover_ver": cover_ver,
        "has_cover": has_cover,
    }


def _build_sync(state):
    with state.lock:
        snap = state.snapshot()
        pos = state.eff_ms()
    return {
        "type": "sync",
        "gen": snap.get("gen") or 0,
        "playing": bool(snap.get("playing")),
        "rate": float(snap.get("rate") or 1.0),
        "duration_ms": float(snap.get("duration_ms") or 0.0),
        "position_ms": float(pos),
        "offset_ms": int(snap.get("lyric_offset_ms") or 0),
        "offset_delta_ms": int(snap.get("lyric_offset_delta_ms") or 0),
        "lyric_gen": snap.get("lyric_gen"),
        "lyric_status": snap.get("lyric_status") or "none",
    }


def _full_key(full):
    return (
        full["gen"], full["lyric_rev"], full["playing"], round(full["rate"], 3),
        full["offset_ms"], full["offset_delta_ms"], full["cover_ver"], full["has_cover"],
        full["title"], full["artist"], full["album"], full["player"],
        full["lyric_gen"], full["lyric_status"],
    )


def _state_sig(state):
    """轻量状态签名：只要这些字段 / 歌词文档对象没变，就不必重建整份 AMLL 歌词行。

    之前 _sse 循环每 40ms 调一次 _build_full（含 build_amll_lines 全量重建），
    即使什么都没变也在持续消耗 CPU / 制造垃圾；现在仅在签名变化时构建。
    """
    with state.lock:
        s = state.snapshot()
        doc = s.get("lyric_doc")
        return (
            s.get("gen"), s.get("lyric_gen"), s.get("lyric_status"), s.get("lyric_meta"),
            bool(s.get("playing")), round(float(s.get("rate") or 1.0), 3),
            float(s.get("duration_ms") or 0.0),
            int(s.get("lyric_offset_ms") or 0), int(s.get("lyric_offset_delta_ms") or 0),
            s.get("cover_ver"), bool(state.cover),
            s.get("title") or "", s.get("artist") or "", s.get("album") or "", s.get("player") or "",
            id(doc) if doc is not None else 0,
        )


# ===== WebSocket 实时通道（单连接复用 full / sync / spectrum，事件驱动，不轮询） =====
_WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def _ws_encode(payload, opcode=0x1):
    """服务端→客户端帧：FIN=1、不掩码（RFC 6455）。"""
    n = len(payload)
    head = bytearray([0x80 | (opcode & 0x0F)])
    if n < 126:
        head.append(n)
    elif n < 65536:
        head.append(126)
        head += n.to_bytes(2, "big")
    else:
        head.append(127)
        head += n.to_bytes(8, "big")
    return bytes(head) + payload


class _WsClient:
    """单个 WebSocket 连接：写帧带锁（推送线程与心跳/控制帧互不交错）。"""

    def __init__(self, wfile, sock=None):
        self.wfile = wfile
        self.sock = sock
        self.lock = threading.Lock()
        self.alive = True
        self.want_spectrum = True
        self.needs_full = True

    def _write(self, opcode, payload):
        data = _ws_encode(payload, opcode)
        with self.lock:
            if not self.alive:
                return False
            # 写超时保护：平板休眠/断网/信号差时单条 WS 的发送缓冲可能写满，
            # 原来没有超时会让推送线程卡死在这一个客户端上，连带所有客户端都收不到状态。
            # 3 秒写不出去直接判死，让前端重连，推送线程继续服务其他人。
            if self.sock is not None:
                try:
                    self.sock.settimeout(3.0)
                except Exception:
                    pass
            try:
                self.wfile.write(data)
                self.wfile.flush()
                return True
            except Exception:
                self.alive = False
                return False
            finally:
                if self.sock is not None:
                    try:
                        self.sock.settimeout(45.0)
                    except Exception:
                        pass

    def send_text(self, text):
        return self._write(0x1, text.encode("utf-8"))

    def send_control(self, opcode, payload=b""):
        return self._write(opcode, payload)


class _WsHub:
    """状态 / 频谱变化时主动推送；没有任何连接时完全不工作（零轮询开销）。"""

    def __init__(self, state):
        self.state = state
        self.cv = threading.Condition()
        self.clients = []
        self.last_sig = None
        self.last_sync = 0.0
        self.spec_seq = -1
        self.spec_last_sent = 0.0
        self.spec_last_rel = 1.0
        self.spec_last_any = 0.0

    def start(self):
        self.state.add_change_listener(self.notify)
        try:
            spectrum.add_listener(self.notify)
        except Exception:
            pass
        threading.Thread(target=self._run, name="ws-hub", daemon=True).start()

    def notify(self):
        # 没有客户端时直接返回：频谱 100Hz / 状态变化都不会唤醒推送循环
        if not self.clients:
            return
        with self.cv:
            self.cv.notify_all()

    def add(self, client):
        with self.cv:
            self.clients.append(client)
            self.cv.notify_all()

    def remove(self, client):
        with self.cv:
            if client in self.clients:
                self.clients.remove(client)

    def _run(self):
        while True:
            with self.cv:
                # 有连接且正在播放时 0.1s 兜底一次（做 0.3s sync 节拍）；其余靠事件通知唤醒
                timeout = 0.1 if (self.clients and self.state.playing) else 1.0
                self.cv.wait(timeout)
            try:
                self._tick()
            except Exception:
                pass

    def _tick(self):
        with self.cv:
            clients = list(self.clients)
        if not clients:
            return
        now = time.monotonic()
        # 1) 状态：签名变化 / 新连接 → full；播放中每 0.3s → sync
        sig = _state_sig(self.state)
        need_full = any(c.needs_full for c in clients)
        if need_full or sig != self.last_sig:
            self.last_sig = sig
            full = _build_full(self.state)
            text = json.dumps(full, ensure_ascii=False, separators=(",", ":"))
            self.last_sync = now
            for c in clients:
                c.needs_full = False
                try:
                    ok = c.send_text(text)
                except Exception:
                    ok = False
                if not ok:
                    self.remove(c)
        elif self.state.playing and now - self.last_sync >= 0.3:
            sync = _build_sync(self.state)
            text = json.dumps(sync, ensure_ascii=False, separators=(",", ":"))
            self.last_sync = now
            for c in clients:
                try:
                    ok = c.send_text(text)
                except Exception:
                    ok = False
                if not ok:
                    self.remove(c)
        # 2) 频谱：只推给需要频谱的连接；普通帧约 45fps，起音瞬时放行
        want_spec = [c for c in clients if c.want_spectrum and c.alive]
        if not want_spec:
            return
        if spectrum.current_seq() == self.spec_seq:
            return
        frame = spectrum.latest()
        if frame["seq"] == self.spec_seq:
            return
        active_now = bool(frame.get("active"))
        if active_now:
            rel = float(frame.get("bass_rel") or 0.0)
            onset = (rel - self.spec_last_rel >= 0.16) and (now - self.spec_last_sent >= 0.010)
            if not onset and (now - self.spec_last_sent < 0.021):
                return
        elif now - self.spec_last_any < 0.5:
            return
        self.spec_seq = frame["seq"]
        self.spec_last_any = now
        self.spec_last_sent = now
        if active_now:
            self.spec_last_rel = rel
        text = json.dumps(frame, ensure_ascii=False, separators=(",", ":"))
        for c in want_spec:
            if not c.send_text(text):
                self.remove(c)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    # SSE 每 10ms 写一次小块，必须关掉 Nagle，避免小包等待 ACK 被延迟几十~几百 ms
    disable_nagle_algorithm = True
    state = None

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, data, ctype, cache="no-cache"):
        try:
            _trace("  RES %s %s %s -> %s (%dB)" % (self.client_address[0], self.command, self.path[:100], code, len(data)))
        except Exception:
            pass
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        if urllib.parse.urlparse(self.path).path.startswith("/api/"):
            # 纯 API 模式下方便第三方客户端 / 自定义前端跨域调用
            self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._json({"error": "not found"}, 404)

    def _json(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send(code, data, "application/json; charset=utf-8")

    def do_GET(self):
        try:
            _trace("REQ %s GET %s UA=%s" % (self.client_address[0], self.path[:120], (self.headers.get("User-Agent") or "")[:110]))
        except Exception:
            pass
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path == "/api/ws":
            return self._websocket()
        if path == "/api/events":
            return self._sse()
        if path == "/api/spectrum":
            return self._sse_spectrum()
        if path == "/api/state":
            return self._json(_build_full(self.state))
        if path == "/api/candidates":
            return self._candidates()
        if path == "/api/kugou/queue":
            return self._kugou_queue(parsed)
        if path == "/api/config":
            return self._json({"ok": True, **cfg.public_config()})
        if path == "/api/cover":
            with self.state.lock:
                data = self.state.cover
                mime = self.state.cover_mime or "application/octet-stream"
            if not data:
                return self._json({"error": "no cover"}, 404)
            return self._send(200, data, mime, "no-cache")
        # WebUI 关闭时只开放 API，不托管任何网页 / 静态资源（每次请求读取，API 可实时开关）
        if not cfg.webui_enabled():
            return self._json({
                "ok": False,
                "error": "WebUI 已关闭（webui_enabled=false），当前仅开放 API",
                "api_only": True,
            }, 404)
        return self._static(path)

    def do_POST(self):
        try:
            _trace("REQ %s POST %s UA=%s" % (self.client_address[0], self.path[:120], (self.headers.get("User-Agent") or "")[:110]))
        except Exception:
            pass
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path not in ("/api/control", "/api/select", "/api/import_lyric",
                               "/api/fill_translations", "/api/config", "/api/kugou/play"):
            return self._json({"ok": False, "error": "not found"}, 404)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            limit = 2_000_000 if parsed.path == "/api/import_lyric" else 4096
            if n <= 0 or n > limit:
                raise ValueError("bad length")
            payload = json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return self._json({"ok": False, "error": "bad request"}, 400)
        if parsed.path == "/api/config":
            return self._update_config(payload)
        if parsed.path == "/api/kugou/play":
            return self._kugou_play(payload)
        if parsed.path == "/api/select":
            return self._select_lyric(payload)
        if parsed.path == "/api/import_lyric":
            return self._import_lyric(payload)
        if parsed.path == "/api/fill_translations":
            return self._fill_translations()
        action = payload.get("action")
        if action not in ("prev", "next", "toggle", "seek"):
            return self._json({"ok": False, "error": "unknown action"}, 400)
        fn = getattr(self.state, "control", None)
        if fn is None:
            return self._json({"ok": False, "error": "服务尚未就绪"})
        try:
            if action == "seek":
                ms = float(payload.get("ms"))
                with self.state.lock:
                    dur = float(self.state.duration_ms or 0.0)
                if dur > 0:
                    ms = max(0.0, min(ms, dur - 100.0))
                else:
                    ms = max(0.0, ms)
                ok = bool(fn("seek", ms))
            else:
                ok = bool(fn(action))
            return self._json({"ok": ok, "error": "" if ok else "当前播放器不支持该操作"})
        except Exception as exc:
            return self._json({"ok": False, "error": str(exc)[:80]})

    def _update_config(self, payload):
        """WebUI 修改 config.json：来源基础偏移 / 控制台显示模式，实时生效。"""
        if not isinstance(payload, dict):
            return self._json({"ok": False, "error": "bad request"}, 400)
        try:
            cfg.update_config(payload)
        except Exception as exc:
            return self._json({"ok": False, "error": str(exc)[:80]}, 400)
        # 基础量变化时保留当前歌词的微调值：实际偏移 = 新基础量 + 原微调
        with self.state.lock:
            st = self.state
            if st.title:
                site = st.lyric_offset_site or ""
                delta = int(st.lyric_offset_delta_ms or 0)
                base = cfg.base_offset_for_site(site)
                st.set_lyric_offset(base + delta, base)
        self.state.wake()
        return self._json({"ok": True, **cfg.public_config()})

    def _kugou_queue(self, parsed):
        """酷狗歌单（客户端内部 SuperCall 桥，需带 --remote_debug_port=9225 启动）。"""
        try:
            import kugou_cdp
        except Exception as exc:
            return self._json({"ok": False, "error": "酷狗桥接模块不可用：" + str(exc)[:80], "items": []})
        if not kugou_cdp.available():
            return self._json({"ok": False, "error": "酷狗未开启调试端口（请用 --remote_debug_port=9225 启动并打开推荐页）",
                               "items": []})
        try:
            name = urllib.parse.parse_qs(parsed.query).get("name", ["我喜欢"])[0] or "我喜欢"
            force = "1" in urllib.parse.parse_qs(parsed.query).get("force", ["0"])
            return self._json(kugou_cdp.queue_payload(name=name, force=force))
        except Exception as exc:
            return self._json({"ok": False, "error": str(exc)[:120], "items": []})

    def _kugou_play(self, payload):
        """按歌单下标直接让酷狗切歌（不动鼠标键盘）。"""
        try:
            import kugou_cdp
        except Exception as exc:
            return self._json({"ok": False, "error": "酷狗桥接模块不可用：" + str(exc)[:80]})
        try:
            idx = int(payload.get("index"))
            name = str(payload.get("name") or "我喜欢")
            r = kugou_cdp.play_index(idx, name=name)
            return self._json(r)
        except (ValueError, TypeError):
            return self._json({"ok": False, "error": "invalid index"}, 400)
        except Exception as exc:
            return self._json({"ok": False, "error": str(exc)[:140]})

    def _candidates(self):
        with self.state.lock:
            snap = self.state.snapshot()
            artist = snap.get("artist") or ""
            title = snap.get("title") or ""
            dur_s = float(snap.get("duration_ms") or 0.0) / 1000.0
        if not title:
            return self._json({"ok": False, "error": "当前没有播放歌曲", "items": []})
        items = lyrics.search_candidates(artist, title, dur_s)
        try:
            choice = cfg.get_lyric_choice(artist, title)
        except Exception:
            choice = None
        return self._json({"ok": True, "artist": artist, "title": title,
                           "duration_ms": dur_s * 1000.0, "items": items, "choice": choice})

    def _select_lyric(self, payload):
        site = str(payload.get("site") or "").strip().lower()
        if site == "auto":
            return self._reset_auto_lyric()
        cid = str(payload.get("id") or "").strip()
        name = str(payload.get("name") or "")
        artist_name = str(payload.get("artist") or "")
        album = str(payload.get("album") or "")
        try:
            duration = float(payload.get("duration") or 0)
        except Exception:
            duration = 0.0
        with self.state.lock:
            snap = self.state.snapshot()
            gen = snap.get("gen")
            artist = snap.get("artist") or ""
            title = snap.get("title") or ""
            dur_s = float(snap.get("duration_ms") or 0.0) / 1000.0
        if not title or not site or not cid:
            return self._json({"ok": False, "error": "参数不完整"}, 400)
        choice = {"site": site, "id": cid, "name": name, "artist": artist_name,
                  "album": album, "duration": duration}
        lyrics.note(f"[select] 网页点选 site={site} id={cid} '{name}' "
                    f"| {artist} - {title} (gen={gen})")
        doc = lyrics.fetch_candidate(choice, artist, title, artist_name)
        if not doc or not doc.get("lines"):
            lyrics.note(f"[select] 选择失败: site={site} id={cid} 该版本无可用歌词 "
                        f"| {artist} - {title}")
            return self._json({"ok": False, "error": "这个版本没有可用歌词（详细原因已写入 latency.log）"})
        lyrics.cache_save(artist, title, doc)
        try:
            cfg.set_lyric_choice(artist, title, choice)
        except Exception:
            pass
        with self.state.lock:
            if self.state.gen != gen:
                return self._json({"ok": False, "error": "歌曲已切换，请重试"})
            st = self.state
            st.lyric_gen = gen
            st.lyric_doc = doc
            _apply_doc_site_offset(st, doc, artist, title)
            st.lyric_status = "ready"
            st.lyric_meta = "手动"
            st.lyric_ready_perf = supertimer()
        self.state.wake()
        return self._json({"ok": True, "source": doc.get("source", ""),
                           "kind": doc.get("kind", ""), "lines": len(doc.get("lines") or [])})

    def _import_lyric(self, payload):
        text = str(payload.get("text") or "")
        filename = str(payload.get("filename") or "")
        with self.state.lock:
            snap = self.state.snapshot()
            gen = snap.get("gen")
            artist = snap.get("artist") or ""
            title = snap.get("title") or ""
        if not title:
            return self._json({"ok": False, "error": "当前没有播放歌曲"})
        doc = lyrics.import_lyric(artist, title, text, filename)
        if not doc or not doc.get("lines"):
            lyrics.note(f"[select] 导入失败 filename={filename!r} 长度={len(text)} "
                        f"| {artist} - {title}")
            return self._json({"ok": False, "error": "无法识别歌词格式（支持 LRC / QRC / YRC / TTML / 导出 JSON）"})
        lyrics.note(f"[select] 导入成功 {doc.get('source')} {doc.get('kind')} "
                    f"{len(doc.get('lines') or [])}行 filename={filename!r} | {artist} - {title}")
        choice = {"site": "custom", "id": "import",
                  "name": filename or doc.get("title") or title,
                  "artist": artist, "album": "", "duration": 0}
        try:
            cfg.set_lyric_choice(artist, title, choice)
        except Exception:
            pass
        doc["chosen"] = True
        doc["choice_site"] = "custom"
        doc["choice_id"] = "import"
        with self.state.lock:
            if self.state.gen != gen:
                return self._json({"ok": False, "error": "歌曲已切换，请重试"})
            st = self.state
            st.lyric_gen = gen
            st.lyric_doc = doc
            _apply_doc_site_offset(st, doc, artist, title)
            st.lyric_status = "ready"
            st.lyric_meta = "手动"
            st.lyric_ready_perf = supertimer()
        self.state.wake()
        return self._json({"ok": True, "source": doc.get("source", ""),
                           "kind": doc.get("kind", ""), "lines": len(doc.get("lines") or [])})

    def _fill_translations(self):
        with self.state.lock:
            snap = self.state.snapshot()
            gen = snap.get("gen")
            artist = snap.get("artist") or ""
            title = snap.get("title") or ""
            doc = snap.get("lyric_doc")
            ready = (snap.get("lyric_gen") == gen and snap.get("lyric_status") == "ready"
                     and bool(doc) and bool(doc.get("lines")))
        if not title:
            return self._json({"ok": False, "error": "当前没有播放歌曲"})
        if not ready:
            return self._json({"ok": False, "error": "当前没有可用歌词"})
        work = copy.deepcopy(doc)
        added = lyrics.fill_translations_from_cache(artist, title, work)
        lines = work.get("lines") or []
        trans_n = sum(1 for ln in lines if (ln.get("trans") or "").strip())
        if added > 0:
            with self.state.lock:
                if self.state.gen != gen:
                    return self._json({"ok": False, "error": "歌曲已切换，请重试"})
                self.state.lyric_gen = gen
                self.state.lyric_doc = work
                self.state.lyric_ready_perf = supertimer()
            self.state.wake()
        return self._json({"ok": True, "added": added, "translated": trans_n,
                           "lines": len(lines)})

    def _reset_auto_lyric(self):
        with self.state.lock:
            snap = self.state.snapshot()
            gen = snap.get("gen")
            artist = snap.get("artist") or ""
            title = snap.get("title") or ""
            dur_s = float(snap.get("duration_ms") or 0.0) / 1000.0
            player = snap.get("player") or ""
            if not title:
                return self._json({"ok": False, "error": "当前没有播放歌曲"})
            try:
                cfg.clear_lyric_choice(artist, title)
            except Exception:
                pass
            self.state.lyric_gen = -1
            self.state.lyric_doc = None
            self.state.lyric_status = "loading"
            self.state.lyric_meta = ""
        self.state.wake()

        def worker():
            def on_doc(doc, upgraded):
                with self.state.lock:
                    if self.state.gen != gen:
                        return
                    self.state.lyric_gen = gen
                    self.state.lyric_doc = doc
                    _apply_doc_site_offset(self.state, doc, artist, title, allow_legacy=True)
                    self.state.lyric_status = "ready"
                    self.state.lyric_meta = "缓存" if doc.get("hit") else "在线"
                    self.state.lyric_ready_perf = supertimer()
                self.state.wake()

            kg_hash = ""
            if lyrics._is_kugou_player(player):
                kg_hash, kg_dur = lyrics.kg_queue_info(artist, title)
                if not dur_s and kg_dur:
                    dur_s = kg_dur
            lyrics.fetch_lyrics_race(
                artist, title, dur_s,
                lambda: self.state.gen == gen, on_doc, None, ignore_cache=True,
                player=player, kg_hash=kg_hash)

        threading.Thread(target=worker, name=f"lyrics-reset-{gen}", daemon=True).start()
        return self._json({"ok": True})

    def _static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        rel = os.path.normpath(urllib.parse.unquote(path)).lstrip("\\/")
        full_path = os.path.abspath(os.path.join(DIST_DIR, rel))
        if not full_path.startswith(os.path.abspath(DIST_DIR) + os.sep):
            return self._json({"error": "forbidden"}, 403)
        if not os.path.isfile(full_path):
            return self._json({"error": "not found"}, 404)
        try:
            with open(full_path, "rb") as f:
                data = f.read()
        except Exception:
            return self._json({"error": "io error"}, 500)
        ctype = mimetypes.guess_type(full_path)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        cache = "public, max-age=31536000, immutable" if "/assets/" in full_path.replace("\\", "/") else "no-cache"
        self._send(200, data, ctype, cache)

    def _websocket(self):
        """RFC 6455 握手；之后 handler 线程负责读客户端的控制帧（close/ping/指令），
        业务数据由 _WsHub 推送线程按状态/频谱事件主动下发。"""
        upgrade = (self.headers.get("Upgrade") or "").lower()
        key = (self.headers.get("Sec-WebSocket-Key") or "").strip()
        hub = getattr(self.server, "ws_hub", None)
        if upgrade != "websocket" or not key or hub is None:
            return self._json({"ok": False, "error": "websocket upgrade required"}, 400)
        accept = base64.b64encode(
            hashlib.sha1((key + _WS_GUID).encode("ascii")).digest()
        ).decode("ascii")
        self.send_response(101, "Switching Protocols")
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.end_headers()
        self.close_connection = True
        client = _WsClient(self.wfile, self.connection)
        hub.add(client)
        try:
            _trace("  WS open %s" % (self.client_address[0],))
        except Exception:
            pass
        try:
            self.connection.settimeout(45.0)
            while client.alive:
                try:
                    hdr = self.rfile.read(2)
                except socket.timeout:
                    # 45s 无客户端数据 → 发 ping 心跳探测连接是否还活着
                    if not client.send_control(0x9, b"hb"):
                        break
                    continue
                except Exception:
                    break
                if not hdr or len(hdr) < 2:
                    break
                opcode = hdr[0] & 0x0F
                masked = bool(hdr[1] & 0x80)
                length = hdr[1] & 0x7F
                try:
                    if length == 126:
                        ext = self.rfile.read(2)
                        if len(ext) < 2:
                            break
                        length = int.from_bytes(ext, "big")
                    elif length == 127:
                        ext = self.rfile.read(8)
                        if len(ext) < 8:
                            break
                        length = int.from_bytes(ext, "big")
                    if length > 65536:
                        break
                    mask = self.rfile.read(4) if masked else b""
                    payload = self.rfile.read(length) if length else b""
                except Exception:
                    break
                if masked and payload:
                    payload = bytes(payload[i] ^ mask[i & 3] for i in range(len(payload)))
                if opcode == 0x8:  # close
                    client.send_control(0x8, b"")
                    break
                if opcode == 0x9:  # ping
                    client.send_control(0xA, payload)
                elif opcode == 0x1:  # 客户端控制指令（如暂停/恢复频谱推送）
                    try:
                        msg = json.loads(payload.decode("utf-8"))
                        if isinstance(msg, dict) and msg.get("type") == "spectrum":
                            client.want_spectrum = bool(msg.get("enabled", True))
                            hub.notify()
                    except Exception:
                        pass
        finally:
            client.alive = False
            hub.remove(client)
            try:
                _trace("  WS close %s" % (self.client_address[0],))
            except Exception:
                pass

    def _sse(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache, no-transform")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.close_connection = True
        last_key = None
        last_sig = None
        last_sync = 0.0
        try:
            self.wfile.write(b": connected\n\n")
            self.wfile.flush()
            while True:
                sig = _state_sig(self.state)
                now = time.monotonic()
                if last_key is None or sig != last_sig:
                    last_sig = sig
                    full = _build_full(self.state)
                    last_key = _full_key(full)
                    payload = full
                    last_sync = now
                elif now - last_sync >= 0.3:
                    payload = _build_sync(self.state)
                    last_sync = now
                else:
                    time.sleep(0.04)
                    continue
                msg = "data: " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n\n"
                self.wfile.write(msg.encode("utf-8"))
                self.wfile.flush()
                time.sleep(0.03)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    def _sse_spectrum(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache, no-transform")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.close_connection = True
        last_seq = -1
        last_t = 0.0
        last_sent_t = 0.0
        last_sent_rel = 1.0
        try:
            self.wfile.write(b": spectrum\n\n")
            self.wfile.flush()
            while True:
                seq_now = spectrum.current_seq()
                if seq_now == last_seq:
                    time.sleep(0.004)
                    continue
                frame = spectrum.latest()
                if frame["seq"] == last_seq:
                    continue
                now = time.monotonic()
                active_now = bool(frame.get("active"))
                if active_now:
                    rel = float(frame.get("bass_rel") or 0.0)
                    # 低音起音瞬间（bass_rel 明显抬升）不节流，按 10ms 帧立即推送，保住鼓点打击感
                    onset = (rel - last_sent_rel >= 0.16) and (now - last_sent_t >= 0.010)
                    # 其余画面合并到约 45fps 推送，前端频谱/律动靠平滑插值画面依然顺滑
                    if not onset and (now - last_sent_t < 0.021):
                        time.sleep(min(0.021 - (now - last_sent_t), 0.006))
                        continue
                elif now - last_t < 0.5:
                    time.sleep(0.008)
                    continue
                last_seq = frame["seq"]
                last_t = now
                last_sent_t = now
                if active_now:
                    last_sent_rel = rel
                msg = "data: " + json.dumps(frame, ensure_ascii=False, separators=(",", ":")) + "\n\n"
                self.wfile.write(msg.encode("utf-8"))
                self.wfile.flush()
                time.sleep(0.003)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def local_urls(port):
    urls = [f"http://127.0.0.1:{port}/"]
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.add(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and not ip.startswith("169.254."):
                ips.add(ip)
    except Exception:
        pass
    for ip in sorted(ips):
        urls.append(f"http://{ip}:{port}/")
    return urls


def start(state, port=None):
    if port is None:
        try:
            port = int(os.environ.get("SMTC_WEB_PORT", str(DEFAULT_PORT)))
        except Exception:
            port = DEFAULT_PORT
    webui_on = cfg.webui_enabled()
    if webui_on and not os.path.isfile(os.path.join(DIST_DIR, "index.html")):
        print(f"[web] 前端未构建，缺少 {os.path.join(DIST_DIR, 'index.html')}（/api 接口仍可用）")
    try:
        spectrum.start(state)
    except Exception as exc:
        print(f"[spectrum] 启动失败: {exc}")
    handler = type("SmtcWebHandler", (_Handler,), {"state": state})
    try:
        srv = _Server(("0.0.0.0", port), handler)
    except OSError as exc:
        print(f"[web] 启动失败（端口 {port}）: {exc}")
        return None, port
    srv.ws_hub = _WsHub(state)
    srv.ws_hub.start()
    threading.Thread(target=srv.serve_forever, name="webui", daemon=True).start()
    return srv, port
