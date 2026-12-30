import React from 'react';
import { BookOpen, Download } from '@phosphor-icons/react';

const DATASET_DISPLAY_MAP = {
  'iftv-top20': ['2024–2025 分站赛事成绩与强敌交手记录', '赛事与强敌表现'],
  'ageha6912-majors': ['2013–2025 历年 Top 20 榜单与历届 Major 决赛数据', '历届 Major 档案'],
  'santtu777-hltv-top': ['2018–2024 年度前五十选手大赛、Major 与荣誉统计', '大赛与个人荣誉'],
  'markzhdan-top20': ['2012–2025 历年年度评选核心指标与 MVP 统计', '年度评选档案'],
  'danilofuchs-top20': ['2013–2022 历年官方 Top 20 获奖专访与报道索引', '官方评选报道'],
  'raymondtoh94-hltv': ['职业选手 13 张比赛地图与 CT / T 攻防阵营表现', '地图池与攻防阵营'],
  'tedtay-csgo': ['历年职业比赛单图十人详细面板、首杀与闪光助攻', '单场技术统计'],
  'onestudio-hltv': ['2012–2022 历年职业赛事日程与场次记录', '历史赛程档案'],
  'valve-vrs': ['Valve 官方全球战队积分榜与赛事分级名单', '官方战队积分'],
  'ektarr-cs2': ['2023–2026 CS2 时代职业赛事单场与单图表现记录', 'CS2 赛事统计'],
  'eupeutro-blast-2026': ['2026 重点赛事 Rating 3.0 与回合胜率贡献统计', '2026 赛季数据'],
  'jamiepacker-roles': ['职业选手场上位置、存活时长、首杀与队友补枪统计', '场上位置与录像细节'],
  'opencs2-telemetry': ['2026 职业赛现役地图攻防胜率、首杀时间与道具节奏', '现役地图攻防参考'],
  'sneakyzero-economy': ['2026 职业赛回合经济与枪械配置统计', '回合经济与节奏'],
  'griffin-ts-rounds': ['2024–2025 职业赛事逐回合进程与状态趋势记录', '赛事进程统计'],
  'esportsbench-cs': ['历年国际大型赛事冠亚军、奖金池与参赛阵容索引', '赛事历史百科'],
  'eshtiak-career': ['职业选手生涯累计地图、爆头率、道具伤害与互救统计', '职业生涯总览'],
  'livanoff-merfaruk': ['2013–2023 历年职业赛事赛果与回合记录汇总', '历史赛果汇总'],
  'pachellber-econ-r30': ['2024–2026 CS2 职业选手 Rating 3.0、回合发枪经济与 CT/T 官方位置', 'CS2 经济与角色'],
  'nmwalsh-hltv-ids': ['14,171 名职业选手官方 HLTV ID、国籍与早期历史赛事索引', '选手与赛事索引'],
  'gungor-major-mvps': ['2013–2025 历届 Major 锦标赛全部 130 人次 MVP 与 EVP 官方名录', 'Major 荣誉档案'],
  'dsckgec-career': ['844 名职业选手生涯实名、手雷伤害、队友互救与 KPR / DPR 面板', '职业生涯扩展'],
  'rlinv1-top20-rosters': ['Top 20 顶尖战队 103 名现役主力 Rating 2.1、KAST、ADR 与定妆照', '现役主力阵容'],
};

