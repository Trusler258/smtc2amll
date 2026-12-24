# -*- coding: utf-8 -*-
"""终端渲染（整帧重绘 + 每行独立清除，避免残影和自动换行）。

- 逐字（QRC/YRC）：按原始 units 的词/字时间着色，不伪造逐字；
- 行级（LRC）：整行高亮，不做逐字填色；
- 每行严格裁到终端列宽（中文按 2 列），颜色/进度每帧按单调时钟现算。
"""
import re
import unicodedata

from supertimer import supertimer
import config as cfg
import weblyrics

RESET = "\x1b[0m"
BOLD = "\x1b[1m"
SUNG = "\x1b[38;2;0;229;204m"        # 已唱：科技青
ACTIVE = "\x1b[1;38;2;255;255;255m"  # 当前词/字：高亮白
UNSUNG = "\x1b[38;2;110;118;128m"    # 未唱：中灰
FAINT = "\x1b[38;2;78;86;96m"        # 上下文/辅助
TRANS = "\x1b[38;2;142;160;178m"     # 翻译行
ACCENT = "\x1b[38;2;120;220;255m"

# 角色/背景和声配色：普通=青白，对唱 A=粉，对唱 B=琥珀，括弧背景人声=紫
PAL_NORMAL = {"sung": SUNG, "active": ACTIVE, "unsung": UNSUNG, "faint": FAINT}
PAL_A = {
    "sung": "\x1b[38;2;255;128;171m",
    "active": "\x1b[1;38;2;255;232;242m",
    "unsung": "\x1b[38;2;156;118;134m",
    "faint": "\x1b[38;2;96;76;86m",
}
PAL_B = {
    "sung": "\x1b[38;2;255;196;96m",
    "active": "\x1b[1;38;2;255;244;220m",
    "unsung": "\x1b[38;2;154;132;102m",
    "faint": "\x1b[38;2;96;84;68m",
}
PAL_BG = {
    "sung": "\x1b[38;2;178;150;255m",
    "active": "\x1b[1;38;2;234;226;255m",
    "unsung": "\x1b[38;2;116;106;148m",
    "faint": "\x1b[38;2;82;76;100m",
}

PREV_LINES = 2      # 当前行之前显示几行
NEXT_LINES = 4      # 当前行之后显示几行（总共最多 7 行上下文）

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]")


def fmt_time(ms):
    ms = max(0, int(ms))
    return f"{ms // 60000:02d}:{(ms % 60000) // 1000:02d}"


def _cw(ch):
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def _dw(s):
    """显示列宽（忽略 ANSI 转义）。"""
    return sum(_cw(c) for c in ANSI_RE.sub("", s))


def _clip_plain(s, width):
    """纯文本按列宽裁剪，超长加省略号。"""
    if _dw(s) <= width:
        return s
    out, used = [], 0
    for ch in s:
        w = _cw(ch)
        if used + w > max(0, width - 1):
            break
        out.append(ch)
        used += w
    return "".join(out) + "…"


def _clip_ansi(s, width):
    """带 ANSI 的行按显示列宽裁剪，保证不触发终端自动换行。"""
    if not s:
        return ""
    if _dw(s) <= width:
        return s
    out, used, i, n = [], 0, 0, len(s)
    while i < n:
        if s[i] == "\x1b":
            m = ANSI_RE.match(s, i)
            if m:
                out.append(m.group(0))
                i = m.end()
                continue
        ch = s[i]
        w = _cw(ch)
        if used + w > width:
            break
        out.append(ch)
        used += w
        i += 1
    return "".join(out) + RESET


def _styled_plain(text, color, width):
    """整段单色、按宽裁剪（用于上一行/下一行/行级歌词）。"""
    return color + _clip_plain(text.strip(), width) + RESET


_DISP_CACHE = {"key": None, "groups": [], "role_side": {}}


def _display_groups(doc, artist):
    """歌词 → 与网页同一套展示行（去掉角色前缀、拆开括号背景人声），按主行分组。"""
    key = (id(doc), artist or "")
    if _DISP_CACHE["key"] == key and _DISP_CACHE["groups"] is not None:
        return _DISP_CACHE["groups"], _DISP_CACHE["role_side"]
    try:
        lines = weblyrics.build_amll_lines(doc, artist or "")
    except Exception:
        lines = []
    roles = []
    for ln in lines:
        r = ln.get("role")
        if r and r != "chorus" and r not in roles:
            roles.append(r)
    role_side = {}
    if len(roles) >= 2:
        for i, r in enumerate(roles):
            role_side[r] = i % 2
    groups = []
    for ln in lines:
        if ln.get("isBG") and groups:
            groups[-1]["bgs"].append(ln)
        else:
            groups.append({"main": ln, "bgs": []})
    _DISP_CACHE.update(key=key, groups=groups, role_side=role_side)
    return groups, role_side


