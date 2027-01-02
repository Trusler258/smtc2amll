# -*- coding: utf-8 -*-
"""歌词聚合：多源并发 + 先上先显示 + 逐字到达热替换 + LRC_temp/Lyrics/<平台> 落盘缓存。

原则：
  1. 只认真实时间戳：QRC/YRC 的 (start,dur) 原样使用，绝不均分伪造逐字；
  2. 没有逐字只有 LRC 时降级为行级（kind=lrc），渲染层不做逐字填色；
  3. 四源并发（QQ QRC > 网易云 YRC > 酷狗 KRC > LRCLIB/行级备选），先返回的先显示；
     后续返回更高等级（行级→逐字）时热替换，并从当前播放位置继续；
  4. 每次得到更优结果即写入 LRC_temp/Lyrics/<平台>/<歌名 - 歌手>.json，下次启动直接命中缓存不再联网。

接口：
  QQ      oiapi.net/api/QQMusicLyric（搜索 + id/mid 取 QRC，失败降级 LRC）
  网易云  music.163.com/api/search/get + /api/song/lyric（yrc 逐字 / lrc 行级）
  LRCLIB  lrclib.net/api/search（syncedLyrics 行级）
  酷狗    mobilecdn.kugou.com 搜索 + krcs.kugou.com 歌词候选 + lyrics.kugou.com 下载（KRC 逐字 / LRC 行级）
  酷我    search.kuwo.cn/r.s 搜索 + m.kuwo.cn/newh5/singles/songinfoandlrc（行级 LRC）
  咪咕    pd.musicapp.migu.cn search_all.do 搜索 + app.u.nf.migu.cn resourceinfo → lrcUrl（行级 LRC）
"""
import ast
import base64
import copy
import difflib
import hashlib
import html
import json
import os
import queue
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zlib

from supertimer import supertimer
import config as cfg

try:
    from zhconv import convert as _to_simplified
except Exception:
    def _to_simplified(s, _locale=None):
        return s

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_ROOT = os.path.join(BASE_DIR, "LRC_temp")
CACHE_DIR = os.path.join(CACHE_ROOT, "Lyrics")
CACHE_VERSION = 24   # 24: 酷狗 hash 歌词为「纯音乐，请欣赏」时直接判无歌词，不回退搜错版本
# 缓存按平台分文件夹、歌名-歌手命名，所有平台的原始结果都保留
SITE_FOLDERS = {"qq": "QQ音乐", "ne": "网易云", "kg": "酷狗", "kw": "酷我", "mg": "咪咕", "lr": "LRCLIB", "amll": "AMLL", "custom": "手动"}
UA = "smtc2amll-test/1.0"
QQ_API = "https://oiapi.net/api/QQMusicLyric"
QQ_MUSICU = "https://u.y.qq.com/cgi-bin/musicu.fcg"
KG_SEARCH = "http://mobilecdn.kugou.com/api/v3/search/song"
KG_LRC_API = "https://krcs.kugou.com/search"
KG_DL_API = "https://lyrics.kugou.com/download"
KW_SEARCH = "http://search.kuwo.cn/r.s"
KW_LYRICS = "https://m.kuwo.cn/newh5/singles/songinfoandlrc"
MG_SEARCH = "https://pd.musicapp.migu.cn/MIGUM2.0/v1.0/content/search_all.do"
MG_RESOURCE = "https://app.u.nf.migu.cn/MIGUM2.0/v1.0/content/resourceinfo.do"
_KRC_KEY = bytes((64, 71, 97, 119, 94, 50, 116, 71, 81, 54, 49, 45, 206, 210, 110, 105))
_LOG_HOOK = None


def set_log_hook(fn):
    global _LOG_HOOK
    _LOG_HOOK = fn


def note(msg):
    """写一条选词/歌词诊断日志（main 启动时挂到 latency.log）。"""
    fn = _LOG_HOOK
    if fn is None:
        return
    try:
        fn(str(msg))
    except Exception:
        pass

_WORD_RE = re.compile(r"\(\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*\d+)?\s*\)")
_LINE_RE = re.compile(r"\[\s*(\d+)\s*,\s*(\d+)\s*\]")
_META_RE = re.compile(r"\[[a-zA-Z]+:[^\]]*\]")
_LRC_TAG_RE = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
_KRC_LINE_RE = re.compile(r"^\[(\d+),(\d+)\]", re.M)
_KRC_WORD_RE = re.compile(r"<(\d+),(\d+),\d+>([^<]*)")
_CREDIT_ROLES = (
    "作词", "作曲", "编曲", "制作人", "制作", "词", "曲", "混音", "录音", "母带",
    "和声", "和音", "监制", "出品", "发行", "吉他", "贝斯", "鼓", "弦乐", "企划",
    "统筹", "演唱", "原唱", "策划", "音乐", "配唱", "封面", "艺人", "推广",
    "总统筹", "总监", "总策划", "总制作", "经纪", "营销", "鸣谢", "特别", "OP", "SP",
    "Lyrics", "Composed", "Produced", "Arranged", "Written", "Music by", "Mixed",
    "Mastered", "Recorded", "Vocals", "Backing",
    # 酷狗 KRC 等平台常见的更细署名（如「歌词创意：林树」「项目统筹：黄才娟」「键盘 Keyboard：…」）
    "歌词", "创意", "键盘", "钢琴", "打击乐", "音频编辑", "编辑", "后期", "器乐",
    "人声", "设计", "插画", "摄影", "翻译", "校对", "文案", "导演", "宣发", "运营",
    "顾问", "指导", "协力", "项目", "版权",
    "Keyboard", "Piano", "Drum", "Bass", "Vocal", "Editor", "Engineer",
    "Studio", "Creative", "Design", "Art", "Producer", "Mixing", "Mastering",
    "Arranger", "Composer", "Lyricist", "A&R", "Director")


def _norm(s):
    return re.sub(r"\s+", " ", _to_simplified(s or "", "zh-cn").strip().lower())


def _strip_parens(s):
    return re.sub(r"\s*[（(][^）)]*[）)]", "", s).strip()


_TITLE_DASH_SUFFIX_RE = re.compile(r"\s+[-–—]\s+.*$")


def _base_title(s):
    """歌名主标题：去括号说明，再去「 - 电影《…》主题曲 / 电视剧…」这类破折号副标题。"""
    raw = s or ""
    t = _strip_parens(raw)
    t = _TITLE_DASH_SUFFIX_RE.sub("", t).strip()
    t = _strip_parens(t).strip()
    return t or raw.strip()


