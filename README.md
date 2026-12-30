# SwingAudit · CS2 职业赛事与选手实证观察室

面向 CS/CS2 职业赛事的**同位置选手对比**、**受控工具调用 AI 问答求证**、**2026 全年 24 站 If 线反事实推演**与 **HLTV 2026 Top 20 官方揭晓追踪**工作台。前端采用 **React / Vite**（暖棉纸出版主题与路由懒加载），后端采用 **Python / SQLite**（分年 Gzip 切片与有界 LRU 懒加载，云端常驻内存低至百兆级）。

> **在线体验**：[**https://cs2.lafivibe.com/**](https://cs2.lafivibe.com/)（阿里云 ECS 原生 `systemd + Nginx` HTTPS 托管，配合 GitHub Actions 每日北京时间 00:30 自动同步开放上游数据并原子热更新，见 [deploy/ecs/README.md](deploy/ecs/README.md)）；本地克隆后亦可直接运行，浏览全部数据、对比与 If 线推演无需模型密钥。

## 界面预览

| 观察室首页（2026 收官与 #20–#14 揭晓速报） | 同位置选手对比（2026 热点对决与官方名次对照） |
| :---: | :---: |
| ![观察室首页](docs/screenshots/01_home_2026_finale.png) | ![选手对比](docs/screenshots/02_compare_duel.png) |

| AI 实证问答与社区言论求证中枢台 | 2026 全年 24 站 If 线反事实推演沙盘 |
| :---: | :---: |
| ![AI 问答求证](docs/screenshots/03_verify_ai_workbench.png) | ![If 线推演](docs/screenshots/04_if_line_replay.png) |

## 核心功能

- **同位置选手对比（Compare）**：覆盖 **2012–2026 共 15 个赛季**、6,974 份选手档案、934 场赛事与 38,245 条分站记录；内置 2026 热点对决预设（`ZywOo vs donk`、`m0NESY vs molodoy`、`HeavyGod #14 vs NiKo #15` 等），对齐战术位置、攻防阵营（CT/T）与 8 张现役地图池，并支持一键交由 AI 深度点评对决。
- **受控工具调用 AI 问答与求证（Verify & Floating Agent）**：支持独立言论求证台与跨页悬浮窗（切页不中断等待、划词/点选上下文联动、实时耗时提示）；数据问询必须先调用检索与规则工具再给带来源的核验结论，通用问候直出使用指引，全站 `POST` 接口开启应用层同源防护。
- **2026 全年 24 站 If 线反事实推演（If-Line Replay）**：2026 赛季全部 24 站主赛已收官，支持对任意 1–12 站已完赛赛事改写冠军、MVP、EVP 与选手表现（内置 4 组一键预设），自动维护单站唯一 MVP 与冠亚军同队联动约束，实时对比真实终榜与 If 线终榜，并可一键唤起 AI 解读推演结果。
- **2026 官方 Top 20 揭晓追踪与双层模型对照（Rankings）**：基于逐站 `@BLUM.` 赛事权重（15%–100%）与凹函数校准的 L1 荣誉基线 + 非共线 L2 残差修正（2025 留出回测 **Top 20 命中 18/20、Top 5 命中 5/5、MAE 2.65、Spearman 0.793**）；现已同步追踪 HLTV 2026 官方已揭晓席位 **#20–#14**（已揭晓 7 席中 **6/7 位命中封盘模型 Top 20**），并列呈现 Valve 全球与三大赛区 VRS 积分榜。

## 数据快照与边界（截至 2026-12-30）

| 维度 | 当前快照口径 |
| --- | --- |
| 历史覆盖 | 2012–2026 共 15 赛季（6,974 人次档案 / 934 场赛事 / 38,245 条记录） |
| 2026 全年主赛 | 24 站完赛主赛（487 人 / 1,718 行，截至 2026-12-13 PGL Major Singapore 2026 收官） |
| 2026 官方奖项 | **24 项官方 MVP + 133 项官方 EVP**（已完整收录 PGL Major Singapore 2026 全部 9 位官方 EVP：KSCERATO、w0nderful、HeavyGod、ZywOo、b1t、makazze、xfl0ud、donk、Krimbo） |
| HLTV 2026 Top 20 | **已揭晓 #20–#14（7/20）**：#14 HeavyGod · #15 NiKo · #16 Wicadia · #17 latto · #18 xertioN · #19 YEKINDAR · #20 dem0n；#13 起每日揭晓，Top 3 将于 2027-01-09 公布 |
| 2026 封盘模型前五 | **ZywOo（6M/7E，1.38）/ donk（3M/7E，1.35）/ KSCERATO（2M/5E，1.21）/ m0NESY（1M/8E，1.29）/ molodoy（1M/6E，1.17）**（#3–#5 仅差 0.44 分） |
| Valve VRS 战队榜 | 官方 GitHub 快照截至 **2026-12-07**（含全球 Top 50、三大赛区榜与两届 Major 直邀名单） |
| 云端运行时切片 | `data/runtime/` 分年 Gzip 预压缩切片（约 12.40 MB） |

**边界说明**：站内 2026 综合排名为项目模型计算结果，严格区分已揭晓官方席位（#20–#14）与未揭晓席位（#1–#13，标注待揭晓，不作编造）。第三方数据来源、许可与 SHA-256 审计见 [DATA_SOURCES.md](DATA_SOURCES.md) 与 [NOTICE.md](NOTICE.md)。

## 快速开始（本地运行）

环境要求：**Node.js 20.19+ / 24**、**Python 3.11+**。

```sh
git clone https://github.com/Lafivibe/swingaudit-cs2.git
cd swingaudit-cs2
npm ci
python -m venv .venv
```

激活虚拟环境（Windows PowerShell：`.\.venv\Scripts\Activate.ps1`；macOS / Linux：`source .venv/bin/activate`），然后安装并启动后端：

```sh
python -m pip install -r backend/requirements-lock.txt
python backend/server.py
```

在第二个终端启动前端：

```sh
npm run dev
```

访问 **http://127.0.0.1:5177/**（后端运行于 `127.0.0.1:5188`）。仓库已包含完整运行快照，浏览数据、对比、揭晓追踪与 If 线推演无需模型密钥。

### 可选：配置 AI 问答

默认使用**智谱 `glm-4-flash`**（OpenAI 兼容接口 `https://open.bigmodel.cn/api/paas/v4`）：设置环境变量 `ZHIPU_API_KEY`（或 `ROUND_ZHIPU_API_KEY`），或复制 `backend/zhipu.example.json` 为 `backend/zhipu.local.json` 并填入 `api_key`。如需切回实验室 `qwen3.8-27b`，设置 `ROUND_LLM_PROVIDER=lab` 并配置 `ROUND_LAB_BASE_URL` / `ROUND_LAB_API_KEY`（或 `backend/lab.local.json` + `backend/credentials.local.py`）即可。所有 `.local.*` 文件均已忽略，请勿将密钥写入代码或 `VITE_*` 变量。

## 验证、自动同步与部署

```sh
npm run build                                        # 构建前端产物 dist/
npm test                                             # 运行全部 95 项离线单元测试
python backend/auto_sync_open_sources.py --check-only --json  # 探测开放上游是否有新数据
python backend/auto_sync_open_sources.py --rebuild   # 有变动时离线重算全量数据与 12MB 切片
```

- **合规开放上游每日自动同步（`.github/workflows/daily-data-sync.yml`）**：严格遵守 HLTV `robots.txt` 与反爬边界（绝不爬取受限 `/stats?*` `/results?*` 或绕过人机校验），每日北京时间 **00:30**（紧随 HLTV 17:00 CET Top 20 揭晓）自动探测并同步 4 条合规开放上游——**Liquipedia MediaWiki API**（`HLTV/Top_20_Players`）、**HLTV 官方 `news-sitemap.xml`**、**Valve VRS GitHub 仓**与**社区 HTPM 仓**；仅在有实质更新且全部单元测试通过后自动提交新切片，并在配置 `ECS_HOST` / `ECS_SSH_KEY` Secrets 时经 `deploy/ecs/hot_update_native.sh` 原子热更新至阿里云 ECS（健康探测失败自动回滚）。
- **单端口云端入口**：`app.py` / `backend/cloud_server.py` 监听 `0.0.0.0:7860`，同源托管 `dist/` 与 `/api/*`（Gzip 缓存、访客 SQLite 会话隔离、并发信号量与全 `POST` 同源校验）。
- **部署方案**：支持容器化部署（`Dockerfile`）与原生 `systemd + Nginx` 部署（见 [deploy/ecs/README.md](deploy/ecs/README.md)）；`deploy/ecs/package_release.py` 仅打包运行所需的 `dist/` 与 `data/runtime/` 切片，自动排除密钥、本地数据库与大体积单体 JSON。
- **可选测试**：`npm run test:browser`（需另行安装 Playwright 并启动前后端）、`npm run test:agent`（会调用已配置的在线模型）。

## 项目结构

| 路径 | 用途 |
| --- | --- |
| `src/`、`public/` | 前端源码、路由懒加载页面与展示素材 |
| `backend/` | API 服务、2026 终局同步、双层排名模型、If 线沙盘与受控 Agent 工具 |
| `data/*.json`、`data/runtime/` | 运行快照、模型/角色/完整性报告与分年 Gzip 懒加载切片 |
| `data/source-audit/` | 启动校验与 2026 终局真源（含新加坡 Major EVP 与 HLTV #20–#14 揭晓记录） |
| `docs/screenshots/` | README 界面实机截图 |
| `deploy/ecs/`、`Dockerfile`、`app.py` | 云端单端口入口、容器与 `systemd + Nginx` 部署配置 |
| `tests/` | 95 项离线单元测试（含智谱 `glm-4-flash` / 实验室双配置协议与开放上游同步测试）与可选浏览器 / Agent 回归脚本 |

## 许可与声明

本仓库用于课程展示与代码交流，未对整体项目追加统一开源许可。第三方数据、字体、依赖及游戏相关素材权利归原权利人所有，详见 [DATA_SOURCES.md](DATA_SOURCES.md) 与 [NOTICE.md](NOTICE.md)。