export function LibraryPage({ context, ui }) {
  const { bundle } = context;
  const { Heading, Table, exportFile } = ui;
  const a = bundle.coverage;
  const registry = a?.verified_datasets_registry || bundle?.sources?.verified_datasets_registry || [];
  const totalRows = Object.values(a?.seasons || {}).reduce((n, s) => n + (s.rows || 0), 0);
  const totalPlayers = Object.values(a?.seasons || {}).reduce((n, s) => n + (s.players || 0), 0);
  const events2026 = a?.seasons?.['2026']?.events || 24;
  const rev2026 = bundle?.report?.official_top20_2026 || bundle?.sources?.official_top20_2026 || null;
  const revRange2026 = rev2026?.revealed_range || '#20–#14';
  const revCount2026 = rev2026?.revealed_count ?? (rev2026?.entries?.length || 7);
  const syncSt = bundle?.sync_status || null;

  const featureCards = [
    {
      title: '历年赛事与年度 Top 20 档案（2012–2026）',
      desc: `汇集 15 个赛季共 ${totalRows.toLocaleString('en-US')} 条分站赛事选手表现（${totalPlayers.toLocaleString('en-US')} 人次选手档案）、2013–2025 连续 13 年 HLTV 官方 Top 20、25 届 Major 档案与 2026 全年 ${events2026} 站完赛记录。`,
    },
    {
      title: '强敌交手、攻防阵营与比赛地图池',
      desc: `涵盖全赛季 ${totalPlayers.toLocaleString('en-US')} 人次职业选手在 13 张主流比赛地图及防守方（CT）/ 进攻方（T）的细分表现，并提供对阵世界前五至前五十强队的交手统计。`,
    },
    {
      title: '场上位置分工与比赛录像细节',
      desc: '结合职业比赛中的首次交火时间、首杀尝试、残局存活、5 秒内队友补枪配合与道具支援表现，梳理主狙、突破、自由人与辅助四类赛场定位。',
    },
    {
      title: '官方评分机制与赛事含金量说明',
      desc: '整理 HLTV Rating 3.0 评分看点、赛事级别划分（Major / 超级精英赛 / 精英赛 / 大型赛事）以及 Valve 2026-12-07 官方全球战队排名规则。',
    },
  ];

  return (
    <>
      <Heading title="资料与评选说明：数据覆盖范围与评分规则" subtitle="了解本站收录的 2012–2026 赛季完赛范围、现役地图攻防参考、评分规则与公开资料来源。" />
      <section className="paper">
        <h2>收录范围与更新说明</h2>
        <p>
          本站汇集 2012–2026 共 15 个赛季的职业赛事选手数据、历年 HLTV 官方 Top 20 荣誉档案、25 届 Major 决赛记录与 Valve 官方战队积分。
          2026 赛季全部 {events2026} 站核心赛事及 PGL Major Singapore 2026 全部 9 位官方 EVP 已完整收录，HLTV 官方 2026 Top 20 已同步揭晓 {revRange2026}（{revCount2026}/20，最近数据日期：{bundle.data.meta.updated_at || bundle.data.meta.retrieved_at}）。
        </p>
        {syncSt && (
          <div className="info-card" style={{ marginBottom: 18 }}>
            <h4>合规开放上游每日自动同步机制</h4>
            <p>
              通过 GitHub Actions 每日定时（北京时间 00:30）检查并同步四条合规开放上游：<b>Valve 官方 VRS GitHub 仓</b>（当前快照 {syncSt.vrs_snapshot_date || '2026-12-07'}）、<b>Liquipedia MediaWiki API</b>（HLTV Top 20 揭晓表）、<b>HLTV robots.txt 放行 news-sitemap.xml</b> 与<b>开源 HTPM 仓</b>；仅在有实质更新且全量单元测试通过后离线重建 12 MB 运行切片并可选平滑热更新至云服务器，绝不爬取受限统计页或绕过人机校验。
              {syncSt.last_checked_beijing ? ` 最近检查时间：${syncSt.last_checked_beijing}。` : ''}
            </p>
          </div>
        )}
        <h3>四大核心资料板块</h3>
        <div className="rules-grid">
          {featureCards.map((item, idx) => (
            <article key={idx} className="rule-card">
              <h4>{item.title}</h4>
              <p>{item.desc}</p>
            </article>
          ))}
        </div>
        {bundle?.sources?.telemetry_2026 && (
          <>
            <h3>2026 赛季现役比赛地图攻防胜率与节奏参考</h3>
            <Table
              headers={['比赛地图', '统计回合数', '平均回合时长', '防守方(CT)胜率', '进攻方(T)胜率', 'C4 安放率', '平均首杀发生时间', '回合均狙击击杀', '回合均补枪击杀']}
              rows={(bundle.sources.telemetry_2026.opencs2_map_benchmarks || []).map(m => {
                const rawMap = String(m.map_name || '').replace(/^de_/i, '');
                const cleanMap = rawMap.toLowerCase() === 'dust2' ? 'Dust2' : (rawMap ? rawMap[0].toUpperCase() + rawMap.slice(1) : '—');
                return [
                  <b>{cleanMap}</b>, m.rounds, `${m.avg_duration_s} 秒`, `${m.ct_win_pct}%`, `${m.t_win_pct}%`, `${m.plant_rate_pct}%`, `${m.avg_opening_kill_s} 秒`, m.avg_awp_kills_per_round, m.avg_trade_kills_per_round,
                ];
              })}
            />
          </>
        )}
        <h3>2012–2026 历年收录赛事与选手规模一览</h3>
        <Table
          headers={['赛季年份', '收录重点赛事', '选手参赛记录', '涵盖选手人数', '官方 Top 20 名单', '强敌交手记录覆盖']}
          rows={Object.entries(a?.seasons || {}).map(([y, s]) => [
            `${y} 赛季`,
            `${s.events} 站`,
            `${s.rows} 条`,
            `${s.players} 人`,
            y === '2026' ? `已完赛 ${s.events} 站 · 官方已揭晓 ${revRange2026}（${revCount2026}/20）` : ((s.official_ranked_players ?? 0) ? `${s.official_ranked_players} 人` : '未设官方榜'),
            `${s.opponent_players} 人`,
          ])}
        />
        <h3>评分与排名规则说明</h3>
        <p><b>赛季综合 Rating</b>：将选手在当季各站重点赛事中的 Rating 按实际参赛地图数加权计算，直观反映全年稳定发挥水平；对阵世界前五至前五十强队的表现在选手档案中单独列出。</p>
        <p><b>场上位置对比参考</b>：结合交火时间、首杀尝试、残局存活、补枪配合与道具支援表现划分位置，方便在相同位置下公平对比选手贡献。</p>
        <p><b>年度排名综合评估</b>：综合考量不同级别赛事（Major、超级精英赛、精英赛、大型赛事）的团队名次与个人 MVP / EVP 荣誉，并结合对阵世界前十强队发挥与大赛出场场次给出年度综合排名参考。</p>
        {registry.length > 0 && (
          <>
            <h3>公开赛事资料与历史档案来源</h3>
            <Table
              headers={['资料内容说明', '所属板块', '涵盖年份', '收录记录数', '来源链接']}
              rows={registry.map(d => {
                const mapped = DATASET_DISPLAY_MAP[d.id] || [d.name, '赛事资料'];
                return [
                  <b>{mapped[0]}</b>,
                  mapped[1],
                  d.years,
                  Number(d.rows).toLocaleString('en-US') + ' 条',
                  <a className="text-link" href={d.url} target="_blank" rel="noreferrer">查看公开来源 ↗</a>,
                ];
              })}
            />
          </>
        )}
        <button className="btn" onClick={() => exportFile('赛事资料概览.json', a)}>导出资料概览 <Download size={17} /></button>
      </section>
    </>
  );
}

