# smtc2amll

**SMTC to AMLL** —— 替代播放器内置歌词的独立 Web 歌词查看器。

smtc2amll 通过 Windows SMTC 读取系统当前正在播放的歌曲与进度，并发匹配多个平台的逐字歌词，再用 AMLL 在浏览器里渲染可自定义的歌词界面。它不接管音频播放，只负责把“正在播放的歌”显示得更好看：可以全屏、放到第二屏，或在局域网里用手机当歌词屏，替代播放器自带的歌词面板。

## 特性

- **独立 Web 歌词视图**：桌面端与手机端自适应；AMLL 逐字渲染，支持当前行高亮、已唱渐变、对唱左右分布、括号内背景和声拆行、翻译显示。
- **SMTC 事件驱动同步**：切歌、播放/暂停、倍速、进度变化实时同步；本地高精度时钟插值，切歌 / seek 自动重新锚定；顶栏显示当前播放器、偏移与歌词状态。
- **多源歌词并发竞速**：QQ 音乐（QRC / TTML）、网易云音乐（YRC / TTML）、酷狗（KRC / LRC）、酷我、咪咕、LRCLIB、AMLL TTML Database；支持按曲目手动选择歌词版本、导入本地歌词文件、扫描各平台缓存补全译文。
- **按歌词版本记忆偏移**：不同平台的歌词时间轴可能不同，可按「歌曲 + 歌词版本」保存微调；QQ 音乐、网易云音乐、酷狗、酷我、咪咕、LRCLIB、AMLL TTML Database、手动导入与默认兜底各自拥有独立的基础提前量，默认值分别为 100 / 100 / 180 / 100 / 100 / 100 / 50 / 100 / 100ms，全部可在 WebUI「来源与终端」或 `config.json` 修改。
- **唱片卡片视觉**：封面作为 3D 卡片，播放时黑胶从背后滑出并旋转；切歌有换碟动画（旧碟飞出、新碟飞入；标签页在后台 / 失焦时切歌不播放，切回页面也不补播，残留换碟状态会被清理）；背景为全屏主题色渐变底 + 140vmax 封面模糊流动层（6 个方向路径，覆盖四角）+ 100vmax 双色极光光团，四角不再被暗角压黑；主题色随封面取色平滑过渡。
- **实时音频分析**：WASAPI loopback 采集系统输出；进度条上方绘制 40 段对数频谱线（20Hz–20kHz，1kHz 居中）；低音能量驱动整屏柔光与卡片光晕随节奏缓慢明暗。
- **完整的 WebUI 设置**：按分类设置歌词排版、歌词动效、背景光效、唱片与频谱、来源与终端、界面沉浸、性能与配置备份；所有特效均有独立开关；支持低性能 / 兼容模式；来源基础偏移与控制台显示模式可在 WebUI 直接写入 `config.json`。
- **配置导出 / 导入**：WebUI 全部设置可导出为 JSON 并重新导入，方便备份或多设备迁移。
- **终端渲染 / 日志**：不打开网页也可以直接在终端里查看逐字歌词（最多 7 行窗口，按需重绘）；控制台可配置为显示「歌词」或「日志」两种模式。
- **本地缓存**：歌词与封面按平台 / 播放器分目录缓存，再次播放同一首歌无需重新拉取。

## 环境要求

- Windows 10 1809 及以上
- Python 3.10+（开发环境 Python 3.12）
- 播放器需要提供 Windows SMTC 会话（Spotify、QQ 音乐、网易云音乐等）
- 实时频谱需要系统存在可用的音频输出设备

依赖（见 `requirements.txt`）：

| 库 | 用途 |
|---|---|
| `zhconv` | 繁简归一（缺失时自动降级，不影响启动） |
| `numpy` | FFT 频谱与 BPM / 能量分析 |
| `soundcard` | WASAPI loopback 采集系统输出 |
| `winrt-runtime`、`winrt-Windows.Media.Control` | 读取 SMTC 状态并发送播放控制 |
| `winrt-Windows.Storage.Streams` | 读取 SMTC 缩略图（封面） |
| `winrt-Windows.Foundation`、`winrt-Windows.Foundation.Collections` | WinRT 基础类型依赖 |

## 快速开始

```powershell
# 安装依赖
python -m pip install -r requirements.txt

# 进入项目目录后启动
python main.py
```

启动后终端会打印实际监听地址，同时开启 Web 歌词页：

