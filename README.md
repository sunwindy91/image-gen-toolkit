# image-gen-toolkit · 多 Agent 图片生成工具包

> 任意风格 · 任意规格 · 多通道调用（CLI / MCP / DSH 插件）· **API Key 隔离** · **用量审计**

一个把「AI 生图」做成**多 Agent 可复用基础设施**的工具包：同一个能力，命令行、MCP 客户端（Cursor 等）、DeepSeek Harness（Cordis 插件）都能调用，全程不接触你的 API Key。

---

## 特性

- 🎨 **任意风格**：风格完全由 prompt 决定（水彩 / 像素 / 3D / 赛博朋克 / 写实 / 梗图 / 漫画…）
- 📐 **任意规格**：`--size 任意宽x高`（官方仅 3 种固定尺寸，脚本自动用最接近的官方尺寸生成再精确裁切）
- 🤖 **多模型**：`gpt-4o-image`（推荐）/ `dall-e-3` / `dall-e-2`；**gpt-4o-image 失败自动降级 dall-e-3**
- 🔐 **Key 隔离**：Key 只从环境变量（或可选 `~/.codex/auth.json`）读取，脚本不硬编码、不打印、不落盘；任何调用方/Agent 均接触不到 Key
- 🗂️ **自动归档**：按调用者归档到 `生成图片库/<user>/`，文件名 = 日期_时间_描述关键词
- 📊 **用量审计**：每次成功生成自动记录，`--usage` 可查总次数/费用（估算）/按调用者/按模型
- 🔌 **三通道**：命令行 / MCP（stdio，Cursor 等通用）/ DeepSeek Harness Cordis 插件

---

## 快速开始

### 1. 安装依赖

```bash
pip install pillow fastmcp      # gen_image.py 需要 pillow；MCP server 需要 fastmcp
```

### 2. 配置 API Key（任选其一）

```bash
# 方式 A：环境变量（推荐）
export OPENAI_API_KEY="sk-..."        # 兼容 OpenAI Images API 的任意服务

# 方式 B：可选 fallback —— ~/.codex/auth.json（含 OPENAI_API_KEY 字段）
```

### 3. 生成一张图

```bash
python gen_image.py --model gpt-4o-image --prompt "一只戴草帽的小狗，水彩风格" --size 1080x1920 --user cursor
```

输出归档到 `生成图片库/cursor/`，并打印完整路径。

---

## 用法

### 命令行

```bash
# 单张
python gen_image.py --prompt "..." --size 1024x1024 --user me

# 批量 3 张（自动序号 _1/_2/_3）
python gen_image.py --prompt "同系列头像" --size 1024x1024 --user me --count 3

# 指定输出路径（不归档）
python gen_image.py --prompt "极简 logo" --size 1024x1024 --out logo.png

# 用量统计（总次数/费用估算/按调用者/按模型）
python gen_image.py --usage
python gen_image.py --usage --user me
```

| 参数 | 说明 |
| --- | --- |
| `--prompt` | 图片内容与风格描述（必填） |
| `--size` | 任意 `宽x高`（默认 1024x1792；1080x1920 竖屏 / 1024x1024 方形 / 1920x1080 横屏） |
| `--model` | `gpt-4o-image`（推荐）/ `dall-e-3`（默认）/ `dall-e-2` |
| `--user` | 调用者标识，自动归档到 `生成图片库/<user>/` |
| `--out` | 自定义输出路径 |
| `--count` | 批量张数（1-5） |
| `--usage` | 用量查询 |

### MCP（Cursor 等任何 MCP 客户端）

MCP server：`gen_image_mcp.py`（stdio）。

Cursor 配置：

| 字段 | 值 |
| --- | --- |
| 类型 | stdio |
| Command | `python` |
| Args | `C:/path/to/gen_image_mcp.py` |

暴露工具：
- `image_gen(prompt, size, model, user, count)` — 生图
- `image_gen_usage(user)` — 用量查询

### DeepSeek Harness（Cordis 插件）

见 `plugin/dsh-tool-imagegen/`——把 `image_gen` 注册为 DSH 会话工具，模型可直接调用。

---

## 环境变量

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `OPENAI_API_KEY` / `OPENAI_NEXT_KEY` | 无 | API Key（优先） |
| `GENIMAGE_ROOT` | 脚本同级 `生成图片库/` | 输出归档根目录 |
| `GENIMAGE_API_URL` | `https://api.openai-next.com/v1/images/generations` | API 地址（可换任意兼容服务） |
| `GENIMAGE_PYTHON` | `python` / `sys.executable` | 插件/MCP 调用 gen_image.py 的解释器 |
| `GENIMAGE_SCRIPT` | 仓库内 `gen_image.py` | gen_image.py 完整路径 |

---

## 项目结构

```
image-gen-toolkit/
├── gen_image.py              # 核心 CLI（生图 + 归档 + 审计 + 降级）
├── gen_image_mcp.py          # MCP server（image_gen / image_gen_usage）
├── plugin/
│   └── dsh-tool-imagegen/    # DeepSeek Harness Cordis 插件
├── 生成图片库/               # 运行时生成：<user>/ 图片 + _usage/usage.jsonl
└── README.md
```

---

## 安全设计

- **Key 永不进入代码**：只从环境变量（或可选 auth.json）读取；脚本内不打印、不落盘 Key。
- **调用者无感**：Agent/用户调用的是脚本或 MCP 工具，看不到也不需知道 Key。
- **用量透明**：`--usage` 随时可查，方便做成本管控。

---

## License

MIT © [sunwindy91](https://github.com/sunwindy91)
