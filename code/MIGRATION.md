# 跨机迁移指南

把项目从本机迁到另一台 Windows 电脑。**新电脑的项目路径可以任意**，不必是
`D:\智能体\`；代码与交付数据都已去掉机器专属的绝对路径。

本文只覆盖迁移准备，**不包含删除本机文件的操作**。

## 1. 三条来源

| 来源 | 内容 | 获取方式 |
|---|---|---|
| GitHub `defier08/mineral_id` | 应用源码、前端、启动脚本、文档 | `git clone` |
| 交付包 `mineral_delivery` | 三份 JSONL 导出、导入脚本、22,220 张成品图 | **整目录拷贝**（该仓库没有 remote，不能只 clone） |
| 新电脑软件 | Python ≥ 3.13、Node、MongoDB、Ollama、Git | 自行安装 |

应用运行**不需要**主项目 `data/` 里的 84.4 GB 原始数据，也不需要本机
`~/.ollama/models` 里的模型文件。

## 2. 最小拷贝清单

交付包整目录 10.86 GB，其中 `raw/` 6.62 GB 只用于重跑数据流水线。最小运行包：

| 必带 | 体积 | 用途 |
|---|---|---|
| `db/` | 0.03 GB | `minerals.jsonl`(76) / `varieties.jsonl`(14) / `mineral_images.jsonl`(20980)，以及 `import_db.py`、`build_indexes.py`、`indexes.json`、`export_counts.json` |
| `processed/images/` | 4.17 GB | 22,220 张成品图 + `manifest.csv` / `manifest_with_boxes.csv` |
| `README.md`、`config.py`、`requirements.txt`、`verify_report.txt` | < 0.1 MB | 交付包说明与配置定义，建议一起带走 |

合计约 **4.2 GB**。

| 可不带 | 体积 | 影响 |
|---|---|---|
| `raw/` | 6.62 GB | 只影响 `python run_all.py` 重跑流水线，不影响应用 |
| `interim/`、`build/`、`pipeline/` | < 0.05 GB | 复现与验收素材；不带则无法跑 60 项验收 |
| `.git/` | 小 | 交付包本地版本记录 |

需要新电脑保留完整复现/验收能力时，直接整目录拷贝 10.86 GB。

## 3. 新电脑搭建

### 3.1 安装软件

Python ≥ 3.13、Node（含 npm）、Git、MongoDB（8.x，本机为 8.3）、Ollama。
MongoDB 需保证 `mongodb://localhost:27017` 可连。

### 3.2 取代码

```bash
git clone https://github.com/defier08/mineral_id.git <任意目录>
```

仓库被跟踪文件里没有硬编码绝对路径，放哪都可以。

### 3.3 放数据

把交付包拷到新电脑任意位置，例如 `E:\mineral_delivery`。
`mineral_images.storage_path` 形如
`processed/images/species/quartz/000001.jpg`，是**相对交付包根**的正斜杠路径，
因此只需在 3.5 把根目录告诉应用，不必改写数据库记录。

### 3.4 导入数据库

```bash
cd <交付包目录>
python db/import_db.py
python db/build_indexes.py
```

`import_db.py` 默认连 `mongodb://localhost:27017` 的 `mineral_id` 库，会清空同名
集合后用 Extended JSON 还原，并按 `export_counts.json` 校验 76 / 14 / 20980。
端口或库名不同时，两个脚本都支持 `--uri` / `--db`。

### 3.5 配置数据根

复制 `code/.env.example` 为 `code/.env.local`，改成新电脑的交付包根目录：

```ini
MINERAL_DELIVERY_ROOT=E:\mineral_delivery
```

`start.bat` 会自动读取该文件；`.env.local` 已被 `.gitignore` 排除。也可以不建
文件，直接设环境变量：

```bat
set MINERAL_DELIVERY_ROOT=E:\mineral_delivery
```

注意填的是**交付包根目录**，不是 `processed/images/`。若数据库里仍是旧库那种
绝对路径，可不配置——绝对路径分支会直接生效。

### 3.6 安装依赖并启动

```bash
cd code
python -m venv .venv
.venv\Scripts\pip install -e .
cd mineral-id-ui && npm install
ollama pull qwen2.5:3b
cd .. && start.bat
```

## 4. 验收清单

逐项确认全部通过之后，才考虑清理本机。

| # | 检查 | 期望 |
|---|---|---|
| 1 | `GET /api/health` | 200，`status=ok` |
| 2 | `GET /api/minerals?limit=1` | `total=76` |
| 3 | 打开图鉴（默认显示「图片充足」的 20 种） | 矿物卡片上的示例图正常显示（**这一项专门验证数据根配置**） |
| 4 | 问答输入「硬度 7，白色条痕，玻璃光泽」 | 候选首位是石英，`source=rules` |
| 5 | 问答输入「石英和方解石怎么区分？」 | `source=lookup`，返回 2 条资料 |
| 6 | 点「让模型详细说说」 | 流式出字 |
| 7 | `git log -1` | 与迁移前最后一次提交一致 |

第 3 项失败时，先检查 `MINERAL_DELIVERY_ROOT` 是否指向交付包根，以及
`<交付包>/processed/images/species/quartz/000001.jpg` 是否存在。
第 6 项首次调用会因 Ollama 加载模型慢约 10 秒，模型常驻后首 token 约 60–90 ms。

## 5. 删除本机的前提（本次不执行）

- 新电脑 7 项验收全部通过，并稳定使用一段时间
- 交付包与数据库导出另有一份独立备份
- 先停本机 8000 / 5173 前后端服务；MongoDB 数据目录在
  `C:\Program Files\MongoDB\Server\8.3\data`，运行中不要删 WiredTiger 文件
- 清理顺序：可重建的 `.venv` / `node_modules` → `code/` → 84.4 GB `data/`
- Ollama 模型在 `C:\Users\<用户>\.ollama\models`，不在项目目录内，需单独处理

## 6. 常见问题

- **克隆/推送报 `Recv failure: Connection was aborted`**：本机 git 配了代理
  `http://127.0.0.1:7897`，代理失效时可临时直连
  `git -c http.proxy= push origin main`（不改 git config）。
- **图鉴显示 0 条**：MongoDB 未启动或 3.4 的导入脚本没跑。
- **图片全是 404**：数据根未配置或指错层级，见 3.5 / 4。