- 本机：`http://127.0.0.1:17890/`
- 局域网：`http://<本机局域网 IP>:17890/`（可用手机 / 另一台设备打开；首次运行 Windows 防火墙弹窗需允许“专用网络”）
- 改端口：设置环境变量 `SMTC_WEB_PORT`，例如 `$env:SMTC_WEB_PORT=18000; python main.py`

> 终端需支持 ANSI 真彩色。Windows Terminal、VS Code 终端均可；旧版 conhost 会自动尝试开启 VT 处理。

项目已包含构建好的前端 `webui/dist/`，**不装 Node.js 也能直接运行**。

## 使用说明

### 播放控制

- 点击封面卡片、播放按钮或按 `Space`：播放 / 暂停
- 点击上一首 / 下一首按钮，或在网页里按 `←` / `→`：切换曲目
- 点击任意歌词行或进度条：跳转到对应进度（取决于播放器是否支持 SMTC seek）
- 按 `F`（可在设置中改为任意按键）：进入沉浸模式；再按一次或按 `Esc` 退出；移动设备上**长按屏幕 5 秒**也可退出（按住时底部显示倒计时进度条，移动超过 20px 或提前松手取消）
- 鼠标 5 秒不动自动隐藏右上角控件**和鼠标指针**，移动鼠标恢复；沉浸模式下同样 5 秒后隐藏指针（可在设置中关闭「空闲自动隐藏」）

### 歌词版本 / 翻译

- 顶栏「选择歌词」打开候选版本列表：列出 QQ 音乐、网易云、酷狗、酷我、咪咕、LRCLIB 的候选并标注时长接近程度；点选后立即切换并优先尝试加载该版本的 AMLL TTML 逐字歌词。
- 「导入歌词文件」支持 LRC、QRC、YRC、KRC、TTML、导出的 JSON 等，自动识别 UTF-8 / GBK，导入后保存到 `LRC_temp/Lyrics/手动/` 并按曲目记忆。
- 「恢复自动匹配」清除手动选词记忆。
- 「翻译补全」仅在缺译文时扫描本曲各平台缓存，把有译文的行按文本匹配补到当前歌词上，不替换当前时间轴。
- 歌词优先级：`LRCLIB < 酷狗 KRC = 酷狗 LRC < 网易云 LRC = QQ LRC < 酷我 LRC = 咪咕 LRC < 网易云 YRC = QQ QRC < AMLL TTML < 手动导入 / 手动选择`（实际以曲目匹配结果为准）；同级优先带译文的版本，更高优先级到达时热替换。

### 偏移校准（在运行 `main.py` 的终端窗口按键）

| 按键 | 作用 |
|---|---|
| `→` / `↑` | 歌词提前 100ms / 500ms |
| `←` / `↓` | 歌词延后 100ms / 500ms |
| `Shift` + 方向键 | 精细调整：`←/→` ±10ms，`↑/↓` ±50ms |
| `0` / `r` | 清除当前歌词版本的微调，恢复来源基础量 |

实际偏移 = **歌词来源基础量 + 版本微调**。每个来源都有独立的基础提前量字段（默认值）：`qq_offset_ms`（100）、`netease_offset_ms`（100）、`kugou_offset_ms`（180）、`kuwo_offset_ms`（100）、`migu_offset_ms`（100）、`lrclib_offset_ms`（100）、`amll_offset_ms`（50，所有 TTML 逐字歌词）、`custom_offset_ms`（100，手动导入）、`default_offset_ms`（100，未知来源兜底）。**界面（终端底栏与 WebUI 顶栏）显示的“偏移”只是相对基础量的微调**，默认基准显示 `+0ms`，按方向键调整后才显示 `+100ms` / `-50ms` 等；基础量始终参与计时但不作为偏移显示。微调保存在项目根目录 `config.json` 的 `version_offsets` 中，手动选词、导入或恢复自动匹配时会按新歌词版本重新读取。

### WebUI 设置

点击顶栏「WebUI 设置」打开分类设置面板（桌面为左侧分类 + 右侧内容，窄屏为顶部横向标签）。歌词 / 特效 / 界面设置实时生效并保存在浏览器 `localStorage`（键名 `smtc2amll.settings.v1`）；「来源与终端」中的设置直接读写后端 `config.json`：

