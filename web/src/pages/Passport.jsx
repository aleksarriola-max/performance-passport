import { loadMatch, loadIndex, loadPlayer, useData, href, fmtDate, minutes, fmtStat, mrz, initials } from '../lib.js'
import PitchMap from '../PitchMap.jsx'
import { Shell, Loading, Stamp, ScoreCount, Radar, Bar, FormTrend, Mrz, SourceLine } from '../components.jsx'

const COMP_STATS = {
  Passing: ['pass_acc', 'prog_passes', 'final_third_passes', 'box_passes'],
  Progression: ['prog_carries', 'dribbles', 'final_third_carries'],
  Creation: ['xa', 'sca', 'key_passes'],
  Defending: ['duel_pct', 'tkl_int', 'recoveries', 'blk_clr'],
  Finishing: ['shots', 'np_xg', 'sot_pct'],
  'Goals & assists': ['ga_points'],
  'Shot-stopping': ['save_pct', 'goals_prevented'],
  Distribution: ['gk_pass_acc', 'gk_long_acc'],
  Sweeping: ['gk_sweeper'],
}

export default function Passport({ mid, pid }) {
  const { data, error } = useData(() => Promise.all([loadMatch(mid), loadIndex(), loadPlayer(pid).catch(() => null)]), [mid, pid])
  if (!data) return <Shell><Loading error={error} /></Shell>
  const [m, idx, player] = data
  const p = m.passports.find((x) => String(x.player_id) === String(pid))
  if (!p) return <Shell source={m.source}><Loading error="This player did not play in this match" /></Shell>
  const comp = `${idx.competition.name} ${idx.competition.season}`
  const group = idx.group_names[p.group]
  const peer = `${p.peer_size} ${group} performances of 45+ minutes, ${comp}`
  const rated = p.score !== null

  return (
    <Shell source={m.source}>
      <section className="cover border-t border-white/10">
        <div className="mx-auto max-w-6xl px-5 py-5 flex flex-wrap justify-between gap-3 text-sm">
          <a href={href.match(p.match_id)} className="text-white/80">
            {m.match.home} {m.match.home_score}–{m.match.away_score} {m.match.away}, {m.match.stage}
          </a>
          <span className="flex gap-4">
            <a href={href.season(p.player_id)} className="text-gilt font-semibold">Season passport</a>
            <a href={href.compare(p.match_id, p.player_id)} className="text-gilt font-semibold">Compare</a>
          </span>
        </div>
      </section>

      <article className="mx-auto max-w-6xl px-3 sm:px-5 py-8">
        <div className="rounded-xl border border-rule bg-paper/60 shadow-[0_30px_60px_-40px_rgba(10,42,32,.6)] p-5 sm:p-8">
          {/* data page */}
          <div className="grid gap-6 md:grid-cols-[9rem_1fr_auto] items-start">
            <div className="hidden md:flex aspect-[3/4] rounded-md border border-rule bg-field flex-col items-center justify-center">
              <span className="text-5xl font-black condensed text-cover">{initials(p.player)}</span>
              <span className="text-xs text-muted mt-1">{p.team}</span>
            </div>
            <div>
              <p className="field-label">Passport · Performance</p>
              <h1 className="text-4xl sm:text-5xl font-black condensed leading-none mt-1">{p.player}</h1>
              {p.player_full_name !== p.player && <p className="text-sm text-muted mt-1">{p.player_full_name}</p>}
              <dl className="mt-5 grid grid-cols-2 sm:grid-cols-3 gap-x-6 gap-y-3">
                <Field k="Team" v={p.team} />
                <Field k="Opponent" v={`${p.opponent} (${p.result === 'W' ? 'won' : p.result === 'D' ? 'drew' : 'lost'})`} />
                <Field k="Date" v={fmtDate(m.match.date)} />
                <Field k="Position" v={`${group}${p.second_group ? `, also ${idx.group_names[p.second_group]}` : ''}`} />
                <Field k="Minutes" v={`${minutes(p.minutes)}${p.started ? '' : ', from the bench'}`} />
                <Field k="Stage" v={m.match.stage} />
              </dl>
            </div>
            <div className="flex md:flex-col items-center md:items-end gap-5 justify-between">
              <div className="text-right">
                <p className="field-label">Passport score</p>
                <p className="text-8xl font-black condensed leading-none"><ScoreCount value={p.score} /></p>
              </div>
              <Stamp verdict={p.verdict} animate />
            </div>
          </div>

          <div className="mt-6 border-t border-rule pt-5">
            <p className="text-lg max-w-3xl">{p.reason}</p>
            {(p.flags.length > 0 || p.decisive.length > 0) && (
              <ul className="mt-3 flex flex-wrap gap-2">
                {p.flags.map((f) => <li key={f} className="rounded-full border-2 border-cover text-cover px-3 py-1 text-sm font-bold">{f}</li>)}
                {p.decisive.map((d) => <li key={d} className="rounded-full bg-field px-3 py-1 text-sm">{d}</li>)}
              </ul>
            )}
            {p.short_sample && <p className="text-sm text-muted mt-3">Short sample: fewer than 45 minutes, so this passport cannot be a statement game and is left out of the best lists.</p>}
            {(p.counts.so_taken > 0 || p.counts.so_faced > 0) && (
              <p className="text-sm mt-2">
                Penalty shoot-out (not part of the score):{' '}
                {p.counts.so_taken > 0 && `scored ${p.counts.so_scored || 0} of ${p.counts.so_taken}`}
                {p.counts.so_taken > 0 && p.counts.so_faced > 0 && '; '}
                {p.counts.so_faced > 0 && `saved ${p.counts.so_saved || 0} of ${p.counts.so_faced}`}.
              </p>
            )}
            {p.counts.red > 0 && <p className="text-sm text-v-statement mt-2">Sent off: minus 10 points.</p>}
            {p.counts.yellow > 0 && !p.counts.red && <p className="text-sm text-muted mt-2">Booked: minus 2 points.</p>}
          </div>

          {rated && (
            <>
              <section className="mt-10 grid gap-8 lg:grid-cols-[400px_1fr] items-start">
                <div>
                  <h2 className="text-xl font-extrabold">Shape of the game</h2>
                  <Radar components={p.components} average={player?.avg_components} />
                  <p className="text-xs text-muted">Solid line: this match. Dashed: this player's average in this competition. Thick ring: the 50th percentile.</p>
                </div>
                <div>
                  <h2 className="text-xl font-extrabold">The numbers behind it</h2>
                  <p className="text-sm text-muted">Each bar is a percentile: the share of {peer} that this performance beat.</p>
                  <div className="mt-4 space-y-6">
                    {Object.keys(p.components).map((c) => (
                      <div key={c}>
                        <div className="flex items-baseline justify-between">
                          <h3 className="font-bold">{c}</h3>
                          <span className="text-sm text-muted">
                            weight {idx.weights[p.group][c]}% · <span className="text-ink font-bold tnum">{p.components[c] ?? 'n/a'}</span>
                          </span>
                        </div>
                        <ul className="mt-2 space-y-2">
                          {(COMP_STATS[c] || []).filter((s) => !(p.unavailable || []).includes(s)).map((s) => {
                            const st = idx.stats[s]
                            const notRecorded = (p.unavailable || []).includes(s)
                            const raw = notRecorded ? 'not recorded' : fmtStat(st.kind, p.stats[s])
                            const pct = p.stat_percentiles[s]
                            return (
                              <li key={s} className="grid grid-cols-[1fr_6rem_2.5rem] sm:grid-cols-[12rem_1fr_7rem_2.5rem] gap-x-3 items-center text-sm">
                                <span>{st.label}</span>
                                <span className="hidden sm:block"><Bar value={pct} /></span>
                                <span className="text-muted tnum text-right">{raw ?? 'not enough attempts'}</span>
                                <span className="font-bold tnum text-right">{pct ?? '—'}</span>
                              </li>
                            )
                          })}
                        </ul>
                      </div>
                    ))}
                  </div>
                  <SourceLine>Peer group: {peer}. {idx.competition.kind === 'league-lite' ? 'Per-player match totals from API-Football.' : 'xG comes from our own model, trained on 42,499 league shots.'} Goal contributions are counted per match, weighted by position.</SourceLine>
                </div>
              </section>
            </>
          )}

          {p.pitch.length > 0 && <section className="mt-12">
            <h2 className="text-xl font-extrabold">On the pitch</h2>
            <p className="text-sm text-muted">Key actions in this match, attacking left to right. Press replay to watch them happen in order.</p>
            <div className="mt-3 max-w-3xl">
              <PitchMap events={p.pitch} title={`${p.player}, ${p.team} v ${p.opponent}`} />
            </div>
            <SourceLine>Drawn from the match event data. Penalty shoot-outs are not included.</SourceLine>
          </section>}
          {idx.competition.kind === 'league-lite' && (
            <p className="mt-10 text-sm text-muted max-w-2xl">
              Lighter passport: this match comes from per-player match totals, so there is no pitch map and no xG.
              Stats marked “not recorded” are left out of the score rather than counted as zero.
            </p>
          )}

          {player && (
            <section className="mt-12 grid gap-6 md:grid-cols-2 items-start">
              <div>
                <h2 className="text-xl font-extrabold">Form this tournament</h2>
                <FormTrend form={player.form} current={p} />
                <a href={href.season(p.player_id)} className="text-sm font-semibold text-cover">Open the season passport</a>
              </div>
              {rated && <Arithmetic p={p} />}
            </section>
          )}

          <Mrz lines={mrz(p, m.match, comp)} />
        </div>
      </article>
    </Shell>
  )
}

