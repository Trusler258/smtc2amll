import re

try:
    import jp_roman
except Exception:  # pragma: no cover - 可选依赖缺失时退回整行罗马音
    jp_roman = None

_ROLE_MAP = {
    "男": "male", "男生": "male", "男声": "male", "男歌手": "male",
    "男声部": "male", "male": "male", "man": "male", "boy": "male",
    "女": "female", "女生": "female", "女声": "female", "女歌手": "female",
    "女声部": "female", "female": "female", "woman": "female", "girl": "female",
    "合唱": "chorus", "合": "chorus", "全体": "chorus",
    "both": "chorus", "all": "chorus", "duet": "chorus",
}
_BRACKET_RE = re.compile(r"^\s*[（(\[【]\s*([^）)\]】]{1,16})\s*[）)\]】]\s*")
_COLON_RE = re.compile(r"^\s*([^:：\s]{1,16})\s*[:：]\s*")
# 整行纯署名（「成龙：」「王霞/李双松：」「揽佬SKAI ISYOURGOD：」「合：」）——
# 群星合唱 / 合作曲里每句前标注演唱者；名字里允许空格（英文名、中英混写）
_SIGN_PART = r"[^\s:：,，。.!！?？;；、/&]{1,24}(?:\s+[^\s:：,，。.!！?？;；、/&]{1,24})*"
_SIGN_NAME_RE = re.compile(
    rf"^\s*({_SIGN_PART}(?:\s*[/&、]\s*{_SIGN_PART})*)\s*[:：]\s*$"
)
_ROLE_LABELS = {"male": "男", "female": "女", "chorus": "合唱"}

# 行首「署名：」前缀（同一行继续写歌词，如「凯：一个一个梦飞出了天窗」）：
# 群像/组合歌里常见的成员昵称（凯 / 源 / 玺 / 王俊凯 …），既不是角色词也不是歌手串里的别名。
# 只有整首歌词里出现 ≥2 个不同署名时才认定为「分人标签」，避免把「我说：…」这类普通歌词误判。
_INLINE_LABEL_RE = re.compile(
    r"^\s*([^\s:：,，。.!！?？;；、/&()（）\[\]【】]{1,8})\s*[:：]\s*")
_LABEL_STOP_CHARS = set("我你他她它咱俺这那谁")
_LABEL_STOP_WORDS = {"旁白", "独白", "念白", "合", "合唱", "全体", "男", "女",
                     "男声", "女声", "歌词", "翻译", "注", "ps", "os", "bgm"}
_LABEL_VERB_ENDINGS = ("说", "道", "问", "答", "喊", "叫", "唱", "讲", "想")


def _inline_labels(doc_lines):
    """扫描整首歌词的行首「X：」前缀，返回可视为分人署名的 token 集合。"""
    counts = {}
    for ln in doc_lines or []:
        if not isinstance(ln, dict) or ln.get("bg"):
            continue
        plain = (ln.get("text") or "").strip()
        if not plain:
            plain = "".join((u.get("text") or "") for u in (ln.get("units") or [])).strip()
        if not plain:
            continue
        m = _INLINE_LABEL_RE.match(plain)
        if not m:
            continue
        tok = m.group(1).strip()
        low = tok.lower()
        if not tok or len(tok) > 8:
            continue
        if low in _ROLE_MAP or low in _LABEL_STOP_WORDS or tok in _LABEL_STOP_WORDS:
            continue
        if any(ch in _LABEL_STOP_CHARS for ch in tok):
            continue
        if tok.endswith(_LABEL_VERB_ENDINGS):
            continue
        if all(ch.isdigit() for ch in tok):
            continue
        counts[tok] = counts.get(tok, 0) + 1
    if len(counts) < 2:
        return set()
    return set(counts)


def _signature_name(plain):
    """纯署名行返回歌手名（去掉冒号），否则 None。"""
    m = _SIGN_NAME_RE.match(plain or "")
    if not m:
        return None
    name = m.group(1).strip()
    if len(name) > 40:
        return None
    return name