export function ResearchPage({ context, ui }) {
  const { bundle, restore } = context;
  const { Heading, Empty, exportFile } = ui;
  return (
    <>
      <Heading title="我的研究记录" subtitle="集中管理您保存的选手对比、言论求证、年度预测与 If 线复盘记录，随时一键恢复继续查看。" />
      <p>您保存的分析记录会自动同步，刷新页面后仍可随时回看或继续推演。</p>
      {!bundle.records.length ? <Empty>可先前往选手对比、言论求证、年度预测或 If 线推演页面保存您感兴趣的分析结果。</Empty> : (
        <div className="research-list">
          {bundle.records.map(r => (
            <article key={r.id}>
              <BookOpen size={24} weight="light" color="#9e3b22" />
              <div className="research-copy">
                <h3>{r.title}</h3>
                <small>类型：{r.payload.type} · 赛季：{r.payload.year} · 保存时间：{new Date(r.created).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai' })}</small>
                <details><summary>查看保存的详细数据</summary><pre>{JSON.stringify(r.payload, null, 2)}</pre></details>
              </div>
              <div className="research-actions">
                <button className="btn primary" onClick={() => restore(r)}>继续研究</button>
                <button className="btn" onClick={() => exportFile('研究记录.json', r)}>导出</button>
              </div>
            </article>
          ))}
        </div>
      )}
    </>
  );
}

export default LibraryPage;
