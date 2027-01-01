# LLMs.md

> 面向 LLM / 代码代理的项目速查文档。开始改代码前先读这里，再按需查 `README.md`（使用说明、歌词/缓存/酷狗适配细节）和 `docs/API.md`（全部 HTTP / WebSocket / SSE 接口字段与示例）。
> 若修改了接口、配置项、缓存格式或目录结构，请同步更新本文件。

## 项目是什么

**smtc2amll**：Windows 上的独立 Web 歌词查看器。通过 Windows SMTC（System Media Transport Controls）读取当前播放状态（不接管音频），并发匹配多平台逐字歌词与翻译，再用 AMLL（Apple Music Like Lyrics 0.7.2）在浏览器中渲染。后端是 Python 标准库 HTTP/WebSocket 服务 + 终端 ANSI 界面，前端是 Vite + 原生 JS + `@applemusic-like-lyrics/core`。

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
- `cache_load`：读全平台缓存 → 剔除残缺文档（行数 ≤ 最完整文档 35% 且最完整 ≥8 行）→ 按 `(doc_rank, 是否有译文, 行数)` 选主歌词 → 用 `merge_trans` 按文本相似度（≥0.72）合并其他缓存译文（不改主时间轴）。酷我旧缓存读入时自动 `_kw_fold_trans_lines` 折叠独立译文行。
- `fetch_lyrics_race`：①有手动选词记录先按记录取对应版本；②酷狗播放且有队列 hash 先查该 hash 歌词，若为「纯音乐，请欣赏」直接判定无歌词；③缓存命中立即回调 `on_doc(..., false)`，达到 `stop_tier`（普通 4 / 酷狗播放器 5）直接停；④否则并发 6 源（qq/ne/kg/kw/mg/lr），每源结果立即 `cache_save`，按 `doc_rank` 择优热替换（同级有译文者优先、低等级只合并译文），12s 超时；全失败回调 `on_done(False)` → `miss`。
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
