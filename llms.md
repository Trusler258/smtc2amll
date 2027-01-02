# llms.md

> 面向 LLM / 代码代理的项目速查文档。开始改代码前先读这里，再按需查 `README.md`（使用说明、歌词/缓存/酷狗适配细节）和 `docs/API.md`（全部 HTTP / WebSocket / SSE 接口字段与示例）。
> 若修改了接口、配置项、缓存格式或目录结构，请同步更新本文件。

## 项目详细介绍

**smtc2amll**（SMTC to AMLL）是一个运行在 Windows 上的**独立实时歌词查看器**：它不接管、不播放音频，只通过系统 SMTC 读取当前正在播放的曲目与进度，再用多平台歌词接口匹配逐字歌词/翻译，最后用 AMLL（Apple Music Like Lyrics）渲染成接近 Apple Music 的逐字歌词画面。适合放在副屏、投到平板/手机当歌词屏，或者用浏览器 OBS 采集。

要解决的问题：
- 很多播放器的内置歌词不支持逐字高亮、翻译排版差，或没有逐字时间轴；
- 不同平台（QQ 音乐 / 网易云 / 酷狗 / 酷我 / 咪咕 / LRCLIB / AMLL TTML 库）歌词质量与格式不一（LRC / QRC / YRC / KRC / TTML），单一来源经常缺失、错版本或没有翻译；
- 桌面歌词工具往往只能显示在电脑屏幕上，不便单独做歌词屏；
- 酷狗桌面版向 SMTC 上报的进度与总时长恒为 0，普通 SMTC 读取无法同步。

主要功能：
1. **高精度同步**：订阅 SMTC 会话事件（切歌 / 暂停 / 倍速 / seek），用 QPC 高精度时钟在两次事件间外推进度；支持终端与网页统一偏移（来源基础提前量 + 按歌词版本的微调），可键盘 ←/→、↑/↓ 实时校准。
2. **多源歌词竞速与缓存**：QQ / 网易云 / 酷狗 / 酷我 / 咪咕 / LRCLIB 并发抓取，同一曲各平台缓存分别落盘；按等级选主歌词、按文本匹配补译文；支持手动选词、导入本地歌词、缓存翻译补全、纯音乐识别、酷我译文折叠、按酷狗队列 hash 精确取同版歌词。
3. **AMLL 逐字渲染**：逐字渐变高亮、当前行放大聚焦、行间弹簧滚动、对唱左右布局、括号内背景和声拆行、群星合唱「歌手：」署名行转上方小字幕、日语逐字罗马音（每字正上方居中的 `romanWord`，过长读音自动分层避免重叠）。
4. **视觉与 WebUI**：3D 封面唱片卡片 + 黑胶滑出旋转、封面取色全屏渐变背景 + 极光、WASAPI 实时频谱线（40 段对数柱顶曲线）、9 组设置面板（排版 / 歌词动效 / 背景光效 / 唱片频谱 / 来源与终端 / 界面沉浸 / 性能兼容 / 配置备份 / 关于）、选择歌词弹窗、酷狗歌单侧栏、中英双语。
5. **多端与性能保护**：响应式布局适配电视/副屏/手机/平板；iPadOS 15 兼容降级；触摸屏自动进入低性能/兼容模式、持续低帧或卡死自动保护；屏幕常亮（Wake Lock，不可用时回退静音视频兼容模式）；沉浸模式长按 5 秒退出。
6. **酷狗深度适配**：UIA 读取真实进度与总时长、窗口标题补歌手、无感 seek（PostMessage 鼠标消息，不动光标不抢焦点）、酷狗封面源、基于内存读取的播放队列、经 CDP 内嵌网页桥的「我喜欢」歌单直选。
7. **多种运行形态**：终端歌词界面 / 终端日志模式二选一；WebUI 可关闭只保留 `/api`（纯 API 模式）；HTTP + WebSocket 推送可被第三方客户端/自建前端复用（见 `docs/API.md`）。

## 技术栈与实现方式

### 一句话选型

