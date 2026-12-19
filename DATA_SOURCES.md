# 数据来源与复现范围

运行快照保留来源标识；原始观测、聚合派生值与预测报告需区分。以下许可标签照录历史登记，**未全部独立核实，不能作为授权结论**。代码仓库的许可证不必然涵盖其数据。

| 来源 | 原登记标签 | 上游链接 |
| --- | --- | --- |
| iftv-top20 | MIT (Code) | [iftv-top20](https://github.com/bootsh-zvuat/IFTV-TOP20) |
| ageha6912-majors | Public Archive | [ageha6912-majors](https://github.com/Ageha6912/cs-major-archive) |
| santtu777-hltv-top | MIT | [santtu777-hltv-top](https://github.com/Santtu777/hltv_top) |
| markzhdan-top20 | Academic Public | [markzhdan-top20](https://github.com/markzhdan/hltv-top-20-predictions) |
| danilofuchs-top20 | MIT | [danilofuchs-top20](https://github.com/danilofuchs/hltv-top20-evolution) |
| raymondtoh94-hltv | Kaggle Public | [raymondtoh94-hltv](https://www.kaggle.com/datasets/raymondtoh94/csgo-players-stats-hltv) |
| tedtay-csgo | MIT | [tedtay-csgo](https://github.com/tedtay/CS-GO-Pro-Matches-Comprehensive-Dataset) |
| onestudio-hltv | GitHub Public | [onestudio-hltv](https://github.com/One-Studio/hltv-stats) |
| valve-vrs | Valve Official | [valve-vrs](https://github.com/ValveSoftware/counter-strike_regional_standings) |
| ektarr-cs2 | CC BY-SA 4.0 | [ektarr-cs2](https://www.kaggle.com/datasets/ektarr/counter-strike-pro-matches) |
| eupeutro-blast-2026 | Kaggle Public | [eupeutro-blast-2026](https://www.kaggle.com/datasets/eupeutro/blast-rivals-2026-cs2-match-statistics) |
| jamiepacker-roles | CC BY 4.0 | [jamiepacker-roles](https://github.com/Jamie-Packer/cs2-playstyle-dataset-2024) |
| opencs2-telemetry | CC BY 4.0 | [opencs2-telemetry](https://huggingface.co/datasets/blanchon/opencs2_dataset) |
| sneakyzero-economy | HF Open | [sneakyzero-economy](https://huggingface.co/datasets/sneakyzero/cs2-pro-round-economy) |
| griffin-ts-rounds | CC0 | [griffin-ts-rounds](https://www.kaggle.com/datasets/griffindesroches/cs2-professional-round-by-round-statistics-dataset) |
| esportsbench-cs | CC BY-SA 3.0 | [esportsbench-cs](https://huggingface.co/datasets/EsportsBench/EsportsBench) |
| eshtiak-career | Kaggle Public | [eshtiak-career](https://www.kaggle.com/datasets/eshtiakferdousmahi/cs2-player-stats) |
| livanoff-merfaruk | Kaggle Public | [livanoff-merfaruk](https://www.kaggle.com/datasets/livanoff/csgo-esport-matches-round-data) |
| pachellber-econ-r30 | MIT | [pachellber-econ-r30](https://github.com/pachellber-marine/CS2-ECONEFFICIENCY) |
| nmwalsh-hltv-ids | GitHub Public | [nmwalsh-hltv-ids](https://github.com/nmwalsh/HLTV-Scraper) |
| gungor-major-mvps | GitHub Public | [gungor-major-mvps](https://github.com/gungorMetehan/csgo-cs2) |
| dsckgec-career | GitHub Public | [dsckgec-career](https://github.com/DSCKGEC/CS-GO-Professionals) |
| rlinv1-top20-rosters | GitHub Public | [rlinv1-top20-rosters](https://github.com/RLinV1/HLTV-Web-Scraper) |

原始来源表位于 `data/source-audit/iftv/`；其 manifest 提供下载 URL、表结构与 SHA-256。其余原始大体积下载不随仓库提供，导入脚本中的路径记录了所需输入。

本发布保留现有运行数据，不执行批量 HLTV 抓取。`integrated_sources.json` 中的 verified 命名是历史程序字段，不意味着授权或事实核验已经全部完成。

## 2026-11-02 GitHub 上游许可文件核对

以下是 GitHub 当前许可接口返回的**仓库级**文件，副本保存在 `third_party/licenses/`；仍不能推定覆盖作者采集的所有统计数据。未返回的条目不意味着已获许可。

- iftv-top20: NOASSERTION — https://github.com/bootsh-zvuat/IFTV-TOP20/blob/main/LICENSE
- ageha6912-majors: not returned by GitHub license API
- santtu777-hltv-top: MIT — https://github.com/Santtu777/hltv_top/blob/main/LICENSE
- markzhdan-top20: not returned by GitHub license API
- danilofuchs-top20: MIT — https://github.com/danilofuchs/hltv-top20-evolution/blob/master/LICENSE
- tedtay-csgo: MIT — https://github.com/tedtay/CS-GO-Pro-Matches-Comprehensive-Dataset/blob/main/LICENSE.txt
- onestudio-hltv: not returned by GitHub license API
- valve-vrs: not returned by GitHub license API
- jamiepacker-roles: CC-BY-4.0 — https://github.com/Jamie-Packer/cs2-playstyle-dataset-2024/blob/main/LICENSE
- pachellber-econ-r30: MIT — https://github.com/pachellber-marine/CS2-ECONEFFICIENCY/blob/master/LICENSE
- nmwalsh-hltv-ids: not returned by GitHub license API
- gungor-major-mvps: MIT — https://github.com/gungorMetehan/csgo-cs2/blob/main/LICENSE
- dsckgec-career: MIT — https://github.com/DSCKGEC/CS-GO-Professionals/blob/main/LICENSE
- rlinv1-top20-rosters: not returned by GitHub license API

## 2026-12-17 2026 全年收官同步记录

2026 赛季全部 S-Tier / Big Event 已于 2026-12-13（PGL Major Singapore 2026）收官，HLTV 官方 2026 Top 20 将于 2026-12-23 起揭晓。本次同步补充了 2026 年 10 月中旬至 12 月 13 日 5 站收官核心赛事与 Valve VRS 2026-12-07 官方 GitHub 榜单：

- **Thunderpick World Championship 2026**（2026-10-14..2026-10-18，HLTV #8932）：https://www.hltv.org/events/8932/thunderpick-world-championship-2026
- **PGL Masters Bucharest 2026**（2026-10-24..2026-10-31，HLTV #8050）：https://www.hltv.org/events/8050/pgl-masters-bucharest-2026 、https://www.hltv.org/news/45920/the-evps-and-all-stars-of-pgl-masters-bucharest
- **IEM Beijing 2026**（2026-11-02..2026-11-08，HLTV #8245）：https://www.hltv.org/events/8245/iem-beijing-2026 、https://www.hltv.org/news/45948/the-evps-and-all-stars-of-iem-beijing-2026
- **BLAST Rivals Hong Kong 2026 / Season 2**（2026-11-11..2026-11-15，HLTV #8251）：https://www.hltv.org/events/8251/blast-rivals-2026-season-2 、https://www.hltv.org/news/45998/the-evps-and-all-stars-of-blast-rivals-2026-season-2
- **PGL Major Singapore 2026**（2026-11-24..2026-12-13，HLTV #8302）：https://www.hltv.org/events/8302/pgl-major-singapore-2026 、https://www.hltv.org/news/46244/molodoy-claims-pgl-major-singapore-mvp-medal （截至 2026-12-17 HLTV 尚未公布本届 Major 官方 EVP，暂仅计入官方 MVP `molodoy`）
- **Valve Regional Standings (VRS) 2026-12-07**：https://github.com/ValveSoftware/counter-strike_regional_standings/blob/main/live/2026/standings_global_2026_12_07.md
- **HTPM 4.5 2026 全年 24 站权威校准快照**（`SHISGAY114514/hltv-top20-predictor@9cc14a4`，发布于 2026-12-15，本地审计归档与 SHA-256 清单位于 `data/source-audit/htpm-2026/`）：
  - 代码许可：MIT；2026 逐图主赛数据 `stage_maps.csv.gz` 改编自 `ektarr/counter-strike-pro-matches`（CC BY-SA 4.0，保留原作者与改动署名）；
  - 24 站赛事参考权重百分比源自 `@BLUM.《2026 加权个人荣誉积分》`；
  - 全年 24 站 MVP 与 124 项官方 EVP 顺位源自 HLTV 官方颁奖与 EVP 文章（`award_snapshot.json`、`evp_orders_2026.json`）；
  - 58 名重点选手年度与对阵 Top 5/10/20/30/50 拆分源自 HLTV 数据库快照（`aggregate_snapshot.json`，截至 2026-11-17）；
  - 阶段细分 Rating 参考 `MartisLaw`（完美世界竞技平台，`published_stage_ratings.json`，截至 2026-11-17）及 PGL Major Singapore 2026 全部 102 张地图实测（`singapore_maps.csv`，来源 HLTV `#8302` / Dust2.us）。

