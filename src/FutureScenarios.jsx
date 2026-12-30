import React, { useEffect, useMemo, useRef, useState } from 'react';
import './scenarios.css';

const TIER_FILTERS = ['全部', 'Major', '超级精英赛', '精英赛', '大型赛事'];
const PLACES = ['未设定', '冠军', '亚军', '四强', '八强', '小组淘汰'];
const SUPPORTED_YEARS = ['2026', '2025', '2024'];

function seedPlayersFromMeta(meta) {
  if (!meta) return [];
  const source = meta.actual_players?.length
    ? meta.actual_players.slice(0, 6)
    : (meta.eligible_players || []).slice(0, 5);
  return source.map(p => ({
    player_id: p.player_id,
    rating: p.rating != null ? Number(p.rating).toFixed(2) : Number(p.actual_rating ?? p.baseline_rating ?? 1.05).toFixed(2),
    maps: String(p.maps ?? p.actual_maps ?? 12),
    team: p.team || '',
    team_place: p.team_place || p.actual_team_place || '未设定',
    evp: (p.award || p.actual_award) === 'EVP',
  }));
}

function seedEventFromMeta(meta) {
  const players = seedPlayersFromMeta(meta);
  const actualMvp = meta?.actual_mvp_id && players.some(p => p.player_id === meta.actual_mvp_id)
    ? meta.actual_mvp_id
    : '';
  return {
    event_id: meta.id,
    mvp_player: actualMvp,
    players,
  };
}

