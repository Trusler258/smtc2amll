# smtc2amll HTTP / WebSocket API 文档

服务由 `main.py` 启动时一并开启，默认地址 `http://127.0.0.1:17890`（可用环境变量 `SMTC_WEB_PORT` 改端口）。
不需要鉴权；所有 `/api/*` 响应带 `Access-Control-Allow-Origin: *`，支持 `OPTIONS` 预检，方便第三方客户端或自建前端调用。

- 请求体统一为 JSON（`Content-Type: application/json`），除 `/api/import_lyric` 上限 2 MB 外，其余 POST 上限 4096 字节。
- 普通 JSON 响应结构：成功 `{"ok": true, ...}`，失败 `{"ok": false, "error": "原因"}`；HTTP 状态码 200 / 400 / 404。
- `webui_enabled: false` 时只开放 `/api/*`，网页与静态资源返回 404，API 不受影响。
- 服务端不落盘会话，无状态鉴权；同一时间只有「当前播放曲目」一份状态。

## 接口总览

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/api/state` | 拉取当前完整状态（曲目信息、歌词行、播放进度、偏移、封面版本） |
| GET | `/api/cover` | 获取当前封面图片二进制（无封面返回 404 JSON） |
| GET | `/api/config` | 读取可编辑配置（偏移量、控制台模式、WebUI 开关） |
| POST | `/api/config` | 修改上述配置，立即生效并写回 `config.json` |
| GET | `/api/candidates` | 用当前曲目搜索各平台候选歌词版本 |
| POST | `/api/select` | 手动选择歌词版本；`site: "auto"` 恢复自动匹配 |
| POST | `/api/import_lyric` | 导入本地歌词文本（LRC / QRC / YRC / TTML / 导出 JSON） |
| POST | `/api/fill_translations` | 扫描本曲各平台缓存为当前歌词补译文 |
| POST | `/api/control` | 播放器控制：上一首 / 下一首 / 播放暂停 / 跳转 |
| GET | `/api/kugou/queue` | 读取酷狗当前歌单（需酷狗带调试端口启动） |
| POST | `/api/kugou/play` | 让酷狗切换歌单中第 `index` 首 |
| GET | `/api/ws` | WebSocket 实时通道：状态 + 频谱主动推送（推荐） |
| GET | `/api/events` | SSE 兼容通道：状态 `full` / `sync` 推送 |
| GET | `/api/spectrum` | SSE 兼容通道：音频频谱帧推送 |

---

## 实时通道

### WebSocket `GET /api/ws`

标准 RFC 6455 握手，连接后服务端主动推送三类 JSON 文本帧（不需要客户端先发请求）：

| `type` | 触发时机 | 内容 |
|---|---|---|
| `full` | 新连接、歌名/歌词/播放状态/偏移/封面等状态变化 | 完整状态，字段同 `GET /api/state` |
| `sync` | 播放中每约 0.3 秒 | 轻量进度同步：`gen`、`playing`、`rate`、`duration_ms`、`position_ms`、`offset_ms`、`offset_delta_ms`、`lyric_gen`、`lyric_status` |
| `spectrum` | 音频频谱帧更新（播放中约 45fps，鼓点起音瞬时放行；暂停后 0.5 秒内停推） | 见下方频谱字段 |

客户端控制消息（可选，文本帧）：

```json
{ "type": "spectrum", "enabled": false }
```

让服务器暂停/恢复给当前连接推送 `spectrum` 帧（低性能模式即用此指令）。不发该消息默认推送频谱。
连接 45 秒没有收到客户端任何帧时，服务端会发送 WebSocket ping（opcode 0x9）保活探测；客户端断网/写超时会被自动移除，不影响其他连接。

### SSE 兼容通道

- `GET /api/events`：`text/event-stream`，事件数据为 `data: <JSON>\n\n`，内容同样是 `full` / `sync` 两种消息。
- `GET /api/spectrum`：`text/event-stream`，事件数据为 `data: <频谱帧 JSON>\n\n`，仅推频谱帧。

连不上 WebSocket 的环境（部分代理/旧浏览器）可回退到这两条 SSE。

### 频谱帧字段（`type: "spectrum"`）

| 字段 | 类型 | 说明 |
|---|---|---|
| `seq` | int | 帧序号 |
| `active` | bool | 当前是否有音频在播放 |
| `bands` | int[40] | 40 段对数频谱能量（0~255），20Hz–20kHz，1kHz 居中 |
| `bars` | int[] | 柱状条能量（0~255） |
| `low` / `mid` / `high` | float 0~1 | 低 / 中 / 高频能量 |
| `rms` | float | 归一化响度 |
| `onset` / `pulse` / `impact` | float | 起音、脉冲、冲击强度 |
| `tension` / `brightness` / `centroid` / `rolloff` | float | 情绪/亮度/频谱质心/滚降 |
| `bpm` / `beat_phase` | float | 估算 BPM 与当前拍相位 |
| `bass_rel` / `bass_att` / `mid_att` / `treb_att` | float | 低音相对能量与攻击包络 |

---

## 状态接口

### `GET /api/state`

返回当前完整状态（即 WebSocket `full` 消息）：

| 字段 | 类型 | 说明 |
|---|---|---|
| `type` | string | 固定 `"full"` |
| `title` / `artist` / `album` | string | 当前曲目信息（来自 SMTC） |
| `player` | string | 当前播放器名（如 `QQ音乐`、`酷狗音乐`、`Spotify`） |
| `gen` | int | 曲目代次；每次切歌/清空递增，用于丢弃旧请求结果 |
| `playing` | bool | 是否在播放 |
| `rate` | float | 播放倍速（默认 1.0） |
| `duration_ms` | float | 总时长（毫秒，SMTC 或酷狗探针校准） |
| `position_ms` | float | 服务器按本地时钟推算的当前播放位置（毫秒） |
| `offset_ms` | int | 实际生效的歌词偏移（来源基础提前量 + 版本微调） |
| `offset_delta_ms` | int | 界面显示的「偏移」（相对来源基础量的微调） |
| `lyric_gen` | int | 歌词所属曲目代次；`lyric_gen == gen` 才表示歌词对应本曲 |
| `lyric_status` | string | `none` / `loading` / `ready` / `miss` |
| `lyric_source` | string | 歌词来源名（如 `QQ QRC`、`网易云 YRC`、`AMLL TTML`、`酷狗 KRC`、`手动导入`） |
| `lyric_kind` | string | 歌词格式：`lrc` / `qrc` / `yrc` / `krc` / `ttml` |
| `lyric_meta` | string | 来源方式：`缓存` / `在线` / `手动`，未就绪为空串 |
| `lyric_chosen` | bool | 是否手动选词/导入的版本 |
| `lyric_choice` | string | 手动选择标识 `site:id`，无则空串 |
| `lyric_active` | string | 当前歌词版本 key（如 `qq:001zgoLn3UZwoX`、`ne:537854958`） |
| `lyric_rev` | string | 歌词内容修订标识；变化表示歌词需要重绘 |
| `lines` | array | 已转成 AMLL 结构的歌词行，未就绪为 `[]` |
| `cover_ver` | int | 封面版本号，变化时重新拉 `/api/cover` |
| `has_cover` | bool | 是否有封面 |

`lines` 每行结构：

```json
{
  "startTime": 21870,
  "endTime": 24500,
  "words": [
    { "word": "这", "startTime": 21870, "endTime": 22100 },
    { "word": "戻", "startTime": 22100, "endTime": 22600, "romanWord": "modo" }
  ],
  "translatedLyric": "翻译文本，可为空",
  "romanLyric": "整行罗马音或合唱小字幕，可为空",
  "isBG": false,
  "isDuet": false,
  "role": null
}
```

- `isBG=true` 表示括号内背景和声拆出的行；`isDuet=true` 表示对唱右对齐行；`role` 为分人标签角色（可能为 `null`）。
- `romanWord` 仅在日语逐字罗马音生效时出现：每个字自己的读音（空白/标点/西文没有该字段），渲染在字正上方。

### `GET /api/cover`

- 有封面：`200`，`Content-Type` 为 `image/jpeg` / `png` / `webp` / `gif` 等，`Cache-Control: no-cache`。
- 无封面：`404` JSON `{"error":"no cover"}`。

前端在 `cover_ver` 变化后带查询串（如 `/api/cover?v=<cover_ver>`）重新拉取。

---

## 控制接口

### `POST /api/control`

```json
{ "action": "toggle" }
{ "action": "prev" }
{ "action": "next" }
{ "action": "seek", "ms": 123456 }
```

- `action` 仅支持 `prev` / `next` / `toggle` / `seek`。
- `seek` 的 `ms` 为绝对目标位置（毫秒），有总时长时自动夹在 `0 ~ duration_ms-100`。
- 返回 `{"ok": true}` 或 `{"ok": false, "error": "..."}`（如播放器不支持该操作）。

### `GET /api/kugou/queue`

查询参数：

- `name`：歌单名，默认 `我喜欢`。
- `force=1`：跳过 90 秒内存缓存强制刷新。

返回（需酷狗以 `--remote_debug_port=9225` 启动并打开「推荐」页，否则返回 `ok:false` 与错误说明）：

```json
{
  "ok": true,
  "name": "我喜欢",
  "listid": 123456,
  "total": 991,
  "current_index": 12,
  "playing": true,
  "title": "当前曲名",
  "items": [
    { "index": 0, "title": "歌名", "artist": "歌手", "name": "歌手 - 歌名", "duration_ms": 234000, "hash": "ABCDEF..." }
  ]
}
```

### `POST /api/kugou/play`

```json
{ "index": 12, "name": "我喜欢" }
```

让酷狗原生播放列表切到该歌单第 `index` 首（0 起），内部经酷狗内嵌网页桥 45 号命令提交并轮询 864 校验当前曲目；返回 `{"ok": true, "index": 12, "playing": true, ...}`，失败返回 `{"ok": false, "error": "..."}`。

---

## 歌词接口

### `GET /api/candidates`

用当前曲目（`artist` + `title` + 时长）并发搜索各平台候选版本，不传参数。

```json
{
  "ok": true,
  "artist": "ヨルシカ",
  "title": "又三郎",
  "duration_ms": 234000,
  "items": [
    {
      "site": "qq",
      "id": "001zgoLn3UZwoX",
      "name": "又三郎",
      "artist": "ヨルシカ",
      "album": "又三郎",
      "duration": 233.6,
      "near": true
    }
  ],
  "choice": { "site": "qq", "id": "001zgoLn3UZwoX", "name": "又三郎", "artist": "ヨルシカ", "album": "又三郎", "duration": 233.6 }
}
```

- 无播放歌曲时返回 `{"ok": false, "error": "当前没有播放歌曲", "items": []}`。
- `site` 可为 `qq` / `ne` / `kg` / `kw` / `mg` / `lr` / `custom`；`near=true` 表示时长与当前曲目相差 ≤3 秒。
- `choice` 为当前已记住的手动选择（没有则为 `null`）。

### `POST /api/select`

```json
{
  "site": "ne",
  "id": "537854958",
  "name": "又三郎",
  "artist": "ヨルシカ",
  "album": "又三郎",
  "duration": 233.6
}
```

- 按指定版本重新抓取并立即生效，同时写入 `config.json` 的 `song_lyrics`（以后自动用这个版本）。
- 传 `{"site":"auto"}` 等价于清除手动选择、恢复自动匹配并忽略缓存重新竞速。
- 成功后返回 `{"ok": true, "source": "网易云 YRC", "kind": "yrc", "lines": 42}`；版本无可用歌词返回 `{"ok": false, "error": "这个版本没有可用歌词..."}`。

### `POST /api/import_lyric`

```json
{ "filename": "song.lrc", "text": "[00:00.00]第一行歌词\n..." }
```

- 上限 2 MB；支持 LRC / QRC / YRC / TTML / 本程序导出 JSON。
- 自动保存到 `LRC_temp/Lyrics/手动/` 并设为当前歌词，同时记住手动选择。
- 返回 `{"ok": true, "source": "手动导入", "kind": "lrc", "lines": 42}`；无法识别返回 `{"ok": false, "error": "无法识别歌词格式（支持 LRC / QRC / YRC / TTML / 导出 JSON）"}`。

### `POST /api/fill_translations`

无请求体字段（可发 `{}`）。扫描本曲全部平台缓存（含手动导入），按歌词文本匹配把已有译文补到当前歌词并回写缓存，立即生效。

返回 `{"ok": true, "added": 5, "translated": 42, "lines": 42}`：
- `added`：本次新增译文行数；
- `translated`：补完后带译文的总行数；
- `lines`：总行数。

无歌曲/无可用歌词时返回 `ok:false`。

---

## 配置接口

### `GET /api/config`

```json
{
  "ok": true,
  "source_offsets": {
    "qq": 100, "ne": 100, "kg": 180, "kw": 100, "mg": 100, "lr": 100, "amll": 50, "custom": 100
  },
  "default_offset_ms": 100,
  "console_mode": "lyrics",
  "webui_enabled": true
}
```

### `POST /api/config`

只提交要改的字段，未提交的保持不变：

```json
{ "source_offsets": { "qq": 100, "kg": 180 } }
{ "default_offset_ms": 100 }
{ "console_mode": "log" }
{ "webui_enabled": true }
```

- 偏移量范围 -5000 ~ +5000 ms，非法值忽略；`console_mode` 取 `lyrics` 或 `log`；`webui_enabled` 必须是布尔。
- 返回 `{"ok": true, ...}`（完整 public_config）；参数类型错误返回 `400 {"ok":false,"error":"..."}`。

---

## 调用示例

```powershell
# 当前完整状态
Invoke-RestMethod http://127.0.0.1:17890/api/state