| 层 | 用什么实现的 |
|---|---|
| 后端语言 | Python 3.10+（仅标准库 `http.server` / `threading` / `asyncio` / `urllib` / `xml.etree` / `json` / `zlib` 等，没有 Flask / FastAPI / Django 等 Web 框架） |
| Windows 媒体状态 | `winrt-Windows.Media.Control`（WinRT `GlobalSystemMediaTransportControlsSessionManager`）异步订阅会话事件，`asyncio` 独立线程 |
| 高精度计时 | `ctypes` 调用 Windows `QueryPerformanceCounter`（`supertimer.py`） |
| 实时频谱 | `soundcard` 抓 WASAPI loopback（不可用时静默禁用）+ `numpy` FFT，48000Hz/1024 窗（闪动）与 4096 窗（40 段频谱线），估算 low/mid/high、onset、BPM、beat_phase 等 |
| 酷狗探针 | `uiautomation`（UI Automation 只读进度条 RangeValue）+ `pywin32` / `ctypes` 窗口消息（PostMessage 无感 seek、读窗口标题） |
| 酷狗歌单 | `websocket-client` 连接酷狗 `--remote_debug_port=9225` 的 CDP 端口，调内嵌网页 `external.SuperCall`；队列读取用 `ctypes` `VirtualQueryEx/ReadProcessMemory` 扫 kgservice 内存 |
| 歌词抓取/解析 | `urllib.request` 多线程并发；自写 LRC / QRC / YRC / KRC（zlib 解密 + 逐字偏移）/ TTML(XML) 解析器；`zhconv` 繁简转换；`difflib` 按文本相似度合并译文；`pykakasi`（可选）日语汉字读音 |
| 缓存 | 本地 JSON 文件 + 内存快照；原子写（`.tmp` + `os.replace`）；无数据库 |
| 后端服务 | 自实现 HTTP 路由（`ThreadingHTTPServer`）+ 自实现 RFC 6455 WebSocket 推送 + SSE 兼容通道；全部响应 JSON，`/api/cover` 返回图片二进制 |
| 前端 | Vite 5 + 原生 ES Modules JS（无框架）+ `@applemusic-like-lyrics/core` 0.7.2（含 PixiJS 依赖）+ 手写 CSS；WebSocket 为主、SSE 回退 |
| 前端状态/持久化 | `localStorage`（`smtc2amll.settings.v1`）；`requestAnimationFrame` 主循环按模式节流（正常 / 低性能 / 兼容） |
| 浏览器能力 | Canvas 2D（封面取色烘焙、`roman_layout.js` 用 `measureText` 量读音宽度）、CSS 3D/动画、Screen Wake Lock API、`<video>` 静音循环作为常亮回退、`MutationObserver` 监听 AMLL DOM |

### 运行架构（线程模型）

- **主线程**：`main.py` 启动 Web 服务、SMTC 线程、键盘监听，然后进入终端事件循环（按歌词字形边界等待唤醒重绘，不固定帧率轮询）。
- **SMTC 线程**：`asyncio` 事件循环监听播放器会话事件（曲目变化、播放状态、时间轴变化等），更新 `AppState`；检测到新曲目触发 `on_track_change(gen, ...)` 启动歌词/封面线程。
- **歌词工作线程**：`fetch_lyrics_race()` 内部为每个来源临时开 daemon 线程并发请求，结果通过 `queue.Queue` 汇总，随时可回调 `on_doc` 热替换当前歌词；切歌后旧结果用 `state.gen == gen` 丢弃。
- **封面工作线程**：`cover.find_cover()` 并发查各源封面并缓存，失败隔 1.5s 重试一次。
- **酷狗探针线程**：`kugou_probe.py` 约 1s 一次 UIA 快照；`seek_ms()` 把点击操作投递到该线程执行（UIA 控件线程亲和）。
- **WebSocket 推送线程**：`webserver._WsHub` 事件驱动（`Condition` 唤醒），状态签名变化推 `full`、播放中约 0.3s 推 `sync`、频谱帧约 45fps（起音瞬时放行），无连接时零工作。
- **频谱线程**：`spectrum.py` 后台采集音频并发布帧，通知订阅者（WS hub）。

