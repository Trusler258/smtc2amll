import json
import os
import re
import threading

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(BASE_DIR, "config.json")
OLD_PATH = os.path.join(BASE_DIR, "LRC_temp", "offsets.json")

_lock = threading.RLock()
_cache = (None, None)


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def song_key(artist, title):
    return f"{_norm(artist)} - {_norm(title)}"


DEFAULT_OFFSET_MS = 100
KUGOU_OFFSET_MS = 180      # 酷狗来源（KRC / 酷狗 LRC）基础提前量
AMLL_OFFSET_MS = 50        # AMLL TTML Database（TTML 逐字）基础提前量
# 每个歌词来源单独的基础提前量字段（config.json 可编辑，WebUI「来源与终端」可改）
SOURCE_CONFIG_KEYS = {
    "qq": "qq_offset_ms",
    "ne": "netease_offset_ms",
    "kg": "kugou_offset_ms",
    "kw": "kuwo_offset_ms",
    "mg": "migu_offset_ms",
    "lr": "lrclib_offset_ms",
    "amll": "amll_offset_ms",
    "custom": "custom_offset_ms",
}
SOURCE_OFFSET_DEFAULTS = {
    "qq": DEFAULT_OFFSET_MS,
    "ne": DEFAULT_OFFSET_MS,
    "kg": KUGOU_OFFSET_MS,
    "kw": DEFAULT_OFFSET_MS,
    "mg": DEFAULT_OFFSET_MS,
    "lr": DEFAULT_OFFSET_MS,
    "amll": AMLL_OFFSET_MS,
    "custom": DEFAULT_OFFSET_MS,
}
OFFSET_MIN_MS = -5000
OFFSET_MAX_MS = 5000
DEFAULT_CONSOLE_MODE = "lyrics"   # 控制台显示内容：lyrics=歌词界面，log=滚动日志
DEFAULT_WEBUI_ENABLED = True      # 是否启用 WebUI 页面；关闭后只开放 /api 且控制台只显示歌词


def _as_bool(val, default=True):
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    s = str(val).strip().lower()
    if s in ("1", "true", "yes", "on"):
        return True
    if s in ("0", "false", "no", "off"):
        return False
    return default


def _defaults():
    data = {"default_offset_ms": DEFAULT_OFFSET_MS,
            "console_mode": DEFAULT_CONSOLE_MODE,
            "webui_enabled": DEFAULT_WEBUI_ENABLED,
            "song_offsets": {}, "version_offsets": {}, "song_lyrics": {}}
    for _site, _key in SOURCE_CONFIG_KEYS.items():
        data[_key] = SOURCE_OFFSET_DEFAULTS[_site]
    return data


def _clamp_offset(val):
    return max(OFFSET_MIN_MS, min(OFFSET_MAX_MS, int(val)))


def _clean(raw):
    data = _defaults()
    if not isinstance(raw, dict):
        return data
    try:
        val = raw.get("default_offset_ms", DEFAULT_OFFSET_MS)
        default_val = int(DEFAULT_OFFSET_MS if val is None else val)
    except Exception:
        default_val = DEFAULT_OFFSET_MS
    data["default_offset_ms"] = default_val
    # 各来源单独字段：旧配置没有这些字段时，普通来源沿用 default_offset_ms，
    # 酷狗 / AMLL 用各自默认值（保持旧行为）；写入后所有来源字段都显式落盘。
    for _site, _key in SOURCE_CONFIG_KEYS.items():
        fb = SOURCE_OFFSET_DEFAULTS[_site]
        if fb == DEFAULT_OFFSET_MS:
            fb = default_val
        try:
            v = raw.get(_key, fb)
            data[_key] = int(fb if v is None else v)
        except Exception:
            data[_key] = fb
    mode = str(raw.get("console_mode") or DEFAULT_CONSOLE_MODE).strip().lower()
    data["console_mode"] = "log" if mode == "log" else "lyrics"
    data["webui_enabled"] = _as_bool(raw.get("webui_enabled"), DEFAULT_WEBUI_ENABLED)
    offs = raw.get("song_offsets")
    if isinstance(offs, dict):
        for k, v in offs.items():
            try:
                data["song_offsets"][str(k)] = int(v)
            except Exception:
                pass
    # 按歌词版本分别保存的微调：{song_key: {version_key: delta_ms}}
    vers = raw.get("version_offsets")
    if isinstance(vers, dict):
        for sk, vmap in vers.items():
            if not isinstance(vmap, dict):
                continue
            clean = {}
            for vk, dv in vmap.items():
                try:
                    clean[str(vk)] = int(dv)
                except Exception:
                    pass
            if clean:
                data["version_offsets"][str(sk)] = clean
    picks = raw.get("song_lyrics")
    if isinstance(picks, dict):
        for k, v in picks.items():
            if not isinstance(v, dict):
                continue
            site = str(v.get("site") or "").strip().lower()
            cid = str(v.get("id") or "").strip()
            if site and cid:
                data["song_lyrics"][str(k)] = {
                    "site": site,
                    "id": cid,
                    "name": str(v.get("name") or ""),
                    "artist": str(v.get("artist") or ""),
                    "album": str(v.get("album") or ""),
                    "duration": float(v.get("duration") or 0),
                }
    return data


