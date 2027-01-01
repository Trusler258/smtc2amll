<div align="center">

# smtc2amll

**SMTC to AMLL** —— 替代播放器内置歌词的独立 Web 歌词查看器

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D6)](#快速开始)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)](requirements.txt)
[![Lyrics](https://img.shields.io/badge/Render-AMLL%200.7.2-ff5a5f)](https://github.com/amll-dev/applemusic-like-lyrics)
[![Repo](https://img.shields.io/badge/GitHub-Trusler258%2Fsmtc2amll-181717)](https://github.com/Trusler258/smtc2amll)

通过 **Windows SMTC** 读取当前播放状态，多源并发匹配逐字歌词与翻译，再用 **AMLL（Apple Music Like Lyrics）** 在浏览器中渲染。
不接管音频播放——全屏放在副屏、投到平板，或用手机当局域网歌词屏都可以。

[快速开始](#快速开始) · [截图预览](#截图预览) · [使用指南](#使用指南) · [WebUI 设置](#webui-设置) · [配置说明](#配置文件-configjson)

<img src="docs/screenshots/02-lyric-zh.jpg" alt="smtc2amll 播放页预览" width="100%">

</div>

> **欢迎 Issues 与 PR**
> - 欢迎大家来仓库提 **[Issues](https://github.com/Trusler258/smtc2amll/issues)**：想要的功能、界面优化建议、歌词源问题或任何使用体验反馈都欢迎。
> - 也欢迎提交 **PR（Pull Request）** 一起参与完善这个项目。
> - **作者**：Trusler（[Trusler258](https://github.com/Trusler258)）
> - **AI 辅助开发说明**：本项目在代码编写与调试过程中使用了 **DeepSeek 辅助 Code**。

---

## 目录

- [核心特性](#核心特性)
- [截图预览](#截图预览)
- [快速开始](#快速开始)
- [使用指南](#使用指南)
- [WebUI 设置](#webui-设置)
- [歌词来源与缓存](#歌词来源与缓存)
- [配置文件 config.json](#配置文件-configjson)
- [HTTP / WebSocket API](#http--websocket-api)
- [项目结构与开发](#项目结构与开发)
- [已知限制](#已知限制)
- [致谢与许可](#致谢与许可)

---

## 核心特性

| 模块 | 说明 |
|---|---|
| **AMLL 逐字歌词** | 当前行高亮、逐字渐变、对唱左右分布、括号内背景和声拆行、翻译 / 音译显示、群星合唱「歌手：」署名行自动转为歌词上方的小字幕（歌手变化时显示一次）、歌词右对齐 / 排版自定义 |
| **SMTC 高精度同步** | 事件驱动切歌 / 暂停 / 倍速 / seek；本地 QPC 高精度时钟插值外推；歌词偏移按「来源基础量 + 版本微调」分层管理 |
| **WebSocket 实时推送** | 单条 `ws://…/api/ws` 复用状态（`full` / `sync`）与音频频谱帧；后端在状态 / 声音变化时主动推送，**不再定时轮询**；低性能模式可经指令让服务器暂停给本连接推频谱；旧 SSE 接口保留作兼容，连不上 WS 时前端自动回退 |
| **多源歌词竞速** | QQ 音乐、网易云、酷狗、酷我、咪咕、LRCLIB、AMLL TTML Database；支持手动选词、导入本地歌词文件、缓存翻译补全 |
| **唱片卡片与换碟** | 3D 封面卡片 + 黑胶滑出旋转；切歌换碟动画（抽出旧碟 → 新碟飞入插回，上一首反向）；后台切歌不补播 |
| **全屏封面色场背景** | 封面取色沿用旧逻辑：16×16 加权平均色作主色 `h1`，`h2 = h1+44°`、`h3 = h1+340°`，强调色为平均色等比提亮（≤1.7 倍）；换封面 / 改「背景模糊」时在 canvas 里烘焙 `saturate(1.85) brightness(0.72)` 成 160×160 小图（约 35KB PNG），3 层流动色场按 400px 小纹理 + 元素级 `filter: blur(bgBlur×0.73px 等效值)` 放大（边缘与旧版一样柔和）；四角主题渐变 + 双色极光；**没有 140vmax 大图模糊层 / 全屏混合 / 毛玻璃**，切歌色调 1.1s 平滑过渡 |
| **实时频谱线** | WASAPI loopback 采集；进度条上方 40 段对数频谱（20Hz–20kHz，1kHz 居中），顶端平滑曲线 + 彩色渐变 |
| **9 类 WebUI 设置** | 排版 / 歌词动效 / 背景光效 / 唱片频谱 / 来源与终端 / 界面沉浸 / 性能兼容 / 配置备份 / 关于，特效逐项独立开关 |
| **多端与无障碍体验** | 手机端自适应；无歌词自动居中布局；中英双语界面；本机字体扫描；沉浸模式长按 5 秒退出；空闲 5 秒隐藏指针 |
| **低性能 / 兼容双档模式** | 低性能模式砍高开销特效但保留主题色背景、2D 卡片与黑胶；兼容模式彻底静止极简渲染；支持持续低帧 / 卡死自动保护（不误伤瞬时卡顿） |
| **移动歌词屏体验** | 可开启屏幕常亮（Wake Lock API；不支持的浏览器如 iPadOS 15 自动回退为静音视频兼容模式）、沉浸模式长按 5 秒退出、空闲自动隐藏指针、超长歌名不撑宽布局 |
| **纯终端 / 纯 API 模式** | `webui_enabled: false` 时不托管任何网页，只开放 `/api` 接口，终端强制只显示歌词；终端也支持歌词 / 日志双模式切换 |

---

## 截图预览

### 1. 普通播放页（首页）

封面卡片默认布局，右侧逐字歌词 + 翻译，背景为封面取色的全屏渐变。

<p align="center">
  <img src="docs/screenshots/01-home.jpg" alt="普通播放页（首页）" width="100%">
</p>

### 2. 中 / 英 / 日歌词与翻译演示

黑胶从封面背后滑出并旋转，进度条上方显示 40 段彩色频谱线，逐字高亮与双语翻译同步滚动。

**中文歌词 · 周杰伦《最伟大的作品》**

<p align="center">
  <img src="docs/screenshots/02-lyric-zh.jpg" alt="中文歌词演示" width="100%">
</p>

**英文歌词 + 中文翻译**

<p align="center">
  <img src="docs/screenshots/03-lyric-en.jpg" alt="英文歌词与翻译演示" width="100%">
</p>

**日文歌词 + 中文翻译**

<p align="center">
  <img src="docs/screenshots/04-lyric-ja.jpg" alt="日文歌词与翻译演示" width="100%">
</p>

### 3. 沉浸模式

按 `F`（可自定义按键）进入沉浸模式，默认只保留唱片卡片与歌词。可单独勾选是否显示顶栏、歌曲信息、进度条、播放按钮。

**无歌词沉浸模式**：确认暂无歌词后，唱片卡片与播放控制区缓慢移到屏幕中央，底部居中提示「暂无歌词」。

<p align="center">
  <img src="docs/screenshots/07-immersive-no-lyrics.jpg" alt="无歌词沉浸模式" width="100%">
</p>

**有歌词右对齐歌词沉浸模式**：歌词列右对齐排布，与左侧唱片卡片形成对照。

<p align="center">
  <img src="docs/screenshots/08-immersive-right-align.jpg" alt="有歌词右对齐沉浸模式" width="100%">
</p>

### 4. 选择歌词界面

顶栏「选择歌词」打开候选列表，跨平台列出候选版本并标注「时长接近」，底部支持导入本地歌词文件与恢复自动匹配。

<p align="center">
  <img src="docs/screenshots/09-select-lyrics.png" alt="选择歌词界面" width="760">
</p>

### 5. WebUI 设置

左侧分类、右侧实时预览式开关；所有修改即时生效并自动保存在浏览器，可导出 / 导入 JSON。

| 设置首页（歌词与排版） | 关于页（版本与开源信息） |
| :---: | :---: |
| <img src="docs/screenshots/05-settings-main.png" alt="设置首页" width="100%"> | <img src="docs/screenshots/06-settings-about.png" alt="关于页" width="100%"> |

---

## 快速开始

### 环境要求

- **Windows 10 1809 及以上**（依赖 SMTC 与 WASAPI loopback，不支持 macOS / Linux）
- **Python 3.10+**（开发环境为 Python 3.12）
- 播放器需支持 Windows SMTC 会话（Spotify、QQ 音乐、网易云音乐等）
- 实时频谱需要系统存在可用的音频输出设备
- 终端需支持 ANSI 真彩色（推荐 Windows Terminal、VS Code 终端）
> **酷狗音乐歌单直选需要特殊启动参数**：普通方式启动的酷狗没有调试端口，右上角「歌单」会提示未开启；
> 必须完全退出酷狗（含托盘）后以 `KuGou.exe --remote_debug_port=9225 --remote-debugging-address=127.0.0.1` 启动并打开「推荐」页，详见「酷狗音乐适配」第 6 条。

### 一键安装与运行

```powershell
# 克隆仓库
git clone https://github.com/Trusler258/smtc2amll.git
cd smtc2amll

# 一键安装全部依赖
python -m pip install -r requirements.txt

# 启动
python main.py
```

启动后终端会打印监听地址，浏览器打开：

- 本机：`http://127.0.0.1:17890/`
- 局域网手机 / 平板 / 副屏：`http://<本机局域网 IP>:17890/`（首次运行 Windows 防火墙弹窗请允许「专用网络」）
- 修改端口：设置环境变量 `SMTC_WEB_PORT`，例如 `$env:SMTC_WEB_PORT=18000; python main.py`

> 仓库已包含构建好的前端 `webui/dist/`，**不安装 Node.js 也能直接运行**。纯前端更新 `Ctrl+F5` 即可；修改 Python 后端需重启 `python main.py`。

依赖清单（`requirements.txt`）：

| 库 | 用途 |
|---|---|
| `zhconv` | 繁简归一（缺失时自动降级，不影响启动） |
| `numpy` | FFT 频谱与低频能量 / BPM 分析 |
| `SoundCard` | WASAPI loopback 采集系统输出 |
| `winrt-runtime`、`winrt-Windows.Media.Control` | 读取 SMTC 状态与发送播放控制 |
| `winrt-Windows.Storage.Streams` | 读取 SMTC 缩略图（封面） |
| `winrt-Windows.Foundation`、`winrt-Windows.Foundation.Collections` | WinRT 基础类型依赖 |
| `uiautomation`、`pywin32`（可选，推荐） | 酷狗音乐真实进度探针：酷狗 SMTC 的位置与总时长恒为 0，靠 UI Automation 读酷狗进度条；不装时退回本地时钟兜底（见「酷狗音乐适配」） |
| `websocket-client`（可选） | 酷狗歌单直选：酷狗带 `--remote_debug_port=9225` 启动时，经本机 CDP 调内嵌网页桥选歌；不装不影响歌词显示 |
| `pykakasi`（可选，推荐） | 日语歌词逐字罗马音（`romanWord`）：按字拆分读音，汉字多音拍（如 戻→modo）整组挂在对应字正上方居中，字格保持原宽，过长的读音自动向上分层避免相邻重叠；优先按歌词自带的整行罗马音切分，缺失时用 pykakasi 词典读音生成；不装则保持原来的整行罗马音显示 |

---

## 使用指南

### 播放控制与快捷键

网页内快捷键可在「WebUI 设置 → 界面与沉浸」中自定义或整体关闭。

| 操作 | 默认方式 | 说明 |
|---|---|---|
| 播放 / 暂停 | 空格 / 点击封面 / 点击播放键 | 也可在运行 `main.py` 的终端按对应控制键 |
| 上一首 / 下一首 | `←` / `→` | 或点击播放控制按钮 |
| 跳转进度 | 点击歌词行 / 点击进度条 | 取决于播放器是否支持 SMTC seek |
| 歌单选歌（仅酷狗） | 顶栏「歌单」→ 点歌曲 | 需带 `--remote_debug_port=9225` 启动酷狗并装 `websocket-client`，不动鼠标键盘 |
| 进入 / 退出沉浸 | `F` / `Esc`（或再按一次 `F`） | 移动端**长按空白处 5 秒**退出 |
| 保持屏幕常亮 | 设置 →「界面与沉浸」→「保持屏幕常亮」 | 首选 Wake Lock API（需 HTTPS 或本机 `localhost`/`127.0.0.1`，部分浏览器限制局域网纯 HTTP）；不可用时自动回退为循环播放极小静音视频的兼容模式（iPadOS 15 及更早、纯 HTTP 等），首次需轻触页面一次激活，切回前台自动续播 |
| 退出移动沉浸判定 | 长按满 5 秒松手 | 按住时底部显示进度条；移动超 20px 或提前松手自动取消，鼠标点击不触发 |
| 自动隐藏界面 | 鼠标 5 秒不动 | 隐藏右上角控件与鼠标指针（沉浸模式同样生效，可在设置中关闭） |

### 歌词版本与翻译

- **选择歌词**：顶栏「选择歌词」列出 QQ 音乐、网易云、酷狗、酷我、咪咕、LRCLIB 候选，标注时长接近程度；选定后优先尝试匹配该版本的 AMLL TTML 逐字歌词。
- **导入歌词文件**：支持 `LRC`、`QRC`、`YRC`、`KRC`、`TTML`、导出 JSON，自动识别 UTF-8 / GBK；导入后存入 `LRC_temp/Lyrics/手动/` 并按曲目记忆。
- **恢复自动匹配**：清除当前曲目的手动选词记忆，回到自动竞速匹配。
- **翻译补全**：只补译文、不换歌词时间轴——扫描本曲各平台缓存，把缺译文的行按文本匹配补上。
- **合唱署名小字幕**：整行「歌手名：」的署名行（如《北京欢迎你》的群星合唱标注）不再作为歌词行显示，改为该段第一句歌词上方的小字字幕——只在歌手变化后显示一次，不每句重复；走音译行位置，不占翻译行；受「显示音译（罗马音）」开关控制。
- **歌词优先级**：`LRCLIB < 酷狗 KRC = 酷狗 LRC < 网易云 LRC = QQ LRC < 酷我 LRC = 咪咕 LRC < 网易云 YRC = QQ QRC < AMLL TTML < 手动导入 / 手动选择`。同级优先带译文版本，更高优先级到达时热替换。
- **酷狗播放器例外**：当前播放器是酷狗音乐时，酷狗 KRC/LRC 提到 4.5——高于 QQ QRC/YRC（4）但仍低于 AMLL TTML（5）：`… < QQ QRC/YRC < 酷狗 KRC/LRC < AMLL TTML < 手动`。有 AMLL 优先用 AMLL，没有则用酷狗 KRC；缓存选优、竞速热替换和「缓存已够好就停」的判断都按这个顺序走（酷狗播放器下缓存到酷狗 KRC/QQ QRC 仍继续竞速等 AMLL）。
- **分人 / 对唱**：整行署名（`凯：`）作为后续歌词的小字幕与角色；行首内嵌前缀（`凯：一个一个梦飞出了天窗`，整首出现 ≥2 个不同署名才算，过滤「我说：」这类普通歌词）会剥掉前缀，改成小字幕 + 分人角色，并参与对唱左右分配（恰好两人时歌词量多的左对齐、少的右对齐；三人及以上保持左对齐）。

### 偏移校准

- **界面显示的偏移 = 版本微调**（默认 `偏移 +0ms`），不是来源基础量；计时用的是「实际偏移 = 来源基础量 + 版本微调」。
- 各来源基础提前量默认：`QQ 100ms` / `网易云 100ms` / `酷狗 180ms` / `酷我 100ms` / `咪咕 100ms` / `LRCLIB 100ms` / `AMLL TTML 50ms` / `手动导入 100ms` / `默认兜底 100ms`，可在 WebUI「来源与终端」直接修改并写入 `config.json`。
- 微调按「歌曲 + 歌词版本」记忆在 `config.json` 的 `version_offsets` 中，手动换源或恢复自动匹配后自动重算。

在运行 `main.py` 的终端窗口按以下按键调整当前歌词版本微调：

| 按键 | 作用 |
|---|---|
| `→` / `↑` | 歌词提前 100ms / 500ms |
| `←` / `↓` | 歌词延后 100ms / 500ms |
| `Shift` + 方向键 | 精细调整：`←/→` ±10ms，`↑/↓` ±50ms |
| `0` / `r` | 清除当前歌词版本的微调，恢复来源基础量 |

### 控制台显示：歌词 / 日志

在「WebUI 设置 → 来源与终端 → 控制台显示内容」切换（保存为 `config.json` 的 `console_mode`）：

- `lyrics`（默认）：终端显示完整逐字歌词界面（最多 7 行窗口，按需重绘）。
- `log`：终端显示最近事件日志流（`HH:MM:SS` 时间戳，保留最近 400 条，含切歌、歌词命中 / 热替换、同步校准、SMTC 等）。

两种模式随时切换，底层抓取与 WebUI 不受影响；`latency.log` 持续按原格式写入。

### 关闭 WebUI：只开放 API + 终端歌词

把 `config.json` 中的 `"webui_enabled"` 设为 `false`（或在 WebUI「来源与终端 → 启用 WebUI 页面」关闭，带二次确认）：

- HTTP 服务仍在原端口启动，但**只响应 `/api/*` 接口**（状态、WebSocket 实时推送 `/api/ws`、SSE 兼容接口、频谱、封面、控制、选词、导入、配置等全部可用），**不再托管任何网页与静态资源**——访问 `http://<IP>:17890/` 返回 `404` 和 JSON 提示。
- `/api` 响应附带 `Access-Control-Allow-Origin: *` 并支持 `OPTIONS` 预检，方便第三方程序或自建前端跨域接入。
- 控制台强制只显示**歌词界面**（即使 `console_mode` 写的是 `log`），底栏显示 `WebUI关闭·仅API` 标记；把 `webui_enabled` 改回 `true` 后自动恢复原来的 `console_mode`。
- **在线实时生效，无需重启**：关闭后当前已打开的网页在本轮会话内仍可通过 API 工作，也可以直接改回。
- 全部接口说明、字段定义与调用示例见 **[docs/API.md](docs/API.md)**。
- **以后想重新打开网页**（二选一）：
  1. 编辑 `config.json` 把 `"webui_enabled"` 改为 `true`，重启 `python main.py`。
  2. 无需重启，直接调用 API 立即恢复（PowerShell 示例）：

  ```powershell
  Invoke-RestMethod -Method Post -Uri http://127.0.0.1:17890/api/config -ContentType 'application/json' -Body '{"webui_enabled":true}'
  ```

### 低性能模式 / 兼容模式 / 自动监测

「性能与兼容」页提供两个档位（原有开关数值全部保留，关闭后自动恢复）：

- **低性能模式（低开销但好看）**
  - 背景：隐藏流动色场、极光与背景闪动、不绘制频谱，直接用主题色 `--h1/h2/h3` 的全屏四角静态渐变（四角有颜色、零动画与滤镜开销）。
  - 频谱：向 WebSocket 发送 `{"type":"spectrum","enabled":false}` 让服务器**暂停给本连接推频谱帧**（零收包、零 JSON 解析；降级 SSE 模式下则断开频谱连接），退出低性能模式自动恢复。
  - 卡片：改为 **2D 平面卡片**（无 3D 厚度层、无反光、无毛玻璃 `backdrop-filter`），保留温和 2D 摇摆、黑胶滑出过渡与黑胶慢转；卡片光晕改为静态柔和阴影。
  - 歌词：AMLL 弹簧切换为 **CSS 过渡滚动**（交给合成器跑，省逐帧 JS 弹簧计算），关闭逐行模糊滤镜，保留逐字高亮与轻微缩放强调；刷新约 30fps（暂停 8fps）。
- **兼容模式（极低开销）**
  - 在低性能基础上隐藏黑胶与摇摆，封面变为完全静止的方形图。
  - 禁用一切 CSS 动画与过渡，歌词关闭弹簧 / 模糊 / 缩放，刷新降至约 15fps（暂停 5fps）。
- **性能自动监测（「低帧 / 卡死自动保护」，默认开启）**
  - 只针对**长时间持续**低性能，切歌、弹窗、加载等短时抖动**不会**误触发：
    - 桌面端——**连续 10 秒低于 15 FPS**：右上角弹出提示，附带「开启低性能」一键按钮（冷却 5 分钟，不反复弹）；**连续 5 秒低于 5 FPS 或主线程持续无响应满 5 秒**：**自动强制切换到兼容模式**并弹窗告知。
    - 触屏 / 移动端（iPad、iPhone、Android 平板等，多数被当作无人值守歌词屏、且 `focus` 事件不可靠）——阈值收紧（预热 1.2 秒、低帧连续 5 秒、严重低帧连续 3 秒、卡死 2.5 秒）：持续低帧**自动开启低性能模式**，仍低帧（或均值低于 9 FPS）**自动切换到兼容模式**，不弹提示等点击；启动 4 秒内还没收到首帧状态（初始特效把界面拖死）会**直接自动切兼容模式**并补发实时连接。
  - 页面在后台（隐藏标签页）、窗口失焦（切窗 / Alt+Tab / 打开文件选择框 / 拖动窗口）时**停止监测**（触屏设备不做失焦判定），恢复前台后先预热 3 秒；手动改动性能开关后有 60 秒保护宽限期。
  - 设置面板内实时显示当前页面 FPS；地址栏加 `?compat=1` 可强制本次以兼容模式启动（弱设备调试兜底）。

---

## WebUI 设置

点击顶栏「WebUI 设置」打开。歌词 / 特效 / 界面设置实时生效并保存在浏览器 `localStorage`（键名 `smtc2amll.settings.v1`，自动迁移旧键 `smtc.amll.settings.v1`）；「来源与终端」直接读写后端 `config.json`。

| 分类 | 可配置项 |
|---|---|
| **歌词与排版** | 歌词字体（中英常见字体 + `queryLocalFonts` 扫描本机字体）、歌词垂直位置、字号大小、行宽比例、逐字渐变宽度、显示翻译、显示音译（罗马音）两个独立开关、翻译补全、隐藏已唱行 |
| **歌词动效** | 弹簧动画、模糊过渡、缩放强调、WebUI 动画提前（`lyricLead` 0–240ms，默认 0ms，只作用于网页 AMLL 时间轴，不影响控制台与歌词偏移） |
| **背景与光效** | 背景流动、极光光团、切歌色调渐变、流动速度、背景模糊（20–160，默认 90px）、背景律动（低频闪动）、闪动最大亮度 |
| **唱片与频谱** | 3D 唱片盒开关（关闭为 2D 平面摆动，黑胶不受影响）、唱片摇摆与幅度、唱片滑出、黑胶旋转、封面反光、卡片光晕、切歌换碟动画、频谱图 |
| **来源与终端** | 9 个来源基础提前量（ms）、启用 WebUI 页面开关（`webui_enabled`）、控制台显示模式（歌词 / 日志，WebUI 关闭时锁定歌词）；保存到 `config.json` 并立即生效 |
| **界面与沉浸** | 界面语言（简体中文 / English 实时切换）、空闲自动隐藏、消息提示弹窗开关、**保持屏幕常亮**、快捷键总开关与捕获框（默认空格 / `←` / `→` / `F`）、沉浸模式 6 项显示复选 |
| **性能与兼容** | 低性能模式、兼容模式（极低开销）、低帧 / 卡死自动保护开关、实时 FPS 显示 |
| **配置备份** | 导出 / 导入 WebUI JSON 配置（`{ app, version: 2, exportedAt, settings }`，导入时校验类型与范围，兼容旧 `smtc-lyrics-webui` 文件）；「恢复初始设置…」带二次确认弹窗 |
| **关于** | 项目定位、作者（Trusler / Trusler258）、仓库地址（可点击跳转）、DeepSeek 辅助 Code 开发说明、参与共建（欢迎 Issues / PR）、版本信息、歌词来源与版权说明 |

**细节说明**

- **消息 Toast**：右上角滑入滑出，顶部带倒计时进度条，走完自动缩回；可在设置中整体关闭。
- **无歌词居中布局**：查找中保持左侧；确认未命中（`miss`）后桌面与手机统一缓慢移至屏幕中心，信息区反补播放位移并居中对齐；找到歌词或切歌找回歌词后缓慢移回左侧。
- **移动端防撑宽**：超长歌名 / 歌手只在左侧固定宽度列内省略截断，不改变唱片与按钮区比例；字号缩放下限手机 13px / 桌面 14px（副行 10px / 9px）。
- **后台切歌**：标签页隐藏 / 失焦时切歌跳过换碟动画并清理残留状态，切回不补播。
- **开源默认配置**：`fadeWidth: 0.4`、`fontSize: 0.8`、`lyricLead: 0`、`beatPulse: false`、`flashGain: 2`，`lang: "zh"`；沉浸默认仅显示唱片卡片与歌词。

---

## 歌词来源与缓存

| 来源 | 抓取内容 |
|---|---|
| QQ 音乐 | AMLL TTML → QRC 逐字 / QQ LRC |
| 网易云音乐 | AMLL TTML → YRC 逐字 / 网易云 LRC |
| 酷狗音乐 | KRC 逐字（含 `[language:]` 译文提取）/ 酷狗 LRC（非官方接口，可能随平台变动） |
| 酷我音乐 | 行级 LRC |
| 咪咕音乐 | 行级 LRC |
| LRCLIB | 行级 LRC（兜底来源） |
| AMLL TTML Database | `amll-ttml-db` 逐字 TTML（按 QQ / 网易云 id 匹配） |

缓存目录（运行时生成，不入库）：

- 歌词：`LRC_temp/Lyrics/<平台>/<歌手 - 歌名>.json`（平台含 `QQ音乐`、`网易云`、`酷狗`、`酷我`、`咪咕`、`LRCLIB`、`AMLL`、`手动`）
- 封面：`LRC_temp/Covers/<播放器>/<歌手 - 歌名>.jpg|png|webp|gif`（旧版平铺缓存自动迁入 `通用/`）
- 匹配综合歌名规范化相似度、歌手与时长打分；各平台原始结果均保留在缓存中，加载时取最高优先级版本并合并其他平台译文。

---

## 配置文件 `config.json`

首次运行自动生成于项目根目录（可在 WebUI「来源与终端」在线修改并写回）：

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
  "webui_enabled": true,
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

- `*_offset_ms` / `default_offset_ms`：各来源基础提前量与兜底提前量。
- `console_mode`：`lyrics`（终端歌词界面）或 `log`（终端日志流）。
- `webui_enabled`：是否启用 WebUI 网页（默认 `true`）。设为 `false` 时 HTTP 只开放 `/api` 接口、不托管网页，且终端强制只显示歌词；设置可通过 `GET/POST /api/config` 读写并立即生效。
- `version_offsets`：按「歌曲 + 歌词版本标识」保存的微调毫秒数（界面显示的“偏移”即这一项）。
- `song_offsets`：旧版按曲目偏移字段，仅作兼容保留。
- `song_lyrics`：手动选词、手动导入与恢复自动匹配留下的记忆。旧版 `LRC_temp/offsets.json` 会自动迁移。

---

## HTTP / WebSocket API

WebUI 与播放器数据全部走本机 HTTP 服务（默认 `http://127.0.0.1:17890`，可用环境变量 `SMTC_WEB_PORT` 改端口），无鉴权，响应 `Access-Control-Allow-Origin: *`，第三方客户端/自建前端可直接接入。完整字段表、消息格式、错误码与 curl / PowerShell / JS 示例见 **[docs/API.md](docs/API.md)**。

| 类型 | 路径 | 说明 |
|---|---|---|
| 实时 | `WS /api/ws` | 主动推送 `full`（完整状态与歌词行）、`sync`（约 0.3s 进度同步）、`spectrum`（频谱帧，可用 `{"type":"spectrum","enabled":false}` 暂停） |
| 兼容 | `GET /api/events`、`GET /api/spectrum` | SSE 版状态与频谱通道，WS 不可用时回退 |
| 状态 | `GET /api/state`、`GET /api/cover` | 当前曲目/进度/偏移/歌词行（AMLL 结构）与封面二进制 |
| 控制 | `POST /api/control` | `toggle` / `prev` / `next` / `seek`（`ms`） |
| 歌词 | `GET /api/candidates`、`POST /api/select`、`POST /api/import_lyric`、`POST /api/fill_translations` | 搜索候选版本、手动选词 / 恢复自动、导入本地歌词、按缓存补译文 |
| 配置 | `GET /api/config`、`POST /api/config` | 来源基础偏移、默认偏移、控制台模式、WebUI 开关（立即生效） |
| 酷狗 | `GET /api/kugou/queue`、`POST /api/kugou/play` | 读取酷狗歌单与按 `index` 直接切歌（需酷狗带 `--remote_debug_port=9225` 启动） |

> 关闭 WebUI（`webui_enabled: false`）时网页与静态资源不托管，但以上 `/api/*` 全部保留可用，控制台强制显示歌词。

---

## 项目结构与开发

| 文件 / 目录 | 作用 |
|---|---|
| `main.py` | 主入口：终端渲染事件循环、歌词 / 封面工作线程、键盘偏移监听 |
| `smtc_source.py` | SMTC 独立 asyncio 线程：会话事件订阅与解绑（防重复监听）、媒体属性与时间轴读取；酷狗无时间线兜底时钟 |
| `kugou_probe.py` | 酷狗真实进度探针（UI Automation 读进度条，~1s 快照；移植自 pc_status_reporter） |
| `kugou_cdp.py` | 酷狗歌单直选（连接本机 CDP 调试端口，调用内嵌网页 SuperCall 桥读取歌单与播放指定曲目） |
| `kugou_queue.py` | 酷狗播放队列读取（只读扫描 kgservice 内存里的 `temp_playlist` 分页消息，拼回「接下来播放」顺序） |
| `state.py` | 共享状态、高精度时钟外推、实际偏移与微调同步 |
| `supertimer.py` | Windows QPC 单调高精度计时器 |
| `lyrics.py` | 多源并发获取、解析与缓存、版本优先级、翻译合并 |
| `cover.py` | 多源封面补齐与按播放器分目录缓存 |
| `weblyrics.py` | 歌词转 AMLL 行数据（对唱、背景和声、子行拆分） |
| `render.py` | 终端 ANSI 渲染（歌词界面 / 日志模式） |
| `logbus.py` | 进程内日志环形缓冲（供终端日志模式使用） |
| `spectrum.py` | WASAPI loopback 实时频谱、低频能量与音频帧发布回调 |
| `webserver.py` | 标准库 HTTP + WebSocket（RFC 6455 自实现，无额外依赖）：静态托管、REST、`/api/ws` 事件推送、SSE 兼容接口 |
| `config.py` | `config.json` 读写、来源偏移字段与 `console_mode` 更新 |
| `webui/` | Vite + AMLL 前端源码；`webui/dist/` 为已提交的构建产物 |
| `docs/API.md` | 全部 HTTP / WebSocket / SSE 接口文档（字段表、示例） |
| `llms.md` | 面向 LLM / 代码代理的项目速查文档（项目介绍、技术栈实现、架构、模块职责、缓存与罗马音规则、修改检查清单） |
| `docs/screenshots/` | README 截图 |
| `LRC_temp/` / `latency.log` | 运行时缓存与诊断日志（`.gitignore` 忽略） |

### 前端开发构建

修改 `webui/src/` 或 `webui/index.html` 后（需 Node.js 18+）：

```bash
cd webui
npm install
npm run build
```

主要 HTTP / WebSocket / SSE 接口：

| 接口 | 说明 |
|---|---|
| `GET /api/ws` | **WebSocket 实时通道**（WebUI 默认使用）：连接后主动推送 `full` / `sync` / `spectrum` 三类 JSON（结构同 `/api/state`），状态与音频变化即时触发、无定时轮询；客户端可发 `{"type":"spectrum","enabled":false/true}` 暂停 / 恢复本连接的频谱推送 |
| `GET /api/state` | 当前完整状态 JSON |
| `GET /api/events` | 状态 SSE 流（兼容保留；WS 连接失败时 WebUI 自动回退） |
| `GET /api/spectrum` | 实时频谱 SSE 流（兼容保留） |
| `GET /api/cover?v=<cover_ver>` | 当前封面图片 |
| `GET /api/candidates` | 当前曲目候选歌词列表 |
| `POST /api/control` | `prev` / `next` / `toggle` / `seek` |
| `POST /api/select` | 选择歌词版本（`site=auto` 恢复自动匹配） |
| `POST /api/import_lyric` | 导入歌词文本 |
| `POST /api/fill_translations` | 扫描各源缓存补全译文 |
| `GET` / `POST /api/config` | 读取 / 更新来源基础偏移、`console_mode` 与 `webui_enabled`，写回 `config.json` 立即生效 |

---

## 酷狗音乐适配

酷狗桌面版向 SMTC 上报的 **Position 与总时长恒为 0**（只有标题、歌手、封面、播放状态是准的），只靠 SMTC 会出现：
播放中靠本地时钟外推看着正常，但一暂停再播放，锚点被 SMTC 的 0 拉回开头，歌词从第一句重新走、和真实进度脱节；总时长显示 0:00；拖进度条 / 播到一半启动也拿不到真实位置。
移植自原项目 `pc_status_reporter` 的两层处理：

1. **真实进度探针（`kugou_probe.py`，需 `pip install uiautomation pywin32`）**
   - 用 Windows UI Automation 只读酷狗窗口里的进度条 `RangeValue`（厘秒 ×10 = 毫秒，首次按增量自动判定单位），独立后台线程 ~1s 刷新快照（pos / 总时长 / 采样时刻）；只读、不写酷狗、不注入。
   - `smtc_source._read_tl` 对酷狗会话用探针快照覆盖 SMTC 的 0：按快照年龄外推到此刻（播放中 `live = pos + age`，暂停 `live = pos`），并用真实总时长替换 0（修 0:00）。
   - 切歌后 2.5s 内只认「换歌之后」采到的样本（过滤上一首残留读数）；探针线程与 SMTC 线程隔离，UIA 卡住最多让快照过期（>5s 自动退回兜底），不会阻塞切歌/歌词。
2. **无时间线兜底时钟（探针没装 / 读不到时）**
   - 识别「位置=0 且总时长=0」的退化时间线；播放时仍用 SMTC 的 `last_updated_time` 外推（`live = 距上次起播/拖动的经过时间`），之后靠本地 perf 时钟积分。
   - **暂停**：冻结在当前外推位置（不采信 raw=0）；**恢复**：从冻结位置继续，并把播放器时钟相对本地外推的固定偏移锁存（`live_bias`），差值不变就不重锚——恢复后播放器时钟从 0 重新计时也不会把歌词拽回开头。
   - 锁存期间若差值突变 >1.2s（例如用户拖回最前面，`live` 重新从 0 计时；或时间线恢复可信）才按 `live` 重锚，所以拖进度到开头仍然可用。
3. **无感跳转（拖进度条 / 点歌词 seek）**：酷狗不响应 SMTC 的 `TryChangePlaybackPositionAsync`；UIA `RangeValuePattern.SetValue` 实测返回 True 但进度不动。补救：按进度条 UIA 的屏幕矩形算目标 x（刻度按 `RangeValue` 线性映射、内缩 5px 拇指半径），给酷狗主窗口（`kugou_ui`）`PostMessage` 客户区坐标的 `WM_MOUSEMOVE / WM_LBUTTONDOWN / WM_LBUTTONUP` —— **不移动真实鼠标、不抢前台焦点、不改内存**，酷狗窗口被别的窗口挡住也能点；最小化时 `SW_SHOWNOACTIVATE` 还原量坐标后点完恢复最小化。WebUI 拖进度条 / 点歌词（`/api/control` 的 `seek`）自动走这条路，落点误差约 ±0.5~0.7s，下一次探针采样读到真实位置后按校准逻辑对齐。
4. **播放队列（接下来播放）读取（`kugou_queue.py`）**：酷狗把播放队列维护成 `temp_playlist`，服务端按页下发（每页 50 首，`tag: "1/20/playlist_tag2"`…，共 ~990 首），由 `KuGou.exe --type=kgservice` 进程接收并留在内存里。`kugou_queue.read_queue(current_title)` 只读扫描 kgservice 进程的私有内存：找 `temp_playlist` 的 IPC 文本消息（`<< {"_t":2,"message":[...]}`，`data` 是转义过的 JSON）→ 解析每页按页号排序拼接（同页取时间戳最新、相邻页时间断层 >30 分钟截断旧残留、按 hash 去重）→ 用当前歌（`歌手 - 歌名`，或只给歌名）定位下标，返回 `items / current_index / upcoming`。实测：队列 989 首，当前「草蜢 - 失恋阵线联盟」下标 11，下一首「周杰伦 - 听妈妈的话」，与酷狗自动切歌的实际顺序一致；首次扫描 ~0.9s，缓存 pid 后 ~0.08s。限制：随机播放模式下「下一首」不等于队列下一项；纯内存读取，酷狗升级改结构就可能失效（目前无版本校验）。
5. **封面**：酷狗 SMTC 的缩略图还会**滞后一首**（切歌瞬间拿到的还是上一首封面：第一首没有、第二首显示第一首的、第三首显示第二首的），所以酷狗会话**完全不用 SMTC 缩略图**（`_grab_cover` 跳过），统一走封面兜底按歌名/歌手重新取；`cover.py` 新增第 4 个来源——酷狗搜索拿 `album_id` → 专辑信息拿 `imgurl` 模板（`{size}` → 480）→ 下载；酷狗播放时它排在 QQ / 网易云 / iTunes 前面并发竞速。`find_cover` 缓存读取补上播放器目录、封面兜底失败会隔 1.5s 重试一次。
6. **歌单直选（`kugou_cdp.py`，纯客户端内部调用，不动鼠标键盘）**：酷狗不响应 SMTC 的切到指定曲目，UIA `SetValue` 也不生效；改用酷狗内嵌网页自带的 `external.SuperCall` 桥（864 读状态 / 681+872 读「我喜欢」/ 45 播放歌单第 N 首）。
   - 前置条件：以 `KuGou.exe --remote_debug_port=9225 --remote-debugging-address=127.0.0.1` 启动（普通启动是单实例、没有调试口；必须完全退出含托盘后再带参数启动），在酷狗打开「推荐」页，并 `pip install websocket-client`。
   - WebUI 在播放酷狗时顶栏出现「歌单」按钮，点开右侧浮动歌单：显示「我喜欢」全量曲目、当前曲高亮、支持搜索过滤，点任意一行即通过 `/api/kugou/play` 调 SuperCall 45 切歌（实测约 0.7s 完成并回读确认）。
   - 顺带把 WebUI 设置 / 选择歌词弹窗与歌单浮动窗口改为**可按标题栏拖动**，避免挡住界面。

---

## 已知限制

- **仅支持 Windows**：依赖 SMTC、WASAPI loopback 与 Windows 键盘监听。
- **非官方歌词接口**：平台接口调整时个别来源可能临时失效，可切换其他来源、使用本地缓存或手动导入歌词。
- **播放器 SMTC 支持差异**：切歌 / seek / 播放控制是否生效取决于播放器本身（Spotify 实测支持良好）；部分播放器（如 Spotify）约 4–5 秒才刷新一次 SMTC 进度，由本地高精度时钟外推并缓慢校准。
- **酷狗音乐**：SMTC 位置/总时长恒 0，需 `pip install uiautomation pywin32` 并保持酷狗主窗口可用（不要最小化到托盘导致进度条控件不在 UI 树里）；不装探针时靠无时间线兜底时钟只能保证连续播放/暂停恢复不跳，**播到一半启动或拖到非 0 位置无法得知真实位置**（酷狗 SMTC 也不响应 seek）。
**歌单直选需以 `--remote_debug_port=9225 --remote-debugging-address=127.0.0.1` 启动酷狗（退出含托盘后重启）并打开「推荐」页**，普通启动没有调试口。
- **极低频分辨率**：20–30Hz 最低两段受 FFT 窗长与频率分辨率限制，间隔较粗。
- **版权归属**：歌词与封面版权归各音乐平台及权利人所有，本项目仅做本地缓存与展示，不随仓库分发任何歌词或封面内容。

### 默认模式性能优化（不降观感）

默认模式也做了不少「纯省开销、不改界面效果」的取舍，目标是高刷屏 / 核显也能稳住帧率：

- **背景：同色同滤镜，小纹理放大**：旧版是 3 层 140vmax 封面大图实时做 `filter: blur(bgBlur×0.73px) saturate(1.85) brightness(0.72)`；现在换封面或改「背景模糊」时在 canvas 里只烘焙颜色 `saturate(1.85) brightness(0.72)` 成 160×160 小图（约 35KB PNG），3 层仍按旧版几何 / 偏移 / 17・21・26s 漂移 / 0.6・0.54・0.5 透明度显示；高斯模糊由元素级 `filter: blur(var(--cover-layer-blur))` 在 **400px 小纹理**上完成（视觉模糊量与旧版一致），连 `border-radius` 的不规则边缘也像旧版一样被一起虚化，不会露出锐利的色块边界；取色仍是旧的 16×16 加权平均 + `h2=h1+44°` / `h3=h1+340°` + 强调色 ≤1.7 倍提亮；极光去掉 96px 模糊与全屏 `screen` 混合，圆形渐变里不可见的旋转关键帧也删掉。
- **合成层纹理瘦身**：背景 3 层色场与 2 层极光只栅格化 **400×400 小纹理**，再用 CSS `transform: scale()` 放大到 140vmax / 96vmax 的视觉尺寸（极光中心点与旧版对齐）；实测同场景渲染进程工作集从约 170MB 降到约 30MB，减少显存/共享内存压力与随之而来的系统分页 IO。
- **去掉全屏混合与毛玻璃**：AMLL 歌词层 `plus-lighter` 覆盖为普通混合；顶部按钮 / 播放控制 / 提示条去掉 `backdrop-filter`；背景律动默认关闭时整层 `.beat-flash`（含 SVG 噪点纹理）直接 `display:none`。
- **精简 3D 合成层**：封面厚度层 8 → 4、黑胶边缘 4 → 2，视觉厚度不变，合成子层减半；光晕 / 反光 / 封面 / 黑胶的逐帧样式写入做了值变更守卫，静止或未开律动时几乎零写入。
- **WebSocket 事件推送（取代轮询）**：WebUI 用单条 `/api/ws` 同时接收状态与频谱；`state.wake()` 与音频帧发布时主动 `notify` 推送线程，没有客户端时零开销、空闲时不重建整首 AMLL 歌词行（旧 SSE 接口仍兼容保留，WS 连不上时自动回退）。客户端可关闭本连接的频谱推送（低性能模式零收包）。
- **高频更新节流**：进度条宽度约 12.5Hz 更新（由 CSS `width` 过渡补帧，减少每帧布局）；时间文本只在整秒变化时更新；频谱帧合并到约 45fps 推送，低音起音瞬间仍按 10ms 原速直推保住打击感；播放进度 `sync` 每 0.3s 一次，暂停时停发。
- 参考来源见文末「[性能优化参考](#性能优化参考)」。

## 参与贡献

- **Issues**：欢迎反馈 Bug、提出想要的新功能、界面 / 动效优化想法、歌词源适配建议等，去 [Issues](https://github.com/Trusler258/smtc2amll/issues) 提即可。
- **Pull Request**：欢迎直接 PR。改完 `webui/src/` 后记得执行 `cd webui && npm run build` 并把更新后的 `webui/dist/` 一起提交（方便不装 Node 的用户直接用）。

## 致谢与许可

- 开发辅助：本项目部分代码编写、重构与调试由 **DeepSeek** 辅助完成（DeepSeek 辅助 Code），最终由作者审核与实机验证。

- 歌词渲染引擎：[AMLL / Apple Music Like Lyrics](https://github.com/amll-dev/applemusic-like-lyrics)（`@applemusic-like-lyrics/core` 0.7.2）
- 逐字歌词库：[AMLL TTML Database](https://github.com/amll-dev/amll-ttml-db)
- 歌词数据来源：QQ 音乐、网易云音乐、酷狗音乐、酷我音乐、咪咕音乐、[LRCLIB](https://lrclib.net/)
- 音频采集：[SoundCard](https://github.com/bastibe/SoundCard)

因使用 `@applemusic-like-lyrics/core`（AGPL-3.0），本项目以 **AGPL-3.0-only** 协议开源，详见 [LICENSE](LICENSE)。

## 性能优化参考

本项目在默认模式、低性能 / 兼容模式与性能自动保护上的取舍，参考了以下开源项目与公开资料（仅借鉴思路，代码为本项目独立实现）：

- **[Apple Music Like Lyrics (AMLL)](https://github.com/amll-dev/applemusic-like-lyrics)**：官方性能说明指出弹簧物理动画开销较高，低性能设备可通过 `setEnableSpring(false)` 回退到 CSS `transition`，并单独关闭非当前行模糊；其动态背景组件默认以 30fps / 半分辨率渲染。本项目低性能模式的「弹簧→CSS 过渡 + 关模糊 + 保留逐字与缩放」即来自这套思路。
- **[YesPlayMusic（a-M1NG fork）· AMLL 歌词整合与性能记录](https://github.com/a-M1NG/YesPlayMusic/blob/HEAD/docs/amll-integration.md)**：记录了把 AMLL 接入 Electron 播放器时的逐帧开销分析与实测数据，包括对高频进度写入做隔帧节流、把逐帧标量移出响应式系统、避免每帧触发全子树样式重算等；启发了本项目的高频更新节流、样式写入守卫，以及频谱推送合并限流与 WebSocket 单通道复用（仅低音起音瞬时放行）。
- **[ArchoeraMvsync · 歌词失焦档位与帧预算](https://github.com/ArchoeraC/ArchoeraMvsync/blob/main/docs/lyrics-amll-alignment.md)**：其分析指出逐行高斯模糊的离屏层数随可见行数增长，弱机应改用「整层单次高斯 / 零离屏层轻量档」并加帧预算守卫自动降级。本项目据此区分「低性能模式（保留 2D 卡片、黑胶与温和过渡）」与「兼容模式（隐藏黑胶、关闭过渡与歌词模糊）」两档，并实现了只在持续低帧 / 卡死时介入的自动保护。
- **[folia-major PR #900 · 歌词发光不再逐帧重新光栅化](https://github.com/chthollyphile/folia-major/pull/900)**：指出 `text-shadow`、模糊半径等绘制属性逐帧变化会让字形每帧重绘 / 重光栅化，改为固定绘制属性、只用合成层 `transform` / `opacity` 动画、仅对活跃层开启 `will-change` 后可显著降低光栅化耗时。本项目因此移除背景大图模糊层与逐帧变化的 `filter`，律动关闭时整层 `display:none`。
- **[yuzhang-ai/web-animation-skill · Web animation performance](https://github.com/yuzhang-ai/web-animation-skill/blob/master/rules/performance.md)**：总结「只动画 `transform` / `opacity`、避免动画 `width` 等触发布局的属性、优先 CSS 关键帧而非 JS 逐帧、`will-change` 按需使用」等原则；本项目背景光团漂移全部交给 CSS 关键帧，3D 厚度子层精简、`will-change` 按需启用，进度条宽度改为低频更新 + CSS 过渡补帧。
- **[flutter_amll](https://github.com/Little-White3110/flutter_amll)**：AMLL 风格歌词渲染的 Flutter 实现，记录了失焦档位、稳态烘焙、eco 限帧与封面取色（`artworkAccentColor`）等优化与配色实践；其「颜色/模糊结果预计算再复用」的思路与本项目把封面颜色烘焙成小图 + 小纹理层模糊的方案一致。
- **[qplayer #135 · 歌词页 120fps 性能优化](https://github.com/TIMER-err/qplayer/issues/135)**：其排查发现全屏 `saveLayer` 离屏层分配与过高分辨率封面解码是掉帧主因，佐证了本项目「去掉全屏大图模糊层、改用纯渐变取色背景」的方向。