def _row_palette(ln, role_side):
    if ln.get("isBG"):
        return PAL_BG
    r = ln.get("role")
    if r in role_side:
        return PAL_A if role_side[r] == 0 else PAL_B
    return PAL_NORMAL


def _group_index(groups, ms):
    lo, hi, ans = 0, len(groups) - 1, -1
    while lo <= hi:
        mid = (lo + hi) // 2
        if groups[mid]["main"]["startTime"] <= ms:
            ans = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return ans


def _words_colored(words, eff, pal, width):
    """逐字/词着色：按网页同款词段时间判定状态，颜色随角色/背景变化。"""
    out, used = [], 0
    for w in words or []:
        txt = w.get("word") or ""
        if not txt:
            continue
        if eff >= w["endTime"]:
            color = pal["sung"]
        elif eff >= w["startTime"]:
            color = pal["active"]
        else:
            color = pal["unsung"]
        seg = []
        for ch in txt:
            if ch == "\t":
                ch = " "
            wch = _cw(ch)
            if used + wch > width:
                break
            seg.append(ch)
            used += wch
        if not seg:
            break
        piece = "".join(seg)
        if piece.strip():
            out.append(color + piece + RESET)
        else:
            out.append(piece)
    return "".join(out)


def _plain_text(words):
    return "".join((w.get("word") or "") for w in words or []).strip()