def _migrate():
    data = _defaults()
    try:
        with open(OLD_PATH, "r", encoding="utf-8") as f:
            old = json.load(f)
        if isinstance(old, dict):
            for k, v in old.items():
                k = str(k).replace("|", " - ", 1)
                try:
                    data["song_offsets"][k] = int(v) - DEFAULT_OFFSET_MS
                except Exception:
                    pass
    except Exception:
        pass
    return data


def _scalar_fields(data):
    """配置文件里所有标量字段（旧配置缺字段时补默认值，保证写回结构完整）。"""
    data = data or {}
    try:
        default_val = int(data.get("default_offset_ms", DEFAULT_OFFSET_MS))
    except Exception:
        default_val = DEFAULT_OFFSET_MS
    out = {"default_offset_ms": default_val}
    for site, key in SOURCE_CONFIG_KEYS.items():
        try:
            out[key] = int(data.get(key, SOURCE_OFFSET_DEFAULTS[site]))
        except Exception:
            out[key] = SOURCE_OFFSET_DEFAULTS[site]
    mode = str(data.get("console_mode") or DEFAULT_CONSOLE_MODE).strip().lower()
    out["console_mode"] = "log" if mode == "log" else "lyrics"
    out["webui_enabled"] = _as_bool(data.get("webui_enabled"), DEFAULT_WEBUI_ENABLED)
    return out


def _write(data):
    global _cache
    vers = {}
    for sk, vmap in sorted((data.get("version_offsets") or {}).items()):
        if isinstance(vmap, dict) and vmap:
            vers[sk] = dict(sorted((str(k), int(v)) for k, v in vmap.items()))
    out = _scalar_fields(data)
    out.update({
        "song_offsets": dict(sorted((data.get("song_offsets") or {}).items())),
        "version_offsets": vers,
        "song_lyrics": dict(sorted((data.get("song_lyrics") or {}).items())),
    })
    tmp = PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, PATH)
    _cache = (os.path.getmtime(PATH), out)


def _save(data, **over):
    """保留全部配置字段写回（覆盖指定字段），避免漏写 version_offsets 等新字段。"""
    out = _scalar_fields(data)
    out.update({
        "song_offsets": dict(data.get("song_offsets") or {}),
        "version_offsets": dict(data.get("version_offsets") or {}),
        "song_lyrics": dict(data.get("song_lyrics") or {}),
    })
    out.update(over)
    _write(out)


def load():
    global _cache
    with _lock:
        try:
            mtime = os.path.getmtime(PATH)
        except OSError:
            return _defaults()
        if _cache[0] == mtime and _cache[1] is not None:
            return _cache[1]
        try:
            with open(PATH, "r", encoding="utf-8") as f:
                data = _clean(json.load(f))
        except Exception:
            data = _defaults()
        _cache = (mtime, data)
        return data


def ensure():
    with _lock:
        if not os.path.exists(PATH):
            data = _migrate()
            _write(data)
            try:
                os.remove(OLD_PATH)
            except OSError:
                pass
            return data
        data = load()
        if os.path.exists(OLD_PATH):
            merged = _scalar_fields(data)
            merged.update({
                "song_offsets": dict(data["song_offsets"]),
                "version_offsets": dict(data.get("version_offsets") or {}),
                "song_lyrics": dict(data.get("song_lyrics") or {}),
            })
            changed = False
            for k, v in _migrate()["song_offsets"].items():
                if k not in merged["song_offsets"]:
                    merged["song_offsets"][k] = v
                    changed = True
            if changed:
                _write(merged)
                data = merged
            try:
                os.remove(OLD_PATH)
            except OSError:
                pass
        return data


