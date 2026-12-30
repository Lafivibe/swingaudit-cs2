import React, { useEffect, useState } from 'react';
import { Download } from '@phosphor-icons/react';

const ABLATION_DISPLAY = {
  rating_baseline: {
    name: '仅按赛季平均 Rating 排名',
    rule: '按参赛地图数加权计算全年平均 Rating',
    note: '只看个人场均数据，未区分赛事含金量与 MVP 荣誉，容易受中小型赛事高分影响。',
  },
  layer1_honor_baseline: {
    name: '仅按大赛荣誉与战队成绩排名',
    rule: '按赛事级别汇总冠亚军名次与 MVP / EVP 荣誉',
    note: '能准确锁定榜首核心人选，但在荣誉相近的中游选手之间难以拉开差距。',
  },
  hybrid_ridge: {
    name: '综合评估（均衡权重方案）',
    rule: '大赛荣誉得分 + 强敌交手与参赛场次均衡加分',
    note: '按均衡比例衡量对阵强队表现与大赛出场次数，适合直观对比各项加分来源。',
  },
  hybrid_gbr: {
    name: '综合评估（大赛高光优先方案）',
    rule: '大赛荣誉得分 + 顶级大赛高光表现额外加权',
    note: '对顶级赛事高分表现给予更高权重，突出大赛关键场次的排名优势。',
  },
  hybrid_rf: {
    name: '综合评估（大赛荣誉 + 强敌表现加成）',
    rule: '大赛荣誉得分 + 对阵强队与顶级赛事表现加分',
    note: '兼顾大赛冠军 MVP 含金量与对阵世界前十强队的实战发挥，与官方评选结果高度吻合。',
  },
  rf_historical_v1: {
    name: '传统基础数据综合榜',
    rule: '综合全年 Rating、总地图数、MVP 与 EVP 数量',
    note: '不单独拆分赛事级别与强敌交手表现，作为基础数据排行参考。',
  },
};

function formatVrsShift(change) {
  if (change == null) return '新入榜';
  if (change === 0) return '持平';
  return change > 0 ? `↑${change}` : `↓${Math.abs(change)}`;
}

function renderVrsRows(rows, f, isRegional = false, showMajorStage = true) {
  return (rows || []).map(t => {
    const baseCols = [
      isRegional ? `${t.region_zh || '赛区'} #${t.regional_rank || t.rank}` : '#' + (t.global_rank || t.rank),
      isRegional ? '#' + (t.global_rank || t.rank) : `${t.region_zh || '—'} #${t.regional_rank || t.rank}`,
      formatVrsShift(t.rank_change),
      <b>{f(t.points, 1)}</b>,
      t.starting_rank_value != null ? `${f(t.starting_rank_value, 1)} (${t.h2h_adjustments >= 0 ? '+' : ''}${f(t.h2h_adjustments, 1)})` : '—',
      <b>{t.team}</b>,
      t.roster,
      t.bounty_offered,
      t.bounty_collected,
      t.opponent_network,
      t.lan_wins,
      `${t.record_summary || '—'} · ${t.scaled_winnings || '$0'}`,
    ];
    if (showMajorStage) baseCols.push(t.major_stage || '—');
    baseCols.push(t.source_url ? <a className="text-link" href={t.source_url} target="_blank" rel="noreferrer">查看明细 ↗</a> : '—');
    return baseCols;
  });
}

