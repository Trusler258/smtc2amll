// 轻量双语字典：源码以中文为基准文案，英文为覆盖翻译。
// 静态 HTML 文案由 applyStaticI18n 遍历文本节点 / 常用属性自动替换；
// JS 动态拼接的提示通过 t(text, vars) 获取当前语言文本。占位符写作 {name}。
const EN = {
  // ===== 主界面 / 提示 =====
  "待机": "Standby",
  "偏移 +0ms": "Offset +0ms",
  "WebUI 设置": "WebUI Settings",
  "选择歌词": "Choose Lyrics",
  "等待播放": "Nothing Playing",
  "在 Spotify 等播放器中播放音乐": "Play music in Spotify or another player",
  "正在连接播放状态…": "Connecting to playback status…",
  "继续长按退出沉浸模式": "Keep holding to exit immersive mode",
  "选择歌词版本": "Choose Lyric Version",
  "导入歌词文件": "Import Lyrics File",
  "恢复自动匹配": "Restore Auto Match",

  // ===== 设置：导航 / 页脚 =====
  "实时生效，自动保存在本机浏览器 · 支持导出 / 导入 JSON": "Changes apply instantly and are saved in this browser · JSON export / import supported",
  "歌词与排版": "Lyrics & Layout",
  "歌词动效": "Lyric Motion",
  "背景与光效": "Background & Effects",
  "唱片与频谱": "Vinyl & Spectrum",
  "来源与终端": "Sources & Terminal",
  "界面与沉浸": "Interface & Immersion",
  "性能与兼容": "Performance & Compatibility",
  "配置备份": "Backup",
  "关于": "About",
  "恢复初始设置…": "Reset to Defaults…",
  "设置实时生效并自动记忆": "Changes apply instantly and are saved automatically",

  // ===== 歌词与排版 =====
  "歌词排版": "Lyrics Layout",
  "歌词垂直位置": "Vertical Position",
  "当前行在屏幕中的高度": "Height of the active line on screen",
  "字号大小": "Font Size",
  "歌词整体缩放": "Overall lyric scale",
  "歌词字体": "Lyric Font",
  "选择本机已安装的字体（中文 / 英文）；缺字时自动回退系统字体": "Pick an installed local font (Chinese / English); missing glyphs fall back to system fonts",
  "系统默认": "System default",
  "中文字体": "Chinese Fonts",
  "英文字体": "English Fonts",
  "本机已扫描": "Scanned Local Fonts",
  "微软雅黑": "Microsoft YaHei",
  "微软雅黑 UI": "Microsoft YaHei UI",
  "等线": "DengXian",
  "宋体": "SimSun",
  "新宋体": "NSimSun",
  "黑体": "SimHei",
  "楷体": "KaiTi",
  "仿宋": "FangSong",
  "幼圆": "YouYuan",
  "隶书": "LiSu",
  "微软正黑体": "Microsoft JhengHei",
  "苹方 SC": "PingFang SC",
  "思源黑体": "Source Han Sans SC",
  "思源宋体": "Source Han Serif SC",
  "华文行楷": "STXingkai",
  "华文楷体": "STKaiti",
  "华文宋体": "STSong",
  "方正舒体": "FZShuTi",
  "扫描本机字体": "Scan Local Fonts",
  "当前使用系统默认字体": "Using the system default font",
  "行宽比例": "Line Width",
  "歌词排版宽度": "Lyric layout width",
  "逐字渐变宽度": "Word Fade Width",
  "卡拉OK 填充柔化边缘（逐字高亮始终保留）": "Softens the karaoke fill edge (word-level highlight is always kept)",
  "显示翻译": "Show Translation",
  "关闭后不显示歌词译文（原文保留）": "Hide lyric translations (original lyrics stay visible)",
  "显示音译（罗马音）": "Show Romanization",
  "关闭后不显示日语逐字罗马音与小字幕音译": "Hide per-character Japanese romaji and romanized sub-labels",
  "翻译补全": "Translation Fill",
  "只补译文不换歌词：扫描本曲各平台缓存并补到当前歌词": "Adds translations without replacing lyrics: scans this track's cached sources and fills the current lyrics",
  "隐藏已唱行": "Hide Passed Lines",
  "只保留当前与后续歌词": "Keep only the current and upcoming lines",

  // ===== 歌词动效 =====
  "弹簧动画": "Spring Animation",
  "切歌与滚动缓动（关闭为单一过渡）": "Track switching and scroll easing (off = single transition)",
  "模糊过渡": "Blur Transition",
  "非当前行景深虚化": "Depth blur for inactive lines",
  "缩放强调": "Scale Emphasis",
  "当前行放大聚焦": "Enlarge and focus the active line",
  "时间提前": "Time Lead",
  "WebUI 动画提前": "WebUI Animation Lead",
  "网页歌词滚动/高亮比控制台提前的毫秒数；0 为完全同步，控制台始终不变": "Milliseconds the web lyrics lead the terminal; 0 = fully synced, terminal is unaffected",

  // ===== 背景与光效 =====
  "背景特效": "Background Effects",
  "背景流动": "Background Flow",
  "封面模糊背景层的缓慢漂移；关闭后静止": "Slow drift of the blurred cover backdrop; static when off",
  "极光光团": "Aurora Blobs",
  "主色 / 次色的流动柔光团": "Drifting soft glow blobs in primary / secondary colors",
  "背景流动速度": "Background Flow Speed",
  "缩放背景流动与光团的漂移速度": "Scales drift speed of the backdrop and aurora blobs",
  "切歌色调渐变": "Palette Transition",
  "切歌/封面取色变化时主题色平滑过渡；关闭立即换色": "Smooth theme color transition on track change / cover recolor; off = instant switch",
  "背景模糊": "Background Blur",
  "封面环境光虚化程度（0 档为最轻，默认 90px）": "Blur strength of the cover ambient light (lightest at 20px, default 90px)",
  "音乐律动": "Musical Pulse",
  "背景律动": "Beat Pulse",
  "按歌曲 BPM 微微闪动（等待音频分析）": "Subtle pulse driven by the song's BPM (waiting for audio analysis)",
  "闪动最大亮度": "Pulse Max Brightness",
  "底鼓/贝斯触发整屏柔光的峰值强度": "Peak brightness of the kick / bass-driven full-screen glow",

  // ===== 唱片与频谱 =====
  "唱片卡片": "Vinyl Card",
  "3D 唱片盒": "3D Vinyl Case",
  "开启为 3D 透视与厚度层；关闭后改为 2D 平面卡片，摇摆变成 2D 平移 / 旋转": "On: 3D perspective with thickness layers; off: flat 2D card with 2D translate / rotation sway",
  "唱片摇摆": "Card Sway",
  "左右摆动与鼠标跟随倾斜（2D 模式同样生效）": "Side-to-side sway and pointer tilt (also works in 2D)",
  "摇摆幅度": "Sway Amplitude",
  "唱片摆动与倾斜的强度": "Strength of card sway and tilt",
  "唱片滑出动画": "Vinyl Slide Animation",
  "播放时黑胶从封面后滑出、暂停时缩回的过渡（关闭则直接切换位置）": "Transition of the vinyl sliding out behind the cover on play and back on pause (off = instant)",
  "黑胶旋转": "Vinyl Spin",
  "播放时黑胶唱片匀速转动（唱片动画，独立于 3D 开关）": "Constant vinyl rotation while playing (record animation, independent of the 3D switch)",
  "封面反光": "Cover Glare",
  "随摆动扫过封面的高光": "Highlight sweeping across the cover with card sway",
  "卡片光晕": "Card Aura",
  "随低音膨胀的卡片背光": "Card backlight expanding with bass",
  "切歌换碟动画": "Track Swap Animation",
  "切歌时旧碟飞出、新碟飞入的换碟效果": "Old vinyl flying out and new vinyl flying in on track change",
  "频谱": "Spectrum",
  "频谱图": "Spectrum Line",
  "进度条上方 40 段对数频谱线（20Hz–20kHz，1kHz 居中）": "40-band logarithmic spectrum line above the progress bar (20Hz–20kHz, 1kHz centered)",

  // ===== 来源与终端 =====
  "歌词来源基础提前量": "Base Lead per Lyric Source",
  "保存到 config.json": "Saved to config.json",
  "每种歌词来源单独设置基础提前量（毫秒）。实际偏移 = 该来源基础量 + 当前歌词版本微调；界面显示的“偏移”只显示微调。修改后立即生效，并同步更新正在播放曲目的计时。": "Set a base lead time (ms) for each lyric source. Effective offset = source base + per-version fine tune; the displayed \"Offset\" shows only the fine tune. Changes apply instantly and update the current track's timing.",
  "QQ 音乐": "QQ Music",
  "QRC 逐字 / QQ LRC · 默认 100ms": "QRC word-level / QQ LRC · default 100ms",
  "网易云音乐": "NetEase Cloud Music",
  "YRC 逐字 / 网易云 LRC · 默认 100ms": "YRC word-level / NetEase LRC · default 100ms",
  "酷狗音乐": "Kugou Music",
  "KRC 逐字 / 酷狗 LRC · 默认 180ms": "KRC word-level / Kugou LRC · default 180ms",
  "酷我音乐": "Kuwo Music",
  "行级 LRC · 默认 100ms": "Line-level LRC · default 100ms",
  "咪咕音乐": "Migu Music",
  "行级 LRC 兜底 · 默认 100ms": "Line-level LRC fallback · default 100ms",
  "TTML 逐字 · 默认 50ms": "TTML word-level · default 50ms",
  "手动导入": "Manual Import",
  "导入的歌词文件 · 默认 100ms": "Imported lyric file · default 100ms",
  "其他 / 默认兜底": "Other / Fallback",
  "未知来源或旧配置回退 · 默认 100ms": "Unknown source or legacy fallback · default 100ms",
  "控制台输出": "Console Output",
  "控制台显示内容": "Console Display",
  "运行 main.py 的终端显示歌词界面，或滚动日志（最近事件）": "Terminal running main.py shows the lyric view or a scrolling recent-event log",
  "歌词": "Lyrics",
  "日志": "Log",
  "打开设置后读取 config.json…": "Reading config.json when settings open…",

  // ===== 界面与沉浸 / 语言 / 快捷键 =====
  "语言": "Language",
  "界面语言": "Interface Language",
  "切换界面显示语言；即时生效并保存到本机设置": "Switch the interface language; applies instantly and is saved locally",
  "简体中文": "Simplified Chinese",
  "界面行为": "Interface Behavior",
  "空闲自动隐藏": "Auto-hide on Idle",
  "鼠标 5 秒不动自动收起右上角控件，移动鼠标恢复": "Hides top-right controls after 5s without mouse movement; move to restore",
  "消息提示弹窗": "Message Toasts",
  "操作反馈以右上角消息框显示；关闭后不弹任何提示": "Feedback appears in the top-right toast; off = no pop-up messages",
  "沉浸模式": "Immersive Mode",
  "隐藏未勾选的内容，只保留你选择的界面元素；Esc 也可退出": "Hides unchecked elements and keeps only what you choose; Esc also exits",
  "沉浸模式显示内容": "Visible in Immersive Mode",
  "进入沉浸模式后，勾选的元素保持显示，未勾选的自动淡出隐藏（可随时在设置里调整）。": "In immersive mode, checked elements stay visible and unchecked ones fade out (adjustable anytime).",
  "顶栏控件": "Top Bar Controls",
  "设置 / 选择歌词 / 状态": "Settings / Lyrics picker / Status",
  "歌曲信息": "Track Info",
  "歌名 / 歌手 / 专辑": "Title / Artist / Album",
  "进度条与时间": "Progress & Time",
  "含频谱线": "Includes spectrum line",
  "播放控制按钮": "Playback Controls",
  "上一首 / 播放 / 下一首": "Previous / Play / Next",
  "封面 / 黑胶": "Cover / Vinyl",
  "AMLL 歌词视图": "AMLL Lyric View",
  "快捷键": "Shortcuts",
  "启用快捷键": "Enable Shortcuts",
  "关闭后键盘快捷键全部停用（Esc 退出沉浸模式仍有效）": "Turns off all keyboard shortcuts (Esc still exits immersive mode)",
  "播放 / 暂停": "Play / Pause",
  "上一首": "Previous Track",
  "下一首": "Next Track",
  "默认 ←": "Default ←",
  "默认 →": "Default →",
  "开启 / 退出沉浸模式": "Toggle Immersive Mode",
  "默认 F": "Default F",
  "默认 空格": "Default Space",
  "点击输入框后按新按键，默认 空格": "Click the box and press a new key; default Space",
  "点击输入框后按一个字母、数字或方向键 / 空格；Esc 取消": "Click a box and press a letter, digit, arrow key or Space; Esc cancels",

  // ===== 性能 / 备份 / 确认框 =====
  "低性能模式 / 兼容模式": "Low Performance / Compatibility Mode",
  "强制关闭全部特效与动画，降低渲染开销": "Forces all effects and animations off to reduce rendering cost",
  "开启后会做什么": "What it disables",
  "关闭全部特效：背景流动 / 极光 / 闪动 / 光晕 / 反光 / 频谱 / 换碟动画全部停用": "All effects off: background flow / aurora / beat pulse / card aura / glare / spectrum / track swap animation",
  "唱片改为 2D 图片式：不再左右摇摆、不倾斜、不转黑胶，只显示静态方形封面": "Vinyl becomes a 2D image: no sway, no tilt, no spinning vinyl — just a static square cover",
  "关闭界面过渡与背景模糊，背景改为静态深色渐变": "UI transitions and background blur disabled; static dark gradient background",
  "AMLL 歌词关闭弹簧、模糊、缩放，降低刷新频率；": "AMLL lyrics disable spring, blur and scale; lower refresh rate;",
  "逐字高亮保留": "word-level highlight is kept",
  "你原来的开关与滑块数值会保留，关闭低性能模式后原样恢复": "Your existing switches and sliders are kept and restored when low performance mode is turned off",
  "配置导出 / 导入": "Export / Import Settings",
  "JSON 配置文件": "JSON Configuration File",
  "导出包含当前全部 WebUI 设置（歌词排版、动效、特效开关、滑块、快捷键、低性能模式）。导入时会校验类型并覆盖当前设置；旧版本配置可缺省字段。": "Export includes all WebUI settings (layout, motion, effect switches, sliders, shortcuts, low performance mode). Import validates types and replaces current settings; older configs may omit fields.",
  "导出 JSON 配置": "Export JSON",
  "导入 JSON 配置": "Import JSON",
  "导出的文件名为 smtc2amll-webui-settings.json": "Exported file: smtc2amll-webui-settings.json",
  "恢复初始设置？": "Reset to default settings?",
  "这会把所有 WebUI 设置恢复为默认值，包括歌词排版、动效、全部特效开关、快捷键、低性能模式与导入的配置。此操作无法撤销。": "This restores all WebUI settings to defaults, including layout, motion, all effect switches, shortcuts, low performance mode and imported config. This cannot be undone.",
  "取消": "Cancel",
  "确认恢复": "Reset",

  // ===== 关于 =====
  "关于 smtc2amll": "About smtc2amll",
  "SMTC to AMLL —— 替代播放器内置歌词的独立 Web 歌词查看器。": "SMTC to AMLL — a standalone web lyric viewer that replaces your player's built-in lyrics.",
  "读取 Windows SMTC 当前播放状态，多源匹配逐字歌词，通过 AMLL 在浏览器中渲染可自定义的歌词视图。": "Reads the current Windows SMTC playback state, matches word-level lyrics from multiple sources, and renders a customizable lyric view in the browser with AMLL.",
  "版本信息": "Version Info",
  "应用名称": "Application",
  "配置格式版本": "Config Format Version",
  "歌词渲染": "Lyric Renderer",
  "前端构建": "Frontend Build",
  "后端": "Backend",
  "开源许可": "License",
  "歌词来源": "Lyric Sources",
  "QQ 音乐、网易云音乐、酷狗音乐、酷我音乐、咪咕音乐、LRCLIB、AMLL TTML Database。": "QQ Music, NetEase Cloud Music, Kugou Music, Kuwo Music, Migu Music, LRCLIB, AMLL TTML Database.",
  "歌词与封面版权归各音乐平台及权利人所有；本项目仅做本地缓存与展示，不随仓库分发任何歌词或封面内容。": "Lyrics and cover art belong to their respective platforms and rights holders. This project only caches and displays them locally and does not distribute any lyrics or cover content in its repository.",

  // ===== 属性提示 =====
  "相对来源基础提前量的微调（+0ms 为默认基准，实际计时仍含来源基础量：普通 100 / 酷狗 180 / AMLL 50ms）": "Fine-tune relative to the source base lead (+0ms is the default baseline; timing still includes the base: normal 100 / Kugou 180 / AMLL 50ms)",
  "WebUI 设置（歌词、特效、性能与配置备份）": "WebUI settings (lyrics, effects, performance and backup)",
  "3D 专辑唱片": "3D album vinyl",
  "点击播放 / 暂停": "Click to play / pause",
  "点击或拖动调整进度": "Click or drag to seek",
  "上一首（←）": "Previous track (←)",
  "播放或暂停": "Play or pause",
  "播放 / 暂停（空格）": "Play / pause (Space)",
  "下一首（→）": "Next track (→)",
  "关闭": "Close",
  "设置分类": "Settings categories",
  "QQ 音乐基础提前量": "QQ Music base lead",
  "网易云音乐基础提前量": "NetEase Cloud Music base lead",
  "酷狗音乐基础提前量": "Kugou Music base lead",
  "酷我音乐基础提前量": "Kuwo Music base lead",
  "咪咕音乐基础提前量": "Migu Music base lead",
  "LRCLIB 基础提前量": "LRCLIB base lead",
  "AMLL TTML Database 基础提前量": "AMLL TTML Database base lead",
  "手动导入基础提前量": "Manual import base lead",
  "默认兜底基础提前量": "Fallback base lead",
  "播放暂停快捷键": "Play/Pause shortcut",
  "上一首快捷键": "Previous track shortcut",
  "下一首快捷键": "Next track shortcut",
  "沉浸模式快捷键": "Immersive mode shortcut",

  // ===== JS 动态提示 =====
  "空格": "Space",
  "未设置": "Not set",
  "当前歌词字体：{name}（需本机已安装，缺字会回退系统字体）": "Current lyric font: {name} (must be installed; missing glyphs fall back to system font)",
  "当前浏览器不支持读取本机字体列表，可从下拉列表选择常见中英文字体": "This browser cannot read local fonts; pick a common Chinese / English font from the list",
  "正在读取本机字体（如弹出权限请选择允许）…": "Reading local fonts (allow the permission prompt if shown)…",
  "已发现 {n} 个本机字体（下拉仅列出前 500 个）": "Found {n} local fonts (first 500 listed in the dropdown)",
  "已发现 {n} 个本机字体": "Found {n} local fonts",
  "读取本机字体被拒绝（可在地址栏权限里允许 local-fonts 后重试）": "Reading local fonts was denied (allow local-fonts in the address bar and try again)",
  "读取本机字体失败：{msg}": "Failed to read local fonts: {msg}",
  "未知错误": "Unknown error",
  "长按屏幕 5 秒退出": "Hold the screen for 5 s to exit",
  "按 {key} 退出": "Press {key} to exit",
  "沉浸模式已开启 · {hint}": "Immersive mode on · {hint}",
  "已退出沉浸模式": "Exited immersive mode",
  "翻译补全 +{n} 条": "Translations filled: +{n}",
  "没有可补全的译文": "No translations to fill",
  "翻译补全失败": "Translation fill failed",
  "翻译补全失败，请检查连接": "Translation fill failed; check connection",
  "读取失败": "Read failed",
  "已读取 config.json · 修改后自动保存并实时生效": "config.json loaded · changes save automatically and apply instantly",
  "读取 config.json 失败：{msg}": "Failed to read config.json: {msg}",
  "连接失败": "Connection failed",
  "保存失败": "Save failed",
  "保存 config.json 失败：{msg}": "Failed to save config.json: {msg}",
  "保存失败：{msg}": "Save failed: {msg}",
  "正在播放": "Playing",
  "已暂停": "Paused",
  "播放中 · {rate}x": "Playing · {rate}x",
  "偏移 {val}ms": "Offset {val}ms",
  "等待媒体播放…": "Waiting for media playback…",
  "暂无歌词": "No lyrics",
  "歌词加载中…": "Loading lyrics…",
  "歌词加载中": "Loading lyrics",
  "无歌词": "No lyrics",
  "当前播放器不支持该操作": "Current player does not support this action",
  "操作失败，请检查连接": "Action failed; check connection",
  "已跳转 {time}": "Seeked to {time}",
  "当前播放器不支持跳转": "Current player does not support seeking",
  "跳转失败，请检查连接": "Seek failed; check connection",
  "QQ音乐": "QQ Music",
  "网易云": "NetEase",
  "酷狗": "Kugou",
  "酷我": "Kuwo",
  "咪咕": "Migu",
  "没有搜到其他歌词版本": "No other lyric versions found",
  "(无标题)": "(Untitled)",
  "时长接近": "Similar duration",
  "当前没有播放歌曲": "No track is playing",
  "正在搜索各平台歌词版本…": "Searching lyric versions across platforms…",
  "搜索失败": "Search failed",
  "搜索失败，请检查连接": "Search failed; check connection",
  "正在加载：{name}": "Loading: {name}",
  "已切换歌词：{name}": "Lyric version switched: {name}",
  "切换失败": "Switch failed",
  "切换失败，请检查连接": "Switch failed; check connection",
  "正在恢复自动匹配…": "Restoring auto matching…",
  "已恢复自动匹配": "Auto matching restored",
  "操作失败": "Action failed",
  "正在导入：{name}": "Importing: {name}",
  "已导入歌词": "Lyrics imported",
  "已导入歌词 · {n} 行": "Lyrics imported · {n} lines",
  "导入失败": "Import failed",
  "导入失败，请检查文件或连接": "Import failed; check file or connection",
  "已恢复初始设置": "Settings reset to defaults",
  "已导出 {n} 项设置 · smtc2amll-webui-settings.json": "Exported {n} settings · smtc2amll-webui-settings.json",
  "已导出 JSON 配置": "JSON config exported",
  "导出失败：浏览器不支持下载": "Export failed: browser cannot download",
  "不是有效的 JSON 文件": "Not a valid JSON file",
  "文件里没有可识别的设置项": "No recognizable settings found in the file",
  "不是 smtc2amll WebUI 的配置文件": "Not an smtc2amll WebUI settings file",
  "已导入 {n} 项设置（{file}）": "Imported {n} settings ({file})",
  "已导入 JSON 配置 · {n} 项": "JSON config imported · {n} items",
  "导入失败：{msg}": "Import failed: {msg}",
  "已保存 {label} 基础偏移 {val}ms 到 config.json": "Saved {label} base lead {val}ms to config.json",
  "已保存：控制台显示{mode}（config.json）": "Saved: console display {mode} (config.json)",
  "控制台显示：{mode}": "Console display: {mode}",
  "已切换歌词：{name}{artist}": "Lyric version switched: {name}{artist}",
  "已导入歌词{count}": "Lyrics imported{count}",
  "已导入歌词{count} 行": "Lyrics imported · {count} lines",
  "播放/暂停": "Play / Pause",
  "{name}快捷键已设为 {key}": "{name} shortcut set to {key}",
  "按歌曲 BPM 微微闪动（当前约 {bpm} BPM）": "Subtle pulse driven by the song's BPM (currently ~{bpm} BPM)",
  "连接中断，正在重试…": "Connection lost, retrying…",

  // ===== 性能保护 / 屏幕常亮 / WebUI 开关 / 关于补充 =====
  "启用 WebUI 页面": "Enable WebUI Page",
  "写入 config.json 的 webui_enabled；关闭后不托管网页，只开放 /api 接口，控制台强制只显示歌词": "Saved to webui_enabled in config.json. When off, no web pages are served: only /api endpoints remain and the terminal always shows lyrics",
  "运行 main.py 的终端显示歌词界面，或滚动日志（最近事件）；WebUI 关闭时强制为歌词": "Terminal running main.py shows the lyrics view or scrolling event logs; forced to lyrics when WebUI is off",
  "操作反馈以右上角消息框显示；关闭后不弹普通提示（性能强制保护等关键提醒仍会显示）": "Show feedback as top-right toasts; when off, normal toasts are hidden (critical alerts like forced performance protection still show)",
  "保持屏幕常亮": "Keep Screen Awake",
  "打开页面时阻止屏幕自动熄灭，适合手机 / 平板当歌词屏（推荐移动设备开启；不支持 Wake Lock 的浏览器会自动改用视频兼容模式，iPad 首次需轻触页面激活）": "Prevent the screen from turning off while this page is open — great for phone/tablet lyric screens (recommended on mobile; browsers without Wake Lock automatically fall back to a video workaround — tap the page once on iPad to activate)",
  "屏幕常亮未开启": "Screen keep-awake is off",
  "性能模式": "Performance Modes",
  "低性能模式": "Low Performance Mode",
  "在开销大幅降低的同时保留好看的效果：关背景流动 / 频谱 / 闪动 / 3D，歌词减轻动画": "Cuts heavy costs while keeping a nice look: disables background flow / spectrum / flash / 3D and lightens lyric animations",
  "兼容模式（极低开销）": "Compatibility Mode (Minimal Overhead)",
  "比低性能模式更激进：隐藏黑胶、完全静止卡片、关闭全部过渡动画、进一步降低刷新率": "More aggressive than Low Performance: hides vinyl, completely static card, no transitions, lower refresh rate",
  "两种模式分别会做什么": "What each mode does",
  "低性能模式：背景改为静态主题色全屏渐变（关闭流动光团 / 极光 / 律动 / 频谱）；断开频谱 SSE；2D 平面卡片（无厚度层与反光），保留温和 2D 摇摆与黑胶慢转，无换碟动画": "Low Performance: static themed gradient background (flow blobs, aurora, beat flash and spectrum off); spectrum SSE disconnected; 2D flat card (no thickness layers or glare) with gentle 2D sway and slow vinyl spin, no track-swap animation",
  "低性能歌词：AMLL 弹簧改由 CSS 合成过渡滚动（平滑且省 CPU）、关闭逐行模糊滤镜，保留逐字高亮与轻微缩放强调；页面刷新约 30fps": "Low Performance lyrics: AMLL spring replaced by compositor CSS scroll transitions, per-line blur disabled, word highlight and subtle scale emphasis kept; ~30fps UI refresh",
  "兼容模式：静态方形封面（隐藏黑胶与摇摆）、禁用一切 CSS 动画与过渡、歌词关闭弹簧 / 模糊 / 缩放、刷新降至约 15fps（暂停 5fps）": "Compatibility: static square cover (no vinyl or sway), all CSS animations and transitions disabled, spring / blur / scale off, refresh ~15fps while playing (5fps paused)",
  "原有开关与滑块数值都会保留，关闭对应模式后自动恢复": "Your original toggles and slider values are preserved and restored when the mode is turned off",
  "低帧 / 卡死自动保护": "Low FPS / Freeze Auto Protection",
  "只在长时间持续低性能时介入，切歌 / 弹窗 / 切后台造成的短暂卡顿不会误触发": "Only acts on sustained poor performance; brief hitches from track changes, dialogs or backgrounding never trigger it",
  "当前帧率：-- FPS": "Current FPS: -- FPS",
  "连续 10 秒低于 15 FPS：右上角提示是否开启低性能模式；连续 5 秒低于 5 FPS 或卡死满 5 秒：自动强制切换到兼容模式。页面在后台或窗口失焦时不监测。": "Sustained <15 FPS for 10s: prompts to enable Low Performance Mode. Sustained <5 FPS for 5s or a 5s freeze: automatically forces Compatibility Mode. Monitoring pauses when the page is hidden or window unfocused.",
  "作者": "Author",
  "仓库地址": "Repository",
  "AI 辅助开发": "AI-Assisted Development",
  "使用 DeepSeek 辅助 Code（代码编写与调试）": "Built with DeepSeek-assisted coding (code writing & debugging)",
  "参与共建": "Contributing",
  "欢迎大家到 GitHub 仓库提 Issues：想要的功能、界面优化、使用问题或建议都欢迎反馈；也欢迎 PR 一起完善这个项目。": "Issues are welcome on GitHub — feature requests, UI polish ideas, bugs and suggestions. Pull requests are also warmly welcome!",
  "关闭 WebUI 页面？": "Turn off the WebUI page?",
  "关闭后将不再提供网页与静态资源，只保留 /api 接口，且终端强制只显示歌词（忽略日志模式）。当前已打开的页面在本轮会话内仍可通过接口操作；刷新或重新访问网页会返回 404。": "Web pages and static assets will no longer be served — only /api endpoints remain, and the terminal is forced to lyrics (ignoring log mode). An already open page keeps working via APIs this session; reloading or reopening the URL returns 404.",
  "以后想恢复网页：把 config.json 里的 webui_enabled 改为 true 重启，或向 /api/config 发送 {\"webui_enabled\": true}（在线立即恢复，无需重启）。": "To restore the WebUI later: set webui_enabled to true in config.json and restart, or POST {\"webui_enabled\": true} to /api/config (restores immediately without restart).",
  "确认关闭": "Turn Off",
  "已关闭 WebUI 页面（config.json: webui_enabled=false）": "WebUI page disabled (webui_enabled=false in config.json)",
  "WebUI 已关闭：刷新或重开网页将只开放 API，终端只显示歌词（可在此页立即改回）": "WebUI is off: reloading or reopening the page will serve API only, and the terminal shows lyrics only (you can switch it back on this page right now)",
  "已开启 WebUI 页面（config.json: webui_enabled=true）": "WebUI page enabled (webui_enabled=true in config.json)",
  "WebUI 页面已开启": "WebUI page enabled",
  "屏幕常亮未开启（开启后本页面在前台时屏幕不会自动熄灭）": "Keep-awake is off (turn it on to keep the screen on while this page is visible)",
  "屏幕常亮未开启（当前浏览器不支持屏幕常亮）": "Keep-awake is off (this browser does not support keep-awake)",
  "屏幕常亮已生效（视频兼容模式：用于不支持 Wake Lock 的浏览器，如 iPad / 局域网 HTTP）": "Screen keep-awake active (video fallback mode: for browsers without Wake Lock, e.g. iPad / plain-HTTP LAN)",
  "屏幕常亮待激活：轻触页面任意位置即可生效（视频兼容模式）": "Screen keep-awake is standing by: tap anywhere on the page to activate (video fallback mode)",
  "当前环境不支持屏幕常亮：浏览器既没有 Wake Lock API，也无法播放兼容视频（可改用 HTTPS / localhost 访问，或在系统设置里关闭自动锁屏）": "Screen keep-awake is unavailable: this browser has neither the Wake Lock API nor video fallback support (try HTTPS / localhost, or turn off auto-lock in system settings)",
  "屏幕常亮未生效，正在重试…": "Screen keep-awake is not active yet, retrying…",
  "屏幕常亮暂不可用：{msg}（切回前台会自动重试）": "Screen keep-awake temporarily unavailable: {msg} (will retry when back in foreground)",
  "屏幕常亮已生效：页面在前台时保持屏幕常亮": "Screen keep-awake active: screen stays on while this page is in the foreground",
  "已请求屏幕常亮，等待浏览器授予…": "Requested screen keep-awake, waiting for browser…",
  "权限被拒绝": "Permission denied",
  "页面持续低帧（均值约 {avg} FPS），已自动开启低性能模式": "Sustained low frame rate (avg ~{avg} FPS) — Low Performance Mode enabled automatically",
  "页面持续低帧（均值约 {avg} FPS），已自动切换到兼容模式": "Sustained low frame rate (avg ~{avg} FPS) — Compatibility Mode enabled automatically",
  "启动时界面负载过重，已自动切换到兼容模式": "Heavy startup load — Compatibility Mode enabled automatically",
  "当前帧率：{fps} FPS": "Current FPS: {fps}",
  "自动监测已关闭。手动开关说明：连续 10 秒低于 15 FPS 提示开启低性能；连续 5 秒低于 5 FPS 或卡死 5 秒强制切兼容模式。": "Auto monitoring is off. Manual guide: <15 FPS for 10s prompts Low Performance; <5 FPS for 5s or a 5s freeze forces Compatibility Mode.",
  "兼容模式运行中（自动监测仍会保护但不重复切换）": "Compatibility Mode active (auto monitor stays on guard without re-switching)",
  "自动监测中（当前约 {fps} FPS）：连续 10 秒 <15 FPS 提示开启低性能；连续 5 秒 <5 FPS 或卡死 5 秒强制切兼容模式": "Auto monitoring active (~{fps} FPS now): <15 FPS for 10s suggests Low Performance; <5 FPS for 5s or a 5s freeze forces Compatibility Mode",
  "页面持续卡死超过 {s} 秒，已自动强制切换到兼容模式": "Page froze for over {s}s; automatically switched to Compatibility Mode",
  "页面已连续约 5 秒低于 5 FPS（当前约 {fps} FPS），已自动强制切换到兼容模式": "FPS stayed below 5 for ~5s (~{fps} FPS now); automatically forced Compatibility Mode",
  "页面已持续约 10 秒低于 15 FPS（均值 {avg} FPS），建议开启低性能模式": "FPS has stayed below 15 for ~10s (avg {avg} FPS). Consider enabling Low Performance Mode.",
  "开启低性能": "Enable Low Performance",
  "已开启低性能模式": "Low Performance Mode enabled",
};