def doc_site(doc):
    """取歌词文档的来源站点（kg=酷狗）；兼容旧缓存没有 site 字段的情况。"""
    if not isinstance(doc, dict):
        return ""
    site = str(doc.get("site") or "").strip().lower()
    if site:
        return site
    src = str(doc.get("source") or "")
    kind = str(doc.get("kind") or "").lower()
    if kind == "ttml" or src == "AMLL TTML":
        return "amll"
    if src.startswith("QQ"):
        return "qq"
    if src.startswith("网易云"):
        return "ne"
    if src.startswith("酷狗"):
        return "kg"
    if src.startswith("酷我"):
        return "kw"
    if src.startswith("咪咕"):
        return "mg"
    if src.startswith("LRCLIB"):
        return "lr"
    if src.startswith("导入"):
        return "custom"
    return ""


def base_offset_for_site(site="", data=None):
    """来源基础提前量：每个来源独立字段；未知/空来源回退 default_offset_ms。"""
    if data is None:
        with _lock:
            data = ensure()
    low = str(site or "").strip().lower()
    key = SOURCE_CONFIG_KEYS.get(low)
    if key:
        fb = SOURCE_OFFSET_DEFAULTS[low]
        try:
            return int(data.get(key, fb))
        except Exception:
            return fb
    try:
        return int(data.get("default_offset_ms", DEFAULT_OFFSET_MS))
    except Exception:
        return DEFAULT_OFFSET_MS


def webui_enabled(data=None):
    """是否启用 WebUI 页面；false 时只开放 /api，不再托管网页静态资源。"""
    if data is None:
        with _lock:
            data = ensure()
    return _as_bool((data or {}).get("webui_enabled"), DEFAULT_WEBUI_ENABLED)


def console_mode(data=None):
    """实际控制台显示内容：WebUI 关闭时强制 lyrics（歌词界面），否则读 console_mode。"""
    if data is None:
        with _lock:
            data = ensure()
    if not webui_enabled(data):
        return "lyrics"
    mode = str((data or {}).get("console_mode") or DEFAULT_CONSOLE_MODE).strip().lower()
    return "log" if mode == "log" else "lyrics"


def public_config(data=None):
    """给 WebUI「来源与终端」编辑的配置子集。"""
    with _lock:
        if data is None:
            data = ensure()
        data = dict(data)
        offsets = {site: base_offset_for_site(site, data) for site in SOURCE_CONFIG_KEYS}
        return {
            "source_offsets": offsets,
            "default_offset_ms": int(data.get("default_offset_ms", DEFAULT_OFFSET_MS)),
            "console_mode": console_mode(data),
            "webui_enabled": webui_enabled(data),
        }


def update_config(payload):
    """从 WebUI 更新来源基础偏移 / 控制台模式 / WebUI 开关并写回 config.json。返回 public_config。"""
    if not isinstance(payload, dict):
        raise ValueError("invalid payload")
    with _lock:
        data = ensure()
        new = dict(data)
        for k in ("song_offsets", "version_offsets", "song_lyrics"):
            new[k] = dict(data.get(k) or {})
        changed = False
        if "default_offset_ms" in payload:
            try:
                v = _clamp_offset(round(float(payload["default_offset_ms"])))
            except Exception:
                v = None
            if v is not None and new.get("default_offset_ms") != v:
                new["default_offset_ms"] = v
                changed = True
        src = payload.get("source_offsets")
        if isinstance(src, dict):
            for site, raw_v in src.items():
                low = str(site or "").strip().lower()
                key = SOURCE_CONFIG_KEYS.get(low)
                if not key:
                    continue
                try:
                    v = _clamp_offset(round(float(raw_v)))
                except Exception:
                    continue
                if new.get(key) != v:
                    new[key] = v
                    changed = True
        if "console_mode" in payload:
            mode = "log" if str(payload.get("console_mode") or "").strip().lower() == "log" else "lyrics"
            if new.get("console_mode") != mode:
                new["console_mode"] = mode
                changed = True
        if "webui_enabled" in payload:
            if not isinstance(payload["webui_enabled"], bool):
                raise ValueError("webui_enabled must be bool")
            if new.get("webui_enabled") != payload["webui_enabled"]:
                new["webui_enabled"] = payload["webui_enabled"]
                changed = True
        if changed:
            _write(new)
        return public_config(new)