def _role_label(kind):
    if not kind:
        return None
    if kind.startswith("artist:"):
        return kind.split(":", 1)[1]
    return _ROLE_LABELS.get(kind, kind)


def _roman_with_role(label, rom):
    """合唱署名小字幕走音译行字段（romanLyric）：前端把它排在歌词行上方的小字，
    不占用翻译行位置（translatedLyric 只放真正的翻译）。已有音译时拼接显示。"""
    label = (label or "").strip()
    rom = (rom or "").strip()
    if not label:
        return rom
    return f"{label} · {rom}" if rom else label


_ARTIST_SPLIT_RE = re.compile(
    r"\s*(?:/|、|,|，|&|\bfeat\.?\b|\bft\.?\b|\bwith\b|\bvs\.?\b)\s*", re.I)


def _artist_parts(text):
    parts = []
    for p in _ARTIST_SPLIT_RE.split(text or ""):
        p = p.strip()
        if p:
            parts.append(p)
            base = re.sub(r"\s*[（(][^）)]*[）)]\s*$", "", p).strip()
            if base and base != p:
                parts.append(base)
    return parts


def _line_words(ln):
    words = []
    for u in ln.get("units") or []:
        text = (u.get("text") or "").replace("\t", " ")
        if not text:
            continue
        s = int(round(u.get("start", ln.get("start") or 0)))
        e = int(round(u.get("end", ln.get("end") or 0)))
        e = max(e, s + 1)
        words.append({"word": text, "startTime": s, "endTime": e})
    if not words:
        text = (ln.get("text") or "").replace("\t", " ")
        if text:
            s = int(round(ln.get("start") or 0))
            e = max(s + 1, int(round(ln.get("end") or 0)))
            words = [{"word": text, "startTime": s, "endTime": e}]
    return words


def _trim_words(words, n):
    if n <= 0:
        return [dict(w) for w in words]
    out = []
    for w in words:
        t = w["word"]
        if n >= len(t):
            n -= len(t)
            continue
        if n > 0:
            t = t[n:]
            n = 0
            if not t:
                continue
        out.append({"word": t, "startTime": w["startTime"], "endTime": w["endTime"]})
    return out


def _clean_words(words):
    out = []
    for w in words:
        t = w["word"]
        if not out:
            t = t.lstrip()
        if not t:
            continue
        out.append({"word": t, "startTime": w["startTime"], "endTime": w["endTime"]})
    if out:
        out[-1]["word"] = out[-1]["word"].rstrip()
        if not out[-1]["word"]:
            out.pop()
    return out


def _role_prefix(plain, artist_parts):
    m = _BRACKET_RE.match(plain)
    if m:
        token = m.group(1).strip()
        key = _ROLE_MAP.get(token.lower())
        if key is None:
            for alias in artist_parts:
                if token.lower() == alias.lower():
                    key = "artist:" + alias.lower()
                    break
        if key is not None:
            return key, m.end()
    m = _COLON_RE.match(plain)
    if m:
        token = m.group(1).strip()
        low = token.lower()
        key = _ROLE_MAP.get(low)
        if key is None and artist_parts:
            for alias in artist_parts:
                al = alias.lower()
                if low == al or al.startswith(low) or (len(low) >= 2 and low in al):
                    key = "artist:" + al
                    break
        if key is not None:
            return key, m.end()
    return None, 0


