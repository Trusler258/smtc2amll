"""日语歌词逐字罗马音（romanWord）生成与对齐。

背景：AMLL 的整行罗马音（romanLyric）是一整串「mo do re na i ka ra」，不会按字对齐；
但 AMLL 的歌词词（word）支持逐词 romanWord，渲染在对应字的上方。
本模块把一行日文拆成逐字词，并把读音分给每个字（汉字可以占多个音，如 戻 → modo）。

- 优先使用歌词里已有的整行罗马音（若有）按音拍切分给每个字，保留官方拼写（wa / wo / 长音等）；
- 没有整行罗马音时，用 pykakasi（可选依赖）取汉字读音，再自己转罗马音；
- pykakasi 缺失时返回 None，调用方保持原来的整行罗马音显示，不影响其他功能。
"""
import re

_KANA_RE = re.compile(r"[\u3040-\u309f\u30a0-\u30ff]")
_CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\u3005\u3006]")
_SMALL_KANA = set("ゃゅょぁぃぅぇぉゎ")

_SINGLE = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o",
    "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so",
    "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no",
    "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo",
    "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro",
    "わ": "wa", "ゐ": "i", "ゑ": "e", "を": "wo", "ん": "n",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go",
    "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do",
    "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ゔ": "vu", "ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o",
    "ゃ": "ya", "ゅ": "yu", "ょ": "yo", "ゎ": "wa",
}
_DIGRAPH = {
    "きゃ": "kya", "きゅ": "kyu", "きょ": "kyo",
    "しゃ": "sha", "しゅ": "shu", "しょ": "sho",
    "ちゃ": "cha", "ちゅ": "chu", "ちょ": "cho",
    "にゃ": "nya", "にゅ": "nyu", "にょ": "nyo",
    "ひゃ": "hya", "ひゅ": "hyu", "ひょ": "hyo",
    "みゃ": "mya", "みゅ": "myu", "みょ": "myo",
    "りゃ": "rya", "りゅ": "ryu", "りょ": "ryo",
    "ぎゃ": "gya", "ぎゅ": "gyu", "ぎょ": "gyo",
    "じゃ": "ja", "じゅ": "ju", "じょ": "jo",
    "びゃ": "bya", "びゅ": "byu", "びょ": "byo",
    "ぴゃ": "pya", "ぴゅ": "pyu", "ぴょ": "pyo",
    "ふぁ": "fa", "ふぃ": "fi", "ふぇ": "fe", "ふぉ": "fo",
    "てぃ": "ti", "でぃ": "di", "とぅ": "tu", "どぅ": "du",
    "うぃ": "wi", "うぇ": "we", "うぉ": "wo", "ゔぁ": "va",
}
_VOWELS = set("aeiou")

_kakasi = None
_kakasi_failed = False
_mora_count_cache = {}
# 整行罗马音拆分结果缓存：(text, rom) -> char_roman 或 None（失败）
_line_cache = {}


def _get_kakasi():
    global _kakasi, _kakasi_failed
    if _kakasi is not None:
        return _kakasi
    if _kakasi_failed:
        return None
    try:
        import pykakasi  # 可选依赖
        _kakasi = pykakasi.kakasi()
    except Exception:
        _kakasi_failed = True
        return None
    return _kakasi


def _to_hira(text):
    out = []
    for ch in text or "":
        o = ord(ch)
        if 0x30A1 <= o <= 0x30F6:
            out.append(chr(o - 0x60))
        elif ch == "ヴ":
            out.append("ゔ")
        else:
            out.append(ch)
    return "".join(out)


def has_kana(text):
    return bool(_KANA_RE.search(text or ""))


def _parse_moras(hira):
    """把平假名读音拆成音拍：きょ 1 拍、っ 单独 1 拍、ー 1 拍；标点/西文等非假名忽略。"""
    out = []
    for ch in _to_hira(hira):
        if not (0x3041 <= ord(ch) <= 0x309F or ch == "ー"):
            continue
        if ch in _SMALL_KANA and out and out[-1] not in ("っ", "ー"):
            out[-1] += ch
        else:
            out.append(ch)
    return out


def _kanji_mora_count(ch):
    n = _mora_count_cache.get(ch)
    if n is not None:
        return n
    k = _get_kakasi()
    n = 1
    if k is not None:
        try:
            hira = "".join(x.get("hira") or x.get("orig") or "" for x in k.convert(ch))
            ms = _parse_moras(hira)
            if ms:
                n = len(ms)
        except Exception:
            n = 1
    _mora_count_cache[ch] = n
    return n