### 前端实现要点

- 单页 `webui/index.html` + `webui/src/main.js`（约 3000+ 行原生 JS）；`style.css` 负责全部布局/主题/动画，`visual.js` 负责唱片卡片、封面取色背景、频谱、换碟动画等视觉。
- 歌词通过 `@applemusic-like-lyrics/core` 的 `LyricPlayer` 渲染，`main.js` 的 `lyricLines()` 把后端返回的 AMLL 行数据转换成 AMLL 需要的结构（注意保留 `romanWord`）。
- 实时数据流：`/api/ws` 收 `full` / `sync` / `spectrum` 三类消息；`applyFull()` 换曲/换歌词，`tick()` 每帧把本地推算时间送入 `player.setCurrentTime()` 并调用 `player.update(dt)`；`full` 只带歌词文档修订信息，切歌/换歌词用 `lyric_rev` 比较。
- 设置面板所有开关都在 `applyAmllSettings()` 里转成 body class 或 CSS 变量（例如 `hide-trans` / `hide-roman`、`low-perf`、`compat-mode`、`immersive-mode`、`fx-no-*`），改设置即时生效并写入 `localStorage`。
- 性能自动保护用 rAF 帧率/卡死检测：持续低帧或主线程卡死时自动提示或强制切低性能/兼容模式；触屏设备阈值更激进并有启动看门狗。

### 后端关键实现细节

- 同步：SMTC 事件给锚点，`state.eff_ms()` 用 `anchor_pos_ms + (QPC now - anchor_perf) * rate` 外推；非 seek 的误差校正限制每次最多 6ms 避免已唱进度回缩闪烁；酷狗会话用探针快照覆盖 0 值，暂停恢复时用 `live_bias` / `latch_hold` 锁存位置。
- 歌词文档：解析器统一输出 `lines`（毫秒级 start/end，行级只有 `text`，逐字带 `units[{text,start,end}]`，以及 `trans` 译文、`rom` 音译）；`weblyrics.build_amll_lines()` 再做分人、对唱、和声拆行与罗马音挂接。
- 酷狗 KRC 解析细节：逐字时间用「相对行首偏移」而不是绝对时间，`っ` 等无读音字并入下一字声母，`[language:]` 里的译文按行匹配提取，修复过「第一句逐字不显示/第二句跟着出来」「分人前缀把整句顶后几秒」等解析问题。
- 酷我歌词：接口对带译文的歌会返回「原文行 + 独立译文行」两条，`_kw_fold_trans_lines` 读缓存时折叠回原文行的 `trans` 并回写，避免错位和行数虚高。
- 酷狗歌单直选协议：酷狗必须以 `--remote_debug_port=9225 --remote-debugging-address=127.0.0.1` 启动（下划线参数，须完全退出托盘重开）并打开「推荐」页；Python 需用 `cmd /c start "" KuGou.exe ...` 启动才能出现 renderer。
- 缓存：`LRC_temp/Lyrics/<平台>/<歌名 - 歌手>.json`；`LRC_temp/Covers/<播放器>/...`；版本号 `CACHE_VERSION` 变更会使旧缓存失效；`config.json` 保存偏移/控制台模式/手动选词记录等。

### 依赖清单说明（`requirements.txt`）

- 必需：`zhconv`（繁简）、`numpy` + `soundcard`（频谱）、`winrt-runtime` + `winrt-Windows.Foundation` + `winrt-Windows.Foundation.Collections` + `winrt-Windows.Media.Control` + `winrt-Windows.Storage.Streams`（SMTC 媒体控制）。
- 可选：`uiautomation` + `pywin32`（酷狗真实进度探针与无感 seek，缺省退回本地时钟）、`websocket-client`（酷狗歌单 CDP 直选）、`pykakasi`（日语逐字罗马音，缺省保持整行罗马音）。

## 项目速查（快速定位）