const ATTRS = ["title", "aria-label", "placeholder", "alt"];
let currentLang = "zh";

export function setLang(lang) {
  currentLang = lang === "en" ? "en" : "zh";
}

export function getLang() {
  return currentLang;
}

export function t(text, vars) {
  const key = String(text == null ? "" : text);
  let out = currentLang === "en" && Object.prototype.hasOwnProperty.call(EN, key) ? EN[key] : key;
  if (vars) {
    for (const k of Object.keys(vars)) {
      out = out.split("{" + k + "}").join(String(vars[k]));
    }
  }
  return out;
}

// 遍历 root 下的文本节点与可翻译属性，在中文原文和英文译文之间切换。
// 原文缓存在节点自身（__i18nZh / __i18nEn / __i18nAttrs）上，来回切换不丢失。
export function applyStaticI18n(root, lang) {
  if (!root) return;
  const en = lang === "en";
  setLang(lang);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      if (!node.nodeValue) return NodeFilter.FILTER_REJECT;
      const p = node.parentNode;
      if (p && (p.nodeName === "SCRIPT" || p.nodeName === "STYLE")) return NodeFilter.FILTER_REJECT;
      return NodeFilter.FILTER_ACCEPT;
    },
  });
  let node;
  while ((node = walker.nextNode())) {
    const orig = node.__i18nZh !== undefined ? node.__i18nZh : node.nodeValue;
    if (node.__i18nZh === undefined) node.__i18nZh = orig;
    if (!en) {
      if (node.__i18nEn || node.nodeValue !== orig) node.nodeValue = orig;
      node.__i18nEn = false;
      continue;
    }
    if (!/[\u4e00-\u9fff]/.test(orig)) continue;
    const m = orig.match(/^(\s*)([\s\S]*?)(\s*)$/);
    const norm = m[2].replace(/\s+/g, " ").trim();
    if (Object.prototype.hasOwnProperty.call(EN, norm)) {
      node.nodeValue = m[1] + EN[norm] + m[3];
      node.__i18nEn = true;
    }
  }
  for (const el of root.querySelectorAll("[title],[aria-label],[placeholder],[alt]")) {
    if (!el.__i18nAttrs) el.__i18nAttrs = {};
    for (const attr of ATTRS) {
      const cur = el.getAttribute(attr);
      if (cur == null) continue;
      if (!(attr in el.__i18nAttrs)) el.__i18nAttrs[attr] = cur;
      const orig = el.__i18nAttrs[attr];
      if (!/[\u4e00-\u9fff]/.test(orig)) continue;
      if (en) {
        const norm = orig.replace(/\s+/g, " ").trim();
        if (Object.prototype.hasOwnProperty.call(EN, norm)) el.setAttribute(attr, EN[norm]);
      } else {
        el.setAttribute(attr, orig);
      }
    }
  }
}