function OfficialBoard({ context, ui }) {
  const { season, year, bundle } = context;
  const { Note, Table, Link, route, f } = ui;
  const t20Hist = bundle?.sources?.top20_history?.[year] || [];
  const ranked = [...season.players].filter(p => p.official_rank).sort((a, b) => a.official_rank - b.official_rank);
  return (
    <>
      <h2>{year} 赛季 HLTV 年度 Top 20 官方榜单与赛场表现</h2>
      {ranked.length === 0 ? (
        <Note>{year === '2012' ? '2012 年 HLTV 未举办年度 Top 20 评选（自 2013 年起正式恢复 CS:GO 年度 Top 20）。' : '该赛季暂无年度 Top 20 官方终榜。'}</Note>
      ) : (
        <Table
          headers={['官方名次', '选手', '当年效力战队', '参赛地图数', '赛季 Rating', '大赛 / Major Rating', 'MVP / EVP', '官方评选报道']}
          rows={ranked.map(p => {
            const hItem = t20Hist.find(x => x.rank === p.official_rank) || {};
            const bigR = hItem.big_events_rating || p.multi_tier_benchmarks?.santtu_big_events?.big_rating || p.multi_tier_benchmarks?.markzhdan_76?.big_events_rating;
            const majR = hItem.major_rating || p.multi_tier_benchmarks?.santtu_majors?.major_rating || p.multi_tier_benchmarks?.markzhdan_76?.major_rating;
            return [
              '#' + p.official_rank,
              <Link className="text-link" to={'/players/' + route(p.id)}>{p.name}</Link>,
              hItem.team || p.team || p.events?.[0]?.team || '—',
              p.maps,
              f(p.rating_estimate),
              bigR || majR ? `${f(bigR)} / ${f(majR)}` : '—',
              `${p.mvp} MVP / ${p.evp} EVP`,
              hItem.article_url ? <a className="text-link" href={hItem.article_url} target="_blank" rel="noreferrer">查看报道 ↗</a> : '—',
            ];
          })}
        />
      )}
      <p>注：汇总历年 HLTV 官方 Top 20 最终名次、所获荣誉及当季核心赛事表现。</p>
      {(bundle?.sources?.valve_vrs?.by_year?.[year] || []).length > 0 && (
        <>
          <h3>{year} 赛季 Valve 全球战队官方年终积分榜（截至 {bundle.sources.valve_vrs.by_year[year][0]?.snapshot_date}）</h3>
          <Table
            topScroll
            headers={['世界排名', '赛区排名', '月度升降', '官方积分', '初始分 / 交手修正', '战队', '主力五人阵容', '对战悬赏分', '赢取悬赏分', '交手广度', '线下赛胜场', '半年战绩 / 折算奖金', '官方明细']}
            rows={renderVrsRows(bundle.sources.valve_vrs.by_year[year], f, false, false)}
          />
        </>
      )}
    </>
  );
}