**smtc2amll** 的核心定位：Windows SMTC → 多源歌词 → AMLL 浏览器渲染 + 终端歌词，**不接管音频**。后端 Python 标准库 HTTP/WebSocket 服务 + 终端 ANSI 界面，前端 Vite + 原生 JS + `@applemusic-like-lyrics/core`。

- 许可证：AGPL-3.0-only
- 仓库：`Trusler258/smtc2amll`
- 运行环境：Windows 10/11，Python 3.10+（当前开发机 Python 3.12），Node.js 18+（仅前端构建需要）
- 默认 Web 端口：`17890`（环境变量 `SMTC_WEB_PORT` 可覆盖），监听 `0.0.0.0`

## 常用命令

```bash
# 安装 Python 依赖（requirements.txt）
pip install -r requirements.txt
# 可选：日语逐字罗马音用 pykakasi；酷狗进度探针用 uiautomation + pywin32；酷狗歌单直选用 websocket-client
# 启动（后端 + 前端静态托管 + 终端界面）
python main.py

# 修改前端后必须重新构建，并提交 webui/dist（dist 已入库）
cd webui
npm install
npm run build
```

- 后端改完需重启 `python main.py`；只改 `webui/dist` 静态文件不需要重启后端（每次请求直接读盘）。
- 推送：优先 `git push origin HEAD`；https 代理常超时/502 时回退
  `git push ssh://git@ssh.github.com:443/Trusler258/smtc2amll.git HEAD:main`（本机已配 SSH key）。

## 整体数据流

```
SMTC (smtc_source.py) ──事件/轮询──> AppState (state.py: 锚点时钟、gen、lyric_doc、offset)
        │ 切歌回调 on_track_change(gen, artist, title, duration_s)
        ├─> _lyric_worker  -> lyrics.fetch_lyrics_race() 多源竞速/缓存选优 -> cache_save / on_doc 热替换
        └─> _cover_worker  -> cover.find_cover() 多源封面 + 本地缓存
AppState ──> render.py（终端歌词/日志） + webserver.py（/api/state、/api/ws、SSE、REST）
                                         └─> webui/dist（Vite 构建的 AMLL 前端）
```

关键事实：
- `gen` 是曲目代次，每次切歌/清空自增；异步任务结果必须校验 `state.gen == gen` 才能写回，否则丢弃。
- `lyric_gen == gen && lyric_status == "ready"` 才算当前歌词就绪；`lyric_status`：`none/loading/ready/miss`。
- 歌词对象 `doc` 结构：`{v, kind, rank, source, site, artist, title, artists, qq_id, source_id, lines}`；`lines` 行：`{start,end,text,trans,rom,units?,bg?}`（时间毫秒）。
- 偏移：实际偏移 = 来源基础提前量（`config.json` 的 `qq_offset_ms` 等，普通 100 / 酷狗 180 / AMLL 50，单位 ms）+ 按「曲目+歌词版本」保存的微调（`version_offsets`）；WebUI 只显示微调。
- 前端歌词行由 `weblyrics.build_amll_lines(doc, artist_hint)` 生成，字段 `{startTime, endTime, words[{word,startTime,endTime,romanWord?}], translatedLyric, romanLyric, isBG, isDuet, role}`。

## 文件职责

### 后端（根目录）