def _mora_to_romaji(mora):
    if mora in _SINGLE:
        return _SINGLE[mora]
    if mora in _DIGRAPH:
        return _DIGRAPH[mora]
    # 未覆盖的组合（含小假名的生僻音）：退化为按字符拼接
    return "".join(_SINGLE.get(ch, ch) for ch in mora)


def _last_vowel(tok):
    for ch in reversed(tok or ""):
        if ch in _VOWELS:
            return ch
    return ""


def _allocate_group_moras(chars, hira):
    """把一组（pykakasi 输出的连续原文字符及其总读音）按字拆分读音音拍。"""
    moras = _parse_moras(hira)
    if len(chars) == 1:
        c = chars[0]
        if not (has_kana(c) or _CJK_RE.match(c)):
            return [[]]
        out = [moras]
        if c == "は" and out[0] and out[0][-1] == "は":
            out[0][-1] = "わ"
        elif c == "へ" and out[0] and out[0][-1] == "へ":
            out[0][-1] = "え"
        return out
    m_total = len(moras)
    counts = []
    kanji_idx = []
    for i, c in enumerate(chars):
        if has_kana(c):
            counts.append(0 if c in _SMALL_KANA else 1)
        elif _CJK_RE.match(c):
            counts.append(0)  # 待分配
            kanji_idx.append(i)
        else:
            # 空白、标点、西文等非日文字符不占读音
            counts.append(0)
    fixed = sum(counts)
    remain = m_total - fixed
    if kanji_idx:
        if remain <= 0:
            # 读音由假名完全解释（极少见），把剩余音拍都给第一个汉字
            counts[kanji_idx[0]] = 1
        else:
            cand = [max(1, _kanji_mora_count(chars[i])) for i in kanji_idx]
            s = sum(cand)
            raw = [remain * c / s for c in cand]
            alloc = [int(x) for x in raw]
            left = remain - sum(alloc)
            order = sorted(range(len(raw)), key=lambda j: raw[j] - alloc[j], reverse=True)
            j = 0
            while left > 0 and order:
                alloc[order[j % len(order)]] += 1
                left -= 1
                j += 1
            for k, i in enumerate(kanji_idx):
                counts[i] = alloc[k]
    else:
        # 全是假名但数量不一致（小假名/长音等）：逐字尽量兜底
        if fixed != m_total:
            counts = [1 if c not in _SMALL_KANA else 0 for c in chars]
            counts[-1] += m_total - sum(counts)
    # 按顺序切分音拍
    out, pos = [], 0
    for cnt in counts:
        out.append(moras[pos:pos + cnt])
        pos += cnt
    if pos < m_total and out:
        out[-1].extend(moras[pos:])
    # 助词 は / へ：位于组尾（或单独成组）时按实际发音读 wa / e
    if chars and out:
        last = chars[-1]
        if last == "は" and out[-1] and out[-1][-1] == "は":
            out[-1][-1] = "わ"
        elif last == "へ" and out[-1] and out[-1][-1] == "へ":
            out[-1][-1] = "え"
    return out


def _char_readings(text):
    """返回 (list[list[mora]]（与 text 每个字符对齐）, list[(group_start, group_end)] 或 None)。"""
    k = _get_kakasi()
    if k is None:
        return None
    try:
        groups = k.convert(text)
    except Exception:
        return None
    if "".join(str(g.get("orig") or "") for g in groups) != text:
        # 极少数情况下 pykakasi 改写/合并了原文，退回逐字对齐会错位，直接放弃
        return None
    per_char = [[] for _ in text]
    pos = 0
    for g in groups:
        orig = str(g.get("orig") or "")
        hira = str(g.get("hira") or orig)
        if not orig:
            continue
        if len(orig) == 1:
            per_char[pos] = _allocate_group_moras(orig, hira)[0]
        else:
            parts = _allocate_group_moras(orig, hira)
            for j, part in enumerate(parts):
                if pos + j < len(per_char):
                    per_char[pos + j] = part
        pos += len(orig)
    return per_char


