# 项目交接文档

> 面向在另一台电脑上接手本项目的人。
> 对应代码提交：`6987b6a`；数据交付包版本：`4a906cf`。
> 最后更新：2026-11-13。

## 0. 一句话结论

**拷数据 + 从 GitHub 拉代码**即可完成迁移，路径可以任意，不必与原机相同。
但「拷数据」指的是拷 **`mineral_delivery` 交付包**，不是主项目的 `data/`；
并且拉完代码后还要做两件事：**导入数据库**、**配置图片根目录**。

应用代码仓库里不含任何矿物数据或图片，光 clone 是跑不起来的。

## 1. 交接内容清单

| 内容 | 位置 | 怎么给接手人 |
|---|---|---|
| 应用源码、前端、脚本、文档 | GitHub `defier08/mineral_id` | `git clone`，不用放介质里 |
| 矿物数据库导出（76 / 14 / 20980 条） | 交付包 `db/*.jsonl` | 随介质拷贝 |
| 22,220 张成品图（4.17 GB） | 交付包 `processed/images/` | 随介质拷贝 |
| Python / Node / MongoDB / Ollama | — | 新电脑自行安装 |

### 交付包怎么拷

整目录 10.86 GB，直接整包拷最省事：

```bat
robocopy <原机交付包路径> <介质>\mineral_delivery /E /XD .git
```

想只带最小运行包（约 4.2 GB），拷这些即可：

| 必带 | 体积 | 说明 |
|---|---|---|
| `db/` | 0.03 GB | 三份 JSONL + `import_db.py` / `build_indexes.py` / `indexes.json` / `export_counts.json` |
| `processed/images/` | 4.17 GB | 22,220 张图 + 两份 manifest |
| `README.md`、`config.py`、`requirements.txt`、`verify_report.txt` | < 0.1 MB | 交付包说明，建议一起带 |

可不带：`raw/`（6.62 GB，只用于重跑数据流水线）、`interim/`、`build/`、`pipeline/`、`.git/`。

**目录层级不能改**：数据库里写的是 `processed/images/species/quartz/000001.jpg`，
是相对**交付包根**的路径。`processed\images` 少一层，图片就会 404。

### 什么东西不用带

- 主项目 `data/`（84.4 GB 原始数据集）——应用不读它
- 当前 MongoDB 数据目录（`C:\Program Files\MongoDB\Server\8.3\data`）——用交付包 JSONL 重建更干净
- `code/.venv`、`node_modules`——可重建
- Ollama 模型文件（6 GB）——新电脑 `ollama pull` 即可
- 交付包没有 GitHub remote，**不能只 clone 它的仓库**，必须拷目录

## 2. 接手人操作步骤

以下命令中的 `D:\mineral`（代码）与 `D:\mineral_delivery`（数据）都是示例，
换成任意路径都行，只要第 5 步的配置与之一致。

### 2.1 装环境

Python ≥ 3.13、Node（含 npm）、Git、MongoDB 8.x（服务监听 `localhost:27017`）、Ollama。

### 2.2 拉代码并核对版本

```bat
git clone https://github.com/defier08/mineral_id.git D:\mineral
git -C D:\mineral log -1 --oneline
```

应看到 `6987b6a`。之后所有 `code\...` 路径都相对 `D:\mineral`。

### 2.3 放数据

把介质上的 `mineral_delivery` 整个目录放到新电脑，例如 `D:\mineral_delivery`。
确认这个文件存在：`D:\mineral_delivery\processed\images\species\quartz\000001.jpg`。

### 2.4 装后端依赖 + 导入数据库

```bat
cd /d D:\mineral\code
python -m venv .venv
.venv\Scripts\pip install -e .
```

`import_db.py` 与 `build_indexes.py` 只依赖 `pymongo`，用刚建好的 `.venv` 跑即可，
不必安装交付包 `requirements.txt` 里的 pandas / numpy：

```bat
D:\mineral\code\.venv\Scripts\python.exe D:\mineral_delivery\db\import_db.py
D:\mineral\code\.venv\Scripts\python.exe D:\mineral_delivery\db\build_indexes.py
```