| 文件 | 职责 / 修改注意点 |
|---|---|
| `main.py` | 入口：终端事件循环、切歌触发 `_lyric_worker` / `_cover_worker`、键盘偏移监听（←/→ ±100ms，↑/↓ ±500ms，Shift 精细，0/r 归零）、控制台歌词/日志模式 |
| `smtc_source.py` | SMTC 独立 asyncio 线程：会话订阅/解绑、媒体属性与时间轴读取；酷狗会话用探针快照覆盖恒 0 的 Position/EndTime，无时间线兜底时钟（`live_bias` / `latch_hold` / `_reanchor_state`） |
| `state.py` | `AppState` 共享状态、`eff_ms()` 时钟外推、歌词偏移字段；改动慎碰锁与唤醒 |
| `kugou_probe.py` | 酷狗真实进度探针（UIA 只读进度条 `RangeValue`，~1s 快照）、`seek_ms()` 无感 seek（PostMessage 鼠标事件点击酷狗进度条，不动光标）、`title_song()` 窗口标题补歌手/歌名 |
| `kugou_queue.py` | 扫描酷狗 kgservice 进程内存的 `temp_playlist` 分页消息读播放队列；注意 SuperCall 提交新列表后该内存页会消失 |
| `kugou_cdp.py` | 酷狗歌单直选：需酷狗以 `--remote_debug_port=9225` 启动并打开「推荐」页；经 CDP 调内嵌网页桥 SuperCall（681 歌单 / 872 我喜欢 / 45 播放列表 / 864 状态 / 841 控制） |
| `lyrics.py` | 多源抓取与解析（QQ QRC/歌词、网易云 YRC/LRC、酷狗 KRC、酷我/咪咕/LRCLIB LRC、AMLL TTML）、`fetch_lyrics_race`、缓存读写与选优、酷我译文折叠、纯音乐判定、手动选词/导入、译文合并 |
| `cover.py` | 封面查找（酷狗/QQ/网易云/iTunes）与 `LRC_temp/Covers/<播放器>/` 缓存 |
| `weblyrics.py` | 文档行 → AMLL 行：分人「名字：」前缀、对唱左右分配、括号背景和声拆行、译文/音译、逐字罗马音接入（`_attach_roman`）、`_roman_with_role` |
| `jp_roman.py` | 日语逐字罗马音：pykakasi 读音 + 音拍分配，`attach_word_romans(words, rom)` 把 `romanWord` 挂到单字词上；官方整行 roman 音拍数匹配时保留官方拼写；缺 pykakasi 返回 `attached=False` 退回整行显示 |
| `webserver.py` | 标准库 HTTP + 自实现 WebSocket：静态托管（`webui/dist`）、REST、`/api/ws` 推送 hub、SSE 兼容、访问日志 `webui_access.log`（256KB 截半）。完整接口见 `docs/API.md` |
| `spectrum.py` | WASAPI loopback 频谱采集与 `type:"spectrum"` 帧发布（`add_listener` 事件驱动） |
| `render.py` / `logbus.py` | 终端 ANSI 渲染 / 日志环形缓冲 |
| `config.py` | `config.json` 读写（偏移、`console_mode`、`webui_enabled`、`version_offsets`、`song_lyrics` 手动选词记录）；`public_config()` 给 API；`update_config()` 校验并立即生效 |
| `supertimer.py` | Windows QPC 高精度计时器 |

### 前端（`webui/`）

| 文件 | 职责 / 修改注意点 |
|---|---|
| `index.html` | 单页结构：播放页、歌词宿主、设置弹窗（含两个独立开关 `setShowTrans` / `setShowRoman`）、选词弹窗、酷狗歌单面板等 |
| `src/main.js` | 入口：创建 AMLL `LyricPlayer`、WebSocket 实时连接、状态应用 `applyFull/applySync`、设置读写 `smtc2amll.settings.v1`（localStorage）、性能监测/兼容模式自动降级、屏幕常亮（Wake Lock + 静音视频回退）、酷狗歌单 UI、`lyricLines()` 必须保留 `romanWord` |
| `src/style.css` | 全站样式；含 AMLL 覆盖规则：逐词罗马音（`[class*="romanWord"]` 规则带 `!important`，压过 AMLL 的 `FmKaba_emphasize` 规则）、`body.hide-trans` / `body.hide-roman`、歌词亮度层几何约束（不要改 `[data-amll-role="line"]` 的块级布局） |
| `src/roman_layout.js` | 长读音垂直分层：canvas 量宽，读音宽 > 字格+0.5px 判为长读音，按碰撞依次抬到 lane1/2/...，用内联 `margin-bottom: ... !important`；每行标记 `data-roman-lanes-ready`，MutationObserver / resize / 字体就绪 / 设置变更时重算 |
| `src/i18n.js` | 中英静态文案表，新增界面文案要同时加中文 key 和英文翻译 |
| `src/visual.js` / `src/wake_media.js` | 唱片卡片/背景/频谱等视觉动画；屏幕常亮回退用的内嵌静音视频素材（来自 NoSleep.js，MIT） |
| `webui/dist/` | Vite 构建产物，已提交；改动 `webui/src` 或 `index.html` 后必须 `npm run build` 并一起提交 |