- **歌词与排版**：歌词字体（内置常见中文字体 / 英文字体下拉选择，可点「扫描本机字体」调用浏览器 Local Fonts API 读取本机已安装字体；缺字自动回退系统字体）、垂直位置、字号大小、行宽比例、逐字渐变宽度、翻译 / 音译显示、翻译补全、隐藏已唱行
- **歌词动效**：弹簧动画、模糊过渡、缩放强调、WebUI 动画提前（0–240ms，默认 0ms；只加给网页 AMLL 播放器时间，控制台与歌词偏移不变）
- **背景与光效**：背景流动、极光光团、切歌色调渐变、背景流动速度、背景模糊、背景律动（实时低频闪动）、闪动最大亮度
- **唱片与频谱**：3D 唱片盒开关（关闭后为 2D 平面卡片，摇摆改为 2D 平移 / 旋转，唱片动画不受影响）、唱片摇摆、摇摆幅度、唱片滑出动画、黑胶旋转、封面反光、卡片光晕、切歌换碟动画、频谱图
- **来源与终端**（写入 `config.json`）：9 个基础提前量输入框（QQ 音乐 / 网易云 / 酷狗 / 酷我 / 咪咕 / LRCLIB / AMLL TTML Database / 手动导入 / 默认兜底，单位 ms）、控制台显示内容（「歌词」/「日志」分段按钮）；修改立即生效，改当前来源基础量会保留微调并同步更新正在播放曲目的实际偏移
- **界面与沉浸**：界面语言（简体中文 / English，实时切换界面与动态状态提示并保存在本机）、空闲自动隐藏、消息提示弹窗开关（关闭后不弹任何提示框）、沉浸模式；沉浸模式显示内容 6 个复选（顶栏控件 / 歌曲信息 / 进度条与时间 / 播放控制按钮 / 唱片卡片 / 歌词，默认保留唱片卡片与歌词）；快捷键总开关与捕获框（播放暂停默认空格、上一首默认 ←、下一首默认 →、沉浸模式默认 F，可任选字母 / 数字 / 方向键 / 空格）
- **性能与兼容**：低性能模式 / 兼容模式
- **配置备份**：导出 / 导入 JSON 配置
- **关于**：应用简介、版本信息（配置格式版本 / AMLL 0.7.2 / Vite 5 / Python · SMTC · WASAPI loopback / AGPL-3.0-only）、歌词来源与版权说明

其他说明：

- 「恢复初始设置…」会先弹出确认框，确认后才会重置全部设置。
- 移动端超长歌名 / 歌手 / 专辑只在左侧列内省略截断（`.left-col` 固定 `--s` 宽并 `min-width:0`），不会把左侧唱片、控制区或卡片比例撑开；字号最低缩到 13px，不再一路缩到 9px。
- 消息提示显示在浏览器右上角，顶部带倒计时进度条，倒计时结束自动缩回；可在设置中关闭。
- 移动端沉浸模式无法按键盘退出时：在屏幕空白处按住 5 秒（显示「继续长按退出沉浸模式」及进度条）松手即退出；仅响应触摸/触控笔，鼠标点击播放按钮等交互元素不会触发。
- **未找到歌词时的居中布局**：查找歌词（加载中）期间左侧唱片 / 控制区仍在左边；确认暂无歌词后（桌面与手机统一）从左侧缓慢平移到画面正中央，歌名 / 歌手 / 进度条 / 控制按钮同步居中对齐（信息区反补播放时左移量，中心与唱片+黑胶视觉中心及屏幕中心一致），并排成居中文字；“暂无歌词”提示落在底部居中；选择歌词 / 自动匹配到歌词 / 切歌后找回歌词时再缓慢移回左侧。
- 开源默认设置取值与导出的默认配置一致：`fadeWidth 0.4`、`fontSize 0.8`、`lyricLead 0`、`beatPulse false`、`flashGain 2`；其余为各开关默认开启 / 沉浸仅保留唱片与歌词。
- WebUI 设置可导出为 `smtc2amll-webui-settings.json`（格式 `{ app: "smtc2amll", version: 2, exportedAt, settings }`）；导入时校验类型、截断越界数值、忽略未知字段，兼容旧名称 `smtc-lyrics-webui` 导出的配置。旧版 localStorage 键 `smtc.amll.settings.v1` 会在首次加载时自动迁移。

### 低性能 / 兼容模式

在「性能与兼容」中开启后：

