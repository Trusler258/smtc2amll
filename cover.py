import json
import os
import queue
import re
import threading
import time
import urllib.parse
import urllib.request

import lyrics as L

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COVER_DIR = os.path.join(BASE_DIR, "LRC_temp", "Covers")   # 根目录：下面按播放器分文件夹
SHARED_PLAYER = "通用"                                     # 旧版平铺封面迁移到这里，仅作兜底读取
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) smtc2amll/1.0"
MAX_BYTES = 6_000_000
_EXTS = ("jpg", "png", "webp", "gif")


def _safe_name(artist, title):
    name = f"{artist} - {title}".strip(" -")
    table = str.maketrans({"<": "＜", ">": "＞", ":": "：", '"': "＂", "/": "／",
                           "\\": "＼", "|": "｜", "?": "？", "*": "＊"})
    name = re.sub(r"[\x00-\x1f]", "", name.translate(table)).strip().rstrip(". ")
    return (name or "unknown")[:140]


def _player_folder(player):
    """播放器名 → 封面子文件夹名（Spotify / QQ音乐 / 网易云音乐 …）；未知/空归到「通用」。"""
    name = str(player or "").strip()
    if not name or name == "未知播放器":
        return SHARED_PLAYER
    table = str.maketrans({"<": "＜", ">": "＞", ":": "：", '"': "＂", "/": "／",
                           "\\": "＼", "|": "｜", "?": "？", "*": "＊"})
    name = re.sub(r"[\x00-\x1f]", "", name.translate(table)).strip().rstrip(". ")
    return name[:48] or SHARED_PLAYER


def _migrate_legacy_covers():
    """旧版平铺在 LRC_temp/Covers/ 根目录的封面 → LRC_temp/Covers/通用/。"""
    try:
        if not os.path.isdir(COVER_DIR):
            return
        shared = os.path.join(COVER_DIR, SHARED_PLAYER)
        moved = False
        for name in os.listdir(COVER_DIR):
            src = os.path.join(COVER_DIR, name)
            if not os.path.isfile(src):
                continue
            if not name.lower().endswith(tuple("." + e for e in _EXTS)):
                continue
            if not moved:
                os.makedirs(shared, exist_ok=True)
                moved = True
            dst = os.path.join(shared, name)
            if not os.path.exists(dst):
                try:
                    os.replace(src, dst)
                except OSError:
                    pass
    except Exception:
        pass


_migrate_legacy_covers()