def offset_with_doc_site(current_offset, prev_site, doc):
    """歌词文档切换来源时换算偏移：保留曲目微调，只替换基础部分（如 QQ→酷狗 +80ms）。"""
    site = doc_site(doc)
    val = int(current_offset) + base_offset_for_site(site) - base_offset_for_site(prev_site or "")
    return val, site


def get_offset(artist, title, site="", version="", allow_legacy=True):
    """实际偏移 = 来源基础提前量 + 当前歌词版本微调。

    同一首歌不同歌词文件（QQ QRC / 网易云 YRC / AMLL TTML / 酷狗 KRC / 手动导入…）
    时间轴可能不同，因此微调按「曲目 + 歌词版本」分别保存在 version_offsets。
    - version 为空（歌词还没加载/兼容查询）：返回 base + 旧版曲目偏移；
    - version 有记录：返回 base + 该版本自己的微调；
    - 旧版 song_offsets（按曲目保存）在自动加载该版本时复制一份到 version_offsets，
      让老调校继续生效；手动切换歌词版本（allow_legacy=False）不继承旧偏移，
      没有该版本记录就回到来源基础量（普通 100 / 酷狗 180）。
    """
    with _lock:
        data = ensure()
        sk = song_key(artist, title)
        base = base_offset_for_site(site, data)
        legacy = data.get("song_offsets") or {}
        if not version:
            return base + int(legacy.get(sk, 0))
        vmap = data.get("version_offsets") or {}
        sv = vmap.get(sk) if isinstance(vmap.get(sk), dict) else None
        if sv is not None and version in sv:
            return base + int(sv[version])
        if allow_legacy and sk in legacy:
            delta = int(legacy[sk])
            new_vmap = {k: dict(v) for k, v in vmap.items() if isinstance(v, dict)}
            new_sv = dict(new_vmap.get(sk) or {})
            new_sv[version] = delta
            new_vmap[sk] = new_sv
            _save(data, version_offsets=new_vmap)
            return base + delta
        return base


def set_offset(artist, title, ms, base_ms=None, version=""):
    with _lock:
        data = ensure()
        sk = song_key(artist, title)
        base = int(data["default_offset_ms"]) if base_ms is None else int(base_ms)
        ms = int(ms)
        delta = ms - base
        if version:
            vmap = {k: dict(v) for k, v in (data.get("version_offsets") or {}).items() if isinstance(v, dict)}
            sv = dict(vmap.get(sk) or {})
            sv[version] = delta
            vmap[sk] = sv
            _save(data, version_offsets=vmap)
        else:
            offs = dict(data.get("song_offsets") or {})
            if delta == 0:
                offs.pop(sk, None)
            else:
                offs[sk] = delta
            _save(data, song_offsets=offs)
        return ms


def reset_offset(artist, title, base_ms=None, version=""):
    with _lock:
        data = ensure()
        sk = song_key(artist, title)
        base = int(data["default_offset_ms"]) if base_ms is None else int(base_ms)
        ret = base if base_ms is None else int(base_ms)
        if version:
            # 显式记 0，避免旧曲目偏移或默认逻辑回填
            vmap = {k: dict(v) for k, v in (data.get("version_offsets") or {}).items() if isinstance(v, dict)}
            sv = dict(vmap.get(sk) or {})
            sv[version] = 0
            vmap[sk] = sv
            _save(data, version_offsets=vmap)
        else:
            offs = dict(data.get("song_offsets") or {})
            offs.pop(sk, None)
            _save(data, song_offsets=offs)
        return ret


def get_lyric_choice(artist, title):
    with _lock:
        data = ensure()
        pick = (data.get("song_lyrics") or {}).get(song_key(artist, title))
        return dict(pick) if isinstance(pick, dict) else None


def set_lyric_choice(artist, title, choice):
    with _lock:
        data = ensure()
        picks = dict(data.get("song_lyrics") or {})
        picks[song_key(artist, title)] = {
            "site": str(choice.get("site") or "").strip().lower(),
            "id": str(choice.get("id") or "").strip(),
            "name": str(choice.get("name") or ""),
            "artist": str(choice.get("artist") or ""),
            "album": str(choice.get("album") or ""),
            "duration": float(choice.get("duration") or 0),
        }
        _save(data, song_lyrics=picks)
        return picks[song_key(artist, title)]


def clear_lyric_choice(artist, title):
    with _lock:
        data = ensure()
        picks = dict(data.get("song_lyrics") or {})
        picks.pop(song_key(artist, title), None)
        _save(data, song_lyrics=picks)