def build_frame(snap, width):
    """拼一帧文本；每一行保证不超过 width 列。"""
    width = max(20, int(width))
    title, artist = snap["title"], snap["artist"]
    dur = snap["duration_ms"]
    now_perf = supertimer()
    if snap["anchored"] and snap["anchor_perf"] > 0:
        if snap["playing"]:
            eff = snap["anchor_pos_ms"] + max(0.0, now_perf - snap["anchor_perf"]) * 1000.0 * snap["rate"]
        else:
            eff = snap["anchor_pos_ms"]
    else:
        eff = 0.0
    offset_ms = int(snap.get("lyric_offset_ms") or 0)
    lyric_eff = eff + offset_ms          # 正 offset = 歌词提前（更快/追赶），负 = 延后

    out = []
    # 顶栏
    if not title:
        out.append(" " + BOLD + _clip_plain("等待媒体播放…", width - 2) + RESET)
        out.append(FAINT + "─" * max(1, width - 2) + RESET)
        out.append("")
        out.append("  " + FAINT + "等待 SMTC 会话（播放器开始播放后出现）" + RESET)
        return "\n".join(_clip_ansi(l, width) for l in out)

    state_txt = "PLAYING" if snap["playing"] else "PAUSED"
    state_col = ACCENT if snap["playing"] else FAINT
    player = _clip_plain(snap.get("player") or "", 14)
    time_plain = f"{fmt_time(eff)} / {fmt_time(dur)}"
    mid_plain = f"{state_txt} {time_plain}"
    right_plain = f"{player}  {mid_plain}" if player else mid_plain
    avail = width - 2 - _dw(right_plain) - 1
    left_plain = f"{title}  —  {artist}"
    if _dw(left_plain) > avail:
        left_plain = _clip_plain(left_plain, max(4, avail))
    pad = max(1, width - 1 - _dw(left_plain) - _dw(right_plain))
    right_col = (ACCENT + player + RESET + "  " if player else "")
    right_col += state_col + state_txt + RESET + " " + FAINT + time_plain + RESET
    out.append(" " + BOLD + left_plain + RESET + " " * pad + right_col)
    out.append(FAINT + "─" * max(1, width - 2) + RESET)
    out.append("")

    # 歌词区
    doc = snap["lyric_doc"]
    lyr_status = snap["lyric_status"]
    if snap["lyric_gen"] != snap["gen"] or lyr_status in ("none", "loading"):
        out.append("  " + FAINT + "歌词加载中…" + RESET)
    elif lyr_status == "miss" or not doc:
        out.append("  " + FAINT + "没有找到歌词" + RESET)
    else:
        kind = doc.get("kind", "lrc")
        word_level = kind in ("qrc", "yrc", "krc", "ttml")
        body_w = max(6, width - 6)
        groups, role_side = _display_groups(doc, artist)
        if not groups:
            out.append("  " + FAINT + "没有找到歌词" + RESET)
        else:
            idx = _group_index(groups, lyric_eff)
            plan = []
            if idx < 0:
                for j in range(min(NEXT_LINES + 1, len(groups))):
                    plan.append(("main", groups[j]["main"], "next"))
                    for bg in groups[j]["bgs"][:1]:
                        plan.append(("bg", bg, "next"))
            else:
                for j in range(max(0, idx - PREV_LINES), idx):
                    plan.append(("main", groups[j]["main"], "prev"))
                plan.append(("main", groups[idx]["main"], "cur"))
                for bg in groups[idx]["bgs"]:
                    plan.append(("bg", bg, "cur"))
                for j in range(idx + 1, min(len(groups), idx + 1 + NEXT_LINES)):
                    plan.append(("main", groups[j]["main"], "next"))
                    for bg in groups[j]["bgs"][:1]:
                        plan.append(("bg", bg, "next"))

            for kind_row, ln, state in plan:
                pal = _row_palette(ln, role_side)
                words = ln.get("words") or []
                plain = _plain_text(words)
                if not plain:
                    continue
                if kind_row == "bg":
                    w2 = max(4, body_w - 2)
                    if state == "cur":
                        if word_level and lyric_eff >= ln["startTime"] - 1:
                            inner = _words_colored(words, lyric_eff, pal, w2)
                            out.append("    " + pal["unsung"] + "(" + RESET + inner + pal["unsung"] + ")" + RESET)
                        else:
                            col = pal["active"] if lyric_eff >= ln["startTime"] else pal["unsung"]
                            out.append("    " + col + _clip_plain("(" + plain + ")", body_w) + RESET)
                    elif state == "prev":
                        out.append("    " + pal["faint"] + _clip_plain("(" + plain + ")", body_w) + RESET)
                    else:
                        if word_level:
                            inner = _words_colored(words, lyric_eff, pal, w2)
                            out.append("    " + pal["unsung"] + "(" + RESET + inner + pal["unsung"] + ")" + RESET)
                        else:
                            out.append("    " + pal["unsung"] + _clip_plain("(" + plain + ")", body_w) + RESET)
                    continue
                if state == "cur":
                    prefix = "  " + ACCENT + "> " + RESET
                    if word_level:
                        out.append(prefix + _words_colored(words, lyric_eff, pal, body_w))
                    else:
                        out.append(prefix + BOLD + pal["active"] + _clip_plain(plain, body_w) + RESET)
                elif state == "prev":
                    out.append("    " + pal["faint"] + _clip_plain(plain, body_w) + RESET)
                else:
                    if word_level:
                        out.append("    " + _words_colored(words, lyric_eff, pal, body_w))
                    else:
                        out.append("    " + pal["unsung"] + _clip_plain(plain, body_w) + RESET)
                trans = (ln.get("translatedLyric") or "").strip()
                if trans:
                    out.append("    " + TRANS + _clip_plain(trans, body_w) + RESET)

    # 底栏
    out.append("")
    if snap["lyric_gen"] != snap["gen"] or lyr_status in ("none", "loading"):
        badge, badge_col = "歌词加载中", FAINT
    elif lyr_status == "miss" or not doc:
        badge, badge_col = "无歌词", FAINT
    else:
        badge = doc.get("source") or "歌词"
        if snap.get("lyric_meta") == "缓存":
            badge += " · 缓存"
        badge_col = ACCENT if doc.get("kind") in ("qrc", "yrc", "krc", "ttml") else FAINT

    off = int(snap.get("lyric_offset_ms") or 0)
    # 界面只显示相对来源基础量的微调：默认基准（普通 100 / 酷狗 180）算 0ms
    off_show = int(snap.get("lyric_offset_delta_ms") or 0)
    off_col = ACCENT if off_show else FAINT
    foot = f"  {badge_col}{badge}{RESET}  {FAINT}|{RESET}  {off_col}偏移 {off_show:+d}ms{RESET}"
    try:
        if not cfg.webui_enabled():
            foot += f"  {FAINT}|{RESET}  {FAINT}WebUI关闭·仅API{RESET}"
    except Exception:
        pass
    diff_ms = snap.get("sync_diff_ms")
    if diff_ms is not None:
        foot += f"  {FAINT}Δ{diff_ms:+.0f}ms{RESET}"
    out.append(_clip_ansi(foot, width - 1))
    hint = "  →↑ 提前  ←↓ 延后  100/500ms  Shift 10/50ms  0 复位"
    out.append(FAINT + _clip_plain(hint, width - 1) + RESET)
    return "\n".join(_clip_ansi(l, width) for l in out)


def build_log_frame(lines, width):
    """控制台日志模式：显示最近日志（带时间戳，由 logbus 维护），替代歌词界面。"""
    width = max(20, int(width))
    head = (f" {BOLD}smtc2amll{RESET}  {ACCENT}日志模式{RESET}  "
            f"{FAINT}最近事件（WebUI 设置 → 来源与终端 可切回歌词）{RESET}")
    out = [_clip_ansi(head, width), FAINT + "─" * max(1, width - 2) + RESET]
    rows = lines or []
    if not rows:
        out.append("  " + FAINT + "暂无日志" + RESET)
    for ln in rows:
        plain = re.sub(r"\x1b\[[0-9;]*m", "", str(ln)).replace("\t", "  ")
        while _dw(plain) > width - 2:
            plain = plain[:-1]
        out.append("  " + plain)
    return "\n".join(_clip_ansi(l, width) for l in out)