def _mime_of(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", "webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif", "gif"
    return None, None


def _download(url, referer=None, timeout=5.0):
    if not url or not url.startswith("http"):
        return None
    headers = {"User-Agent": UA, "Accept": "image/*,*/*;q=0.8"}
    if referer:
        headers["Referer"] = referer
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(MAX_BYTES + 1)
    except Exception:
        return None
    if len(data) < 1200 or len(data) > MAX_BYTES:
        return None
    mime, ext = _mime_of(data)
    if not mime:
        return None
    return data, mime, ext


def _base_path(artist, title, player=""):
    return os.path.join(COVER_DIR, _player_folder(player), _safe_name(artist, title))


def _read_from_dir(folder, artist, title):
    base = os.path.join(COVER_DIR, folder, _safe_name(artist, title))
    for ext in _EXTS:
        try:
            with open(base + "." + ext, "rb") as f:
                data = f.read(MAX_BYTES + 1)
        except OSError:
            continue
        mime, _real_ext = _mime_of(data)
        if mime and len(data) >= 1200:
            return data, mime, "缓存"
    return None


def load_cache(artist, title, player=""):
    """先读当前播放器自己的封面文件夹，没有再回退到「通用」（旧版迁移的兜底）。"""
    folder = _player_folder(player)
    hit = _read_from_dir(folder, artist, title)
    if hit:
        return hit
    if folder != SHARED_PLAYER:
        return _read_from_dir(SHARED_PLAYER, artist, title)
    return None


def save_cache(artist, title, data, ext, player=""):
    try:
        folder = os.path.join(COVER_DIR, _player_folder(player))
        os.makedirs(folder, exist_ok=True)
        base = os.path.join(folder, _safe_name(artist, title))
        path = base + "." + ext
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        for other in _EXTS:
            if other != ext:
                try:
                    os.remove(base + "." + other)
                except OSError:
                    pass
    except Exception:
        pass


# ── 源 1：QQ 音乐（搜索结果自带 album_mid）─────────────────────────────
def _qq_cover(artist, title, duration_s):
    items = L._qq_search_items(artist, title, duration_s)
    if not items:
        return None
    it = L._pick_best(items, artist, title, duration_s)
    if not isinstance(it, dict):
        return None
    urls = []
    album_mid = str(it.get("album_mid") or "").strip()
    if album_mid:
        urls.append(f"https://y.gtimg.cn/music/photo_new/T002R500x500M000{album_mid}.jpg")
        urls.append(f"https://y.gtimg.cn/music/photo_new/T002R800x800M000{album_mid}.jpg")
    img = str(it.get("image") or "").strip()
    if img:
        urls.append(re.sub(r"(M000[0-9A-Za-z]+)(jpg|png)", r"\1.\2", img))
    for u in urls:
        got = _download(u, referer="https://y.qq.com/")
        if got:
            return got + ("QQ音乐",)
    return None


# ── 源 2：网易云（搜索拿 id，再查歌曲详情拿 al.picUrl）────────────────
def _ne_cover(artist, title, duration_s):
    songs = L._ne_search_songs(artist, title, limit=10)
    if not songs:
        return None
    cands = []
    by_name = {}
    for s in songs:
        if not isinstance(s, dict):
            continue
        nm = s.get("name")
        cand = {
            "name": nm,
            "singer": [a.get("name", "") for a in (s.get("artists") or []) if isinstance(a, dict)],
            "duration": (s.get("duration") or 0) / 1000.0,
        }
        cands.append(cand)
        by_name.setdefault(nm, []).append(s)
    pick = L._pick_best(cands, artist, title, duration_s)
    if not pick:
        return None
    same = by_name.get(pick.get("name")) or []
    try:
        same.sort(key=lambda s: abs((s.get("duration") or 0) / 1000.0 - float(duration_s or 0)))
    except Exception:
        pass
    for s in same[:3]:
        sid = s.get("id")
        if not sid:
            continue
        url = "https://music.163.com/api/v3/song/detail?c=" + urllib.parse.quote(json.dumps([{"id": sid}]))
        j = L._http_json(url, timeout=5.0, headers={"Referer": "https://music.163.com/", "User-Agent": UA})
        al = {}
        try:
            song = ((j or {}).get("songs") or [{}])[0]
            al = song.get("al") or song.get("album") or {}
        except Exception:
            al = {}
        pic = str((al or {}).get("picUrl") or (al or {}).get("blurPicUrl") or "").strip()
        if not pic:
            continue
        sep = "&" if "?" in pic else "?"
        got = _download(pic + sep + "param=600y600", referer="https://music.163.com/")
        if got:
            return got + ("网易云",)
    return None


# ── 源 3：iTunes Search（海外曲兜底）──────────────────────────────────
def _itunes_cover(artist, title, duration_s):
    q = f"{artist} {title}".strip()
    for cc in ("CN", "US"):
        url = ("https://itunes.apple.com/search?term=" + urllib.parse.quote(q)
               + f"&entity=song&limit=10&country={cc}")
        j = L._http_json(url, timeout=5.0)
        results = (j or {}).get("results") if isinstance(j, dict) else None
        if not results:
            continue
        cands = []
        for r in results:
            if not isinstance(r, dict):
                continue
            cands.append({
                "name": r.get("trackName"),
                "singer": [r.get("artistName") or ""],
                "duration": (r.get("trackTimeMillis") or 0) / 1000.0,
                "_r": r,
            })
        pick = L._pick_best(cands, artist, title, duration_s)
        if not isinstance(pick, dict):
            continue
        art = str((pick.get("_r") or {}).get("artworkUrl100") or "")
        if not art:
            continue
        art = art.replace("100x100bb", "600x600bb")
        if "600x600" not in art:
            art = re.sub(r"/\d+x\d+", "/600x600", art)
        got = _download(art, timeout=6.0)
        if got:
            return got + ("iTunes",)
    return None


# ── 源 4：酷狗音乐（专辑封面 imgurl 模板）────────────────────────────
def _kg_cover(artist, title, duration_s):
    """酷狗搜索拿 album_id → 专辑信息拿 imgurl 模板（{size} 替换为 480）→ 下载。
    酷狗 SMTC 不给封面（或封面读不到）时，用酷狗自己的接口兜底（歌词也是从这套接口来的）。"""
    items = L._kg_search_items(artist, title, duration_s)
    if not items:
        return None
    it = L._pick_best(items, artist, title, duration_s)
    if not isinstance(it, dict):
        return None
    album_id = str(it.get("album_id") or "").strip()
    if not album_id:
        return None
    try:
        j = L._http_json("http://mobilecdn.kugou.com/api/v3/album/info?albumid="
                         + urllib.parse.quote(album_id), timeout=5.0)
    except Exception:
        j = None
    data = (j or {}).get("data") if isinstance(j, dict) else None
    img = str((data or {}).get("imgurl") or "").strip() if isinstance(data, dict) else ""
    if not img:
        return None
    urls = []
    for size in (480, 240, ""):
        u = img.replace("{size}", str(size)) if "{size}" in img else img
        if u not in urls:
            urls.append(u)
    for u in urls:
        got = _download(u, referer="https://www.kugou.com/", timeout=6.0)
        if got:
            return got + ("酷狗音乐",)
    return None


def find_cover(artist, title, duration_s=0.0, timeout=6.5, player=""):
    """并发查询各平台封面，先到先得；结果写入 LRC_temp/Covers/<播放器>/ 缓存。"""
    if not (artist or title):
        return None
    cached = load_cache(artist, title, player)
    if cached:
        return cached
    if str(player or "") == "酷狗音乐":
        sources = (_kg_cover, _qq_cover, _ne_cover, _itunes_cover)
    else:
        sources = (_qq_cover, _ne_cover, _kg_cover, _itunes_cover)
    results = queue.Queue()

    def run(fn):
        try:
            res = fn(artist, title, duration_s)
        except Exception:
            res = None
        results.put(res)

    for fn in sources:
        threading.Thread(target=run, args=(fn,), daemon=True).start()
    deadline = time.monotonic() + timeout
    for _ in range(len(sources)):
        remain = deadline - time.monotonic()
        if remain <= 0:
            break
        try:
            res = results.get(timeout=remain)
        except queue.Empty:
            break
        if not res:
            continue
        data, mime, ext, src = res
        save_cache(artist, title, data, ext, player)
        return data, mime, src
    return None