## 歌词获取与缓存（改 lyrics.py 前必读）

- 缓存根目录 `LRC_temp/Lyrics/`；平台文件夹：`qq→QQ音乐, ne→网易云, kg→酷狗, kw→酷我, mg→咪咕, lr→LRCLIB, amll→AMLL, custom→手动`；文件名 `歌名 - 歌手`（非法字符全角替换）。
- 文件带 `v` 字段，必须等于 `CACHE_VERSION`（当前 24），不匹配视为无效；解析格式/字段变更时递增 `CACHE_VERSION` 作废旧缓存。写缓存走 `.tmp` 再 `os.replace`。
- 优先级 `doc_level / doc_rank`：手动 6 > TTML 5 > 酷狗播放时的酷狗 KRC/LRC 4.5 > QQ QRC / 网易云 YRC 4 > 行级 LRC 3（细分：网易云 3.30 > QQ 3.25 > 酷我 3.10 > 咪咕 3.05）> 普通酷狗 2 > LRCLIB 1。
- `cache_load`：读全平台缓存 → 剔除残缺文档（行数 ≤ 最完整文档 35%，或行数 ≤70% 且时间跨度不到完整版 60% 的截断片段，如只覆盖前 63 秒的 QQ QRC）→ 按 `(doc_rank, 是否有译文, 行数)` 选主歌词 → 用 `merge_trans` 按文本相似度（≥0.72）合并其他缓存译文（不改主时间轴）。酷我旧缓存读入时自动 `_kw_fold_trans_lines` 折叠独立译文行；QQ 双语 QRC（原文行后紧跟独立译文行）同样折叠进原文 `trans`，并过滤逐字母带空格的制作信息行（`_is_credit` 去空格再判）。
- `fetch_lyrics_race`：①有手动选词记录先按记录取对应版本；②酷狗播放且有队列 hash 先查该 hash 歌词，若为「纯音乐，请欣赏」直接判定无歌词；③缓存命中立即回调 `on_doc(..., false)`，达到 `stop_tier`（普通 4 / 酷狗播放器 5）直接停；④否则并发 6 源（qq/ne/kg/kw/mg/lr），每源结果立即 `cache_save`，按 `doc_rank` 择优热替换（同级有译文者优先、低等级只合并译文）；但如果当前最佳只是截断片段而新来源完整，则完整来源优先（即使等级稍低，例如 14 行截断 QQ QRC 会被 33 行网易云 LRC 替换）；12s 超时；全失败回调 `on_done(False)` → `miss`。`_qq_doc_for_ids` 会用时长判定截断 QRC 并标 `incomplete`。
- 译文补全：前端「翻译补全」调用 `POST /api/fill_translations` → `fill_translations_from_cache` 扫描本曲全部缓存补入当前 doc 并回写；`_spawn_translation_fill` 在竞速/缓存流程里后台按 kg→qq→ne→lr 抓译文（只合并译文不换时间轴）。

## 逐字罗马音（易回退，重点）

- 后端 `jp_roman.attach_word_romans` 只在 `rom_word` 非空时给单字符词加 `romanWord`（多字符词/空白/标点/西文不挂，AMLL 会自动给同行的每个词补空 `romanWord` 占位，保证高度一致）。
- 前端 `lyricLines()` 必须写 `if (w.romanWord) item.romanWord = w.romanWord;`，丢了这一步逐字罗马音会整体消失。
- 渲染约定：每个读音在对应字的**正上方居中**，字格保持原宽（`romanWord` 用 `width:0; display:flex; justify-content:center; overflow:visible` 溢出居中；父词容器 `inline-flex; flex-direction:column-reverse; align-items:center; vertical-align:bottom`）。
- AMLL 会给部分词加 `FmKaba_emphasize` 类并套 `margin:-1em; padding:1em`，必须靠 `style.css` 里的 `!important` 压过，否则这些词的读音比别人低约 6px（历史 bug）。
- 长读音（`roman_layout.js`）：读音宽度超过字格 0.5px 就抬层（`margin-bottom: (0.32 + lane*1.0)em`），同层水平相交（gap 1px）继续往高层，最多 4 层；短读音留在 0 层。改 word 结构/字体大小时记得测试这一层。