def _http_json(url, timeout=4.0, headers=None, data=None):
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    try:
        req = urllib.request.Request(url, data=data, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return None


def _http_raw(url, timeout=4.0, headers=None):
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as resp:
            return resp.read()
    except Exception:
        return b""


def _is_credit(t):
    """制作信息行：`角色[英文]：人名`。逗号前的角色串（≤24 字）里含词表任一角色词即可，
    不再要求角色词正好在行首——覆盖「词Lyricist：周仁」「编曲 Arranger：筱明」以及
    「歌词创意：林树」「项目统筹：黄才娟」「键盘 Keyboard：张浩然Kenor」这类署名行。"""
    raw = (t or "").strip()
    if len(raw) > 160 or ("：" not in raw and ":" not in raw):
        return False

    def _hit(s):
        if s.startswith(_CREDIT_ROLES):
            return True
        head = re.split(r"[：:]", s, 1)[0].strip()
        if not head or len(head) > 24:
            return False
        low = head.lower()
        return any(r.lower() in low for r in _CREDIT_ROLES)

    if _hit(raw):
        return True
    # QQ QRC 的部分制作信息行每个字母之间带空格（`L y r i c s b y：…`），去空格再判一次
    compact = re.sub(r"\s+", "", raw)
    return compact != raw and _hit(compact)


def _is_junk(t, n_title="", n_artist=""):
    t = (t or "").strip()
    if not t:
        return True
    if _is_credit(t) or "版权所有" in t or "未经许可" in t or "著作权" in t:
        return True
    if ("没有填词" in t) or ("纯音乐" in t and "欣赏" in t):
        return True
    low = t.lower()
    if n_title and (low.startswith(n_title + " - ") or low.startswith(n_title + "-")):
        return True
    flat = re.sub(r"[\s\-_—–·•:：,.，。、!！?？()（）\[\]『』「」\"'“”‘’/\\|]", "", low)
    flat_title = re.sub(r"[\s\-_—–·•:：,.，。、!！?？()（）\[\]『』「」\"'“”‘’/\\|]", "", n_title)
    flat_artist = re.sub(r"\s+", "", n_artist)
    # 只过滤「歌名+歌手」连写的标题行；不能单独比较歌名——歌词里出现歌名（如
    # 《北京欢迎你》副歌整句就是歌名）不能被当成标题行删掉
    if flat_title and flat_artist and flat == flat_title + flat_artist:
        return True
    if n_title and n_artist and n_artist in low and ("-" in t or "—" in t) and len(t) <= 80:
        return True
    # 注意：不能按「以『/「开头」整行丢弃——很多歌词用引号写对白/台词
    # （如「初音ミクの消失」有 7 行「信じたものは、「歌いたい、「アリガトウ 等）；
    # 带引号的署名行（「作词：…」）由上面的 _is_credit 处理
    if "星曜计划" in t:
        return True
    # 纯符号占位行：QQ 对没有歌词的曲目会返回几行 "/"，以及 "..."、"♪"、"——" 等噪声行
    if not re.sub(r"[\s\-_—–－·•:：,.，。、!！?？()（）\[\]【】『』「」\"'“”‘’/\\|~～…♪♫★☆◆◇&+*=<>]", "", t):
        return True
    return False


# ── 逐字格式解析 ──────────────────────────────────────────────────────
# 两种逐字格式文本与时间的先后相反，不能混用同一个切片逻辑：
#   QQ QRC ：文本在前  `[行start,行dur]夜(18259,225)空(18484,349)…`
#   网易云 YRC：时间在前 `[行start,行dur](18010,420,0)夜(18430,270,0)空…`
# 每个词段原样使用自己的 (start,dur)，绝不把时长均分给多字来伪造逐字。
def parse_units(raw, title="", artist="", style="auto"):
    """返回 lines：[{"start","end","text","units":[{"text","start","end"}, ...]}]"""
    if not raw:
        return []
    text = _META_RE.sub("", raw)
    heads = list(_LINE_RE.finditer(text))
    n_title, n_artist = _norm(title), _norm(artist)
    out = []
    for i, m in enumerate(heads):
        start = int(m.group(1))
        dur = int(m.group(2))
        end = start + dur
        if start == 0 and end == 0:
            continue
        seg_end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body = text[m.end():seg_end].replace("\r", "").replace("\n", "")
        matches = list(_WORD_RE.finditer(body))
        units = []
        if matches:
            before_first = body[:matches[0].start()].strip()
            text_first = (style == "qrc") or (style == "auto" and bool(before_first))
            if text_first:
                # QRC：文本紧挨在所属时间戳前面
                prev = 0
                for wm in matches:
                    ws = int(wm.group(1))
                    wd = int(wm.group(2))
                    piece = body[prev:wm.start()]
                    prev = wm.end()
                    if not piece:
                        continue
                    units.append({"text": piece, "start": ws, "end": ws + wd})
            else:
                # YRC：时间戳在前，文本到下一个时间戳为止（末段到行尾）
                for j, wm in enumerate(matches):
                    ws = int(wm.group(1))
                    wd = int(wm.group(2))
                    nxt = matches[j + 1].start() if j + 1 < len(matches) else len(body)
                    piece = body[wm.end():nxt]
                    if not piece:
                        continue
                    units.append({"text": piece, "start": ws, "end": ws + wd})
        else:
            plain = body
            if plain:
                # 没有词段时间的行只能整行一个单元（不伪造逐字）
                units.append({"text": plain, "start": start, "end": end or start + 1})
        if not units:
            continue
        for k in range(len(units) - 1):
            a, b = units[k]["text"], units[k + 1]["text"]
            if a and b and a[-1].isascii() and a[-1].isalnum() and b[0].isascii() and b[0].isalnum():
                units[k]["text"] = a + " "
        line_text = "".join(u["text"] for u in units)
        if _is_junk(line_text, n_title, n_artist):
            continue
        if i == 0 and " - " in line_text:
            continue
        out.append({"start": start, "end": end, "text": line_text, "units": units})
    out.sort(key=lambda d: d["start"])
    return out



# ── 酷狗 KRC 逐字解析 ─────────────────────────────────────────────────
def _kg_decrypt(content):
    """KRC：base64 → 跳过 4 字节头（krc1）→ 16 字节循环 XOR → zlib inflate → UTF-8 文本。"""
    try:
        raw = base64.b64decode(content or "")
    except Exception:
        return ""
    if len(raw) < 8:
        return ""
    body = raw[4:] if raw[:4].lower() == b"krc1" else raw
    data = bytes(b ^ _KRC_KEY[i % 16] for i, b in enumerate(body))
    try:
        return zlib.decompress(data).decode("utf-8-sig", errors="replace")
    except Exception:
        return data.decode("utf-8", errors="replace")


def _krc_lang_map(raw):
    """解析 KRC 的 `[language:<base64>]` 元数据，返回 {行序号: 译文}。

    结构：{"content":[{"type":1,"lyricContent":[["译文"],...]},
                     {"type":0,"lyricContent":[["romaji ","syllable "],...]}]}
    type=1 是整行译文（与 KRC 所有带时间戳的原始行一一对应，含标题/制作信息行），
    type=0 是罗马音分词数组，不在这里使用。
    """
    m = re.search(r"\[language:([^\]]*)\]", raw or "")
    if not m or not m.group(1).strip():
        return {}
    try:
        data = json.loads(base64.b64decode(m.group(1).strip()).decode("utf-8-sig", "replace"))
    except Exception:
        return {}
    entries = data.get("content") if isinstance(data, dict) else None
    out = {}
    for ent in entries or []:
        if not isinstance(ent, dict):
            continue
        if str(ent.get("type", "1")) != "1":
            continue
        lc = ent.get("lyricContent")
        if not isinstance(lc, list):
            continue
        for i, item in enumerate(lc):
            if i in out:
                continue
            if isinstance(item, list):
                txt = " ".join(str(x).strip() for x in item if isinstance(x, str) and str(x).strip())
            elif isinstance(item, str):
                txt = item.strip()
            else:
                txt = ""
            if txt:
                out[i] = txt
    return out


def parse_krc(raw, title="", artist=""):
    """解析酷狗 KRC 明文：`[行起始ms,行时长ms]<词相对行首ms,词时长ms,0>词...`。

    同时读取 `[language:...]` 里的整行译文，挂到对应行的 `trans`（KRC 译文较全，
    之后可按文本匹配补到 QQ QRC / 网易云 YRC 等主歌词上）。
    """
    if not raw:
        return []
    n_title, n_artist = _norm(title), _norm(artist)
    lang_map = _krc_lang_map(raw)
    out = []
    first = True
    timed_idx = -1
    for line in raw.replace("\r\n", "\n").replace("\r", "\n").splitlines():
        m = _KRC_LINE_RE.match(line.strip())
        if not m:
            continue
        timed_idx += 1
        start, dur = int(m.group(1)), int(m.group(2))
        body = line.strip()[m.end():]
        if start == 0 and dur == 0:
            continue
        units, prev_end, prev_word_dur, seen_timed = [], 0, 0, False
        for wm in _KRC_WORD_RE.finditer(body):
            piece = wm.group(3)
            if not piece:
                continue
            off, wd = int(wm.group(1)), int(wm.group(2))
            solid = bool(piece.strip())
            if wd == 0 and solid and off == 0 and seen_timed and prev_end > 0:
                # 无时间残留字（如行尾「山」）：接在上一字后面（保留旧兜底）
                ws = prev_end
                we = ws + (prev_word_dur or 1)
            else:
                # KRC 的时间是「相对行首」的偏移：ws = off，绝对不能用 prev_end 累加。
                # 行首「女：」「男：」这类 0 时长标记占 0ms（不是把冒号拉长到行尾），
                # 否则后面的字整体被顶后几秒：首句没有逐字动画、第二句与第一句重叠一起亮。
                ws = off
                if wd > 0:
                    we = off + wd
                elif not solid:
                    # 空格等零时长词段只是时间点，不拉长、不推动后续字
                    we = off
                else:
                    # 实字但 KRC 给了 0 时长：瞬时字（1ms），不占后续时间
                    we = off + 1
            if solid and we > ws:
                prev_word_dur = we - ws
            if we > prev_end:
                prev_end = we
            if wd > 0:
                seen_timed = True
            units.append({"text": piece, "start": start + ws, "end": start + we})
        if not units:
            continue
        line_text = "".join(u["text"] for u in units)
        if _is_junk(line_text, n_title, n_artist):
            continue
        if first and " - " in line_text:
            first = False
            continue
        first = False
        item = {"start": start, "end": start + max(dur, prev_end),
                "text": line_text, "units": units}
        tr = lang_map.get(timed_idx, "")
        if tr and tr != line_text.strip():
            item["trans"] = tr
        out.append(item)
    out.sort(key=lambda d: d["start"])
    return out


# ── LRC 行级解析 ──────────────────────────────────────────────────────
def parse_lrc(raw, title="", artist=""):
    if not raw:
        return []
    n_title, n_artist = _norm(title), _norm(artist)
    entries = []
    for line in raw.splitlines():
        tags = list(_LRC_TAG_RE.finditer(line))
        if not tags:
            continue
        body = line[tags[-1].end():].strip()
        if not body:
            continue
        for m in tags:
            mm, ss, frac = int(m.group(1)), int(m.group(2)), m.group(3) or ""
            ms = mm * 60000 + ss * 1000
            if frac:
                ms += int(frac) * (10 if len(frac) == 2 else 100 if len(frac) == 1 else 1)
            entries.append((ms, body))
    entries.sort(key=lambda x: x[0])
    out = []
    seen = set()
    for idx, (ms, body) in enumerate(entries):
        if _is_junk(body, n_title, n_artist):
            continue
        if (ms, body) in seen:
            continue
        seen.add((ms, body))
        nxt = entries[idx + 1][0] if idx + 1 < len(entries) else ms + 5000
        end = max(ms + 500, nxt)
        out.append({"start": ms, "end": end, "text": body,
                    "units": [{"text": body, "start": ms, "end": end}]})
    return out


def parse_trans(raw):
    entries = []
    if not raw:
        return entries
    text = _META_RE.sub("", raw)
    if _LINE_RE.search(text):
        heads = list(_LINE_RE.finditer(text))
        for i, m in enumerate(heads):
            start = int(m.group(1))
            seg_end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
            body = text[m.end():seg_end].replace("\r", "").replace("\n", "")
            body = _WORD_RE.sub("", body).strip()
            if body:
                entries.append((start, body))
    else:
        for line in text.splitlines():
            tags = list(_LRC_TAG_RE.finditer(line))
            if not tags:
                continue
            body = line[tags[-1].end():].strip()
            if not body:
                continue
            for m in tags:
                mm, ss, frac = int(m.group(1)), int(m.group(2)), m.group(3) or ""
                ms = mm * 60000 + ss * 1000
                if frac:
                    ms += int(frac) * (10 if len(frac) == 2 else 100 if len(frac) == 1 else 1)
                entries.append((ms, body))
    entries.sort(key=lambda x: x[0])
    return entries


def attach_trans(lines, raw, tol_ms=1000.0):
    entries = parse_trans(raw) if isinstance(raw, str) else list(raw or [])
    if not lines or not entries:
        return 0
    added = 0
    for ms, text in entries:
        text = text.strip()
        if not text:
            continue
        best_i, best_d = -1, 1e9
        for i, ln in enumerate(lines):
            d = abs(ln["start"] - ms)
            if d < best_d:
                best_i, best_d = i, d
        if best_i < 0 or best_d > tol_ms:
            continue
        if not lines[best_i].get("trans"):
            lines[best_i]["trans"] = text
            added += 1
    return added


def merge_trans(dst_lines, src_lines, tol_ms=1000.0):
    if not dst_lines or not src_lines:
        return 0
    def mtxt(s):
        return re.sub(r"[\W_]+", "", (s or "").lower())
    dtexts = [(mtxt(l.get("text")), l) for l in dst_lines]
    used = set()
    added = 0
    for sl in src_lines:
        text = (sl.get("trans") or "").strip()
        if not text:
            continue
        stxt = mtxt(sl.get("text"))
        best_i, best_score = -1, 0.0
        if stxt:
            for i, (dt, dl) in enumerate(dtexts):
                if i in used or not dt or dl.get("trans"):
                    continue
                if dt == stxt or dt in stxt or stxt in dt:
                    score = 1.0
                else:
                    score = difflib.SequenceMatcher(None, stxt, dt).ratio()
                if score > best_score:
                    best_i, best_score = i, score
        if best_i >= 0 and best_score >= 0.72:
            dst_lines[best_i]["trans"] = text
            used.add(best_i)
            added += 1
    return added


def _has_trans(lines):
    return any((ln.get("trans") or "").strip() for ln in lines or [])


# ── AMLL TTML（Apple Music 逐字格式）解析与数据库获取 ─────────────────
TTML_MIRRORS = (
    "https://amll-ttml-db.gbclstudio.cn",
    "https://amlldb.bikonoo.com",
    "https://raw.githubusercontent.com/amll-dev/amll-ttml-db/refs/heads/main",
)
TTML_DIRS = {"qq": "qq-lyrics", "ne": "ncm-lyrics",
             "apple": "am-lyrics", "spotify": "spotify-lyrics"}


def _xml_local(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _xml_attr(el, name):
    for k, v in el.attrib.items():
        if k == name or k.endswith("}" + name):
            return v
    return None


def _ttml_time_ms(v):
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    try:
        if s.endswith("s") and ":" not in s:
            return float(s[:-1]) * 1000.0
        parts = s.split(":")
        if len(parts) == 1:
            return float(parts[0]) * 1000.0
        if len(parts) == 2:
            return int(parts[0]) * 60000.0 + float(parts[1]) * 1000.0
        if len(parts) == 3:
            return (int(parts[0]) * 3600000.0 + int(parts[1]) * 60000.0 +
                    float(parts[2]) * 1000.0)
    except Exception:
        return None
    return None


def _ttml_plain_text(el, skip_roles=("x-translation", "x-roman", "x-bg")):
    parts = []

    def walk(node):
        if node.text:
            parts.append(node.text)
        for ch in list(node):
            role = (_xml_attr(ch, "role") or "").lower()
            if role not in skip_roles:
                walk(ch)
            if ch.tail:
                parts.append(ch.tail)

    walk(el)
    return "".join(parts)


def _ttml_meta_lang(existing, lang, val):
    if not val:
        return existing
    prio = 0 if str(lang or "").lower().startswith("zh") else 1
    if existing is None or prio < existing[0]:
        return (prio, val)
    return existing


def _parse_ttml(xml_text, artist, title, source_id="", qq_id=""):
    if not xml_text or "<tt" not in xml_text[:2000]:
        return None
    try:
        root = ET.fromstring(xml_text.strip())
    except Exception:
        return None
    n_title, n_artist = _norm(title), _norm(artist)
    meta, agents = {}, []
    trans_map, roman_map = {}, {}

    for el in root.iter():
        tag = _xml_local(el.tag)
        if tag == "meta":
            k = _xml_attr(el, "key")
            v = _xml_attr(el, "value")
            if k and v is not None:
                meta[k] = v
        elif tag == "agent":
            aid = _xml_attr(el, "id")
            if aid:
                agents.append(str(aid))
        elif tag in ("translation", "transliteration"):
            lang = _xml_attr(el, "lang") or ""
            is_roman = tag == "transliteration"
            for node in el.iter():
                if _xml_local(node.tag) != "text":
                    continue
                key = _xml_attr(node, "for")
                if not key:
                    continue
                if is_roman:
                    val = " ".join(x.strip() for x in node.itertext() if x.strip())
                else:
                    val = "".join(node.itertext()).strip()
                if not val:
                    continue
                tgt = roman_map if is_roman else trans_map
                tgt[key] = _ttml_meta_lang(tgt.get(key), lang, val)

    main_agent = "v1" if "v1" in agents else (agents[0] if agents else "")
    body = None
    for el in root.iter():
        if _xml_local(el.tag) == "body":
            body = el
            break
    if body is None:
        return None

    lines = []

    def handle_line(p):
        key = _xml_attr(p, "key") or ""
        agent = _xml_attr(p, "agent") or ""
        main_units, bg_units = [], []
        pending = ["", ""]          # [main, bg]
        trans_parts, roman_parts = [], []

        def target_for(is_main):
            return main_units if is_main else bg_units

        def append_text(txt, is_main):
            if not txt:
                return
            if "\n" in txt or "\t" in txt or "\r" in txt:
                txt = re.sub(r"\s+", " ", txt)
            target = target_for(is_main)
            if not txt.strip():
                if target:
                    if not target[-1]["text"].endswith(" "):
                        target[-1]["text"] += " "
                else:
                    pending[0 if is_main else 1] += " "
                return
            if target:
                target[-1]["text"] += txt
            else:
                pending[0 if is_main else 1] += txt

        def walk(node, is_main):
            if node.text:
                append_text(node.text, is_main)
            for ch in list(node):
                role = (_xml_attr(ch, "role") or "").lower()
                if role == "x-translation":
                    txt = "".join(ch.itertext()).strip()
                    if txt:
                        trans_parts.append(txt)
                elif role == "x-roman":
                    txt = "".join(ch.itertext()).strip()
                    if txt:
                        roman_parts.append(txt)
                elif role == "x-bg":
                    before = len(bg_units)
                    walk(ch, False)
                    if len(bg_units) == before:
                        txt = "".join(ch.itertext()).strip()
                        s = _ttml_time_ms(_xml_attr(ch, "begin")) or 0
                        e = _ttml_time_ms(_xml_attr(ch, "end"))
                        if e is None:
                            e = s + 1000.0
                        bg_units.append({"text": txt, "start": s, "end": e})
                else:
                    b = _xml_attr(ch, "begin")
                    if b is not None:
                        s = _ttml_time_ms(b)
                        e = _ttml_time_ms(_xml_attr(ch, "end"))
                        if e is None:
                            dm = _ttml_time_ms(_xml_attr(ch, "dur"))
                            if dm is not None and s is not None:
                                e = s + dm
                        txt = _ttml_plain_text(ch)
                        if txt:
                            if pending[0 if is_main else 1]:
                                txt = pending[0 if is_main else 1] + txt
                                pending[0 if is_main else 1] = ""
                            if s is None:
                                s = 0.0
                            if e is None or e <= s:
                                e = s + 1.0
                            target_for(is_main).append(
                                {"text": txt, "start": round(s), "end": round(e)})
                    else:
                        # 无时间戳的普通 span：当作文本并入相邻词
                        txt = _ttml_plain_text(ch)
                        if txt:
                            append_text(txt, is_main)
                tail = ch.tail
                if tail:
                    if role in ("x-translation", "x-roman"):
                        if tail.strip():
                            append_text(tail, is_main)
                    else:
                        append_text(tail, is_main)

        walk(p, True)
        pstart = _ttml_time_ms(_xml_attr(p, "begin"))
        pend = _ttml_time_ms(_xml_attr(p, "end"))
        if pend is None:
            dm = _ttml_time_ms(_xml_attr(p, "dur"))
            if dm is not None and pstart is not None:
                pend = pstart + dm

        def clean_units(units, ls=None, le=None):
            raw = []
            for u in units:
                t = u["text"].replace("\t", " ")
                if not t:
                    continue
                s = max(0, int(u["start"]))
                e = max(s + 1, int(u["end"]))
                raw.append({"text": t, "start": s, "end": e})
            if not raw:
                return []
            line_s = int(round(ls)) if ls is not None else None
            line_e = int(round(le)) if le is not None else None
            prev_end = line_s
            out = []
            for i, u in enumerate(raw):
                s, e = u["start"], u["end"]
                bad = ((line_s is not None and s < line_s)
                       or e <= s
                       or (line_s is not None and line_s > 100 and s == 0 and e <= 1)
                       or (line_e is not None and s >= line_e))
                if bad:
                    ns = prev_end if prev_end is not None else (line_s if line_s is not None else s)
                    ne = line_e if (line_e is not None and line_e > ns) else ns + 1
                    for nxt in raw[i + 1:]:
                        if nxt["start"] > ns and (line_e is None or nxt["start"] < line_e):
                            ne = min(ne, nxt["start"])
                            break
                    s, e = ns, max(ns + 1, ne)
                out.append({"text": u["text"], "start": s, "end": e})
                prev_end = max(prev_end or 0, e)
            out[0]["text"] = out[0]["text"].lstrip()
            out[-1]["text"] = out[-1]["text"].rstrip()
            return [u for u in out if u["text"]]

        main_units = clean_units(main_units, pstart, pend)
        bg_units = clean_units(bg_units)

        if not main_units and not bg_units:
            plain = re.sub(r"\s+", " ", _ttml_plain_text(p)).strip()
            if plain and pstart is not None:
                ps = round(pstart)
                pe = round(pend) if pend is not None else ps + 5000
                main_units = [{"text": plain, "start": ps, "end": max(ps + 1, pe)}]

        trans = " ".join(dict.fromkeys(trans_parts)).strip()
        if not trans and key and key in trans_map:
            trans = trans_map[key][1]
        roman = " ".join(dict.fromkeys(roman_parts)).strip()
        if not roman and key and key in roman_map:
            roman = roman_map[key][1]

        duet = bool(agent and main_agent and agent != main_agent)
        if main_units:
            main_text = "".join(u["text"] for u in main_units)
            if not _is_junk(main_text, n_title, n_artist):
                ps = round(pstart) if pstart is not None else main_units[0]["start"]
                pe = round(pend) if pend is not None else max(u["end"] for u in main_units)
                pe = max(pe, main_units[-1]["end"], ps + 1)
                lines.append({"start": ps, "end": pe, "text": main_text,
                              "units": main_units, "trans": trans, "rom": roman,
                              "duet": duet, "bg": False})
        if bg_units:
            bg_text = "".join(u["text"] for u in bg_units)
            if bg_text:
                bs = bg_units[0]["start"]
                be = max(bg_units[-1]["end"], bs + 1)
                lines.append({"start": bs, "end": be, "text": bg_text,
                              "units": bg_units, "trans": "", "rom": "",
                              "duet": False, "bg": True})

    for p in body.iter():
        if _xml_local(p.tag) == "p":
            handle_line(p)
    if not lines:
        return None
    artists = []
    if meta.get("artists"):
        artists = [x.strip() for x in re.split(r"[/,、&]", meta.get("artists") or "") if x.strip()]
    doc = _doc("ttml", 4, "AMLL TTML", artist, title, lines,
               qq_id=qq_id, source_id=source_id, artists=artists)
    if meta.get("ttmlAuthorGithubLogin"):
        doc["ttml_author"] = meta.get("ttmlAuthorGithubLogin")
    if meta.get("musicName"):
        doc["ttml_name"] = meta.get("musicName")
    return doc


def _http_ttml(url, timeout=2.5):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(2_000_000)
        if b"<tt" not in data[:2000]:
            return None
        return data.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return "MISS" if exc.code == 404 else None
    except Exception:
        return None


def _amll_fetch_ttml(site, cid, artist, title, source_id="", qq_id=""):
    folder = TTML_DIRS.get(str(site or "").lower())
    cid = str(cid or "").strip()
    if not folder or not cid:
        return None
    path = f"{folder}/{urllib.parse.quote(cid)}.ttml"
    for i, base in enumerate(TTML_MIRRORS):
        res = _http_ttml(f"{base}/{path}", timeout=2.5 if i == 0 else 3.5)
        if res == "MISS":
            return None
        if res:
            doc = _parse_ttml(res, artist, title,
                              source_id=source_id or (cid if site == "ne" else ""),
                              qq_id=qq_id or (cid if site == "qq" else ""))
            if doc and doc.get("lines"):
                return doc
    return None


# ── 搜索候选评分 ──────────────────────────────────────────────────────
_VER_RE = re.compile(
    r"(?:(?<![a-z])(?:dj|remix|mix|live|cover|instrumental|demo)(?![a-z])"
    r"|加速|减速|倍速|伴奏|纯音乐|钢琴|吉他|现场|演唱会|音乐会|巡演|音乐节|"
    r"翻唱|女声|男声|童声|甜妹|台妹|抒情|欢快|烟嗓|戏腔|方言|河南话|粤语|"
    r"片段|铃声|串烧|完整版|新版|旧版|原版|官方版|重置|重制|版)", re.I)


def _artist_aliases(text):
    out = []
    for p in re.split(r"\s*(?:/|、|,|，|&|\bfeat\.?\b|\bft\.?\b|\bwith\b|\bvs\.?\b)\s*",
                      text or "", flags=re.I):
        p = _norm(p)
        if not p:
            continue
        out.append(p)
        base = _strip_parens(p)
        if base and base != p:
            out.append(base)
    return out


def _pick_best(items, artist, title, duration_s=0):
    """候选评分：歌名优先 > 时长 > 歌手（相对权重 0.66 / 0.28 / 0.06）。

    - 歌名：规范化相似度（含去括号兜底），<0.4 或版本不符直接淘汰；
    - 时长：与目标差 <=2s 满分，之后线性衰减（窗口为时长的 12%，夹在 6~20s），
      候选缺时长或未知目标时长给中性分 0.5；
    - 歌手：只作末位加权（平手/微小时区分），不再能压过歌名或时长；
    - 防串台：歌手完全对不上（相似度 <0.34）时，只有「歌名几乎一致 + 时长差 <=3s」
      才放行（例如 Spotify 的 Silk Ye vs QQ/网易云的 七叔（叶泽浩）），其余淘汰。
    """
    nt, ntp = _norm(title), _base_title(_norm(title))
    na_parts = _artist_aliases(artist)
    qver = bool(_VER_RE.search(nt))
    dur0 = float(duration_s or 0)
    span = max(6.0, min(20.0, dur0 * 0.12)) if dur0 > 0 else 18.0
    best, best_score = None, -1.0
    for it in items or []:
        if not isinstance(it, dict):
            continue
        name = _norm(it.get("name"))
        if not name:
            continue
        cver = bool(_VER_RE.search(name))
        if cver and not qver:
            continue
        base_name = _base_title(name)
        title_sim = difflib.SequenceMatcher(None, nt, name).ratio()
        if ntp:
            title_sim = max(title_sim, difflib.SequenceMatcher(None, ntp, base_name).ratio())
        if title_sim < 0.4:
            continue
        if qver and not cver:
            title_sim -= 0.25
        exact_name = (name == nt) or (bool(ntp) and base_name == ntp) or title_sim >= 0.92

        gap = None
        dur_sim = 0.5
        if dur0 > 0:
            try:
                d = float(it.get("duration") or 0)
            except Exception:
                d = 0.0
            if d > 0:
                gap = abs(d - dur0)
                dur_sim = max(0.0, min(1.0, 1.0 - max(0.0, gap - 2.0) / span))

        singers = it.get("singer") or []
        singer_list = singers if isinstance(singers, list) else [str(singers)]
        aliases = []
        for s in singer_list:
            aliases.extend(_artist_aliases(str(s)))
        artist_sim = 0.5
        if na_parts and aliases:
            artist_sim = 0.0
            for q in na_parts:
                for s in aliases:
                    sim = difflib.SequenceMatcher(None, q, s).ratio()
                    if sim > artist_sim:
                        artist_sim = sim
            if artist_sim < 0.34:
                if not (exact_name and gap is not None and gap <= 3.0):
                    continue

        score = 0.66 * title_sim + 0.28 * dur_sim + 0.06 * artist_sim
        if score > best_score:
            best, best_score = it, score
    return best if best_score >= 0.55 else None


# ── 源 1：QQ 音乐（QRC 逐字，失败降级 LRC）───────────────────────────
def _qq_search_items(artist, title, duration_s=0):
    queries = []
    base_title = _base_title(title) or title
    for q in (f"{title} {artist}".strip(), f"{base_title} {artist}".strip()):
        if q and q not in queries:
            queries.append(q)
    items, seen = [], set()

    def collect(q):
        keyword = urllib.parse.quote(q)
        j1 = _http_json(f"{QQ_API}?keyword={keyword}&limit=15&type=json", timeout=8.0)
        data = (j1 or {}).get("data") if isinstance(j1, dict) else None
        got = data.get("items") if isinstance(data, dict) else data
        for it in got or []:
            if not isinstance(it, dict):
                continue
            key = str(it.get("mid") or it.get("id") or "")
            if not key or key in seen:
                continue
            seen.add(key)
            items.append(it)

    for q in queries:
        collect(q)
    if _pick_best(items, artist, title, duration_s) is None:
        # 搜索里歌手带括号别名时（如 刀酱（张萌）），用别名再搜一次常能翻出原版
        na_parts = _artist_aliases(artist)
        aliases = []
        for it in items:
            singers = it.get("singer") or []
            if not isinstance(singers, list):
                singers = [singers]
            for sname in singers:
                for raw in re.findall(r"[（(]([^）)]+)[）)]", str(sname)):
                    for a in _artist_aliases(raw):
                        if len(a) >= 2 and a not in aliases and a not in na_parts:
                            aliases.append(a)
        for a in aliases[:2]:
            collect(f"{base_title} {artist} {a}".strip())
    return items


def _qq_musicu_doc(sid, artist, title, song_id="", singers=None):
    """QQ 官方 musicu 歌词接口（oiapi 失败时的备用；返回 base64 LRC）。"""
    payload = {
        "comm": {"ct": 24, "cv": 1003006, "v": 1003006, "uin": 0},
        "req": {
            "module": "music.musichallSong.PlayLyricInfo",
            "method": "GetPlayLyricInfo",
            "param": {
                "songMID": str(sid),
                "songID": int(song_id or 0),
                "format": 0, "crypt": 0, "trans": 0,
            },
        },
    }
    h = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json",
         "Referer": "https://y.qq.com/"}
    j = _http_json(QQ_MUSICU, timeout=6.0, headers=h,
                   data=json.dumps(payload).encode("utf-8"))
    if not isinstance(j, dict):
        note(f"[lyric:qq] musicu 请求失败 id={sid}")
        return None
    req = j.get("req") or {}
    data = req.get("data") or {}
    rcode = req.get("code")
    raw_b64 = data.get("lyric") or ""
    if not raw_b64:
        note(f"[lyric:qq] musicu 无歌词 id={sid} songID={song_id or 0} code={rcode}")
        return None
    try:
        raw = base64.b64decode(raw_b64).decode("utf-8", errors="replace")
    except Exception:
        raw = ""
    lines = parse_lrc(raw, title=title, artist=artist)
    if not lines:
        note(f"[lyric:qq] musicu 歌词解析为空 id={sid} len={len(raw)}")
        return None
    trans = ""
    tb64 = data.get("trans") or ""
    if tb64:
        try:
            trans = base64.b64decode(tb64).decode("utf-8", errors="replace")
        except Exception:
            trans = ""
    attach_trans(lines, trans)
    arts = [s for s in (singers or []) if s] or None
    note(f"[lyric:qq] musicu 命中 id={sid} {len(lines)}行")
    return _doc("lrc", 1, "QQ LRC", artist, title, lines, qq_id=str(sid), artists=arts)


def _qq_doc_for_ids(ids, artist, title, singers=None, duration_s=0, song_id=None):
    fallback = None
    truncated = None
    for sid in ids:
        ttml = _amll_fetch_ttml("qq", sid, artist, title, qq_id=sid)
        if ttml and ttml.get("lines"):
            return ttml
        j2 = _http_json(f"{QQ_API}?id={urllib.parse.quote(sid)}&format=qrc&type=json", timeout=8.0)
        if not isinstance(j2, dict) or j2.get("code") != 1:
            code = j2.get("code") if isinstance(j2, dict) else "net"
            msg = (j2.get("message") or "") if isinstance(j2, dict) else ""
            note(f"[lyric:qq] oiapi 失败 id={sid} code={code} {msg}".strip())
            doc2 = _qq_musicu_doc(sid, artist, title, song_id or "", singers)
            if doc2:
                return doc2
            continue
        payload = j2.get("data")
        if not isinstance(payload, dict):
            continue
        raw = payload.get("content") or payload.get("lyric") or ""
        if not raw:
            b64 = payload.get("base64") or payload.get("basr64") or ""
            if b64:
                try:
                    raw = base64.b64decode(b64).decode("utf-8", errors="replace")
                except Exception:
                    raw = ""
        if not raw:
            continue
        trans = payload.get("trans") or payload.get("trans_content") or ""
        if isinstance(trans, dict):
            trans = trans.get("content") or trans.get("lyric") or ""
        fmt = str(payload.get("format") or "").lower()
        singers = singers or []
        arts = singers if isinstance(singers, list) else [str(singers)]
        if fmt == "qrc":
            lines = parse_units(raw, title=title, artist=artist, style="qrc")
            if lines:
                # QQ 双语 QRC 会把每句的译文作为紧邻的独立「正文行」返回（原文-译文-原文-译文）；
                # 复用译文折叠逻辑合并到原文行的 trans，避免译文同时以大字歌词行重复显示
                lines, _bifolded = _kw_fold_trans_lines(lines)
                attach_trans(lines, trans)
                doc = _doc("qrc", 3, "QQ QRC", artist, title, lines, qq_id=sid, artists=arts)
                try:
                    dur_ms = float(duration_s or 0) * 1000.0
                    last_end = max(int(ln.get("end") or 0) for ln in lines)
                except Exception:
                    dur_ms, last_end = 0.0, 0
                if dur_ms > 30000.0 and last_end < dur_ms * 0.55:
                    # 明显只有前段（试听/片段）的 QRC，降级不冒充整首
                    doc["incomplete"] = True
                    if truncated is None:
                        truncated = doc
                    continue
                return doc
        else:
            lines = parse_lrc(raw, title=title, artist=artist)
            if lines and fallback is None:
                attach_trans(lines, trans)
                fallback = _doc("lrc", 1, "QQ LRC", artist, title, lines, qq_id=sid, artists=arts)
    if fallback is None and truncated is None:
        note(f"[lyric:qq] 无可用歌词 ids={ids} | {artist} - {title}")
    return fallback or truncated


def _qq_fetch(artist, title, duration_s):
    items = _qq_search_items(artist, title, duration_s)
    cand = _pick_best(items, artist, title, duration_s)
    if not cand:
        note(f"[lyric:qq] 搜索无合格候选 items={len(items)} | {artist} - {title}")
        return None
    # 优先 mid：实测同一首歌 mid 的 QRC 请求明显更快，部分曲目数字 id 还会返回 -3
    ids = []
    for v in (cand.get("mid"), cand.get("id")):
        if v and str(v) not in ids:
            ids.append(str(v))
    return _qq_doc_for_ids(ids, artist, title, cand.get("singer"), duration_s,
                           song_id=cand.get("id"))


# ── 源 2：网易云（YRC 逐字 / LRC 行级）────────────────────────────────
def _ne_by_id(sid, artist, title, singers=None):
    ttml = _amll_fetch_ttml("ne", sid, artist, title, source_id=str(sid))
    if ttml and ttml.get("lines"):
        return ttml
    j2 = _http_json(
        f"https://music.163.com/api/song/lyric?id={sid}"
        f"&lv=0&kv=0&tv=0&rv=0&yv=0&ytv=0&yrv=0&cp=1",
        headers={"Referer": "https://music.163.com/"})
    if not isinstance(j2, dict):
        note(f"[lyric:ne] 歌词接口请求失败 id={sid}")
        return None
    tlyric = (j2.get("tlyric") or {}).get("lyric") or ""
    ytlrc = (j2.get("ytlrc") or {}).get("lyric") or ""
    yrc = (j2.get("yrc") or {}).get("lyric") or ""
    arts = list(singers or [])
    if yrc:
        lines = parse_units(yrc, title=title, artist=artist, style="yrc")
        if lines:
            if ytlrc:
                attach_trans(lines, ytlrc)
                if tlyric:
                    # ytlrc 常缺行（只标部分句），tlyric 覆盖更全；只补空缺、紧容差防错挂
                    attach_trans(lines, tlyric, tol_ms=800.0)
            else:
                attach_trans(lines, tlyric)
            return _doc("yrc", 2, "网易云 YRC", artist, title, lines, source_id=sid, artists=arts)
    lrc = (j2.get("lrc") or {}).get("lyric") or ""
    lines = parse_lrc(lrc, title=title, artist=artist)
    if lines:
        attach_trans(lines, tlyric)
        return _doc("lrc", 1, "网易云 LRC", artist, title, lines, source_id=sid, artists=arts)
    note(f"[lyric:ne] id={sid} 无歌词(lrc/yrc 均为空)")
    return None


def _ne_search_songs(artist, title, limit=10):
    """歌名+歌手 搜不到时补一次只搜歌名：海外艺名（如 Silk Ye）在网易云可能是中文名（七叔）。"""
    base = _base_title(title) or title
    queries = []
    for q in (f"{title} {artist}".strip(), f"{base} {artist}".strip(),
              f"{base}".strip(), f"{title}".strip()):
        if q and q not in queries:
            queries.append(q)
    songs, seen = [], set()
    for q in queries:
        j = _http_json(f"https://music.163.com/api/search/get?s={urllib.parse.quote(q)}"
                       f"&type=1&limit={limit}",
                       headers={"Referer": "https://music.163.com/"})
        got = (((j or {}).get("result") or {}).get("songs") or []) if isinstance(j, dict) else []
        for it in got:
            if not isinstance(it, dict):
                continue
            sid = it.get("id")
            if sid in seen:
                continue
            seen.add(sid)
            songs.append(it)
        # 第一轮就命中「歌名一致 + 歌手对得上」就不再补搜歌名，省一次请求
        nt, ntp = _norm(title), _base_title(_norm(title))
        na = _artist_aliases(artist)
        for it in got:
            if not isinstance(it, dict):
                continue
            nm = _norm(it.get("name"))
            if not (nm == nt or (ntp and _base_title(nm) == ntp)):
                continue
            arts = []
            for a in (it.get("artists") or []):
                if isinstance(a, dict):
                    arts.extend(_artist_aliases(a.get("name")))
            if na and arts and any(
                    difflib.SequenceMatcher(None, q, x).ratio() >= 0.5
                    for q in na for x in arts):
                return songs
    return songs


def _netease_fetch(artist, title, duration_s):
    songs = _ne_search_songs(artist, title, 10)
    cands = []
    for s in songs:
        if not isinstance(s, dict):
            continue
        cands.append({"name": s.get("name"),
                      "singer": [a.get("name", "") for a in (s.get("artists") or [])
                                 if isinstance(a, dict)],
                      "duration": (s.get("duration") or 0) / 1000.0})
    cand = _pick_best(cands, artist, title, duration_s)
    if not cand:
        note(f"[lyric:ne] 搜索无合格候选 songs={len(songs)} | {artist} - {title}")
        return None
    same = [s for s in songs if isinstance(s, dict) and s.get("name") == cand.get("name")]
    if not same:
        return None
    try:
        same.sort(key=lambda s: abs((s.get("duration") or 0) / 1000.0 - float(duration_s or 0)))
    except Exception:
        pass
    for s in same:
        sid = s.get("id")
        if not sid:
            continue
        doc = _ne_by_id(sid, artist, title, cand.get("singer"))
        if doc and doc.get("lines"):
            return doc
    note(f"[lyric:ne] 命中候选 '{cand.get('name')}' 但歌词接口均无内容 | {artist} - {title}")
    return None


# ── 源 3：LRCLIB（行级兜底）───────────────────────────────────────────
def _lr_rows(artist, title):
    rows, seen = [], set()
    for t in dict.fromkeys([_base_title(title), title]):
        if not t:
            continue
        u = ("https://lrclib.net/api/search?artist_name=" + urllib.parse.quote(artist) +
             "&track_name=" + urllib.parse.quote(t))
        j = _http_json(u, headers={"User-Agent": UA})
        if isinstance(j, list):
            for r in j:
                if not isinstance(r, dict):
                    continue
                rid = r.get("id") or (r.get("trackName"), r.get("artistName"), r.get("duration"))
                if rid in seen:
                    continue
                seen.add(rid)
                rows.append(r)
        if rows:
            break
    return rows


def _lr_parse(row, artist, title):
    if not isinstance(row, dict) or not row.get("syncedLyrics"):
        return None
    lines = parse_lrc(row.get("syncedLyrics") or "", title=title, artist=artist)
    if not lines:
        return None
    doc = _doc("lrc", 1, "LRCLIB", artist, title, lines, source_id=str(row.get("id") or ""))
    if row.get("trackName"):
        doc["artists"] = [str(row.get("artistName") or "")]
    return doc


def _lrclib_fetch(artist, title, duration_s):
    rows = _lr_rows(artist, title)
    best, best_gap = None, 1e9
    for r in rows:
        if not isinstance(r, dict) or not r.get("syncedLyrics"):
            continue
        try:
            gap = abs(float(r.get("duration") or 0) - float(duration_s or 0))
        except Exception:
            gap = 0.0
        if gap < best_gap:
            best, best_gap = r, gap
    if best:
        return _lr_parse(best, artist, title)
    note(f"[lyric:lr] 无匹配逐行歌词 rows={len(rows)} | {artist} - {title}")
    return None


# ── 源 4：酷狗音乐（KRC 逐字，降级 LRC）────────────────────────────────
def _kg_artists(text):
    return [x for x in re.split(r"\s*[、/,&]\s*", str(text or "")) if x]


def _kg_search_items(artist, title, duration_s=0):
    """酷狗歌曲搜索：返回带 hash 的条目（duration 单位秒）。"""
    title = str(title or "")
    artist = str(artist or "")
    base_title = _base_title(title) or title
    queries = []
    for q in (f"{artist} {title}".strip(), f"{title} {artist}".strip(),
              f"{artist} {base_title}".strip()):
        if q and q not in queries:
            queries.append(q)
    items, seen = [], set()

    def collect(q):
        j = _http_json(f"{KG_SEARCH}?format=json&keyword={urllib.parse.quote(q)}"
                       f"&page=1&pagesize=10&showtype=1", timeout=6.0)
        info = ((j or {}).get("data") or {}).get("info") if isinstance(j, dict) else None
        for it in info or []:
            if not isinstance(it, dict):
                continue
            h = str(it.get("hash") or "")
            if not h or h in seen:
                continue
            seen.add(h)
            try:
                dur = float(it.get("duration") or 0)
            except Exception:
                dur = 0.0
            if dur > 1000:            # 个别返回毫秒
                dur /= 1000.0
            singers = _kg_artists(it.get("singername"))
            items.append({"name": str(it.get("songname") or it.get("filename") or ""),
                          "singer": singers, "duration": dur, "hash": h,
                          "album": str(it.get("album_name") or ""),
                          "album_id": str(it.get("album_id") or "")})

    for q in queries:
        try:
            collect(q)
        except Exception:
            pass
        if _pick_best(items, artist, title, duration_s):
            break
    return items


def _kg_download(cid, accesskey):
    """下载歌词：先 KRC 逐字，失败回退 LRC 行级。返回 (文本, "krc"|"lrc"|None)。"""
    q = (f"ver=1&client=pc&id={urllib.parse.quote(str(cid))}"
         f"&accesskey={urllib.parse.quote(str(accesskey))}&charset=utf8")
    jk = _http_json(f"{KG_DL_API}?{q}&fmt=krc", timeout=6.0)
    if isinstance(jk, dict) and jk.get("status") == 200 and jk.get("content"):
        text = _kg_decrypt(jk.get("content"))
        if text and _KRC_LINE_RE.search(text):
            return text, "krc"
    jl = _http_json(f"{KG_DL_API}?{q}&fmt=lrc", timeout=6.0)
    if isinstance(jl, dict) and jl.get("status") == 200 and jl.get("content"):
        try:
            text = base64.b64decode(jl.get("content") or "").decode("utf-8-sig", errors="replace")
        except Exception:
            text = ""
        if text and _LRC_TAG_RE.search(text):
            return text, "lrc"
    return "", None


def _krc_plain_text(raw):
    """把 KRC 正文的词拼成纯文本（去掉 <off,dur,0> 标记），用于识别「纯音乐，请欣赏」占位词。"""
    return "".join(m.group(3) for m in _KRC_WORD_RE.finditer(raw or ""))


def _is_instrumental_text(text):
    """纯音乐占位歌词：酷狗对纯音乐曲目会返回「纯音乐，请欣赏」（有的带逗号/换行）。"""
    t = str(text or "")
    return ("纯音乐" in t and ("欣赏" in t or "请" in t)) or ("没有填词" in t)


def _kg_by_hash(h, artist, title, singers=None, duration_s=0):
    """按酷狗歌曲 hash 取歌词（krcs 候选表 → 优先 KRC 逐字，降级 LRC）。
    若 hash 对应的歌词是「纯音乐，请欣赏」占位行，返回带 instrumental=True 的空行 doc，
    调用方据此判定「纯音乐」而不是回退去按歌名搜出别的版本的歌词。"""
    h = str(h or "").strip()
    if not h:
        return None
    d_ms = int(round(float(duration_s or 0) * 1000.0))
    j = _http_json(f"{KG_LRC_API}?ver=1&man=yes&client=mobi&keyword=&duration={d_ms}"
                   f"&hash={urllib.parse.quote(h)}", timeout=6.0)
    cands = j.get("candidates") if isinstance(j, dict) else None
    norm = []
    for c in cands or []:
        if not isinstance(c, dict) or not c.get("id") or not c.get("accesskey"):
            continue
        try:
            cdur = float(c.get("duration") or 0) / 1000.0
        except Exception:
            cdur = 0.0
        norm.append({"name": str(c.get("song") or ""),
                     "singer": _kg_artists(c.get("singer")),
                     "duration": cdur, "_c": c})
    if not norm:
        note(f"[lyric:kg] 无歌词候选 hash={h} | {artist} - {title}")
        return None
    norm.sort(key=lambda x: -float(x["_c"].get("score") or 0))
    pick = _pick_best(norm, artist, title, duration_s)
    order = ([pick] if pick else []) + [x for x in norm if x is not pick]
    arts = list(singers) if isinstance(singers, list) else ([str(singers)] if singers else [])
    if not arts:
        arts = [artist] if artist else []
    for item in order[:4]:
        c = item["_c"]
        text, fmt = _kg_download(c.get("id"), c.get("accesskey"))
        instr = False
        if fmt == "krc":
            lines = parse_krc(text, title=title, artist=artist)
            if lines:
                return _doc("krc", 3, "酷狗 KRC", artist, title, lines,
                            source_id=h, artists=arts)
            instr = _is_instrumental_text(_krc_plain_text(text))
        elif fmt == "lrc":
            lines = parse_lrc(text, title=title, artist=artist)
            if lines:
                return _doc("lrc", 2, "酷狗 LRC", artist, title, lines,
                            source_id=h, artists=arts)
            instr = _is_instrumental_text(text)
        if instr:
            d = _doc("krc" if fmt == "krc" else "lrc", 3 if fmt == "krc" else 2,
                     "酷狗 KRC" if fmt == "krc" else "酷狗 LRC",
                     artist, title, [], source_id=h, artists=arts)
            d["instrumental"] = True
            return d
    note(f"[lyric:kg] 候选均无可用歌词 hash={h} cands={len(norm)} | {artist} - {title}")
    return None


def _kg_fetch(artist, title, duration_s):
    items = _kg_search_items(artist, title, duration_s)
    cand = _pick_best(items, artist, title, duration_s) if items else None
    if not cand:
        note(f"[lyric:kg] 搜索无合格候选 items={len(items)} | {artist} - {title}")
        return None
    return _kg_by_hash(cand.get("hash"), artist, title, cand.get("singer"), duration_s)


# ── 源 5：酷我（行级 LRC）────────────────────────────────────────────
def _split_singers(text):
    return [x for x in re.split(r"\s*[、/,，]\s*", str(text or "")) if x]


def _kw_search_items(artist, title, duration_s=0):
    """酷我搜索（返回 Python repr 风格文本，需 ast 解析）；duration 单位秒。"""
    title, artist = str(title or ""), str(artist or "")
    base_title = _base_title(title) or title
    queries = []
    for q in (f"{title} {artist}".strip(), f"{artist} {title}".strip(),
              f"{base_title} {artist}".strip()):
        if q and q not in queries:
            queries.append(q)
    items, seen = [], set()

    def collect(q):
        u = (f"{KW_SEARCH}?client=kt&all={urllib.parse.quote(q)}&pn=0&rn=10"
             f"&vipver=1&show_copyright_off=1&encoding=utf8&rformat=json&mobi=1")
        raw = _http_raw(u, timeout=6.0).decode("utf-8", "replace").strip().lstrip("\ufeff")
        a, b = raw.find("{"), raw.rfind("}")
        if a < 0 or b <= a:
            return
        try:
            j = ast.literal_eval(html.unescape(raw[a:b + 1]))
        except Exception:
            return
        for it in (j.get("abslist") or []) if isinstance(j, dict) else []:
            if not isinstance(it, dict):
                continue
            rid = str(it.get("MUSICRID") or "").split("_")[-1] or str(it.get("DC_TARGETID") or "")
            if not rid or rid in seen:
                continue
            seen.add(rid)
            name = re.sub(r"\s+", " ", str(it.get("SONGNAME") or "").replace("\xa0", " ")).strip()
            if not name:
                continue
            try:
                dur = float(it.get("DURATION") or 0)
            except Exception:
                dur = 0.0
            items.append({"name": name, "singer": _split_singers(it.get("ARTIST")),
                          "duration": dur, "rid": rid,
                          "album": str(it.get("ALBUM") or "").strip()})

    for q in queries:
        try:
            collect(q)
        except Exception:
            pass
        if _pick_best(items, artist, title, duration_s):
            break
    return items


_KW_KANA_RE = re.compile(r"[\u3040-\u30ff\u31f0-\u31ff\uac00-\ud7af]")
_KW_CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
_KW_LATIN_RE = re.compile(r"[A-Za-z]")


def _kw_is_translation_of(orig, trans):
    """酷我对带译文的歌词会把「原文行」和「独立译文行」拆成两条返回（译文行紧跟原文行）。
    通过文字判断后一条是不是前一条的译文：日语/韩语原文→中文译文，或纯拉丁字母原文→中文译文；
    中文原文（酷我常见）不做配对，避免把正常歌词行误当译文吞掉。"""
    o, t = (orig or "").strip(), (trans or "").strip()
    if not o or not t or o == t:
        return False
    o_kana, t_kana = bool(_KW_KANA_RE.search(o)), bool(_KW_KANA_RE.search(t))
    o_cjk, t_cjk = bool(_KW_CJK_RE.search(o)), bool(_KW_CJK_RE.search(t))
    o_lat = bool(_KW_LATIN_RE.search(o))
    if o_kana and t_cjk and not t_kana:
        return True
    if o_lat and not o_cjk and t_cjk and not t_kana:
        return True
    return False


def _kw_fold_trans_lines(lines):
    """把酷我「原文行 + 紧随其后的独立译文行」折叠为原文行的 trans，并删掉多余的译文行。
    判定还要求译文行的时间紧贴原文行结束（或与原文同时间），避免误伤正常双语歌词。"""
    out, folded = [], 0
    i, n = 0, len(lines or [])
    while i < n:
        cur = lines[i]
        if i + 1 < n:
            nxt = lines[i + 1]
            same_or_follow = (abs((nxt.get("start") or 0) - (cur.get("end") or 0)) <= 400
                              or abs((nxt.get("start") or 0) - (cur.get("start") or 0)) <= 200)
            if same_or_follow and _kw_is_translation_of(cur.get("text"), nxt.get("text")):
                if not (cur.get("trans") or "").strip():
                    cur["trans"] = (nxt.get("text") or "").strip()
                cur["end"] = max(cur.get("end") or 0, nxt.get("end") or 0)
                folded += 1
                out.append(cur)
                i += 2
                continue
        out.append(cur)
        i += 1
    for j, ln in enumerate(out):
        nxt_start = out[j + 1].get("start") if j + 1 < len(out) else None
        if nxt_start is not None and nxt_start > (ln.get("start") or 0):
            ln["end"] = nxt_start
    return out, folded


def _kw_by_rid(rid, artist, title, singers=None):
    rid = str(rid or "").strip()
    if not rid:
        return None
    j = _http_json(f"{KW_LYRICS}?musicId={urllib.parse.quote(rid)}", timeout=6.0,
                   headers={"Referer": "https://m.kuwo.cn/"})
    lr = ((j.get("data") or {}).get("lrclist") if isinstance(j, dict) and isinstance(j.get("data"), dict) else None) or []
    rows = []
    for e in lr:
        if not isinstance(e, dict):
            continue
        txt = str(e.get("lineLyric") or "").strip()
        if not txt:
            continue
        try:
            ms = int(round(float(e.get("time") or 0) * 1000.0))
        except Exception:
            continue
        mm, rest = divmod(max(0, ms), 60000)
        ss, msec = divmod(rest, 1000)
        rows.append(f"[{mm:02d}:{ss:02d}.{msec // 10:02d}]{txt}")
    lines = parse_lrc("\n".join(rows), title=title, artist=artist) if rows else []
    if lines:
        lines, _folded = _kw_fold_trans_lines(lines)
    if not lines:
        note(f"[lyric:kw] 无可用歌词 rid={rid} lrclist={len(lr)} | {artist} - {title}")
        return None
    arts = list(singers) if isinstance(singers, list) else ([str(singers)] if singers else [])
    if not arts:
        arts = [artist] if artist else []
    return _doc("lrc", 2, "酷我 LRC", artist, title, lines, source_id=rid, artists=arts)


def _kw_fetch(artist, title, duration_s):
    items = _kw_search_items(artist, title, duration_s)
    cand = _pick_best(items, artist, title, duration_s) if items else None
    if not cand:
        note(f"[lyric:kw] 搜索无合格候选 items={len(items)} | {artist} - {title}")
        return None
    return _kw_by_rid(cand.get("rid"), artist, title, cand.get("singer"))


# ── 源 6：咪咕音乐（行级 LRC）──────────────────────────────────────────
def _mg_search_items(artist, title, duration_s=0):
    title, artist = str(title or ""), str(artist or "")
    base_title = _base_title(title) or title
    queries = []
    for q in (f"{artist} {title}".strip(), f"{title} {artist}".strip(),
              f"{artist} {base_title}".strip()):
        if q and q not in queries:
            queries.append(q)
    items, seen = [], set()
    sw = urllib.parse.quote('{"song":1,"album":0,"singer":0,"tagSong":0,"mv":0,"mmdv":0}')

    def collect(q):
        u = (f"{MG_SEARCH}?ua=default&contentVer=1&text={urllib.parse.quote(q)}"
             f"&pageNo=1&pageSize=10&searchSwitch={sw}")
        j = _http_json(u, timeout=6.0, headers={"Referer": "https://music.migu.cn/"})
        res = ((j.get("songResultData") or {}).get("result") if isinstance(j, dict) else None) or []
        for it in res:
            if not isinstance(it, dict):
                continue
            if str(it.get("resourceType") or "2") != "2":
                continue
            cid = str(it.get("contentId") or "")
            name = str(it.get("name") or "").strip()
            if not cid or not name or cid in seen:
                continue
            seen.add(cid)
            singers = [str(x.get("name")) for x in (it.get("singers") or [])
                       if isinstance(x, dict) and x.get("name")]
            albums = it.get("albums") or []
            album = str((albums[0] or {}).get("name") or "") if albums and isinstance(albums[0], dict) else ""
            items.append({"name": name, "singer": singers or _split_singers(it.get("singer")),
                          "duration": 0.0, "contentId": cid,
                          "copyrightId": str(it.get("copyrightId") or ""),
                          "album": album})

    for q in queries:
        try:
            collect(q)
        except Exception:
            pass
        if _pick_best(items, artist, title, duration_s):
            break
    return items


def _mg_by_content(cid, artist, title, singers=None):
    cid = str(cid or "").strip()
    if not cid:
        return None
    j = _http_json(f"{MG_RESOURCE}?resourceId={urllib.parse.quote(cid)}&resourceType=2",
                   timeout=6.0, headers={"Referer": "https://music.migu.cn/"})
    res = (j.get("resource") if isinstance(j, dict) else None) or []
    info = res[0] if res and isinstance(res[0], dict) else {}
    url = str(info.get("lrcUrl") or "")
    text = ""
    if url:
        if url.startswith("//"):
            url = "https:" + url
        raw = _http_raw(url, timeout=6.0, headers={"Referer": "https://music.migu.cn/"})
        text = raw.decode("utf-8-sig", "replace")
    lines = parse_lrc(text, title=title, artist=artist) if text else []
    if not lines:
        note(f"[lyric:mg] 无可用歌词 contentId={cid} lrcUrl={'yes' if url else 'no'} | {artist} - {title}")
        return None
    arts = list(singers) if isinstance(singers, list) and singers else []
    if not arts:
        arts = _split_singers(info.get("singer")) or ([artist] if artist else [])
    return _doc("lrc", 2, "咪咕 LRC", artist, title, lines, source_id=cid, artists=arts)


def _mg_fetch(artist, title, duration_s):
    items = _mg_search_items(artist, title, duration_s)
    cand = _pick_best(items, artist, title, duration_s) if items else None
    if not cand:
        note(f"[lyric:mg] 搜索无合格候选 items={len(items)} | {artist} - {title}")
        return None
    return _mg_by_content(cand.get("contentId"), artist, title, cand.get("singer"))


# ── 手动选词：候选搜索与按候选加载 ────────────────────────────────────
def _fmt_item_artists(v):
    if isinstance(v, list):
        return " / ".join(str(x) for x in v if x)
    return str(v or "")


def search_candidates(artist, title, duration_s=0):
    out, seen = [], set()
    try:
        qq_items = _qq_search_items(artist, title, duration_s)
        qq_rows = []
        for it in qq_items:
            cid = str(it.get("mid") or it.get("id") or "")
            if not cid or ("qq", cid) in seen:
                continue
            seen.add(("qq", cid))
            qq_rows.append({"site": "qq", "id": cid, "name": str(it.get("name") or ""),
                            "artist": _fmt_item_artists(it.get("singer")),
                            "album": str(it.get("album") or ""),
                            "duration": float(it.get("duration") or 0)})
        dur0 = float(duration_s or 0)
        if dur0 > 0:
            qq_rows.sort(key=lambda c: 0 if c["duration"] > 0 and abs(c["duration"] - dur0) <= 3 else 1)
        out.extend(qq_rows[:24])
    except Exception:
        pass
    try:
        for s in _ne_search_songs(artist, title, 10):
            if not isinstance(s, dict):
                continue
            cid = str(s.get("id") or "")
            if not cid or ("ne", cid) in seen:
                continue
            seen.add(("ne", cid))
            out.append({"site": "ne", "id": cid, "name": str(s.get("name") or ""),
                        "artist": _fmt_item_artists([a.get("name", "") for a in (s.get("artists") or [])
                                                     if isinstance(a, dict)]),
                        "album": str((s.get("album") or {}).get("name") or ""),
                        "duration": float(s.get("duration") or 0) / 1000.0})
    except Exception:
        pass
    try:
        kg_rows = []
        for it in _kg_search_items(artist, title, duration_s):
            h = str(it.get("hash") or "")
            if not h or ("kg", h) in seen:
                continue
            seen.add(("kg", h))
            kg_rows.append({"site": "kg", "id": h, "name": str(it.get("name") or ""),
                            "artist": _fmt_item_artists(it.get("singer")),
                            "album": str(it.get("album") or ""),
                            "duration": float(it.get("duration") or 0)})
        dur_k = float(duration_s or 0)
        if dur_k > 0:
            kg_rows.sort(key=lambda c: 0 if c["duration"] > 0 and abs(c["duration"] - dur_k) <= 3 else 1)
        out.extend(kg_rows[:24])
    except Exception:
        pass
    try:
        kw_rows = []
        for it in _kw_search_items(artist, title, duration_s):
            rid = str(it.get("rid") or "")
            if not rid or ("kw", rid) in seen:
                continue
            seen.add(("kw", rid))
            kw_rows.append({"site": "kw", "id": rid, "name": str(it.get("name") or ""),
                            "artist": _fmt_item_artists(it.get("singer")),
                            "album": str(it.get("album") or ""),
                            "duration": float(it.get("duration") or 0)})
        dur_w = float(duration_s or 0)
        if dur_w > 0:
            kw_rows.sort(key=lambda c: 0 if c["duration"] > 0 and abs(c["duration"] - dur_w) <= 3 else 1)
        out.extend(kw_rows[:10])
    except Exception:
        pass
    try:
        mg_rows = []
        for it in _mg_search_items(artist, title, duration_s):
            cid = str(it.get("contentId") or "")
            if not cid or ("mg", cid) in seen:
                continue
            seen.add(("mg", cid))
            mg_rows.append({"site": "mg", "id": cid, "name": str(it.get("name") or ""),
                            "artist": _fmt_item_artists(it.get("singer")),
                            "album": str(it.get("album") or ""),
                            "duration": 0.0})
        out.extend(mg_rows[:10])
    except Exception:
        pass
    try:
        for r in _lr_rows(artist, title):
            if not isinstance(r, dict) or not r.get("id") or not r.get("syncedLyrics"):
                continue
            cid = str(r.get("id"))
            if ("lr", cid) in seen:
                continue
            seen.add(("lr", cid))
            out.append({"site": "lr", "id": cid,
                        "name": str(r.get("trackName") or ""),
                        "artist": _fmt_item_artists(r.get("artistName")),
                        "album": str(r.get("albumName") or ""),
                        "duration": float(r.get("duration") or 0)})
    except Exception:
        pass
    note("[candidates] {} - {}: QQ {} / 网易云 {} / 酷狗 {} / 酷我 {} / 咪咕 {} / LRCLIB {}".format(
        artist, title,
        sum(1 for c in out if c.get("site") == "qq"),
        sum(1 for c in out if c.get("site") == "ne"),
        sum(1 for c in out if c.get("site") == "kg"),
        sum(1 for c in out if c.get("site") == "kw"),
        sum(1 for c in out if c.get("site") == "mg"),
        sum(1 for c in out if c.get("site") == "lr")))
    dur = float(duration_s or 0)
    for c in out:
        c["near"] = bool(dur > 0 and c["duration"] > 0 and abs(c["duration"] - dur) <= 3.0)
    return out


def fetch_candidate(choice, artist, title, subtitle_artist=""):
    site = str((choice or {}).get("site") or "").lower()
    cid = str((choice or {}).get("id") or "")
    site_name = {"qq": "QQ音乐", "ne": "网易云", "kg": "酷狗", "kw": "酷我", "mg": "咪咕", "lr": "LRCLIB", "custom": "手动"}.get(site, site or "?")
    if not site or not cid:
        note(f"[select] 参数不完整 site={site!r} id={cid!r}")
        return None
    doc = None
    try:
        if site == "qq":
            singers = [subtitle_artist] if subtitle_artist else None
            dur_s = float((choice or {}).get("duration") or 0)
            doc = _qq_doc_for_ids([cid], artist, title, singers, dur_s)
        elif site == "ne":
            singers = [subtitle_artist] if subtitle_artist else None
            doc = _ne_by_id(cid, artist, title, singers)
        elif site == "kg":
            singers = [subtitle_artist] if subtitle_artist else None
            dur_s = float((choice or {}).get("duration") or 0)
            doc = _kg_by_hash(cid, artist, title, singers, dur_s)
        elif site == "kw":
            singers = [subtitle_artist] if subtitle_artist else None
            doc = _kw_by_rid(cid, artist, title, singers)
        elif site == "mg":
            singers = [subtitle_artist] if subtitle_artist else None
            doc = _mg_by_content(cid, artist, title, singers)
        elif site == "lr":
            j = _http_json(f"https://lrclib.net/api/get/{urllib.parse.quote(cid)}",
                           headers={"User-Agent": UA})
            if isinstance(j, dict):
                doc = _lr_parse(j, artist, title)
        elif site == "custom":
            doc = cache_load_site(artist, title, "custom")
    except Exception as exc:
        note(f"[select] {site_name} id={cid} 请求异常 {exc!r}"[:300])
        doc = None
    if doc and doc.get("lines"):
        doc["chosen"] = True
        doc["choice_site"] = site
        doc["choice_id"] = cid
        note(f"[select] {site_name} id={cid} 命中 {doc.get('source')} "
             f"{doc.get('kind')} {len(doc.get('lines') or [])}行 | {artist} - {title}")
        return doc
    note(f"[select] {site_name} id={cid} 没有可用歌词 | {artist} - {title}")
    return None


# ── 文档与缓存 ────────────────────────────────────────────────────────
def _infer_site(kind, source):
    src = source or ""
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
    return "custom"


def version_key(doc):
    """稳定的「歌词版本」标识：同曲不同来源/ID/导入文件会得到不同 key，用于按文件保存偏移。

    优先用底层歌词身份（站点 + 平台歌曲 ID / hash / 导入文件名），手动选择与自动加载
    同一份歌词时得到同一个 key；最后用内容指纹兜底。
    """
    if not isinstance(doc, dict):
        return ""
    site = str(doc.get("site") or "").strip().lower() or _infer_site(doc.get("kind"), doc.get("source"))
    kind = str(doc.get("kind") or "lrc").lower()
    qq_id = str(doc.get("qq_id") or "").strip()
    sid = str(doc.get("source_id") or "").strip()
    if site == "qq" and (qq_id or sid):
        return f"qq:{qq_id or sid}"
    if site == "ne" and sid:
        return f"ne:{sid}"
    if site == "kg" and sid:
        return f"kg:{sid}"
    if site in ("kw", "mg", "lr") and sid:
        return f"{site}:{sid}"
    if site == "amll":
        if qq_id and not sid:
            return f"amll:qq:{qq_id}"
        if sid and not qq_id:
            return f"amll:ne:{sid}"
        if sid and qq_id:
            return f"amll:{qq_id}:{sid}"
        if qq_id:
            return f"amll:qq:{qq_id}"
    if site == "custom":
        fn = str(doc.get("imported") or "").strip()
        if fn:
            return f"custom:{fn}"
    lines = doc.get("lines") or []
    sig = [site or "?", kind, str(doc.get("source") or ""), str(len(lines))]
    if lines:
        try:
            first, last = lines[0], lines[-1]
            sig.extend([str(first.get("start")), str(last.get("start")),
                        str(first.get("text") or "")[:24], str(last.get("text") or "")[:24]])
        except Exception:
            pass
    digest = hashlib.md5("|".join(sig).encode("utf-8", "replace")).hexdigest()[:12]
    return f"{site or 'doc'}:{kind}:{digest}"


def _doc(kind, rank, source, artist, title, lines, qq_id="", source_id="", artists=None,
         site=""):
    return {"v": CACHE_VERSION, "kind": kind, "rank": rank, "source": source,
            "site": site or _infer_site(kind, source),
            "artist": artist, "title": title, "artists": list(artists or []),
            "qq_id": qq_id, "source_id": source_id, "lines": lines}


def _is_kugou_player(player):
    p = str(player or "").strip().lower()
    return ("酷狗" in p) or ("kugou" in p)


def doc_level(doc, player=""):
    """优先级：LRCLIB(1) < 酷狗 KRC/LRC(2) < 其他来源行级(3)
               < QQ QRC/网易云 YRC(4) < AMLL TTML(5) < 手动导入(6)。

    酷狗降级为兜底（只比 LRCLIB 高）：酷狗时间轴有时整体偏慢几百毫秒，不再用它的
    时间轴顶掉 QQ/网易云等更准的来源；但它的 KRC 带译文，仍会作为译文来源补到
    QQ QRC / 网易云 YRC 等主歌词上（按歌词文本匹配，不用酷狗时间轴）。

    例外：当前播放器就是酷狗音乐时，酷狗 KRC/LRC 提到 4.5——高于 QQ QRC/网易云 YRC(4)
    但低于 AMLL TTML(5)：AMLL 有逐字 TTML 时仍优先用 AMLL，没有 AMLL 时用酷狗 KRC。
    """
    doc = doc or {}
    kind = doc.get("kind") or "lrc"
    site = doc.get("site") or _infer_site(kind, doc.get("source"))
    if site == "custom":
        return 6
    if kind == "ttml":
        return 5
    if site == "kg":
        return 4.5 if _is_kugou_player(player) else 2
    if kind in ("qrc", "yrc"):
        return 4
    if site == "lr":
        return 1
    return 3


# 行级 LRC（tier 3）内部细分：网易云 > QQ > 酷我 > 咪咕。
# 酷我 LRC 质量通常不如网易云（译文拆成独立行、行数虚高），不能靠先到先得或行数抢走主歌词。
_SITE_LRC_TIE = {"ne": 0.30, "qq": 0.25, "kw": 0.10, "mg": 0.05}


def doc_rank(doc, player=""):
    """同一 doc_level 内的细分排序值（整数级不变，仅 tier 3 行级来源加小数偏好）。"""
    lvl = doc_level(doc, player)
    if lvl == 3:
        site = (doc or {}).get("site") or _infer_site((doc or {}).get("kind"), (doc or {}).get("source"))
        return lvl + _SITE_LRC_TIE.get(site, 0.0)
    return lvl


def _safe_cache_name(artist, title):
    name = f"{title} - {artist}".strip(" -")
    table = str.maketrans({"<": "＜", ">": "＞", ":": "：", '"': "＂", "/": "／",
                           "\\": "＼", "|": "｜", "?": "？", "*": "＊"})
    name = re.sub(r"[\x00-\x1f]", "", name.translate(table)).strip().rstrip(". ")
    return (name or "unknown")[:140] + ".json"


def _migrate_legacy_cache():
    """旧结构 LRC_temp/<平台>/*.json → 新结构 LRC_temp/Lyrics/<平台>/*.json。"""
    try:
        for folder in set(SITE_FOLDERS.values()):
            old = os.path.join(CACHE_ROOT, folder)
            new = os.path.join(CACHE_DIR, folder)
            if not os.path.isdir(old) or os.path.abspath(old) == os.path.abspath(CACHE_DIR):
                continue
            try:
                os.makedirs(new, exist_ok=True)
                for name in os.listdir(old):
                    src = os.path.join(old, name)
                    dst = os.path.join(new, name)
                    if os.path.isfile(src) and not os.path.exists(dst):
                        try:
                            os.replace(src, dst)
                        except OSError:
                            pass
                try:
                    os.rmdir(old)
                except OSError:
                    pass
            except Exception:
                pass
    except Exception:
        pass


_migrate_legacy_cache()


def cache_path(site, artist, title):
    folder = SITE_FOLDERS.get(site or "custom", SITE_FOLDERS["custom"])
    return os.path.join(CACHE_DIR, folder, _safe_cache_name(artist, title))


def cache_load_site(artist, title, site):
    try:
        with open(cache_path(site, artist, title), "r", encoding="utf-8") as f:
            doc = json.load(f)
        if doc.get("v") == CACHE_VERSION and doc.get("lines"):
            doc["site"] = site
            if site == "kw":
                # 旧版酷我把译文行当成独立歌词行落盘（行数翻倍、译文错位显示）：读入时折叠修复并回写
                fixed, folded = _kw_fold_trans_lines(doc["lines"])
                if folded > 0:
                    doc["lines"] = fixed
                    cache_save(artist, title, doc)
            elif site == "qq":
                # 旧版 QQ 双语 QRC 同样把译文行当独立歌词行（且制作信息可能逐字母带空格）：
                # 读入时过滤逐字母制作信息并折叠译文行回写，避免译文以大歌词行重复显示
                raw_lines = doc["lines"]
                kept = [ln for ln in raw_lines if not _is_credit(ln.get("text") or "")]
                fixed, folded = _kw_fold_trans_lines(kept)
                if folded > 0 or len(fixed) != len(raw_lines):
                    doc["lines"] = fixed
                    cache_save(artist, title, doc)
            return doc
    except Exception:
        pass
    return None


def cache_load_all(artist, title, include_custom=False):
    out = {}
    for site in SITE_FOLDERS:
        if site == "custom" and not include_custom:
            continue
        doc = cache_load_site(artist, title, site)
        if doc:
            out[site] = doc
    return out


def _doc_span(doc):
    """歌词时间跨度（最后一行结束时间，毫秒），用于识别只覆盖前段的截断歌词。"""
    best = 0
    for ln in (doc or {}).get("lines") or []:
        try:
            e = int(ln.get("end") or ln.get("start") or 0)
        except Exception:
            e = 0
        if e > best:
            best = e
    return best


def _doc_too_sparse(new_doc, cur_doc):
    """新歌词是否明显不完整（占位 QRC / 试听片段 / 截断歌词）：行数或时间跨度远小于完整版。"""
    a = (new_doc or {}).get("lines") or []
    b = (cur_doc or {}).get("lines") or []
    n_new, n_cur = len(a), len(b)
    if n_cur < 8 or n_new == 0:
        return False
    if n_new <= max(2, int(n_cur * 0.35)):
        return True
    # 行数明显偏少（≤70%）且末尾只到完整版 60% 之前（如只覆盖前 63 秒的截断 QRC）
    if n_new <= max(2, int(n_cur * 0.7)):
        span_new, span_cur = _doc_span(new_doc), _doc_span(cur_doc)
        if span_cur >= 30000 and span_new > 0 and span_new < span_cur * 0.6:
            return True
    return False


def cache_load(artist, title, player=""):
    docs = cache_load_all(artist, title)
    if not docs:
        return None
    doc_list = list(docs.values())
    # 先排除明显残缺的高等级缓存（如只有十几行的 QQ 占位 QRC），不让它顶掉行数完整的网易云 LRC
    fullest = max(doc_list, key=lambda d: len(d.get("lines") or []))
    cands = [d for d in doc_list if d is fullest or not _doc_too_sparse(d, fullest)]
    best, best_key = None, None
    for doc in cands:
        key = (doc_rank(doc, player), _has_trans(doc.get("lines") or []), len(doc.get("lines") or []))
        if best_key is None or key > best_key:
            best, best_key = doc, key
    for doc in docs.values():
        if doc is best:
            continue
        if _has_trans(doc.get("lines") or []):
            merge_trans(best["lines"], doc["lines"])
    return best


def cache_save(artist, title, doc):
    try:
        site = doc.get("site") or _infer_site(doc.get("kind"), doc.get("source"))
        doc["site"] = site
        doc["v"] = CACHE_VERSION
        path = cache_path(site, artist, title)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        saved = {k: v for k, v in doc.items()
                 if k not in ("hit", "chosen", "choice_site", "choice_id")}
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(saved, f, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        pass


def _merge_cached_trans(artist, title, doc):
    added = 0
    for other in cache_load_all(artist, title).values():
        if other is doc or not _has_trans(other.get("lines") or []):
            continue
        added += merge_trans(doc["lines"], other["lines"])
    return added


def fill_translations_from_cache(artist, title, doc):
    """扫描该曲所有平台缓存歌词，把有译文的行按文本匹配补到 doc 里；返回新增译文条数。"""
    if not doc or not doc.get("lines"):
        return 0
    added = 0
    for _site, other in cache_load_all(artist, title, include_custom=True).items():
        if not _has_trans(other.get("lines") or []):
            continue
        added += merge_trans(doc["lines"], other["lines"])
    if added > 0:
        cache_save(artist, title, doc)
    return added


def _trans_missing(lines):
    main = [ln for ln in lines or [] if not ln.get("bg") and (ln.get("text") or "").strip()]
    return any(not (ln.get("trans") or "").strip() for ln in main)


def _spawn_translation_fill(artist, title, duration_s, base_doc, should_accept, on_doc):
    base_site = base_doc.get("site") or _infer_site(base_doc.get("kind"), base_doc.get("source"))
    # 酷狗 KRC 译文最全，优先作为译文来源；它只贡献译文，不覆盖主歌词时间轴
    jobs = [(s, fn) for s, fn in (("kg", _kg_fetch), ("qq", _qq_fetch),
                                  ("ne", _netease_fetch), ("lr", _lrclib_fetch))
            if s != base_site]
    if not jobs:
        return
    base = copy.deepcopy(base_doc)

    def run():
        for _site, fn in jobs:
            if not should_accept():
                return
            try:
                other = fn(artist, title, duration_s)
            except Exception:
                other = None
            if not other or not other.get("lines"):
                continue
            cache_save(artist, title, other)
            if not _has_trans(other["lines"]):
                continue
            if merge_trans(base["lines"], other["lines"]) > 0 and should_accept():
                out = copy.deepcopy(base)
                out["hit"] = False
                cache_save(artist, title, out)
                try:
                    on_doc(out, True)
                except Exception:
                    pass

    threading.Thread(target=run, name="lyric-trans-fill", daemon=True).start()


def parse_imported(raw, artist, title, filename=""):
    text = (raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return None
    if text.startswith("{"):
        try:
            data = json.loads(text)
            src_lines = data.get("lines") if isinstance(data, dict) else None
            if isinstance(src_lines, list) and src_lines:
                lines = []
                for ln in src_lines:
                    if not isinstance(ln, dict):
                        continue
                    s = int(ln.get("start") or 0)
                    e = max(s + 1, int(ln.get("end") or s + 1000))
                    t = str(ln.get("text") or "").strip()
                    units = []
                    for u in ln.get("units") or []:
                        if isinstance(u, dict) and str(u.get("text") or ""):
                            us = int(u.get("start", s))
                            ue = max(us + 1, int(u.get("end", e)))
                            units.append({"text": str(u.get("text")), "start": us, "end": ue})
                    if not units and t:
                        units = [{"text": t, "start": s, "end": e}]
                    if not t:
                        t = "".join(u["text"] for u in units)
                    if not units or not t:
                        continue
                    item = {"start": s, "end": e, "text": t, "units": units}
                    for k in ("trans", "rom", "duet", "bg"):
                        if ln.get(k):
                            item[k] = ln.get(k)
                    lines.append(item)
                if lines:
                    kind = str(data.get("kind") or "lrc")
                    if kind not in ("lrc", "qrc", "yrc", "krc", "ttml"):
                        kind = "lrc"
                    label = {"qrc": "QRC", "yrc": "YRC", "krc": "KRC", "ttml": "TTML", "lrc": "LRC"}[kind]
                    doc = _doc(kind, 1, f"导入 {label}", artist, title, lines, site="custom")
                    if data.get("artists"):
                        doc["artists"] = data["artists"]
                    return doc
        except Exception:
            pass
    head = text[:20000]
    if "<tt" in head.lower()[:4000] or "ttm:" in head or re.search(r"<p\b[^>]*\bbegin=", head):
        doc = _parse_ttml(text, artist, title, source_id="import")
        if doc and doc.get("lines"):
            doc["site"] = "custom"
            doc["source"] = "导入 TTML"
            return doc
    if _KRC_LINE_RE.search(text) and _KRC_WORD_RE.search(text):
        lines = parse_krc(text, title=title, artist=artist)
        if lines:
            return _doc("krc", 1, "导入 KRC", artist, title, lines, site="custom")
    if _LINE_RE.search(text):
        m = _LINE_RE.search(text)
        style = "yrc" if text[m.end():m.end() + 300].lstrip().startswith("(") else "qrc"
        lines = parse_units(text, title=title, artist=artist, style=style)
        if lines:
            return _doc(style, 1, f"导入 {style.upper()}", artist, title, lines, site="custom")
    if _LRC_TAG_RE.search(text):
        lines = parse_lrc(text, title=title, artist=artist)
        if lines:
            return _doc("lrc", 1, "导入 LRC", artist, title, lines, site="custom")
    return None


def import_lyric(artist, title, text, filename=""):
    doc = parse_imported(text, artist, title, filename)
    if not doc or not doc.get("lines"):
        return None
    doc["site"] = "custom"
    doc["imported"] = filename or ""
    cache_save(artist, title, doc)
    return doc


# ── 并发竞速入口 ──────────────────────────────────────────────────────
def kg_queue_info(artist, title):
    """酷狗播放时取「正在播这首」的 (hash, duration_s)（kugou_queue 只读 kgservice 的 temp_playlist）。
    酷狗自己的歌词按这个 hash 拉，和酷狗窗口显示的是同一版本（同名不同版/纯音乐不会串）。
    拿不到返回 ("", 0.0)，调用方回退到按歌名搜索。"""
    try:
        import kugou_queue
        q = kugou_queue.read_queue(("%s - %s" % (artist or "", title or "")).strip(" -"), limit=1)
        i = q.get("current_index")
        if q.get("ok") and i is not None:
            it = q["items"][i] or {}
            return str(it.get("hash") or ""), float(it.get("duration") or 0.0)
    except Exception:
        pass
    return "", 0.0


def fetch_lyrics_race(artist, title, duration_s, should_accept, on_doc, on_done=None,
                      ignore_cache=False, player="", kg_hash=""):
    """并发跑多源；每个更优结果立即回调 on_doc(doc, is_upgrade)。

    should_accept() -> bool  是否仍是当前曲目（切歌后旧请求直接丢弃）
    on_doc(doc, upgraded)    doc["hit"] 表示缓存命中 / 在线结果
    优先级：LRCLIB < 酷狗(2，兜底但高于 LRCLIB) < 其他来源行级 < QQ QRC/网易云 YRC
            < AMLL TTML < 手动导入；播放器为酷狗音乐时 酷狗 KRC/LRC 提到 4.5（AMLL TTML 仍在其上）。
    每个源的结果都按平台落盘保留；酷狗 KRC 即使不采用其时间轴，其译文也会按歌词
    文本匹配补到 QQ QRC / 网易云 YRC 等主歌词上；其他平台译文同理。
    """
    def tier(d):
        return doc_rank(d, player)

    # 缓存到 5 级（AMLL TTML / 手动）才算「足够好」就停：酷狗播放器下缓存是酷狗 KRC(4.5)
    # 或 QQ QRC(4) 时仍继续竞速去等 AMLL
    stop_tier = 5 if _is_kugou_player(player) else 4

    # 用户手动选过的歌词版本优先：按记住的选择加载，不再自动竞速
    try:
        pick = cfg.get_lyric_choice(artist, title)
    except Exception:
        pick = None
    if pick and not ignore_cache:
        chosen = fetch_candidate(pick, artist, title, pick.get("artist") or "")
        if chosen and chosen.get("lines"):
            chosen["hit"] = False
            chosen["chosen"] = True
            chosen["choice_site"] = str(pick.get("site") or "")
            chosen["choice_id"] = str(pick.get("id") or "")
            cache_save(artist, title, chosen)
            if _merge_cached_trans(artist, title, chosen) > 0:
                cache_save(artist, title, chosen)
            if should_accept():
                on_doc(chosen, False)
            if chosen.get("site") != "custom" and _trans_missing(chosen["lines"]):
                _spawn_translation_fill(artist, title, duration_s, chosen, should_accept, on_doc)
            if on_done:
                on_done(True)
            return

    # 酷狗播放且已知当前曲目 hash：先看酷狗自己给这首的歌词是不是「纯音乐，请欣赏」——
    # 是就直接判无歌词（否则会被别的源按同名歌匹配成别的版本，例如 Energy / On the Run）。
    kg_pre = None
    if kg_hash:
        try:
            kg_pre = _kg_by_hash(kg_hash, artist, title, None, duration_s)
        except Exception:
            kg_pre = None
        if kg_pre is not None and kg_pre.get("instrumental"):
            if on_done:
                on_done(False)
            return

    def _too_sparse(new_doc, cur_doc):
        return _doc_too_sparse(new_doc, cur_doc)

    best, best_tier = None, 0
    best_trans = False
    cached = None if ignore_cache else cache_load(artist, title, player)
    if cached:
        best = cached
        best_tier = tier(cached)
        best_trans = _has_trans(cached.get("lines") or [])
        shown = dict(cached)
        shown["hit"] = True
        if should_accept():
            on_doc(shown, False)
        if best_tier >= stop_tier:
            # 缓存已是准确逐字（QQ QRC / 网易云 YRC）或更高级，不再联网竞速；
            # 但主歌词缺译文且本曲还没有酷狗缓存时，后台补一次（酷狗 KRC 译文较全）
            if best.get("site") not in ("custom", "kg") and _trans_missing(best.get("lines") or []):
                kg_cached = cache_load_site(artist, title, "kg")
                if not (kg_cached and _has_trans(kg_cached.get("lines") or [])):
                    _spawn_translation_fill(artist, title, duration_s, best, should_accept, on_doc)
            if on_done:
                on_done(True)
            return

    def _kg_source(a, t, d):
        # 酷狗播放时已有队列曲目 hash：直接按 hash 取酷狗自己的歌词（与酷狗窗口显示同版本）
        if kg_pre and kg_pre.get("lines"):
            return kg_pre
        if kg_hash:
            doc = _kg_by_hash(kg_hash, a, t, None, d)
            if doc and doc.get("lines"):
                return doc
        return _kg_fetch(a, t, d)

    sources = (_qq_fetch, _netease_fetch, _kg_source, _kw_fetch, _mg_fetch, _lrclib_fetch)
    q = queue.Queue()

    def worker(fn):
        try:
            doc = fn(artist, title, duration_s)
        except Exception:
            doc = None
        if doc and doc.get("lines"):
            cache_save(artist, title, doc)        # 结果一返回就落盘，保证全平台各留一份
        q.put(doc)

    for fn in sources:
        threading.Thread(target=worker, args=(fn,), daemon=True).start()

    pending = len(sources)
    deadline = supertimer() + 12.0      # QQ 接口偶发 5~8s；行级/逐字先到者已先行显示
    while pending > 0:
        remain = deadline - supertimer()
        if remain <= 0:
            break
        try:
            doc = q.get(timeout=remain)
        except queue.Empty:
            break
        pending -= 1
        if not should_accept():
            return
        if not doc or not doc.get("lines"):
            continue
        cache_save(artist, title, doc)            # 每个平台的原始结果都保留
        t = tier(doc)
        has_tr = _has_trans(doc["lines"])
        emit = False
        upgraded = False
        if best is None:
            best, best_tier, best_trans = doc, t, has_tr
            emit = True
        elif _too_sparse(best, doc) and not _too_sparse(doc, best):
            # 当前主歌词只是片段（如 QQ 截断 QRC），完整的新来源优先（即使等级稍低）
            merge_trans(doc["lines"], best["lines"])
            best, best_tier = doc, t
            best_trans = _has_trans(best["lines"])
            emit = True
            upgraded = True
        elif t > best_tier and _too_sparse(doc, best):
            # 更高级但明显更短（QQ 占位 QRC / 试听片段等）：不换时间轴，只把译文补到现有歌词
            if has_tr and merge_trans(best["lines"], doc["lines"]) > 0:
                best_trans = _has_trans(best["lines"])
                emit = True
                upgraded = True
        elif t > best_tier:
            merge_trans(doc["lines"], best["lines"])   # 升级时继承旧结果里的译文
            best, best_tier = doc, t
            best_trans = _has_trans(best["lines"])
            emit = True
            upgraded = True
        elif t == best_tier:
            if has_tr and not best_trans and not _too_sparse(doc, best):
                # 同级且都有逐字时翻译优先：用带译文的版本作为主歌词
                merge_trans(doc["lines"], best["lines"])
                best, best_tier = doc, t
                best_trans = _has_trans(best["lines"])
                emit = True
                upgraded = True
            elif has_tr and merge_trans(best["lines"], doc["lines"]) > 0:
                best_trans = _has_trans(best["lines"])
                emit = True
                upgraded = True
        else:
            # 更低级：不换时间轴，只把它带的译文按文本匹配补到当前歌词
            if has_tr and merge_trans(best["lines"], doc["lines"]) > 0:
                best_trans = _has_trans(best["lines"])
                emit = True
                upgraded = True
        if emit:
            if _merge_cached_trans(artist, title, best) > 0:
                best_trans = _has_trans(best["lines"])
            cache_save(artist, title, best)
            out = dict(best)
            out["hit"] = False
            on_doc(out, upgraded)
    if on_done:
        on_done(best is not None)


def current_line_index(lines, ms):
    """二分找最后一个 start <= ms 的行；早于首行返回 -1。"""
    lo, hi = 0, len(lines) - 1
    ans = -1
    while lo <= hi:
        mid = (lo + hi) // 2
        if lines[mid]["start"] <= ms:
            ans = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return ans