- 强制关闭全部特效与动画：CSS 动画、过渡、`backdrop-filter` 全部禁用；背景改为静态深色渐变
- 隐藏背景流动、极光、闪动、光晕、反光、频谱线与换碟动画
- 封面卡片改为 **2D 静态方形图片**：不摇摆、不倾斜、不旋转黑胶、不显示厚度层
- AMLL 关闭弹簧、模糊、缩放与自动跳转推导，**逐字高亮保留**；渲染刷新降至约 30fps（暂停时 8fps）
- 频谱 SSE 消息在前端直接跳过解析与绘制，主题色切换瞬时完成

原来的特效开关与滑块数值会保留，关闭低性能模式后恢复原样；开启期间对应控件置灰不可改。

### 控制台显示：歌词 / 日志

在 WebUI「来源与终端 → 控制台显示内容」选择（保存到 `config.json` 的 `console_mode`）：

- `lyrics`（默认）：运行 `main.py` 的终端显示完整歌词界面。
- `log`：终端改为显示最近事件日志（带 `HH:MM:SS` 时间戳，保留最近 400 条，包含切歌、歌词命中 / 热替换 / 未命中、封面补齐、同步校准、SMTC 等）；新日志到达立即刷新，屏幕只展示最近窗口行数。

两种模式随时切换，底层歌词抓取、时间轴同步与 WebUI 不受影响；`latency.log` 仍按原格式持续写入。

## 歌词来源与缓存

| 来源 | 说明 |
|---|---|
| QQ 音乐 | AMLL TTML → QRC 逐字 / QQ LRC |
| 网易云音乐 | AMLL TTML → YRC 逐字 / 网易云 LRC |
| 酷狗音乐 | KRC 逐字（含 `[language:]` 译文提取）/ 酷狗 LRC；接口非官方逆向，可能随平台变动 |
| 酷我音乐 | 行级 LRC |
| 咪咕音乐 | 行级 LRC |
| LRCLIB | 行级 LRC，作为兜底来源 |
| AMLL TTML Database | `amll-ttml-db` 逐字 TTML（按 QQ / 网易云 id 匹配） |

缓存目录（运行时生成，不随仓库分发）：

- 歌词：`LRC_temp/Lyrics/<平台>/<歌手 - 歌名>.json`（平台：`QQ音乐`、`网易云`、`酷狗`、`酷我`、`咪咕`、`LRCLIB`、`AMLL`、`手动`）
- 封面：`LRC_temp/Covers/<播放器>/<歌手 - 歌名>.jpg|png|webp|gif`（Spotify / QQ音乐 / 网易云音乐 等分目录，旧版平铺缓存会迁入 `通用/`）
- 歌词匹配同时参考歌名、时长与歌手；歌名规范化后按相似度打分，优先时长接近的版本
- 所有平台的原始结果都会保留在缓存里；加载时选择优先级最高的版本，并合并其他平台的译文

## 配置文件 `config.json`

首次运行自动生成于项目根目录：

```json
{
  "default_offset_ms": 100,
  "qq_offset_ms": 100,
  "netease_offset_ms": 100,
  "kugou_offset_ms": 180,
  "kuwo_offset_ms": 100,
  "migu_offset_ms": 100,
  "lrclib_offset_ms": 100,
  "amll_offset_ms": 50,
  "custom_offset_ms": 100,
  "console_mode": "lyrics",
  "song_offsets": {},
  "version_offsets": {
    "歌手 - 歌名": {
      "qq:001zgoLn3UZwoX": 40,
      "ne:537854958": -20
    }
  },
  "song_lyrics": {}
}
```

- `default_offset_ms`：未知 / 未单独配置来源的兜底基础提前量（默认 `100`）
- `qq_offset_ms` / `netease_offset_ms` / `kuwo_offset_ms` / `migu_offset_ms` / `lrclib_offset_ms` / `custom_offset_ms`：对应来源的基础提前量（默认均 `100`）
- `kugou_offset_ms`：酷狗来源（KRC / 酷狗 LRC）基础提前量（默认 `180`）
- `amll_offset_ms`：AMLL TTML Database（所有 TTML 逐字歌词）基础提前量（默认 `50`）
- `console_mode`：控制台显示内容，`lyrics`（歌词界面，默认）或 `log`（最近日志）
- `version_offsets`：按「歌曲 + 歌词版本标识」保存的微调毫秒数
- `song_offsets`：旧版按曲目保存的偏移，仅兼容
- `song_lyrics`：手动选择歌词版本 / 手动导入文件 / 恢复自动匹配留下的记忆
- 可直接编辑文件（在 WebUI「来源与终端」修改会自动写回本文件并立即生效）；旧版 `LRC_temp/offsets.json` 会自动迁移