## 前端设置与状态约定

- 设置持久化：`localStorage["smtc2amll.settings.v1"]`（旧键 `smtc.amll.settings.v1` 自动迁移）；`sanitizeAmllSettings()` 负责清洗/兼容。
- 字幕开关已拆为 `showTrans`（显示翻译）与 `showRoman`（显示音译/罗马音）；旧 `subLines` 会在 `sanitizeAmllSettings` 里映射为这两个值。对应 body class：`hide-trans`（隐藏 `[data-amll-role="translation"]`）、`hide-roman`（隐藏行级 `[data-amll-role="romanization"]` 与逐字 `[class*="romanWord"]`）。
- AMLL DOM 类名带构建哈希前缀（如 `FmKaba_romanWord`），CSS 统一用 `[class*="..."]` 模糊匹配，不要写死前缀。
- WebSocket `/api/ws` 是主通道（`full` / `sync` / `spectrum`），连不上回退 `/api/events` SSE；低性能模式会发 `{"type":"spectrum","enabled":false}` 让服务端停止给本连接推频谱。接口细节见 `docs/API.md`。

## 酷狗音乐适配（逆向结论，勿重复踩坑）

- 必须以 `--remote_debug_port=9225 --remote-debugging-address=127.0.0.1`（下划线参数）启动酷狗并完全退出托盘后重启，打开「推荐」页，歌单直选才可用；Python 用 `cmd /c start "" KuGou.exe ...` 启动才出 renderer（Popen DETACHED 会导致 `/json/list` 空）。
- 酷狗 SMTC 的 Position/EndTime 恒 0，只能靠 `kugou_probe.py`（UIA 读进度条 + 无感 seek）；`RangeValue.SetValue` 返回成功但无效；进度条单位自动判定（厘秒×10 或 1ms 窗口）。
- 酷狗不响应 SMTC seek：seek 先走 `asyncio.to_thread(kugou_probe.seek_ms, target)`，失败再回退 SMTC。
- SMTC 缩略图滞后一首，酷狗会话跳过 `_grab_cover` 改走 `cover._kg_cover`。
- `SuperCall` 45 号提交播放列表后回 callback 不保证、hash 可能变化，需轮询 864 状态且用 filename 归一化判当前曲。
- 更详细的逆向协议与 21 条踩坑记录见用户级 Skill `kugou-reverse`（仓库外）。

## 修改前/后检查清单

1. 改后端：`python -m py_compile <file>`；若动歌词解析/缓存格式，递增 `CACHE_VERSION` 并用真实缓存跑一遍 `build_amll_lines` / `cache_load`；重启 `main.py` 验证 `http://127.0.0.1:17890/api/state`。
2. 改前端：`cd webui && npm run build`；本地无头验证可用 Edge：
   `msedge --headless=new --disable-gpu --no-sandbox --dump-dom "http://127.0.0.1:17890/"`；
   布局/罗马音类问题可临时起 Vite 测试页（`npx vite --port 5199`）用 Range.getBoundingClientRect 量测，测完删除临时文件。
3. 不提交运行时文件：`LRC_temp/`、`latency.log`、`webui_access.log`、`config.json` 均不入库（见 `.gitignore`）；不要改 `webui/node_modules/`，改样式用 `webui/src/style.css` 覆盖。
4. 提交信息用中文简述 + 影响面；推送后确认 `git ls-remote ... refs/heads/main` 指向最新 commit。