function Field({ k, v }) {
  return (
    <div>
      <dt className="field-label">{k}</dt>
      <dd className="font-semibold">{v}</dd>
    </div>
  )
}

function Arithmetic({ p }) {
  const r = p.rating
  return (
    <details className="rounded-lg border border-rule bg-white/40 p-4">
      <summary className="font-extrabold cursor-pointer">How this score was made</summary>
      <table className="mt-3 w-full text-sm tnum">
        <tbody>
          {r.lines.map((l) => (
            <tr key={l.component} className="border-b border-rule/60">
              <td className="py-1">{l.component}</td>
              <td className="text-right">{l.percentile} × {l.effective_weight}%</td>
              <td className="text-right font-semibold">{l.contribution.toFixed(1)}</td>
            </tr>
          ))}
          <tr><td className="py-1 font-semibold">Weighted average</td><td /><td className="text-right font-bold">{r.weighted.toFixed(1)}</td></tr>
          <tr><td className="py-1" colSpan={2}>Better than this share of {p.peer_size} performances</td><td className="text-right font-bold">{Number(r.scaled).toFixed(1)}</td></tr>
          {r.penalty > 0 && <tr><td className="py-1" colSpan={2}>Cards</td><td className="text-right">−{r.penalty}</td></tr>}
          {r.bonus > 0 && <tr><td className="py-1" colSpan={2}>Goalkeeper goal or assist bonus</td><td className="text-right">+{r.bonus}</td></tr>}
          {r.score === 99 && r.scaled < 100 && Math.round(r.scaled - r.penalty + r.bonus) >= 100 && (
            <tr><td className="py-1" colSpan={2}>A 100 needs the top 0.1% of the position</td><td className="text-right">capped at 99</td></tr>
          )}
          <tr className="border-t-2 border-ink"><td className="py-1 font-extrabold" colSpan={2}>Passport score</td><td className="text-right font-extrabold">{r.score}</td></tr>
        </tbody>
      </table>
      {r.missing_components.length > 0 && <p className="text-xs text-muted mt-2">Missing: {r.missing_components.join(', ')}. Their weight was shared out.</p>}
      <p className="text-xs text-muted mt-2">Rating version 1.2. A 100 needs the top 0.1% of the position. Verdict bands: statement game 95+ with a goal, assist, big chance creation or decisive defending; excellent 85+; solid 60+; quiet game 30+.</p>
    </details>
  )
}