# 播放/暂停
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:17890/api/control `
  -ContentType 'application/json' -Body '{"action":"toggle"}'

# 跳转到 60 秒
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:17890/api/control `
  -ContentType 'application/json' -Body '{"action":"seek","ms":60000}'

# 补译文
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:17890/api/fill_translations `
  -ContentType 'application/json' -Body '{}'

# 读取当前候选歌词列表
Invoke-RestMethod http://127.0.0.1:17890/api/candidates
```

```js
// 订阅实时推送（浏览器 / Node.js 20+）
const ws = new WebSocket("ws://127.0.0.1:17890/api/ws");
ws.onmessage = (evt) => {
  const msg = JSON.parse(evt.data);
  if (msg.type === "full") console.log("曲目:", msg.title, "歌词:", msg.lines.length);
  else if (msg.type === "sync") console.log("进度:", msg.position_ms, "playing:", msg.playing);
  else if (msg.type === "spectrum") console.log("低音:", msg.low, "BPM:", msg.bpm);
};
// 低性能模式：不用频谱时告诉服务器别再给它推
ws.send(JSON.stringify({ type: "spectrum", enabled: false }));
```

```bash
# curl 示例
curl http://127.0.0.1:17890/api/state
curl -X POST http://127.0.0.1:17890/api/config \
  -H "Content-Type: application/json" -d '{"webui_enabled":true}'
```

---

## 备注

- `position_ms` 是服务器按事件锚点 + 本地高精度时钟外推的实时值，每次请求/推送到达时都不同；客户端可用 `sync` 帧对本地时钟做校准。
- 歌词/封面/切歌状态变化时才会收到新的 `full`；播放过程中持续收到 `sync` 与 `spectrum`。
- 歌词文档结构（各平台缓存 `LRC_temp/Lyrics/<平台>/<歌名 - 歌手>.json`）与选优规则见 README 的「歌词来源与缓存」章节。
- 接口均在 `webserver.py` 实现，默认监听 `0.0.0.0:17890`；若客户端与服务不在同一台机器，请用运行本程序的机器局域网 IP 访问，并注意防火墙/端口放行。
