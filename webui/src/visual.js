function clamp(value, lo, hi) {
  return Math.max(lo, Math.min(hi, value));
}

export function createVisual(onToggle) {
  const $ = (id) => document.getElementById(id);
  const cardRig = $("cardRig");
  const cardStage = $("cardStage");
  const leftCol = $("leftCol");
  const vinylDisc = $("vinylDisc");
  const cardAura = $("cardAura");
  const beatFlash = $("beatFlash");
  const specCanvas = $("spectrumCanvas");
  // 不再跟随系统 prefers-reduced-motion：部分 Windows 关闭“动画效果”时桌面浏览器会一直上报
  // reduce，导致桌面端背景不流动、闪光不显示、唱片摆幅只剩 5.6°，而手机端正常。
  // 现在桌面与手机统一完整动效；需要关闭节拍闪动可用设置里的“背景律动”。

  // 封面卡片厚度：4 层薄片叠出侧边（总厚度与 8 层版一致，3D 合成的子层数减半）
  const front = cardRig ? cardRig.querySelector(".album-front") : null;
  if (cardRig && front) {
    for (let i = 1; i <= 4; i++) {
      const d = document.createElement("div");
      d.className = "album-layer";
      d.style.transform = "translateZ(-" + (i * 2.8).toFixed(1) + "px)";
      d.style.background = "hsl(240 9% " + (42 - i * 5.2).toFixed(1) + "%)";
      cardRig.insertBefore(d, front);
    }
  }
  // 黑胶边缘厚度：2 层（视觉厚度不变，减少 3D 子层）
  const vinylWrap = cardRig ? cardRig.querySelector(".vinyl-wrapper") : null;
  if (vinylWrap && vinylDisc) {
    for (let i = 1; i <= 2; i++) {
      const d = document.createElement("div");
      d.className = "vinyl-rim";
      d.style.transform = "translateZ(-" + (i * 2.0).toFixed(1) + "px)";
      d.style.background = "hsl(240 6% " + (28 - i * 10).toFixed(1) + "%)";
      vinylWrap.insertBefore(d, vinylDisc);
    }
  }

  const glare = cardRig ? cardRig.querySelector(".album-glare") : null;
  let cardW = 0;
  if (cardRig) {
    const measure = () => {
      cardW = cardRig.clientWidth || 0;
    };
    measure();
    if (window.ResizeObserver) {
      try {
        new ResizeObserver(measure).observe(cardRig);
      } catch {
        /* ignore */
      }
    }
  }

  const SW = 7;    // 唱片左右摆幅（30.4° → 14° → 7°，约为上版一半）
  const st = { rx: 0, ry: 0, px: 0, py: 0, hov: 0, hovTarget: 0, ang: 0, spd: 0 };
  // 每帧样式写入缓存：值没变就不碰 style，减少无效样式重算（节拍闪动关闭 / 静止时几乎零写入）
  const wr = { card: "", glare: "", vinyl: "", flashOp: "", flashTf: "", aura: "" };

  // 音频分析帧（/api/spectrum）：用于背景律动与底部频谱线
  const spec = {
    active: false, bpm: 0, low: 0, rms: 0, impact: 0, onset: 0, pulse: 0,
    bands: [], prevBass: 0, bassSlow: 0, bassInit: false, hit: 0, at: 0,
    bassAtt: 1, bassRel: 1, hasLevels: false, hasRel: false, relHold: 0,
    barsTarget: null, barsSmooth: null, hasBars: false,
  };
  const fx = { wash: 0 };

  // ===== 唱片下方频谱线：40 段对数频段（后端 20Hz–20kHz、1kHz 居中），只画柱顶连线 =====
  const sctx = specCanvas ? specCanvas.getContext("2d") : null;
  const sx = {
    w: 0, h: 0, dpr: 0, grad: null, gradW: 0, gradHue: -999, gradAt: -1e9,
    vis: 0, pts: [], dirty: false,
  };

  function resizeSpectrum() {
    if (!specCanvas || !sctx) return;
    const rect = specCanvas.getBoundingClientRect();
    const w = Math.max(1, Math.round(rect.width));
    const h = Math.max(1, Math.round(rect.height));
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    if (w === sx.w && h === sx.h && dpr === sx.dpr) return;
    sx.w = w;
    sx.h = h;
    sx.dpr = dpr;
    specCanvas.width = Math.max(1, Math.round(w * dpr));
    specCanvas.height = Math.max(1, Math.round(h * dpr));
    sctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    sx.grad = null;
  }

  if (specCanvas && sctx) {
    resizeSpectrum();
    window.addEventListener("resize", resizeSpectrum);
    if (window.ResizeObserver) {
      try {
        new ResizeObserver(resizeSpectrum).observe(specCanvas);
      } catch {
        /* ignore */
      }
    }
  }

  function drawSpectrum(now, dt, info) {
    if (!specCanvas || !sctx) return;
    const enabled = !(info && info.spectrum === false) && spec.hasBars && !!spec.barsSmooth;
    const active = enabled && spec.active && !!(info && info.playing);
    let any = false;
    if (spec.barsSmooth) {
      const n = spec.barsSmooth.length;
      const rise = 1 - Math.exp(-dt / 0.02);
      const fall = 1 - Math.exp(-dt / 0.16);
      for (let i = 0; i < n; i++) {
        const tgt = active && spec.barsTarget ? spec.barsTarget[i] : 0;
        const cur = spec.barsSmooth[i];
        const next = cur + (tgt - cur) * (tgt > cur ? rise : fall);
        spec.barsSmooth[i] = next;
        if (next > 0.004) any = true;
      }
    }
    sx.vis += ((active ? 1 : 0) - sx.vis) * (1 - Math.exp(-dt / (active ? 0.25 : 0.45)));
    if (sx.w < 2 || sx.h < 2) resizeSpectrum();
    if (sx.w < 2 || sx.h < 2) return;
    if (sx.vis < 0.002 && !any) {
      if (sx.dirty) {
        sctx.clearRect(0, 0, sx.w, sx.h);
        sx.dirty = false;
      }
      sx.vis = 0;
      return;
    }
    sx.dirty = true;
    const W = sx.w;
    const H = sx.h;
    sctx.clearRect(0, 0, W, H);
    if (!spec.barsSmooth || !spec.barsSmooth.length) return;

    // 渐变颜色跟着当前曲目主题色走（调色板写在 #app 上并整体继承，读画布的计算样式才能拿到过渡中的实时值），
    // 横跨 5 个色相，形成彩色频谱线
    const cs = getComputedStyle(specCanvas);
    const h1 = parseFloat(cs.getPropertyValue("--h1")) || 224;
    if (!sx.grad || sx.gradW !== W || Math.abs(h1 - sx.gradHue) > 0.5 || now - sx.gradAt > 1500) {
      sx.gradW = W;
      sx.gradHue = h1;
      sx.gradAt = now;
      const g = sctx.createLinearGradient(0, 0, W, 0);
      const stops = [
        [0.0, (h1 + 330) % 360, 88, 64],
        [0.25, (h1 + 55) % 360, 90, 64],
        [0.5, (h1 + 130) % 360, 86, 66],
        [0.75, (h1 + 215) % 360, 88, 64],
        [1.0, (h1 + 300) % 360, 90, 64],
      ];
      for (const [p, hue, sat, li] of stops) {
        g.addColorStop(p, `hsla(${hue.toFixed(1)}, ${sat}%, ${li}%, 1)`);
      }
      sx.grad = g;
    }

    const n = spec.barsSmooth.length;
    // 画布在 .progress-visual 顶部 35px：底边正好对齐进度条上边沿（padding-top 28 + 条上沿 7），
    // 横向从 x=0 到 x=W 铺满整个进度条宽度，不再留左右边距
    const baseY = H - 0.5;
    const topY = 3;
    const spanY = Math.max(1, baseY - topY);
    const pts = sx.pts;
    for (let i = 0; i < n; i++) {
      const x = n === 1 ? W * 0.5 : (i / (n - 1)) * W;
      const v = Math.pow(clamp(spec.barsSmooth[i], 0, 1), 0.82);
      pts[i] = [x, baseY - v * spanY];
    }
    const trace = () => {
      sctx.beginPath();
      sctx.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < n - 1; i++) {
        const mx = (pts[i][0] + pts[i + 1][0]) * 0.5;
        const my = (pts[i][1] + pts[i + 1][1]) * 0.5;
        sctx.quadraticCurveTo(pts[i][0], pts[i][1], mx, my);
      }
      if (n > 1) {
        sctx.quadraticCurveTo(pts[n - 1][0], pts[n - 1][1], pts[n - 1][0], pts[n - 1][1]);
      }
    };

    const vis = sx.vis;
    // 不按进度硬切亮暗（会在曲线中间出现一条明暗接缝，融合感差）：
    // 整条频谱保持同一彩色渐变亮度，进度由下方白色进度条填充表示；频谱从条上沿自然长出
    sctx.strokeStyle = sx.grad;
    sctx.lineJoin = "round";
    sctx.lineCap = "butt";
    trace();
    sctx.lineTo(pts[n - 1][0], baseY);
    sctx.lineTo(pts[0][0], baseY);
    sctx.closePath();
    sctx.globalAlpha = 0.11 * vis;
    sctx.fillStyle = sx.grad;
    sctx.fill();

    for (const [lw, alpha] of [[4.6, 0.12], [2.4, 0.36], [1.25, 0.96]]) {
      sctx.globalAlpha = alpha * vis;
      sctx.lineWidth = lw;
      trace();
      sctx.stroke();
    }
    sctx.globalAlpha = 1;
    sctx.lineCap = "round";
  }
  // 旧后端回退用：40–106Hz 为主（底鼓/贝斯），106–173Hz 递减带一点敲击感
  const BASS_W = [1.0, 1.0, 0.9, 0.75, 0.55, 0.35];
  const BASS_SUM = 4.55;

  function setSpectrum(frame) {
    if (!frame || typeof frame !== "object") return;
    spec.active = !!frame.active;
    spec.bpm = Number(frame.bpm) || 0;
    spec.low = Number(frame.low) || 0;
    spec.rms = Number(frame.rms) || 0;
    spec.impact = Number(frame.impact) || 0;
    spec.onset = Number(frame.onset) || 0;
    spec.pulse = Number(frame.pulse) || 0;
    const bands = Array.isArray(frame.bands) ? frame.bands : [];
    spec.bands = bands;
    const t = performance.now();
    const sdt = spec.at ? clamp((t - spec.at) / 1000, 0.004, 0.2) : 0.012;
    spec.at = t;
    // 优先用后端 MilkDrop/projectM 式相对低音能量（bass_att）：线性幅度按 20–320Hz 求和，
    // 再除以约 4.2s 长平均，得到与音量无关、常态≈1.0 的数值；鼓点/贝斯重音会冲到 1.4~2.5。
    // 这样不需要前端猜阈值，也能自适应安静段落；旧后端没有该字段时回退到频段差值算法。
    const att = Number(frame.bass_att);
    spec.hasLevels = Number.isFinite(att);
    if (spec.hasLevels) spec.bassAtt = att;
    const rel = Number(frame.bass_rel);
    spec.hasRel = Number.isFinite(rel);
    if (spec.hasRel) spec.bassRel = rel;
    // 频谱线：后端 40 段 20Hz–20kHz 对数频段（1kHz 居中，0–255），无该字段的旧后端不显示
    const rawBars = Array.isArray(frame.bars) ? frame.bars : null;
    if (rawBars && rawBars.length) {
      if (!spec.barsTarget || spec.barsTarget.length !== rawBars.length) {
        spec.barsTarget = new Float32Array(rawBars.length);
        spec.barsSmooth = new Float32Array(rawBars.length);
      }
      spec.hasBars = true;
      for (let i = 0; i < rawBars.length; i++) {
        spec.barsTarget[i] = clamp((Number(rawBars[i]) || 0) / 255, 0, 1);
      }
    } else {
      spec.hasBars = false;
    }
    if (spec.active) {
      if (spec.hasLevels) {
        // bass_att≈1.0 为常态，起伏的鼓点/贝斯会到 1.4~2.5；用软饱和曲线保留强弱层次，
        // 避免所有鼓点都顶到 1 造成“一直亮”（1.3→0.25 / 1.5→0.40 / 2.0→0.65 / 3.0→0.89）
        const attPulse = 1 - Math.exp(-Math.max(0, spec.bassAtt - 1.04) * 1.1);
        // bass_rel 是未做快平滑的瞬时比值：鼓点刚进 FFT 窗的那一帧就响应，用来压掉上升沿延迟；
        // 衰减抖动由前端包络兜底（只向上取 max，不会因为瞬时掉到 0 而变暗）
        const relPulse = spec.hasRel
          ? 1 - Math.exp(-Math.max(0, spec.bassRel - 1.04) * 0.95)
          : 0;
        // 瞬时 rel 每 10ms 抖得很厉害，直接取 max 会让亮度出现锯齿/断层：
        // 用 ~0.22s 的快速峰值保持（向上的瞬时峰立即采纳、之后平滑回落）把它抹顺
        spec.relHold = Math.max(relPulse, spec.relHold * Math.exp(-sdt / 0.22));
        spec.hit = clamp(Math.max(attPulse, spec.relHold), 0, 1);
      } else if (bands.length) {
        let bass = 0;
        for (let i = 0; i < BASS_W.length; i++) bass += (Number(bands[i]) || 0) * BASS_W[i];
        bass /= 255 * BASS_SUM;
        if (!spec.bassInit) {
          spec.bassInit = true;
          spec.prevBass = bass;
          spec.bassSlow = bass;
        }
        const dBass = Math.max(0, bass - spec.prevBass);
        spec.prevBass = bass;
        spec.bassSlow += (bass - spec.bassSlow) * (1 - Math.exp(-sdt / 1.3));
        const accent = Math.max(0, bass - spec.bassSlow);
        const impact = Number(frame.impact) || 0;
        const onset = Number(frame.onset) || 0;
        spec.hit = clamp(dBass * 4.2 + accent * 1.8 + impact * 1.2 + onset * 0.1, 0, 1);
      } else {
        spec.hit = 0;
      }
    } else {
      spec.prevBass = 0;
      spec.bassSlow = 0;
      spec.bassInit = false;
      spec.relHold = 0;
      spec.at = 0;
      spec.hit = 0;
    }
  }

  if (cardRig) {
    const limit = (v) => Math.max(-1.3, Math.min(1.3, v));
    cardRig.addEventListener("pointermove", (evt) => {
      const r = (cardStage || cardRig).getBoundingClientRect();
      st.px = limit(((evt.clientX - r.left) / Math.max(1, r.width)) * 2 - 1);
      st.py = limit(((evt.clientY - r.top) / Math.max(1, r.height)) * 2 - 1);
      st.hovTarget = 1;
    });
    cardRig.addEventListener("pointerleave", () => {
      st.hovTarget = 0;
      st.px = 0;
      st.py = 0;
    });
    cardRig.addEventListener("click", () => {
      if (typeof onToggle === "function") onToggle();
    });
    cardRig.addEventListener("keydown", (evt) => {
      if (evt.key === "Enter") {
        evt.preventDefault();
        if (typeof onToggle === "function") onToggle();
      }
    });
  }

  function setPlaying(playing) {
    if (cardRig) cardRig.classList.toggle("is-paused", !playing);
    if (leftCol) leftCol.classList.toggle("is-playing", playing);
  }

  // ===== 切歌唱片换碟动画 =====
  // 下一首：卡片停止摇摆回正 → 旧碟从盒内抽出 → 旧碟往下掉出画面 → 新碟（新封面）从画面上方飞入 →
  //        插回唱片盒 → 播放中再滑回半露位置继续转。
  // 上一首：方向上下相反 —— 旧碟抽出后往上飞出画面 → 新碟从底下画面外飞上来 → 插回唱片盒。
  // 旧碟用克隆节点演完飞出（保留旧封面），原 vinyl-wrapper 隐藏到新碟入场时再显示（封面已换成新歌）。
  const SWAP = { settle: 0.42, eject: 0.48, fall: 0.58, arrive: 0.78, insert: 0.5, resume: 0.52 };
  const swap = {
    active: false, t: 0, out: null, startX: 0, wrapH: 300, vh: 900,
    topOff: -600, bottomOff: 900, dir: "next",
  };
  const easeInOut3 = (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
  const easeOut3 = (p) => 1 - Math.pow(1 - p, 3);
  const easeIn2 = (p) => p * p;

  function finishTrackSwap() {
    if (swap.out) {
      swap.out.remove();
      swap.out = null;
    }
    swap.active = false;
    swap.t = 0;
    if (cardRig) cardRig.classList.remove("is-swapping");
    if (vinylWrap) {
      vinylWrap.style.transition = "";
      vinylWrap.style.visibility = "";
      vinylWrap.style.transform = "";
      vinylWrap.style.opacity = "";
    }
  }

  function startTrackSwap(direction) {
    if (!cardRig || !vinylWrap || !vinylDisc) return;
    // 后台标签页不启动换碟动画（切回来也不补播）
    if (document.hidden) {
      finishTrackSwap();
      return;
    }
    if (swap.active) finishTrackSwap();
    const oldPlaying = !cardRig.classList.contains("is-paused");
    const startX = oldPlaying ? 54 : 0; // 旧碟当前所在位置：播放中半露 54%，暂停在盒内 0
    const rect = cardRig.getBoundingClientRect();
    const vh = Math.max(320, window.innerHeight || 800);
    const wrapH = vinylWrap.offsetHeight || Math.round(rect.width) || 300;
    const out = vinylWrap.cloneNode(true);
    out.querySelectorAll("[id]").forEach((n) => n.removeAttribute("id"));
    out.classList.add("vinyl-out");
    out.style.transition = "none";
    out.style.visibility = "visible";
    out.style.opacity = "1";
    out.style.transform = `translate3d(${startX}%, 0px, -40px)`;
    const cloneDisc = out.querySelector(".vinyl-disc");
    if (cloneDisc) cloneDisc.style.rotate = vinylDisc.style.rotate || "0deg";
    const frontEl = cardRig.querySelector(".album-front");
    cardRig.insertBefore(out, frontEl || null);

    swap.active = true;
    swap.t = 0;
    swap.out = out;
    swap.startX = startX;
    swap.wrapH = wrapH;
    swap.vh = vh;
    swap.dir = direction === "prev" ? "prev" : "next";
    swap.topOff = -(Math.max(0, rect.top) + wrapH + 80);
    swap.bottomOff = (vh - Math.max(0, rect.top)) + 60;
    cardRig.classList.add("is-swapping");
    vinylWrap.style.transition = "none";
    vinylWrap.style.visibility = "hidden";
    vinylWrap.style.transform = `translate3d(${startX}%, 0px, -40px)`;
  }

  function updateTrackSwap(dt, info) {
    if (!swap.active) return;
    // 换碟动画关闭时直接结束（保留当前封面），不再逐帧演换碟
    if (info && info.swapAnim === false) {
      finishTrackSwap();
      return;
    }
    swap.t += dt;
    const t = swap.t;
    const playing = !!(info && info.playing);
    const t1 = SWAP.settle;
    const t2 = t1 + SWAP.eject;
    const t3 = t2 + SWAP.fall;
    const t4 = t3 + SWAP.arrive;
    const t5 = t4 + SWAP.insert;
    const t6 = t5 + SWAP.resume;
    const ejectX = 66;
    const up = swap.dir === "prev";
    const exitY = swap.vh + swap.wrapH * 1.2;

    let outVisible = false;
    let outX = 0, outY = 0, outRot = 0, outAlpha = 1;
    let newVisible = false;
    let newX = 0, newY = 0, newRot = 0;

    if (t < t1) {
      // 1. 卡片回正的同时，旧碟收回唱片盒内
      const p = easeInOut3(Math.max(0, Math.min(1, t / SWAP.settle)));
      outVisible = true;
      outX = swap.startX * (1 - p);
    } else if (t < t2) {
      // 2. 旧碟从唱片盒抽出
      const p = easeInOut3(Math.max(0, Math.min(1, (t - t1) / SWAP.eject)));
      outVisible = true;
      outX = ejectX * p;
    } else if (t < t3) {
      // 3. 旧碟飞出画面：下一首往下掉，上一首往上飞
      const p = Math.max(0, Math.min(1, (t - t2) / SWAP.fall));
      outVisible = true;
      outX = ejectX + 5 * p;
      outY = (up ? -1 : 1) * exitY * easeIn2(p);
      outRot = (up ? -1 : 1) * 20 * p;
      outAlpha = 1 - 0.3 * p;
    } else if (t < t4) {
      // 4. 新碟（新封面）入场：下一首从上方飞入，上一首从下方飞上来
      if (swap.out) {
        swap.out.remove();
        swap.out = null;
      }
      const p = Math.max(0, Math.min(1, (t - t3) / SWAP.arrive));
      const e = easeOut3(p);
      const startY = up ? swap.bottomOff : swap.topOff;
      newVisible = true;
      newX = ejectX;
      newY = startY * (1 - e);
      newRot = (up ? 1 : -1) * 15 * (1 - e);
    } else if (t < t5) {
      // 5. 新碟插回唱片盒
      const p = easeInOut3(Math.max(0, Math.min(1, (t - t4) / SWAP.insert)));
      newVisible = true;
      newX = ejectX * (1 - p);
    } else if (playing && t < t6) {
      // 6. 若新歌在播放，滑回半露位置继续正常旋转（CSS 正常状态也是 54%）
      const p = easeOut3(Math.max(0, Math.min(1, (t - t5) / SWAP.resume)));
      newVisible = true;
      newX = 54 * p;
    } else {
      finishTrackSwap();
      return;
    }

    if (swap.out) {
      if (outVisible) {
        swap.out.style.visibility = "visible";
        swap.out.style.opacity = outAlpha.toFixed(3);
        swap.out.style.transform =
          `translate3d(${outX.toFixed(2)}%, ${outY.toFixed(1)}px, -40px) rotate(${outRot.toFixed(2)}deg)`;
      } else {
        swap.out.style.visibility = "hidden";
      }
    }
    if (newVisible) {
      vinylWrap.style.visibility = "visible";
      vinylWrap.style.opacity = "1";
      vinylWrap.style.transform =
        `translate3d(${newX.toFixed(2)}%, ${newY.toFixed(1)}px, -40px) rotate(${newRot.toFixed(2)}deg)`;
    } else {
      vinylWrap.style.visibility = "hidden";
    }
  }

  function update(now, dt, info) {
    dt = clamp(Number(dt) || 0, 0, 0.06);
    const playing = !!(info && info.playing);
    const sec = now / 1000;
    const lowPerf = !!(info && info.lowPerf);

    // 低性能/兼容模式：不做律动、频谱、光晕/反光逐帧更新、3D 与换碟动画
    if (lowPerf) {
      if (swap.active) finishTrackSwap();
      fx.wash = 0;
      if (glare && glare.style.transform) glare.style.transform = "";
      if (beatFlash) {
        if (beatFlash.style.opacity !== "0") beatFlash.style.opacity = "0";
        if (beatFlash.style.transform !== "scale(1)") beatFlash.style.transform = "scale(1)";
      }
      if (cardAura && cardAura.style.transform) cardAura.style.transform = "";
      // 进入低性能/兼容时重置写入缓存，退出后首帧会重新写一次正确样式
      wr.card = "";
      wr.glare = "";
      wr.vinyl = "";
      wr.flashTf = "";
      wr.aura = "";
      if (spec.barsTarget) spec.barsTarget.fill(0);
      if (spec.barsSmooth) spec.barsSmooth.fill(0);
      sx.vis = 0;
      if (sx.dirty && sctx && sx.w > 0 && sx.h > 0) {
        sctx.clearRect(0, 0, sx.w, sx.h);
        sx.dirty = false;
      }

      // 兼容模式：卡片彻底静止，只留静态方形封面
      if (info && info.compat) {
        st.hov = 0;
        st.rx = 0;
        st.ry = 0;
        st.spd = 0;
        if (cardRig && cardRig.style.transform) cardRig.style.transform = "";
        if (vinylDisc && vinylDisc.style.rotate) vinylDisc.style.rotate = "";
        wr.card = "";
        wr.vinyl = "";
        wr.glare = "";
        return;
      }

      // 低性能模式：保留温和的 2D 平面摇摆 + 黑胶慢转（只改 2 个元素的 transform/rotate，GPU 合成即可）
      const lpSwayOn = !(info && info.cardSway === false);
      let lpAmp = Number(info && info.swayAmp);
      if (!Number.isFinite(lpAmp)) lpAmp = 1;
      lpAmp = clamp(lpAmp, 0, 2);
      const lpSway = lpSwayOn && lpAmp > 0.001;
      const lpAm = SW * 0.5 * lpAmp;
      const ty = lpSway ? Math.sin((sec * Math.PI * 2) / 9.0) * lpAm : 0;
      const tx = lpSway ? Math.sin((sec * Math.PI * 2) / 13.0 + 1) * lpAm * 0.2 : 0;
      const lpRotK = Math.min(1, dt * 5);
      st.rx += (tx - st.rx) * lpRotK;
      st.ry += (ty - st.ry) * lpRotK;
      if (cardRig) {
        const dx2 = st.ry * 0.5;
        const rot2 = st.ry * 0.4 + st.rx * 0.4;
        const nextT = `translate3d(${dx2.toFixed(2)}%, 0%, 0) rotate(${rot2.toFixed(2)}deg)`;
        if (wr.card !== nextT) {
          wr.card = nextT;
          cardRig.style.transform = nextT;
        }
      }
      const lpSpinOn = !(info && info.vinylSpin === false);
      st.spd += ((playing && lpSpinOn ? 40 : 0) - st.spd) * Math.min(1, dt * (playing ? 3 : 1.6));
      if (st.spd < 0.02) st.spd = 0;
      st.ang = (st.ang + st.spd * dt) % 360;
      if (vinylDisc) {
        const nextR = st.ang.toFixed(1) + "deg";
        if (wr.vinyl !== nextR) {
          wr.vinyl = nextR;
          vinylDisc.style.rotate = nextR;
        }
      }
      return;
    }

    // 匀速左右摇摆；切歌换碟动画期间停止摇摆并慢慢回正到中间平面
    const swapOn = swap.active;
    const swayOn = !(info && info.cardSway === false);
    let ampK = Number(info && info.swayAmp);
    if (!Number.isFinite(ampK)) ampK = 1;
    ampK = clamp(ampK, 0, 2);
    const swayActive = swayOn && ampK > 0.0001;
    st.hov += (((swapOn || !swayActive) ? 0 : st.hovTarget) - st.hov) * Math.min(1, dt * 4);
    const am = SW * ampK * (1 - 0.55 * st.hov);
    const ty = swayActive ? Math.sin((sec * Math.PI * 2) / 8.0) * am + st.px * 3.5 * st.hov : 0;
    const tx = swayActive
      ? Math.sin((sec * Math.PI * 2) / 11.0 + 1) * am * 0.22 - st.py * 3 * st.hov
      : 0;
    const rotK = Math.min(1, dt * (swapOn ? 6 : 8));
    st.rx += (((swapOn || !swayActive) ? 0 : tx) - st.rx) * rotK;
    st.ry += (((swapOn || !swayActive) ? 0 : ty) - st.ry) * rotK;

    // 2D 唱片盒：只做平面水平平移 + 平面旋转，不做 rotateX/rotateY 透视倾斜
    const card3d = !(info && info.card3d === false);
    if (cardRig) {
      const nextCard = card3d
        ? "rotateX(" + st.rx.toFixed(2) + "deg) rotateY(" + st.ry.toFixed(2) + "deg)"
        : "translate3d(" + (st.ry * 0.62).toFixed(2) + "%, 0%, 0) rotate(" +
          (st.ry * 0.55 + st.rx * 0.5).toFixed(2) + "deg)";
      if (wr.card !== nextCard) {
        wr.card = nextCard;
        cardRig.style.transform = nextCard;
      }
    }
    // 高光用 transform 平移（GPU 合成），不再每帧改 CSS 变量触发重绘
    if (glare && cardW) {
      const gx = (-st.ry * 2.6 / 100) * cardW;
      const gy = ((-10 - st.rx * 2.6) / 100) * cardW;
      const nextGlare = "translate3d(" + gx.toFixed(1) + "px," + gy.toFixed(1) + "px,0)";
      if (wr.glare !== nextGlare) {
        wr.glare = nextGlare;
        glare.style.transform = nextGlare;
      }
    }

    // 黑胶匀速旋转，暂停/关闭黑胶旋转时缓缓停下
    const spinOn = !(info && info.vinylSpin === false);
    st.spd += ((playing && spinOn ? 40 : 0) - st.spd) * Math.min(1, dt * (playing ? 3 : 1.6));
    if (st.spd < 0.02) st.spd = 0;
    st.ang = (st.ang + st.spd * dt) % 360;
    if (vinylDisc) {
      const nextVinyl = st.ang.toFixed(1) + "deg";
      if (wr.vinyl !== nextVinyl) {
        wr.vinyl = nextVinyl;
        vinylDisc.style.rotate = nextVinyl;
      }
    }

    // 背景律动：直接按实时频谱低频能量闪动（不再用 BPM 拍点相位估时）
    // 提亮只做很短的平滑（~14ms 时间常数，60fps 约 2 帧到位），避免硬跳产生亮度断层；
    // 之后按约 0.8s 指数缓慢变暗，只快速提亮、不快速熄灭，所以不会逐拍频闪
    const beatOn = !(info && info.beatPulse === false);
    const activeSpec = playing && beatOn && spec.active;
    const rawWash = activeSpec ? spec.hit : 0;
    if (rawWash > fx.wash) {
      fx.wash += (rawWash - fx.wash) * (1 - Math.exp(-dt / 0.014));
    } else {
      fx.wash *= Math.exp(-dt / 0.8);
      if (fx.wash < 0.0003) fx.wash = 0;
    }
    const scoreRaw = Number(info && info.flashGain);
    const flashGain = Number.isFinite(scoreRaw) ? clamp(scoreRaw, 0, 3) : 1;
    // 律动关闭时只在数值变化的那一次写样式，之后逐帧零写入
    if (beatFlash) {
      // 用 4 位小数输出，避免 toFixed(3) 让缓慢变暗出现一格一格的亮度台阶
      const op = beatOn ? (flashGain * (0.003 + 0.17 * fx.wash)).toFixed(4) : "0";
      if (wr.flashOp !== op) {
        wr.flashOp = op;
        beatFlash.style.opacity = op;
      }
      const tf = "scale(" + (1.0 + 0.03 * fx.wash).toFixed(4) + ")";
      if (wr.flashTf !== tf) {
        wr.flashTf = tf;
        beatFlash.style.transform = tf;
      }
    }
    if (cardAura) {
      const nextAura = beatOn
        ? "translateZ(-42px) scale(" + (1 + 0.075 * flashGain * fx.wash).toFixed(4) + ")"
        : "";
      if (wr.aura !== nextAura) {
        wr.aura = nextAura;
        cardAura.style.transform = nextAura;
      }
    }
    updateTrackSwap(dt, info);
    drawSpectrum(now, dt, info);
  }

  function resetSpectrum() {
    if (spec.barsTarget) spec.barsTarget.fill(0);
    if (spec.barsSmooth) spec.barsSmooth.fill(0);
    sx.vis = 0;
    if (sctx && sx.w > 0 && sx.h > 0) {
      sctx.clearRect(0, 0, sx.w, sx.h);
      sx.dirty = false;
    }
  }

  return { setPlaying, setSpectrum, resetSpectrum, startTrackSwap, cancelTrackSwap: finishTrackSwap, update };
}