def _split_bg(words):
    main, bg = [], []
    depth = 0
    for w in words:
        text = w["word"]
        st, en = w["startTime"], w["endTime"]
        if not any(ch in "()（）" for ch in text):
            (bg if depth > 0 else main).append(
                {"word": text, "startTime": st, "endTime": en})
            continue
        n = max(1, len(text))

        def emit(chars, i0, i1, is_bg):
            if not chars:
                return
            piece = "".join(chars)
            if i0 == 0 and i1 == len(text):
                s, e = st, en
            else:
                s = int(round(st + (en - st) * i0 / n))
                e = int(round(st + (en - st) * i1 / n))
                e = max(s + 1, e)
            (bg if is_bg else main).append(
                {"word": piece, "startTime": s, "endTime": e})

        chars = []
        char_bg = depth > 0
        start_i = 0
        i = 0
        while i < len(text):
            ch = text[i]
            if ch in "（(":
                if chars:
                    emit(chars, start_i, i, char_bg)
                    chars = []
                depth += 1
                char_bg = True
                i += 1
                continue
            if ch in "）)":
                if chars:
                    emit(chars, start_i, i, char_bg)
                    chars = []
                depth = max(0, depth - 1)
                char_bg = depth > 0
                i += 1
                continue
            if not chars:
                char_bg = depth > 0
                start_i = i
            chars.append(ch)
            i += 1
        if chars:
            emit(chars, start_i, len(text), char_bg)
    return main, bg


def _to_word_list(words):
    out = []
    for w in words:
        s = max(0, int(w["startTime"]))
        e = max(s + 1, int(w["endTime"]))
        item = {"word": w["word"], "startTime": s, "endTime": e}
        rw = w.get("romanWord")
        if rw:
            item["romanWord"] = rw
        out.append(item)
    return out


def _attach_roman(words, rom=""):
    """给日语歌词逐字附加 romanWord（每个字上方显示自己的发音）。
    返回 (words, attached)；attached=False 时保持原 words，调用方继续用整行 romanLyric。"""
    if not words or jp_roman is None:
        return words, False
    try:
        return jp_roman.attach_word_romans(words, rom)
    except Exception:
        return words, False


def _make_line(words, start, end, is_bg, is_duet, trans="", rom="", role=None):
    ws = min(w["startTime"] for w in words)
    we = max(w["endTime"] for w in words)
    if is_bg:
        s = ws
        e = max(we, s + 1)
    else:
        s = max(0, min(start, ws)) if start is not None else ws
        e = max(end or 0, we, s + 1)
    return {
        "startTime": int(s),
        "endTime": int(e),
        "words": _to_word_list(words),
        "translatedLyric": (trans or "").strip(),
        "romanLyric": (rom or "").strip(),
        "isBG": bool(is_bg),
        "isDuet": bool(is_duet),
        "role": role,
    }