## 项目结构

| 文件 / 目录 | 作用 |
|---|---|
| `main.py` | 主入口：终端渲染事件循环、歌词/封面工作线程、全局快捷键 |
| `smtc_source.py` | SMTC 独立 asyncio 线程：事件订阅、会话管理、媒体属性与时间轴读取 |
| `state.py` | 共享状态与高精度时钟外推 |
| `supertimer.py` | Windows QPC 单调高精度计时器 |
| `lyrics.py` | 多源歌词并发获取、解析与缓存、版本优先级、翻译合并 |
| `cover.py` | 多源封面补齐与按播放器分目录缓存 |
| `weblyrics.py` | 歌词转换为 AMLL 行数据（对唱、背景和声、子行） |
| `render.py` | 终端 ANSI 渲染：歌词界面 / 日志模式 |
| `logbus.py` | 进程内最近日志环形缓冲（控制台日志模式用，不影响 `latency.log`） |
| `spectrum.py` | WASAPI loopback 实时频谱、低频能量、BPM 估计与 SSE 数据帧 |
| `webserver.py` | 标准库 HTTP 服务：静态页面、`/api/state`、`/api/events`、`/api/spectrum`、`/api/config`、封面与各类操作接口 |
| `config.py` | `config.json` 读写、各来源基础偏移、`console_mode` 与 WebUI 配置更新 |
| `webui/` | Vite + AMLL 前端源码；`webui/dist/` 为已构建产物 |
| `LRC_temp/` | 运行时歌词 / 封面缓存目录（不入库） |
| `latency.log` | 切歌 / 歌词延迟诊断日志（运行时生成，不入库） |

## 开发构建前端

修改 `webui/src/` 或 `webui/index.html` 后：

```bash
cd webui
npm install
npm run build
```

需要 Node.js 18+。前端构建产物直接由 `webserver.py` 托管；只改前端不需要重启后端，强制刷新浏览器即可（`Ctrl+F5`）。修改 Python 后端后需要重启 `python main.py`。

主要接口：

- `GET /api/state`：当前完整状态 JSON
- `GET /api/events`：状态 SSE 流
- `GET /api/spectrum`：实时频谱 SSE 流
- `GET /api/cover?v=<cover_ver>`：当前封面
- `GET /api/candidates`：当前曲目的候选歌词版本
- `POST /api/control`：`prev` / `next` / `toggle` / `seek`
- `POST /api/select`：选定歌词版本（`site=auto` 恢复自动匹配）
- `POST /api/import_lyric`：导入歌词文本
- `POST /api/fill_translations`：扫描各源缓存补全译文
- `GET /api/config`：读取可编辑的 `config.json` 字段（各来源基础偏移、`default_offset_ms`、`console_mode`）
- `POST /api/config`：更新来源基础偏移（`source_offsets` / `default_offset_ms`）或 `console_mode`，写回 `config.json` 并立即生效

## 已知限制

- 仅支持 Windows：依赖 SMTC、WASAPI loopback 与 Windows 键盘监听。
- 歌词来源包含非官方接口，平台改动时可能偶尔失效；届时可切换其他来源、使用缓存或手动导入歌词。
- 切歌 / seek / 播放控制是否生效取决于当前播放器对 SMTC 的支持（Spotify 实测支持）。
- 部分播放器刷新时间轴不频繁（如 Spotify 约 4~5 秒更新一次），进度由本地时钟外推并缓慢校准，可能出现极小偏差。
- 20Hz–30Hz 的频谱最低两根受 4096 点 FFT 频率分辨率限制，间隔较粗。
- 歌词与封面版权归各音乐平台及权利人所有；本项目只做本地缓存与展示，不随仓库分发任何歌词或封面内容。

## 致谢与许可

- 歌词渲染：[AMLL / Apple Music Like Lyrics](https://github.com/amll-dev/applemusic-like-lyrics)（AGPL-3.0-only）
- 歌词数据来源：QQ 音乐、网易云音乐、酷狗音乐、酷我音乐、咪咕音乐、LRCLIB、[AMLL TTML Database](https://github.com/amll-dev/amll-ttml-db)
- 音频采集：[SoundCard](https://github.com/bastibe/SoundCard)
- 本项目以 **AGPL-3.0-only** 许可开源，详见 [LICENSE](LICENSE)。
