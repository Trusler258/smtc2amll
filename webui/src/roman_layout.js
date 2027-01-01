// 日语逐字罗马音：长读音自动抬高分层，避免相邻读音横向叠在一起。
//
// 每个字的读音居中在字正上方、字格保持原宽（见 style.css 的 romanWord 规则）；
// 当读音比字格宽（如 kyuu / kutsu / namida）时会溢出到相邻字上方。这里用 canvas 量出
// 每个读音和对应字的实际渲染宽度，把这类长读音向上抬一层（内联 margin-bottom 撑起），
// 同层仍会相撞的继续往更高层放；短读音不动。整行高度随层数自动撑开。
//
// 用 canvas 量宽而不是读 DOM 布局：离屏行带 content-visibility:auto 时量不到真实宽度，
// 且不用强制同步布局，性能更稳。每个行容器处理完打标记，字体/尺寸变化时强制重算。

const BASE_MARGIN_EM = 0.32;
const LANE_STEP_EM = 1.0;
const MAX_LANE = 4;
const COLLIDE_GAP_PX = 1;

export function createRomanLaneLayout(player) {
  let timer = 0;
  let pendingForce = false;
  let ctx = null;
  let fontReady = false;

  function getCtx() {
    if (!ctx) {
      const canvas = document.createElement("canvas");
      ctx = canvas.getContext("2d");
    }
    return ctx;
  }

  function fontString(cs) {
    return `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
  }

  function measure(text, cs) {
    if (!text) return 0;
    const c = getCtx();
    if (!c) return 0;
    c.font = fontString(cs);
    const ls = Number.parseFloat(cs.letterSpacing) || 0;
    return c.measureText(text).width + ls * text.length;
  }

  function charTextOf(parent, romanEl) {
    let s = "";
    for (const n of parent.childNodes) {
      if (n === romanEl) continue;
      if (n.nodeType === 3) s += n.textContent || "";
      else if (n.nodeType === 1 && !n.contains(romanEl)) s += n.textContent || "";
    }
    return s;
  }

  function layoutLine(line) {
    const els = line.querySelectorAll('[class*="romanWord"]');
    if (!els.length) return true;
    const items = [];
    const fontCache = new Map();
    let x = 0;
    // 按行内顶层顺序累加水平位置：emphasizeWrapper 文本词（宽度=字格宽）+ 空白文本节点
    const lineStyle = getComputedStyle(line);
    for (const node of line.childNodes) {
      if (node.nodeType === 3) {
        x += measure(node.textContent || "", lineStyle);
        continue;
      }
      if (node.nodeType !== 1) continue;
      const rw = node.querySelector('[class*="romanWord"]');
      const parent = rw ? rw.parentElement : null;
      if (!rw || !parent) {
        // 普通节点（无读音词）：宽度按文字量
        x += measure(node.textContent || "", getComputedStyle(node));
        continue;
      }
      let pcs = fontCache.get(parent);
      if (!pcs) {
        pcs = getComputedStyle(parent);
        fontCache.set(parent, pcs);
      }
      const ctext = charTextOf(parent, rw);
      const cellW = measure(ctext, pcs);
      const rcs = getComputedStyle(rw);
      const text = (rw.textContent || "").trim();
      const textW = measure(text, rcs);
      items.push({
        el: rw,
        cx: x + cellW / 2,
        cellW,
        textW,
        hasText: !!text,
        valid: true,
      });
      x += cellW;
    }
    // 兜底：若顶层遍历漏掉了某些 romanWord（如多层包装），按全部 els 补齐基础项
    if (items.length < els.length) {
      for (const el of els) {
        if (items.some((it) => it.el === el)) continue;
        items.push({ el, cx: x, cellW: 0, textW: 0, hasText: !!(el.textContent || "").trim(), valid: false });
      }
    }
    items.sort((a, b) => a.cx - b.cx);
    const lanes = [[]]; // 只记录各抬高层的占用区间，底层（短读音）不参与碰撞
    let measureOk = true;
    for (const it of items) {
      if (it.hasText && it.textW <= 0) measureOk = false; // 字体还没量到，先别打标记
      let lane = 0;
      if (it.valid && it.hasText && it.textW > it.cellW + 0.5) {
        lane = 1;
        const left = it.cx - it.textW / 2;
        const right = it.cx + it.textW / 2;
        for (;;) {
          const used = lanes[lane] || (lanes[lane] = []);
          let clash = false;
          for (const seg of used) {
            if (left < seg.right + COLLIDE_GAP_PX && seg.left < right + COLLIDE_GAP_PX) {
              clash = true;
              break;
            }
          }
          if (!clash || lane >= MAX_LANE) {
            used.push({ left, right });
            break;
          }
          lane += 1;
        }
      }
      const mb = BASE_MARGIN_EM + lane * LANE_STEP_EM;
      it.el.style.setProperty("margin-bottom", `${mb.toFixed(2)}em`, "important");
    }
    return measureOk;
  }

  function layout(force = false) {
    const host = player && player.getElement ? player.getElement() : null;
    if (!host) return;
    const lines = host.querySelectorAll('[class*="lyricMainLine"]');
    for (const line of lines) {
      if (!force && line.dataset.romanLanesReady === "1") continue;
      const ok = layoutLine(line);
      if (ok) line.dataset.romanLanesReady = "1";
      else delete line.dataset.romanLanesReady;
    }
  }

  function schedule(delay = 30, force = false) {
    pendingForce = pendingForce || !!force;
    if (timer) return;
    timer = window.setTimeout(() => {
      timer = 0;
      const f = pendingForce;
      pendingForce = false;
      layout(f);
    }, delay);
  }

  return { schedule, layout };
}