def build_amll_lines(doc, artist_hint=""):
    if not doc:
        return []
    artist_parts = _artist_parts(artist_hint)
    doc_lines = doc.get("lines") or []
    inline_labels = _inline_labels(doc_lines)
    raw = []
    current_role = None
    current_label = None
    label_pending = False      # 只有歌手名变化后的第一句才显示小字幕（不每句重复）
    role_order = []
    seen_roles = set()

    for ln in doc.get("lines") or []:
        words = _line_words(ln)
        if not words:
            continue
        start = int(round(ln.get("start") or 0))
        end = max(start + 1, int(round(ln.get("end") or 0)))
        if ln.get("bg"):
            bg_w = _clean_words(words)
            if not bg_w:
                continue
            raw.append({
                "main": [], "bg": bg_w, "start": start, "end": end,
                "trans": (ln.get("trans") or "").strip(),
                "rom": (ln.get("rom") or "").strip(),
                "role": None, "duet": False, "label": None,
            })
            continue
        plain = "".join(w["word"] for w in words)
        kind, prefix_len = _role_prefix(plain, artist_parts)
        if kind is not None:
            words = _trim_words(words, prefix_len)
            current_role = kind
            new_label = _role_label(kind)
            if new_label != current_label:
                current_label = new_label
                label_pending = True
            if kind != "chorus" and kind not in seen_roles:
                seen_roles.add(kind)
                role_order.append(kind)
        else:
            # 整行只有「歌手名：」的署名行：不作为歌词行显示，改为后续歌词的小字幕，
            # 同时记为对唱角色（参与左右对齐分配）
            sig = _signature_name(plain)
            if sig is not None:
                if sig != current_label:
                    current_label = sig
                    label_pending = True
                key = "name:" + sig
                current_role = key
                if key not in seen_roles:
                    seen_roles.add(key)
                    role_order.append(key)
                continue
            if inline_labels:
                # 行首「成员名：正文」：剥掉前缀作为分人标签（小字幕 + 对唱角色），正文照常显示
                m = _INLINE_LABEL_RE.match(plain)
                if m and m.group(1).strip() in inline_labels:
                    tok = m.group(1).strip()
                    words = _trim_words(words, m.end())
                    key = "name:" + tok
                    if tok != current_label:
                        current_label = tok
                        label_pending = True
                    current_role = key
                    if key not in seen_roles:
                        seen_roles.add(key)
                        role_order.append(key)
        words = _clean_words(words)
        if not words:
            continue
        main_w, bg_w = _split_bg(words)
        main_w = _clean_words(main_w)
        bg_w = _clean_words(bg_w)
        if not main_w and not bg_w:
            continue
        raw.append({
            "main": main_w,
            "bg": bg_w,
            "start": start,
            "end": end,
            "trans": (ln.get("trans") or "").strip(),
            "rom": (ln.get("rom") or "").strip(),
            "role": current_role,
            "duet": ln.get("duet"),
            "label": current_label if label_pending else None,
        })
        label_pending = False

    # 对唱左右分配：按各角色「主歌词行数」从多到少排序后左右交替
    # → 两个人时歌词量多者左对齐（side 0）、少者右对齐（side 1）；量相同按出场顺序
    counts = {}
    for r in raw:
        rl = r.get("role")
        if rl and r["main"]:
            counts[rl] = counts.get(rl, 0) + 1
    duet_roles = [r for r in role_order if r != "chorus"]
    order_idx = {r: i for i, r in enumerate(role_order)}
    ranked = sorted(duet_roles, key=lambda r: (-counts.get(r, 0), order_idx[r]))
    side = {r: (i % 2) for i, r in enumerate(ranked)}
    # 只在恰好两个人（对唱）时启用左右分布；多人合唱（如群星）保持全部左对齐，避免逐句左右乱跳
    duet_active = len(ranked) == 2

    out = []
    for r in raw:
        if r["duet"] is None:
            is_duet = bool(duet_active and r["role"] in side and side[r["role"]] == 1)
        else:
            is_duet = bool(r["duet"])
        main_w, bg_w = r["main"], r["bg"]
        label = None if duet_active else r.get("label")
        # 日语歌词：把读音按字对齐成逐词 romanWord（汉字多音拍如 戻→modo 也整体挂在对应字上）
        main_w, main_attached = _attach_roman(main_w, r.get("rom") or "")
        bg_w, bg_attached = _attach_roman(bg_w, "")
        # 逐字罗马音已经显示时，整行 romanLyric 只保留合唱署名小字幕，避免罗马音重复显示
        # 两人对唱（duet_active）：左右布局本身已经区分谁在唱，不再显示 男/女/名字 小字幕
        if main_attached or bg_attached:
            rom = (label or "").strip()
        else:
            rom = _roman_with_role(label, r.get("rom"))
        if main_w:
            out.append(_make_line(main_w, r["start"], r["end"], False, is_duet, r["trans"], rom, r["role"]))
            if bg_w:
                out.append(_make_line(bg_w, bg_w[0]["startTime"], bg_w[-1]["endTime"],
                                      True, False, "", "", r["role"]))
        elif bg_w:
            if out and not out[-1]["isBG"]:
                out.append(_make_line(bg_w, bg_w[0]["startTime"], bg_w[-1]["endTime"],
                                      True, False, "", "", r["role"]))
            elif out and out[-1]["isBG"]:
                last = out[-1]
                last["words"].extend(_to_word_list(bg_w))
                last["endTime"] = max(last["endTime"], bg_w[-1]["endTime"])
            else:
                out.append(_make_line(bg_w, r["start"], r["end"], False, is_duet, r["trans"], rom, r["role"]))
    return out
