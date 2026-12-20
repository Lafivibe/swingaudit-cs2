# SwingAudit · CS2 职业赛事与选手实证观察室

面向 CS/CS2 职业赛事的选手评价、年度排名预测、**2026 全年 24 站 If 线复盘**与受控工具调用 AI 求证工作台。前端采用 **React / Vite**（暖棉纸出版主题与路由懒加载），后端采用 **Python / SQLite**（分年 Gzip 切片与有界 LRU 懒加载，云端常驻内存低至百兆级）。

> **在线入口**：[独立工作台](https://lafivibe-swingaudit-cs2.ms.show/) · [魔搭创空间](https://www.modelscope.cn/studios/Lafivibe/swingaudit-cs2?mode=full)

## 核心功能

- **跨赛季实证档案与同位置对比**：覆盖 **2012–2026 共 15 个赛季**、6,974 份选手档案、934 场赛事与 38,245 条分站记录；对齐战术位置与地图池 / CT·T 阵营实测，2013–2025 历年 HLTV 官方 Top 20 严格去重（每年 20 人）。
- **2026 封盘预测与双层混合模型**：基于逐站 `@BLUM.` 赛事参考权重（15%–100%）与凹函数校准的 L1 荣誉基线 + 非共线 L2 残差修正（RF / Ridge / GBR），在 **2025 留出回测**取得 **Top 20 命中 18/20、Top 5 命中 5/5、MAE 2.65、Spearman 0.793**；2026 封盘模型前五为 **ZywOo（6 MVP / 6 EVP，1.38）/ donk（3/6，1.35）/ m0NESY（1 Major MVP / 8 EVP，1.29）/ molodoy（1 Major MVP / 6 EVP，1.17）/ KSCERATO（2/4，1.21）**。
- **2026 全年 24 站 If 线复盘沙盘**：支持对任意 1–12 站已完赛赛事进行反事实改写（内置 4 组一键预设），自动维护单站唯一 MVP 与冠亚军名次联动约束，实时对比真实终榜与 If 线终榜。
- **受控工具调用 AI 求证助手**：支持跨页悬浮窗（切页不中断等待、回车直发、实时耗时提示）与独立言论求证台；数据问询先调用检索与规则工具再给结论并附核对状态，通用问候直接返回使用指引，全站 `POST` 接口开启应用层同源防护。

## 数据快照与边界

| 维度 | 当前快照口径 |
| --- | --- |
| 历史覆盖 | 2012–2026 共 15 赛季（6,974 人次档案 / 934 场赛事 / 38,245 条记录） |
| 2026 全年 | 24 站完赛主赛（487 人 / 1,718 行，截至 2026-12-13 PGL Major Singapore 2026） |
| 2026 官方奖项 | 24 项官方 MVP + 124 项官方 EVP（源自 HLTV 档案与 HTPM 4.5 审计快照） |
| Valve VRS 战队榜 | 官方 GitHub 快照截至 **2026-12-07**（含全球 Top 50 与三大赛区榜） |
| 云端运行时切片 | `data/runtime/` 分年 Gzip 预压缩切片（共 12.37 MB） |

**边界说明**：站内 2026 综合排名为项目模型计算结果，不代表 HLTV 官方终榜。截至 2026-12-17，**PGL Major Singapore 2026 官方 EVP** 尚未公布（标注待公布，不作编造）；**HLTV 官方 2026 Top 20** 将于 **2026-12-23** 起陆续揭晓。第三方数据来源、许可与 SHA-256 审计见 [DATA_SOURCES.md](DATA_SOURCES.md) 与 [NOTICE.md](NOTICE.md)。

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

访问 **http://127.0.0.1:5177/**（后端运行于 `127.0.0.1:5188`）。仓库已包含完整运行快照，浏览数据、对比、预测与 If 线推演无需模型密钥。

### 可选：配置 AI 问答

复制 `backend/lab.example.json` 为 `backend/lab.local.json`，复制 `backend/credentials.example.py` 为 `backend/credentials.local.py` 并填入自己的 `API_KEY` 与服务 `base_url`（默认模型为 `qwen3.8-27b`，须支持工具调用）；云端部署可通过环境变量 `ROUND_LAB_BASE_URL` / `ROUND_LAB_API_KEY` 注入。所有 `.local.*` 文件均已忽略，请勿将密钥写入代码或 `VITE_*` 变量。

## 验证与部署

```sh
npm run build   # 构建前端产物 dist/
npm test        # 运行全部 86 项离线单元测试
```

- **单端口云端入口**：`app.py` / `backend/cloud_server.py` 监听 `0.0.0.0:7860`，同源托管 `dist/` 与 `/api/*`（Gzip 缓存、访客 SQLite 会话隔离、并发信号量与全 `POST` 同源校验）。
- **部署方案**：支持容器化部署（`Dockerfile`，适用魔搭创空间等平台）与原生 `systemd + Nginx` 部署（见 [deploy/ecs/README.md](deploy/ecs/README.md)）；`deploy/ecs/package_release.py` 仅打包运行所需的 `dist/` 与 `data/runtime/` 切片，自动排除密钥、本地数据库与大体积单体 JSON。
- **可选测试**：`npm run test:browser`（需另行安装 Playwright 并启动前后端）、`npm run test:agent`（会调用已配置的在线模型）。

## 项目结构

| 路径 | 用途 |
| --- | --- |
| `src/`、`public/` | 前端源码、路由懒加载页面与展示素材 |
| `backend/` | API 服务、数据同步、双层排名模型、If 线沙盘与受控 Agent 工具 |
| `data/*.json`、`data/runtime/` | 运行快照、模型/角色/完整性报告与分年 Gzip 懒加载切片 |
| `data/source-audit/iftv/` | 启动校验所需的原始来源表与 SHA-256 清单 |
| `deploy/ecs/`、`Dockerfile`、`app.py` | 云端单端口入口、容器与 `systemd + Nginx` 部署配置 |
| `tests/` | 86 项离线单元测试与可选浏览器 / Agent 回归脚本 |

## 许可与声明

本仓库用于课程展示与代码交流，未对整体项目追加统一开源许可。第三方数据、字体、依赖及游戏相关素材权利归原权利人所有，详见 [DATA_SOURCES.md](DATA_SOURCES.md) 与 [NOTICE.md](NOTICE.md)。