def _tokens_from_moras(char_moras):
    """把逐字音拍转成 (char_index, token) 列表：っ 并入下一字声母、ー 拉长上一字元音。"""
    flat = []
    for ci, ms in enumerate(char_moras):
        for m in ms:
            flat.append((ci, m))
    tokens = []
    pending_gem = False
    for idx, (ci, m) in enumerate(flat):
        if m == "っ":
            pending_gem = True
            continue
        if m == "ー":
            if tokens:
                tci, t = tokens[-1]
                v = _last_vowel(t)
                if v:
                    tokens[-1] = (tci, t + v)
            continue
        tok = _mora_to_romaji(m)
        if m == "ん":
            # ん 后接元音 / y 时加撇号（n'a / n'i…）
            if idx + 1 < len(flat):
                nxt = _mora_to_romaji(flat[idx + 1][1])
                if nxt and (nxt[0] in _VOWELS or nxt.startswith("y")):
                    tok = "n'"
        if pending_gem:
            if tok.startswith("ch"):
                tok = "t" + tok
            elif tok.startswith("sh"):
                tok = "s" + tok
            elif tok.startswith("ts"):
                tok = "t" + tok
            elif tok and tok[0] not in _VOWELS and tok[0].isalpha():
                tok = tok[0] + tok
            pending_gem = False
        tokens.append((ci, tok))
    return tokens


def _char_romans(text, rom=""):
    """返回与 text 每个字符对齐的罗马音列表；不适用/失败返回 None。"""
    key = (text, rom or "")
    if key in _line_cache:
        return _line_cache[key]
    res = None
    try:
        if (has_kana(text) or (rom and _CJK_RE.search(text))) and _get_kakasi() is not None:
            char_moras = _char_readings(text)
            if char_moras is not None:
                tokens = _tokens_from_moras(char_moras)
                official = (rom or "").split()
                if official and len(official) == len(tokens):
                    tokens = [(ci, official[i]) for i, (ci, _t) in enumerate(tokens)]
                per_char = [""] * len(text)
                for ci, tok in tokens:
                    if 0 <= ci < len(per_char):
                        per_char[ci] += tok
                if any(per_char):
                    res = per_char
    except Exception:
        res = None
    if len(_line_cache) > 2000:
        _line_cache.clear()
    _line_cache[key] = res
    return res


def _split_words(words):
    """把含日文的词拆成逐字词（时间按字符数均分）；纯西文/标点/空白保持原样成组。"""
    out = []
    for w in words:
        text = w.get("word") or ""
        st, en = w.get("startTime", 0), w.get("endTime", 0)
        if not text:
            continue
        # 切成「日文字符」与「其他连续串」两类片段
        pieces = []
        buf = ""
        for ch in text:
            is_jp = bool(_KANA_RE.match(ch) or _CJK_RE.match(ch))
            if is_jp:
                if buf:
                    pieces.append(buf)
                    buf = ""
                pieces.append(ch)
            else:
                buf += ch
        if buf:
            pieces.append(buf)
        if len(pieces) <= 1:
            out.append(dict(w))
            continue
        # 按片段权重分配时间：日文字 1，其他串按字符数（空白权重 0.3 少占点）
        weights = []
        for p in pieces:
            if p.strip() == "":
                weights.append(0.3)
            elif _KANA_RE.match(p[0]) or _CJK_RE.match(p[0]):
                weights.append(1.0)
            else:
                weights.append(float(max(1, len(p))))
        total = sum(weights) or 1.0
        acc = 0.0
        cur = st
        for p, wt in zip(pieces, weights):
            acc += wt
            nxt = int(round(st + (en - st) * acc / total))
            end = max(cur + 1, min(en, nxt))
            out.append({"word": p, "startTime": int(cur), "endTime": int(end)})
            cur = end
    return out


def attach_word_romans(words, rom=""):
    """给一行歌词的词附加 romanWord。

    返回 (new_words, attached)。
    attached=True 时每字读音已对齐，调用方应清空整行 romanLyric（避免重复显示）；
    attached=False 时原样返回 words，调用方保留原来的整行罗马音显示。
    """
    if not words:
        return words, False
    text = "".join((w.get("word") or "") for w in words)
    if not text.strip():
        return words, False
    per_char = _char_romans(text, rom)
    if not per_char:
        return words, False
    # 把原 words 拆成逐字词后，按展开后的字符顺序一一对应 romanWord
    split_words = _split_words(words)
    # _split_words 后的片段文本拼接应等于原文；逐字对应罗马音
    out = []
    ci = 0
    ok = True
    for w in split_words:
        wt = w.get("word") or ""
        if ci + len(wt) > len(per_char):
            ok = False
            break
        rom_word = "".join(per_char[ci:ci + len(wt)])
        nw = dict(w)
        # 无读音片段（空白/标点/西文）不挂 romanWord：避免多字符词被按列布局拆行，
        # 字底对齐由 CSS 的 vertical-align: bottom 天然保持（读音在字上方，不占底部）
        if rom_word:
            nw["romanWord"] = rom_word
        out.append(nw)
        ci += len(wt)
    if not ok or ci != len(per_char):
        return words, False
    return out, True