期望输出 `minerals 76 / varieties 14 / mineral_images 20980`、`文档数校验通过` 与索引列表。
`import_db.py` 会**清空同名集合**，请跑在新库的空 `mineral_id` 上；
端口或库名不同时两个脚本都支持 `--uri` / `--db`。

### 2.5 配置图片根并启动

```bat
copy D:\mineral\code\.env.example D:\mineral\code\.env.local
```

编辑 `.env.local`，填**交付包根目录**（不是 `processed\images`）：

```ini
MINERAL_DELIVERY_ROOT=D:\mineral_delivery
```

`.env.local` 已被 `.gitignore` 排除；`start.bat` 会自动读取它。
若数据库里仍是旧库那种绝对路径，可不配置——绝对路径分支会直接生效。

```bat
cd /d D:\mineral\code\mineral-id-ui
npm install
ollama pull qwen3:14b
```

最后双击 `D:\mineral\code\start.bat`，它会检查 MongoDB / Ollama 并启动
后端 `8001` 与前端 `5600`。

## 3. 验收清单

| # | 检查 | 期望 |
|---|---|---|
| 1 | `http://localhost:8001/api/health` | 200 `status=ok` |
| 2 | `http://localhost:8001/api/minerals?limit=1` | `total=76` |
| 3 | 打开图鉴（默认「图片充足」20 种） | 卡片示例图正常显示 ← **专验数据根配置** |
| 4 | 问「硬度 7，白色条痕，玻璃光泽」 | 首位石英，`source=rules`，百毫秒返回 |
| 5 | 问「石英和方解石怎么区分？」 | `source=lookup`，2 条资料 |
| 6 | 点「让模型详细说说」 | 流式出字 |
| 7 | `git -C D:\mineral log -1 --oneline` | `6987b6a` |

第 3 项失败先查 `.env.local` 是否指向交付包根、图片目录层级是否完整。
第 6 项首次调用会因 Ollama 加载模型慢约 10 秒，模型常驻后首 token 约 60–90 ms。

## 4. 系统在跑什么（接手人速览）

- **问答**：`POST /api/ask` 用本地词表抽性质 + 加权规则打分，百毫秒返回候选与依据，
  **不调用模型**；点「让模型详细说说」才走 `POST /api/explain`（SSE 流式，Ollama `qwen3:14b`）。
- **图鉴**：`/api/minerals/*` 与 `/api/mineral-image/*` 是独立只读通道，不参与问答。
  默认列表不带图片统计，前端传 `min_image_count` 才会附带示例图 URL。
- **图片**：对话框可选图/粘贴/预览，随请求发 base64；`engine/image_recognition.py` 已接入
  实验15 自训练 Xception 8 分类模型（独立服务 `127.0.0.1:8010`，源码在
  `D:\DH\projects\矿物智能体-图像\图片识别`），识别结果写进 `images.predictions`；
  服务未启动时如实返回 available=False。
- **光谱**：`SpectrumData` 只是前后端类型契约，后端接收但不解析、不参与匹配。
- **数据位置**：MongoDB `mineral_id` 库（三集合）；示例图在交付包 `processed/images/`。
- 架构与代码地图见 `CODEWIKI.md`。

## 5. 常见问题

| 现象 | 原因 / 处理 |
|---|---|
| `Recv failure: Connection was aborted` | 原机 git 配的代理 `127.0.0.1:7897` 失效；临时直连 `git -c http.proxy= ...`，不改 git config |
| 图鉴显示 0 条 | MongoDB 没启动或 2.4 的导入脚本没跑 |
| 图片全 404 | `MINERAL_DELIVERY_ROOT` 未配置、指错层级，或 `processed/images/` 没拷全 |
| 首次解读很慢 | Ollama 首次加载模型约 10 秒，之后常驻 |
| `start.bat` 提示找不到 `.venv` | 按 2.4 先建虚拟环境；脚本提示的 `pip install -e .` 是正确命令 |

## 6. 状态与后续

- 本机文件**尚未删除**，服务也仍在运行；删除前提与顺序见 `MIGRATION.md`。
- 完整迁移原理、体积口径与清理注意事项见 `MIGRATION.md`（详细版）。
- 图片识别模型、光谱解析尚未接入，属于预留扩展点。