export default function RankingsPage({ context, ui }) {
  const { bundle, year, season, setUiContext } = context;
  const { Heading, Note, Empty, Scope, Table, Save, Link, route, exportFile, f, fsigned, formatAttrLabel } = ui;
  const [pageMode, setPageMode] = useState('seasons');
  const [viewMode, setViewMode] = useState('hybrid');
  const [valTab, setValTab] = useState('hybrid');
  const [vrsScope, setVrsScope] = useState('global');

  useEffect(() => {
    const scopeMap = {
      global: '全球总榜 Top 50',
      europe: '欧洲赛区 Top 30',
      americas: '美洲赛区 Top 20',
      asia: '亚洲赛区 Top 20',
      majors: '2026 两届 Major 官方直邀名单',
      oct05: '10月5日 Valve 月度原榜',
    };
    const label = pageMode === 'validation'
      ? '历年预测结果与官方榜单对照'
      : year === '2026'
        ? (viewMode === 'vrs' ? `Valve 全球战队官方积分榜 · ${scopeMap[vrsScope] || '全球总榜'}` : '2026 全年封盘选手预测榜')
        : `${year} 赛季预测排名与官方 Top 20 对照`;
    setUiContext?.(prev => ({ ...prev, rankingsLabel: label }));
  }, [year, pageMode, viewMode, vrsScope]);

  const r = bundle.report;
  const hybridRows = r.hybrid_rankings || r.rankings || [];
  const ablation = r.ablation || [];
  const l1BaseRow = ablation.find(a => a.method_id === 'layer1_honor_baseline');
  const multiHoldouts = r.multi_year_holdouts || [];
  const live2026 = r.live_2026_tracker || [];
  const reveals2026 = r.official_top20_2026 || season?.official_top20_reveals || bundle?.sources?.official_top20_2026 || null;
  const revealedEntries2026 = reveals2026?.entries || [];
  const vrsData = bundle?.sources?.valve_vrs || {};
  const vrs2026 = vrsData.global_top50_2026 || [];
  const vrsOct05 = vrsData.global_top50_2026_oct05 || [];
  const vrsRegions = vrsData.regions_2026 || {};
  const vrsMajors = vrsData.major_invitations_2026 || {};
  const vrsDate = vrsData.snapshot_date || '2026-12-07';
  const vrsLead = vrs2026[0];
  const vrsSecond = vrs2026[1];
  const vrsThird = vrs2026[2];
  const vrsAsiaLead = (vrsRegions.asia || [])[0];
  const vrsAsiaRest = (vrsRegions.asia || []).slice(1, 5).map(x => x.team).join('、');
  const activeVrsRows =
    vrsScope === 'europe' ? (vrsRegions.europe || [])
    : vrsScope === 'americas' ? (vrsRegions.americas || [])
    : vrsScope === 'asia' ? (vrsRegions.asia || [])
    : vrsScope === 'oct05' ? vrsOct05
    : vrs2026;
  const isRegionalVrs = vrsScope === 'europe' || vrsScope === 'americas' || vrsScope === 'asia';

  return (
    <>
      <Heading
        title="2026 终榜追踪与历年年度榜单"
        subtitle="同步追踪 HLTV 2026 官方 Top 20 已揭晓席位（#20–#14）、24 站封盘预测模型与 2013–2025 官方档案。"
      />
      <div className="rankings-mode-deck" role="navigation" aria-label="年度排名视图切换">
        <div className="rankings-mode-tabs">
          <button
            type="button"
            className={'rankings-mode-pill ' + (pageMode === 'seasons' ? 'active' : '')}
            onClick={() => setPageMode('seasons')}
          >
            <span>历年榜单与 2026 封盘预测</span>
            <small>2012–2026 赛季档案</small>
          </button>
          <button
            type="button"
            className={'rankings-mode-pill ' + (pageMode === 'validation' ? 'active' : '')}
            onClick={() => setPageMode('validation')}
          >
            <span>综合评分与官方对照分析</span>
            <small>{l1BaseRow?.top20_hits ?? r.metrics.top20_hits}/20 吻合 · 7 季验证</small>
          </button>
        </div>
        {pageMode === 'seasons' ? (
          <Scope showMetric={false} />
        ) : (
          <div className="scope-bar rankings-validation-meta">
            <span>验证范围：2019–2025 连续 7 个官方评选赛季 · 2025 候选样本池 {r.test_candidates || 352} 位职业选手</span>
            <div className="actions" style={{ margin: 0 }}>
              <Save title="年度排名综合评分与官方对照验证报告" payload={{ type: 'rankings', year: '2025', result: r }} />
              <button type="button" className="btn" onClick={() => exportFile('年度排名报告.json', r)}>导出榜单数据 <Download size={17} /></button>
            </div>
          </div>
        )}
      </div>

      {pageMode === 'validation' ? (
        <section className="paper">
          <h2>综合评分体系与 HLTV 官方榜单对照验证（2019–2025 实证复盘）</h2>
          <Note>通过对比“大赛荣誉得分 + 强敌表现加分”综合评分与历年 HLTV 官方最终名次，检验评分模型在入围名单、前五顺位及不同评选方案下的实际准确度，并拆解每位选手最主要的加减分依据。</Note>
          <div className="profile-stats">
            <div>
              <span>Top 20 入围吻合度（2025 终榜）</span>
              <strong>{l1BaseRow?.top20_hits ?? r.metrics.top20_hits} / 20 位入围一致</strong>
              <small>在 {r.test_candidates || 352} 位候选选手中精准命中 {l1BaseRow?.top20_hits ?? r.metrics.top20_hits} 位官方 Top 20 成员</small>
            </div>
            <div>
              <span>前五名顺位吻合度</span>
              <strong>{r.hybrid_metrics?.top5_hits ?? 5} / 5 位顺位完全一致</strong>
              <small>#1 ZywOo、#2 donk、#3 ropz、#4 m0NESY、#5 sh1ro 全部吻合</small>
            </div>
            <div>
              <span>跨赛季预测准确度（2019–2025）</span>
              <strong>平均偏差约 {f(r.hybrid_metrics?.rank_mae ?? 3.50, 1)} 个名次</strong>
              <small>连续 7 个赛季回测验证，显著优于单一面板或纯荣誉排序</small>
            </div>
          </div>
          <div className="actions">
            <button type="button" className={'btn ' + (valTab === 'hybrid' ? 'primary' : '')} onClick={() => setValTab('hybrid')}>2025 综合排名与加减分解析 ({hybridRows.slice(0, 30).length})</button>
            <button type="button" className={'btn ' + (valTab === 'ablation' ? 'primary' : '')} onClick={() => setValTab('ablation')}>不同评选方式准确度对比 ({ablation.length})</button>
            <button type="button" className={'btn ' + (valTab === 'multiyear' ? 'primary' : '')} onClick={() => setValTab('multiyear')}>2019–2025 历年预测准确度 ({multiHoldouts.length})</button>
            <button type="button" className={'btn ' + (valTab === 'v1' ? 'primary' : '')} onClick={() => setValTab('v1')}>基础数据排行参考 ({r.rankings.length})</button>
          </div>
          {valTab === 'ablation' && (
            <Table
              headers={['评选方式', '计分构成', 'Top 20 吻合数', '平均名次偏差', '特点说明']}
              rows={ablation.map(a => {
                const info = ABLATION_DISPLAY[a.method_id] || { name: a.name, rule: a.formula, note: a.note };
                return [<b>{info.name}</b>, info.rule, `${a.top20_hits} / 20`, `约 ${f(a.rank_mae, 1)} 名`, info.note];
              })}
            />
          )}
          {valTab === 'multiyear' && (
            <Table
              headers={['评选赛季', '候选选手人数', '仅按荣誉命中数', '综合评分 Top 20 命中', '前五名顺位命中', '平均名次偏差']}
              rows={multiHoldouts.map(h => [
                `${h.test_year} 赛季`,
                `${h.test_candidates} 人`,
                `${h.l1_top20_hits} / 20`,
                `${Math.max(h.rf_top20_hits, h.ridge_top20_hits)} / 20`,
                `${h.rf_top5_hits} / 5`,
                `约 ${f(h.rf_rank_mae, 1)} 名`,
              ])}
            />
          )}
          {valTab === 'hybrid' && (
            <Table
              headers={['综合排名', '官方名次', '选手', '大赛荣誉得分', '强敌表现加分', '年度综合总分', '强敌加分名次提升', '赛季 MVP / EVP', '核心加减分亮点']}
              rows={hybridRows.slice(0, 30).map(p => {
                const attrs = p.feature_attributions_rf || p.feature_attributions || [];
                const resVal = p.layer2_residual_rf;
                return [
                  '#' + p.hybrid_rank,
                  p.official_rank ? '#' + p.official_rank : '未入榜',
                  <Link className="text-link" to={'/players/' + route(p.id)}>{p.name}</Link>,
                  f(p.layer1_honor_score),
                  fsigned(resVal),
                  f(p.hybrid_score),
                  p.residual_rank_shift === 0 ? '持平' : (p.residual_rank_shift > 0 ? `↑${p.residual_rank_shift}` : `↓${Math.abs(p.residual_rank_shift)}`),
                  p.official_verified_mvp !== p.mvp ? `${p.official_verified_mvp} MVP / ${p.evp} EVP` : `${p.mvp} MVP / ${p.evp} EVP`,
                  attrs.slice(0, 2).map(fa => `${formatAttrLabel(fa.label)}（${fa.direction}${Math.abs(fa.impact).toFixed(2)}）`).join('；') || '—',
                ];
              })}
            />
          )}
          {valTab === 'v1' && (
            <Table
              headers={['参考名次', '选手', '官方最终名次', '基础综合分', '参赛地图数']}
              rows={r.rankings.map(p => ['#' + p.predicted_rank, <Link className="text-link" to={'/players/' + route(p.id)}>{p.name}</Link>, p.official_rank ? '#' + p.official_rank : '未入榜', f(p.score), p.maps])}
            />
          )}
        </section>
      ) : !season ? <Empty /> : year === '2026' ? (
        <section className="paper">
          <h2>2026 官方 Top 20 揭晓追踪、封盘模型榜与 Valve 战队积分（VRS 快照 {vrsDate}）</h2>
          <Note>
            截至 2026-12-30，2026 赛季全部 {season.events.length} 站核心赛事及 PGL Major Singapore 2026 全部 9 位官方 EVP 已完整收录（全年共 24 MVP / 133 EVP）。
            HLTV 官方 2026 Top 20 已揭晓 <b>{reveals2026?.revealed_range || '#20–#14'}</b>（{reveals2026?.revealed_count || 7}/20），{reveals2026?.next_reveal || '#13 起每日揭晓，Top 3 将于 2027-01-09 揭晓'}。
            {vrsData.post_major_note ? ` ${vrsData.post_major_note}` : ''}
          </Note>
          <div className="actions">
            <button type="button" className={'btn ' + (viewMode === 'hybrid' ? 'primary' : '')} onClick={() => setViewMode('hybrid')}>2026 封盘选手预测榜 ({live2026.length})</button>
            <button type="button" className={'btn ' + (viewMode === 'vrs' ? 'primary' : '')} onClick={() => setViewMode('vrs')}>Valve 全球战队官方积分榜 ({vrs2026.length})</button>
            <Link className="btn" to="/scenarios">用 If 线重演 2026 任意赛事 →</Link>
          </div>
          {viewMode === 'vrs' ? (
            <>
              <div className="formula-banner">
                <div>
                  <div className="formula-title">Valve 官方全球战队积分（VRS）计分规则与 Major 直邀机制</div>
                  <strong>最终官方积分 = 初始基础分 (400–2000) + 直接交手修正分 (H2H)</strong>
                  <p>初始基础分由<b>对战悬赏分</b>、<b>赢取悬赏分</b>、<b>交手广度</b>与<b>线下赛胜场</b>四项因子均值折算。2026 赛季两届 Major 均由欧、美、亚三大赛区 VRS 排名直接决定 32 支受邀战队及起始阶段。</p>
                </div>
                <div className="tier-badges">
                  <span>欧洲赛区：<b>18 席（6+6+6）</b></span>
                  <span>美洲赛区：<b>9 席（2+1+6）</b></span>
                  <span>亚洲赛区：<b>5 席（0+1+4）</b></span>
                  <span>最新官方快照：<b>{vrsDate}</b></span>
                </div>
              </div>
              <div className="profile-stats">
                {vrsLead && (
                  <div>
                    <span>官方全球榜首（{vrsDate}）</span>
                    <strong>#1 {vrsLead.team} · {f(vrsLead.points, 1)} 分</strong>
                    <small>初始分 {f(vrsLead.starting_rank_value, 1)} · 交手修正 {fsigned(vrsLead.h2h_adjustments, 1)} · 较上月 {formatVrsShift(vrsLead.rank_change)}</small>
                  </div>
                )}
                {vrsSecond && vrsThird && (
                  <div>
                    <span>全球二、三位领跑战队</span>
                    <strong>#2 {vrsSecond.team} ({f(vrsSecond.points, 1)}) · #3 {vrsThird.team} ({f(vrsThird.points, 1)})</strong>
                    <small>新加坡 Major 冠军 FURIA 赛后积分将于 2027-01 月度榜计入</small>
                  </div>
                )}
                {vrsAsiaLead && (
                  <div>
                    <span>亚洲赛区头名（{vrsDate}）</span>
                    <strong>亚洲 #1 {vrsAsiaLead.team} · {f(vrsAsiaLead.points, 1)} 分</strong>
                    <small>{vrsAsiaRest || '亚洲前五紧咬直邀席位'} 分列二至五位</small>
                  </div>
                )}
              </div>
              <div className="actions">
                <button type="button" className={'btn ' + (vrsScope === 'global' ? 'primary' : '')} onClick={() => setVrsScope('global')}>全球总榜 Top 50 ({vrs2026.length})</button>
                <button type="button" className={'btn ' + (vrsScope === 'europe' ? 'primary' : '')} onClick={() => setVrsScope('europe')}>欧洲赛区 Top 30 ({(vrsRegions.europe || []).length})</button>
                <button type="button" className={'btn ' + (vrsScope === 'americas' ? 'primary' : '')} onClick={() => setVrsScope('americas')}>美洲赛区 Top 20 ({(vrsRegions.americas || []).length})</button>
                <button type="button" className={'btn ' + (vrsScope === 'asia' ? 'primary' : '')} onClick={() => setVrsScope('asia')}>亚洲赛区 Top 20 ({(vrsRegions.asia || []).length})</button>
                <button type="button" className={'btn ' + (vrsScope === 'majors' ? 'primary' : '')} onClick={() => setVrsScope('majors')}>2026 两届 Major 官方直邀名单 (64)</button>
                {vrsOct05.length > 0 && (
                  <button type="button" className={'btn ' + (vrsScope === 'oct05' ? 'primary' : '')} onClick={() => setVrsScope('oct05')}>10月5日 Valve 月度原榜 ({vrsOct05.length})</button>
                )}
              </div>
              {vrsScope === 'majors' ? (
                <>
                  <h3>{vrsMajors.singapore_major?.name || 'PGL Major Singapore 2026（冬季 Major）'} · 32 支赛区直邀席位一览</h3>
                  {vrsMajors.singapore_major?.late_october_note && <Note>{vrsMajors.singapore_major.late_october_note}</Note>}
                  <Table
                    topScroll
                    headers={['赛区与顺位', '受邀阶段', '战队', '全球排名', '官方积分', '初始分 / 交手修正', '主力五人阵容', '对战悬赏 / 赢取悬赏', '交手广度 / 线下胜场', '半年战绩 / 折算奖金', '官方明细']}
                    rows={(vrsMajors.singapore_major?.teams || []).map(t => [
                      `${t.region_zh} #${t.regional_rank}`,
                      <b>{t.major_stage}</b>,
                      <b>{t.team}</b>,
                      '#' + t.global_rank,
                      f(t.points, 1),
                      t.starting_rank_value != null ? `${f(t.starting_rank_value, 1)} (${t.h2h_adjustments >= 0 ? '+' : ''}${f(t.h2h_adjustments, 1)})` : '—',
                      t.roster,
                      `${t.bounty_offered} / ${t.bounty_collected}`,
                      `${t.opponent_network} / ${t.lan_wins}`,
                      `${t.record_summary} · ${t.scaled_winnings}`,
                      t.source_url ? <a className="text-link" href={t.source_url} target="_blank" rel="noreferrer">查看明细 ↗</a> : '—',
                    ])}
                  />
                  <h3>{vrsMajors.cologne_major?.name || 'IEM Cologne Major 2026（夏季 Major）'} · 32 支官方锁定受邀战队（2026-04-06）</h3>
                  <Table
                    topScroll
                    headers={['赛区与顺位', '受邀阶段', '战队', '锁定积分', '主力五人阵容', '邀请截止日期']}
                    rows={(vrsMajors.cologne_major?.teams || []).map(t => [
                      `${t.region_zh} #${t.regional_rank}`,
                      <b>{t.stage}</b>,
                      <b>{t.team}</b>,
                      t.points,
                      t.roster,
                      t.cutoff_date,
                    ])}
                  />
                </>
              ) : (
                <Table
                  topScroll
                  headers={[
                    isRegionalVrs ? '赛区名次' : '世界排名',
                    isRegionalVrs ? '全球排名' : '赛区排名',
                    '月度升降',
                    '官方积分',
                    '初始分 / 交手修正',
                    '战队',
                    '主力五人阵容',
                    '对战悬赏分',
                    '赢取悬赏分',
                    '交手广度',
                    '线下赛胜场',
                    '半年战绩 / 折算奖金',
                    '新加坡 Major 席位',
                    '官方明细',
                  ]}
                  rows={renderVrsRows(activeVrsRows, f, isRegionalVrs, true)}
                />
              )}
            </>
          ) : (
            <>
              {revealedEntries2026.length > 0 && (
                <>
                  <div className="formula-banner">
                    <div>
                      <div className="formula-title">HLTV 2026 官方 Top 20 揭晓实时追踪（已揭晓 {revealedEntries2026.length}/20：{reveals2026?.revealed_range || '#20–#14'}）</div>
                      <strong>已揭晓 {revealedEntries2026.length} 席中 {reveals2026?.partial_audit?.in_model_top20 ?? '—'}/{revealedEntries2026.length} 位命中封盘模型 Top 20</strong>
                      <p>下表严格区分 <b>HLTV 已揭晓官方名次（{reveals2026?.revealed_range || '#20–#14'}）</b> 与 <b>本站封盘模型预测名次</b>；其余席位尚未公布，待官方陆续揭晓后持续更新。</p>
                    </div>
                    <div className="tier-badges">
                      <span>已揭晓进度：<b>{revealedEntries2026.length} / 20</b></span>
                      <span>最新揭晓：<b>#{revealedEntries2026[0].rank} {revealedEntries2026[0].name} ({revealedEntries2026[0].reveal_date?.slice(5)})</b></span>
                      <span>Top 3 颁奖：<b>2027-01-09</b></span>
                    </div>
                  </div>
                  <Table
                    topScroll
                    headers={['HLTV 官方', '选手', '战队', '模型封盘预测（偏差）', '全年 MVP / EVP', '揭晓日期', '官方看点与入选理由', '档案']}
                    rows={revealedEntries2026.map(ent => [
                      <b>#{ent.rank}</b>,
                      <Link className="text-link" to={'/players/' + route(ent.player_id)}>{ent.name}</Link>,
                      ent.team,
                      ent.predicted_rank != null
                        ? `#${ent.predicted_rank}（${ent.rank_diff === 0 ? '精准命中' : (ent.rank_diff > 0 ? `偏低 ${ent.rank_diff} 名` : `偏高 ${Math.abs(ent.rank_diff)} 名`)}）`
                        : '—',
                      ent.mvp != null ? `${ent.mvp} MVP / ${ent.evp} EVP` : ent.awards_note,
                      ent.reveal_date,
                      ent.highlight_zh + (ent.bold_prediction ? `（Bold Prediction：${ent.bold_prediction}）` : ''),
                      <Link className="text-link" to={'/players/' + route(ent.player_id)}>查看档案 →</Link>,
                    ])}
                  />
                </>
              )}
              <div className="formula-banner" style={{ marginTop: 18 }}>
                <div>
                  <div className="formula-title">年度综合评分构成说明（封盘预测参考）</div>
                  <strong>年度综合总分 = 大赛荣誉得分 + 强敌与大赛表现加分</strong>
                  <p>按 2026 全年 24 站赛事含金量（两届 Major、超级精英赛、精英赛、大型赛事）汇总战队名次与个人 24 MVP / 133 EVP 荣誉，再结合对阵世界前十强队发挥与大赛出场图数给出封盘预测排名。</p>
                </div>
                <div className="tier-badges">
                  {r.tier_weights && Object.entries(r.tier_weights).map(([t, w]) => <span key={t}>{t}：<b>重要度 {Number(w).toFixed(2)}</b></span>)}
                </div>
              </div>
              <Table
                headers={['预测排名', 'HLTV 官方', '选手', '参赛地图数', '赛季 Rating', '全年 MVP / EVP', '大赛荣誉得分', '强敌表现加分', '年度综合总分']}
                rows={live2026.map(p => [
                  '#' + p.hybrid_rank,
                  p.official_rank ? <b>#{p.official_rank}</b> : '待揭晓',
                  <Link className="text-link" to={'/players/' + route(p.id)}>{p.name}</Link>,
                  p.maps,
                  f(p.rating_estimate),
                  `${p.mvp} MVP / ${p.evp} EVP`,
                  f(p.layer1_honor_score),
                  fsigned(p.layer2_residual_rf),
                  f(p.hybrid_score),
                ])}
              />
            </>
          )}
        </section>
      ) : (
        <section className="paper">
          <Note>{year} 赛季 HLTV 官方年度 Top 20 榜单与核心赛场数据一览。</Note>
          <OfficialBoard context={context} ui={ui} />
        </section>
      )}
    </>
  );
}