export default function FutureScenarios({ context, ui }) {
  const { year, setYear, restored, setPrompt, setVerifyPrompt } = context;
  const { Heading, Note, Table, Save, api, exportFile, f } = ui;
  const replayYear = SUPPORTED_YEARS.includes(year) ? year : '2026';
  const saved = restored?.mode === 'season_replay' && restored?.year === replayYear ? restored : null;

  const [catalog, setCatalog] = useState(null);
  const [events, setEvents] = useState([]);
  const [active, setActive] = useState(0);
  const [tierFilter, setTierFilter] = useState('全部');
  const [searchText, setSearchText] = useState('');
  const [onlyChanged, setOnlyChanged] = useState(false);
  const [addPlayerId, setAddPlayerId] = useState('');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const req = useRef(null);

  useEffect(() => {
    const c = new AbortController();
    setCatalog(null);
    setResult(null);
    setError('');
    api(`season-events?year=${encodeURIComponent(replayYear)}`, undefined, c.signal)
      .then(data => {
        setCatalog(data);
        const byId = Object.fromEntries((data.events || []).map(e => [e.id, e]));
        if (saved?.events?.length) {
          const validSaved = saved.events.filter(e => byId[e.event_id]);
          if (validSaved.length) {
            setEvents(validSaved);
            setActive(0);
            if (saved.result) setResult(saved.result);
            return;
          }
        }
        const defaultEv =
          byId['pgl-major-singapore-2026']
          || byId['iem-cologne-major-2026']
          || data.events?.[data.events.length - 1];
        setEvents(defaultEv ? [seedEventFromMeta(defaultEv)] : []);
        setActive(0);
      })
      .catch(e => {
        if (e.name !== 'AbortError') setError(e.message || '读取赛事目录失败');
      });
    return () => { c.abort(); req.current?.abort(); };
  }, [replayYear]);

  const eventMap = useMemo(
    () => Object.fromEntries((catalog?.events || []).map(e => [e.id, e])),
    [catalog]
  );

  const filteredCatalogEvents = useMemo(() => {
    const list = catalog?.events || [];
    const q = searchText.trim().toLowerCase();
    return list.filter(e => {
      if (tierFilter !== '全部' && e.tier !== tierFilter) return false;
      if (!q) return true;
      return `${e.name} ${e.name_zh} ${e.actual_winner} ${e.actual_mvp_name}`.toLowerCase().includes(q);
    });
  }, [catalog, tierFilter, searchText]);

  const current = events[active] || null;
  const currentMeta = current ? eventMap[current.event_id] : null;
  const eligibleMap = useMemo(
    () => Object.fromEntries((currentMeta?.eligible_players || []).map(p => [p.player_id, p])),
    [currentMeta]
  );
  const addablePlayers = useMemo(() => {
    if (!current || !currentMeta) return [];
    const selectedSet = new Set(current.players.map(p => p.player_id));
    return (currentMeta.eligible_players || []).filter(p => !selectedSet.has(p.player_id));
  }, [current, currentMeta]);

  useEffect(() => {
    if (!addablePlayers.some(p => p.player_id === addPlayerId)) {
      setAddPlayerId(addablePlayers[0]?.player_id || '');
    }
  }, [addablePlayers, addPlayerId]);

  useEffect(() => {
    context.setUiContext?.(prev => ({
      ...prev,
      scenarioEvent: currentMeta?.name || '',
      scenarioMvp: eligibleMap[current?.mvp_player]?.name || current?.mvp_player || '',
      scenarioPlayers: (current?.players || [])
        .slice(0, 4)
        .map(p => `${eligibleMap[p.player_id]?.name || p.player_id}(Rating ${p.rating}, ${p.maps}图)`)
        .join('、'),
    }));
  }, [replayYear, active, events, catalog]);

  function resetResult() {
    req.current?.abort();
    req.current = null;
    setResult(null);
    setError('');
    setBusy(false);
  }

  function updateEvents(next, nextActive = active) {
    resetResult();
    setEvents(next);
    setActive(Math.max(0, Math.min(nextActive, next.length - 1)));
  }

  function toggleEventInQueue(meta) {
    const idx = events.findIndex(e => e.event_id === meta.id);
    if (idx >= 0) {
      setActive(idx);
      return;
    }
    if (events.length >= 12) return;
    updateEvents([...events, seedEventFromMeta(meta)], events.length);
  }

  function removeEventAt(idx) {
    if (events.length <= 1) return;
    const next = events.filter((_, i) => i !== idx);
    updateEvents(next, Math.max(0, Math.min(active, next.length - 1)));
  }

  function restoreCurrentReal() {
    if (!currentMeta) return;
    const next = events.map((e, i) => (i === active ? seedEventFromMeta(currentMeta) : e));
    updateEvents(next, active);
  }

  function patchCurrentEvent(patch) {
    const next = events.map((e, i) => (i === active ? { ...e, ...patch } : e));
    updateEvents(next, active);
  }

  function patchPlayer(index, patch) {
    if (!current) return;
    const targetTeam = (current.players[index]?.team || '').toLowerCase();
    const nextPlayers = current.players.map((p, i) => {
      if (i === index) return { ...p, ...patch };
      if (patch.team_place !== undefined && targetTeam && (p.team || '').toLowerCase() === targetTeam) {
        return { ...p, team_place: patch.team_place };
      }
      return p;
    });
    patchCurrentEvent({ players: nextPlayers });
  }

  function addEligiblePlayer() {
    if (!addPlayerId || !current || !eligibleMap[addPlayerId]) return;
    if (current.players.some(p => p.player_id === addPlayerId)) return;
    const ep = eligibleMap[addPlayerId];
    const row = {
      player_id: ep.player_id,
      rating: Number(ep.actual_rating ?? ep.baseline_rating ?? 1.05).toFixed(2),
      maps: String(ep.actual_maps ?? 12),
      team: ep.team || '',
      team_place: ep.actual_team_place || '未设定',
      evp: ep.actual_award === 'EVP',
    };
    patchCurrentEvent({ players: [...current.players, row] });
  }

  async function runSimulation(overrideEvents = null) {
    const targetEvents = overrideEvents || events;
    if (!targetEvents.length) return;
    resetResult();
    const c = new AbortController();
    req.current = c;
    setBusy(true);
    try {
      const payload = {
        mode: 'season_replay',
        year: replayYear,
        events: targetEvents.map(ev => ({
          event_id: ev.event_id,
          mvp_player: ev.mvp_player || '',
          players: ev.players.map(p => ({
            player_id: p.player_id,
            rating: p.rating === '' ? null : Number(p.rating),
            maps: p.maps === '' ? null : Number(p.maps),
            team: p.team || '',
            team_place: p.team_place || '未设定',
            evp: Boolean(p.evp),
          })),
        })),
      };
      const response = await api('scenarios', payload, c.signal);
      if (req.current === c) setResult(response);
    } catch (err) {
      if (err.name !== 'AbortError' && req.current === c) setError(err.message || '推演失败');
    } finally {
      if (req.current === c) setBusy(false);
    }
  }

  function applyPreset(preset) {
    const seeded = preset.events.map(ev => ({
      event_id: ev.event_id,
      mvp_player: ev.mvp_player || '',
      players: ev.players.map(p => ({
        player_id: p.player_id,
        rating: Number(p.rating).toFixed(2),
        maps: String(p.maps),
        team: p.team || '',
        team_place: p.team_place || '未设定',
        evp: Boolean(p.evp),
      })),
    }));
    setEvents(seeded);
    setActive(0);
    runSimulation(seeded);
  }

  const delta = n => (n > 0 ? `+${f(n, 3)}` : f(n, 3));
  const displayedRows = useMemo(() => {
    if (!result?.rows) return [];
    return onlyChanged
      ? result.rows.filter(r => r.change !== 0 || r.score_delta !== 0 || r.touched)
      : result.rows;
  }, [result, onlyChanged]);

  return (
    <>
      <Heading
        title={`If 线推演：重演 ${replayYear} 任意赛事，改写年度结局`}
        subtitle={
          replayYear === '2026'
            ? '2026 全年 24 站核心赛事已于 12 月 13 日（PGL Major Singapore）全部收官。选择任意 1–12 站已打赛事改写冠军、MVP 与选手发挥，实时对比真实 2026 终榜与 If 线终榜。'
            : `选择 ${replayYear} 赛季任意已完赛赛事进行反事实复盘改写，观察不同赛果下的年度排名变动。`
        }
      />

      <div className="scope-bar future-scope">
        <label>
          复盘赛季
          <select
            aria-label="研究年份"
            value={replayYear}
            onChange={e => setYear(e.target.value)}
          >
            {SUPPORTED_YEARS.map(y => (
              <option key={y} value={y}>{y} 赛季</option>
            ))}
          </select>
        </label>
        <span>
          {catalog
            ? `已收录 ${catalog.total_events} 站完赛记录 · 截至 ${catalog.as_of}`
            : '正在加载全年赛事目录…'}
        </span>
      </div>

      {error && <p role="alert" className="error">{error}</p>}

      {!catalog ? (
        <section className="paper">
          <p>正在加载 {replayYear} 全年赛事与真实基线…</p>
          {error && <button className="btn" onClick={() => location.reload()}>重新加载</button>}
        </section>
      ) : (
        <section className="paper future-paper">
          {restored?.type === 'scenario' && restored?.mode !== 'season_replay' && (
            <Note>这份历史收藏来自旧版“未来赛程”模式。2026 赛季现已全部完赛，请在下方选择任意 2026 赛事重新运行复盘推演。</Note>
          )}

          {catalog.presets?.length > 0 && (
            <div className="replay-presets">
              <div className="future-event-head" style={{ marginTop: 0 }}>
                <h3>一键热门 2026 If 线预设</h3>
                <span className="future-caption" style={{ margin: 0 }}>点击即可载入对应改写并立即计算终榜变化</span>
              </div>
              <div className="replay-preset-grid">
                {catalog.presets.map(preset => (
                  <button
                    key={preset.id}
                    type="button"
                    className="replay-preset-card"
                    disabled={busy}
                    onClick={() => applyPreset(preset)}
                  >
                    <strong>{preset.title}</strong>
                    <small>{preset.summary}</small>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="replay-picker">
            <div className="future-event-head">
              <h3>01 / 选择要改写的 {replayYear} 已完赛赛事（已选 {events.length} / 12 站）</h3>
              <input
                type="search"
                className="replay-search"
                aria-label="筛选赛事"
                placeholder="搜索赛事名、冠军队或 MVP…"
                value={searchText}
                onChange={e => setSearchText(e.target.value)}
              />
            </div>

            <div className="replay-tier-pills" role="group" aria-label="按赛事级别筛选">
              {TIER_FILTERS.map(t => (
                <button
                  key={t}
                  type="button"
                  className={'replay-pill ' + (tierFilter === t ? 'active' : '')}
                  onClick={() => setTierFilter(t)}
                >
                  {t}
                </button>
              ))}
            </div>

            <div className="replay-event-grid" aria-label="全年已完赛赛事列表">
              {filteredCatalogEvents.map(ev => {
                const queuedIdx = events.findIndex(x => x.event_id === ev.id);
                const isSelected = queuedIdx === active;
                return (
                  <button
                    key={ev.id}
                    type="button"
                    className={'replay-event-card ' + (queuedIdx >= 0 ? 'queued ' : '') + (isSelected ? 'active' : '')}
                    onClick={() => toggleEventInQueue(ev)}
                  >
                    <div className="replay-event-top">
                      <span className="replay-tier-tag">{ev.tier} · {ev.weight_label}</span>
                      <span className="replay-date">{ev.period_start?.slice(5)}</span>
                    </div>
                    <b>{ev.name_zh || ev.name}</b>
                    <small className="replay-event-en">{ev.name}</small>
                    <div className="replay-event-meta">
                      <span>冠军 {ev.actual_winner || '—'}</span>
                      <span>MVP {ev.actual_mvp_name || '—'}</span>
                    </div>
                    <span className="replay-event-state">
                      {isSelected ? '正在编辑' : queuedIdx >= 0 ? `队列 #${queuedIdx + 1}` : '＋ 加入改写'}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {events.length > 0 && (
            <div className="future-stations" aria-label="已选改写赛事队列">
              {events.map((ev, i) => {
                const meta = eventMap[ev.event_id];
                const mvpName = (meta?.eligible_players || []).find(p => p.player_id === ev.mvp_player)?.name || '未设定';
                return (
                  <button
                    type="button"
                    key={ev.event_id}
                    className={'future-station ' + (i === active ? 'selected' : '')}
                    aria-pressed={i === active}
                    onClick={() => setActive(i)}
                  >
                    <span>{String(i + 1).padStart(2, '0')}</span>
                    {meta?.name_zh || meta?.name || ev.event_id}
                    <small>{ev.players.length} 位选手 · If 线 MVP {mvpName}</small>
                  </button>
                );
              })}
            </div>
          )}

          {current && currentMeta && (
            <form onSubmit={e => { e.preventDefault(); runSimulation(); }}>
              <div className="future-event-head">
                <div>
                  <h3>02 / 改写本站赛果：{currentMeta.name}</h3>
                  <p className="future-caption" style={{ margin: '6px 0 0' }}>
                    {currentMeta.period_start} — {currentMeta.period_end} · {currentMeta.tier}（权重 {currentMeta.weight_label}）·
                    真实冠军 <b>{currentMeta.actual_winner || '—'}</b> · 真实 MVP <b>{currentMeta.actual_mvp_name || '—'}</b>
                    {currentMeta.official_evp_pending && ' · 注：截至 2026-12-17 本站官方 EVP 尚未公布'}
                    {currentMeta.source_url && (
                      <> · <a href={currentMeta.source_url} target="_blank" rel="noreferrer">赛事档案 ↗</a></>
                    )}
                  </p>
                </div>
                <div className="replay-head-actions">
                  <button type="button" className="btn" onClick={restoreCurrentReal}>恢复本站真实赛果</button>
                  {events.length > 1 && (
                    <button type="button" className="text-link" onClick={() => removeEventAt(active)}>移除本站</button>
                  )}
                </div>
              </div>

              <div className="replay-add-bar">
                <select
                  aria-label="添加本站其他参赛选手"
                  value={addPlayerId}
                  onChange={e => setAddPlayerId(e.target.value)}
                  disabled={!addablePlayers.length}
                >
                  {addablePlayers.length === 0 ? (
                    <option value="">本站全部已收录选手已在列表中</option>
                  ) : (
                    addablePlayers.map(p => (
                      <option key={p.player_id} value={p.player_id}>
                        {p.name}（{p.team || '未知战队'} · {p.in_actual_stats ? `实测 ${f(p.actual_rating)}` : `赛季均值 ${f(p.baseline_rating)}`}）
                      </option>
                    ))
                  )}
                </select>
                <button
                  type="button"
                  className="btn"
                  disabled={!addPlayerId}
                  onClick={addEligiblePlayer}
                >
                  ＋ 添加参赛选手（池共 {currentMeta.eligible_players.length} 人）
                </button>
              </div>

              <div className="future-player-scroll">
                <table className="future-player-table">
                  <thead>
                    <tr>
                      <th>选手与真实基线</th>
                      <th>If 线 Rating</th>
                      <th>图数</th>
                      <th>战队与名次（同队联动）</th>
                      <th>EVP</th>
                      <th><span className="sr-only">操作</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {current.players.map((p, i) => {
                      const ep = eligibleMap[p.player_id];
                      return (
                        <tr key={p.player_id}>
                          <td>
                            <strong>{ep?.name || p.player_id}</strong>
                            <small>
                              {ep?.in_actual_stats
                                ? `真实 ${f(ep.actual_rating)} · ${ep.actual_maps}图 · ${ep.actual_team_place}${ep.actual_award !== '无' ? ` · ${ep.actual_award}` : ''}`
                                : `参赛名单成员 · 赛季均值 ${f(ep?.baseline_rating)}`}
                            </small>
                          </td>
                          <td>
                            <input
                              aria-label={`Rating ${i + 1}`}
                              required
                              type="number"
                              min="0"
                              max="3"
                              step="0.01"
                              value={p.rating}
                              onChange={e => patchPlayer(i, { rating: e.target.value })}
                            />
                          </td>
                          <td>
                            <input
                              aria-label={`图数 ${i + 1}`}
                              required
                              type="number"
                              min="1"
                              max="50"
                              step="1"
                              value={p.maps}
                              onChange={e => patchPlayer(i, { maps: e.target.value })}
                            />
                          </td>
                          <td>
                            <div className="future-team">
                              <span className="future-team-name">{p.team || '暂未收录'}</span>
                              <select
                                aria-label={`队伍成绩 ${i + 1}`}
                                disabled={!p.team}
                                value={p.team_place}
                                onChange={e => patchPlayer(i, { team_place: e.target.value })}
                              >
                                {PLACES.map(pl => <option key={pl} value={pl}>{pl}</option>)}
                              </select>
                            </div>
                          </td>
                          <td>
                            <input
                              aria-label={`EVP ${i + 1}`}
                              type="checkbox"
                              disabled={current.mvp_player === p.player_id}
                              checked={current.mvp_player !== p.player_id && p.evp}
                              onChange={e => patchPlayer(i, { evp: e.target.checked })}
                            />
                          </td>
                          <td>
                            <button
                              type="button"
                              className="text-link"
                              disabled={current.players.length <= 1}
                              onClick={() => patchCurrentEvent({
                                players: current.players.filter((_, j) => j !== i),
                                mvp_player: current.mvp_player === p.player_id ? '' : current.mvp_player,
                              })}
                            >
                              移除
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div className="future-mvp">
                <div>
                  <h3>03 / 设定本站 If 线 MVP</h3>
                  <p>若将 MVP 改给新选手，原真实 MVP（{currentMeta.actual_mvp_name || '无'}）会自动取消，避免单站双 MVP。</p>
                </div>
                <label className="field">
                  If 线 MVP 得主
                  <select
                    aria-label="假设 MVP 得主"
                    value={current.mvp_player}
                    onChange={e => patchCurrentEvent({ mvp_player: e.target.value })}
                  >
                    <option value="">不设 MVP</option>
                    {current.players.map(p => (
                      <option key={p.player_id} value={p.player_id}>
                        {eligibleMap[p.player_id]?.name || p.player_id}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <div className="future-submit">
                <span>已选 {events.length} 站 {replayYear} 赛事 · 提交后将与真实终榜逐项对比</span>
                <button className="btn primary" disabled={busy || events.some(e => !e.players.length)}>
                  {busy ? '正在重新计算年度终榜…' : '运行 If 线推演'}
                </button>
              </div>
            </form>
          )}

          {result && (
            <section className="future-result" aria-live="polite">
              <div className="future-event-head" style={{ marginTop: 0 }}>
                <div>
                  <h2>真实 {replayYear} 终榜 vs If 线终榜</h2>
                  <p style={{ margin: '6px 0 0', color: 'var(--mute)', fontSize: 14 }}>{result.method}</p>
                </div>
                <label className="replay-toggle">
                  <input
                    type="checkbox"
                    checked={onlyChanged}
                    onChange={e => setOnlyChanged(e.target.checked)}
                  />
                  仅看发生变动的选手
                </label>
              </div>

              {result.summary && (
                <div className="replay-kpi-strip">
                  <div>
                    <small>年度 TOP 1</small>
                    <b>
                      {result.summary.top1_changed
                        ? `${result.summary.before_top1} → ${result.summary.after_top1}`
                        : `${result.summary.after_top1}（未易主）`}
                    </b>
                  </div>
                  <div>
                    <small>最大上升</small>
                    <b>
                      {result.summary.biggest_riser
                        ? `${result.summary.biggest_riser.name} ↑${result.summary.biggest_riser.change}（#${result.summary.biggest_riser.rank}）`
                        : '无名次上升'}
                    </b>
                  </div>
                  <div>
                    <small>最大下滑</small>
                    <b>
                      {result.summary.biggest_faller
                        ? `${result.summary.biggest_faller.name} ↓${-result.summary.biggest_faller.change}（#${result.summary.biggest_faller.rank}）`
                        : '无名次下滑'}
                    </b>
                  </div>
                  <div>
                    <small>改写范围</small>
                    <b>{result.summary.rewritten_event_count} 站 · {result.summary.affected_player_count} 人变动</b>
                  </div>
                </div>
              )}

              <div className="future-outcomes">
                {(result.rewritten_events || []).map(ev => (
                  <div key={ev.event_id}>
                    <small>{ev.name_zh || ev.name}（{ev.tier}）</small>
                    <b>MVP：{ev.before_mvp} → {ev.after_mvp}</b>
                    <span>冠军：{ev.before_winner} → {ev.after_winner}</span>
                    {ev.auto_adjustments?.length > 0 && (
                      <span className="replay-auto-note">自动联动：{ev.auto_adjustments.slice(0, 3).join('；')}</span>
                    )}
                  </div>
                ))}
              </div>

              <Table
                headers={['If 排名', '真实排名', '升降', '选手', 'Rating 变化', '图数', 'MVP / EVP', '模型综合分', '分数变化']}
                rows={displayedRows.map(r => [
                  r.rank,
                  r.before_rank,
                  r.change === 0 ? '—' : r.change > 0 ? `↑${r.change}` : `↓${-r.change}`,
                  r.name,
                  `${f(r.before_rating, 3)} → ${f(r.after_rating, 3)}`,
                  `${r.before_maps} → ${r.after_maps}`,
                  `${r.before_mvp}/${r.before_evp} → ${r.after_mvp}/${r.after_evp}`,
                  `${f(r.before)} → ${f(r.after)}`,
                  delta(r.score_delta),
                ])}
              />

              <div className="actions">
                <Save
                  title={`${replayYear} If 线复盘 · ${events.length} 站`}
                  payload={{
                    type: 'scenario',
                    mode: 'season_replay',
                    year: replayYear,
                    events,
                    result: { summary: result.summary, rewritten_events: result.rewritten_events, rows: (result.rows || []).slice(0, 30), method: result.method },
                  }}
                />
                <button className="btn" onClick={() => exportFile(`If线复盘_${replayYear}.json`, result)}>
                  导出推演 JSON
                </button>
                <button
                  type="button"
                  className="btn primary"
                  onClick={() => {
                    const evNames = (result.rewritten_events || []).map(ev => `${ev.name_zh || ev.name}（MVP→${ev.after_mvp}）`).join('、') || '所选赛事';
                    const qText = `在 ${replayYear} If 线推演中，我将 ${evNames} 改写后，年度 TOP 1 为 ${result.summary?.after_top1 || '—'}，请结合真实赛季数据解读这次反事实改动对前五与 Top 20 格局的影响。`;
                    if (year !== replayYear) setYear?.(replayYear);
                    setVerifyPrompt?.(qText);
                    location.hash = '/verify';
                  }}
                >
                  让 AI 解读此次 If 线 →
                </button>
              </div>
            </section>
          )}
        </section>
      )}
    </>
  );
}
