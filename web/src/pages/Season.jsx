import { loadIndex, loadPlayers, useData, href, fmtDate, minutes } from '../lib.js'
import { Shell, Loading, Stamp, Radar, SourceLine } from '../components.jsx'

export default function Season({ pid }) {
  const { data, error } = useData(() => Promise.all([loadIndex(), loadPlayers()]), [pid])
  if (!data) return <Shell><Loading error={error} /></Shell>
  const [idx, pl] = data
  const p = pl.players[pid]
  if (!p) return <Shell source={idx.source}><Loading error="No passport for this player" /></Shell>
  const s = p.season
  const rated = p.form.filter((f) => f.score !== null && f.minutes >= 45)
  const best = rated.length ? rated.reduce((a, b) => (b.score > a.score ? b : a)) : null
  const worst = rated.length > 1 ? rated.reduce((a, b) => (b.score < a.score ? b : a)) : null
  const comp = `${idx.competition.name} ${idx.competition.season}`

  return (
    <Shell source={idx.source}>
      <section className="cover border-t border-white/10">
        <div className="mx-auto max-w-6xl px-5 py-10">
          <p className="text-sm text-white/70">Season passport, {comp}</p>
          <h1 className="text-5xl font-black condensed leading-none mt-1">{p.player}</h1>
          <p className="mt-2 text-white/80">{p.team}, {idx.group_names[s.group]}, {minutes(s.minutes)} over {p.form.length} matches</p>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 py-10">
        <h2 className="text-xl font-extrabold">Visa pages</h2>
        <p className="text-sm text-muted">One stamp per match, in the order they were played.{best && ` Best: ${best.score} against ${best.opponent}.`}{worst && ` Lowest: ${worst.score} against ${worst.opponent}.`}</p>
        <ol className="mt-6 grid gap-5 grid-cols-2 sm:grid-cols-3 lg:grid-cols-4">
          {p.form.map((f, i) => (
            <li key={f.match_id}>
              <a href={href.passport(f.match_id, pid)}
                className={`no-underline block rounded-lg border border-rule bg-white/30 p-4 h-full hover:bg-white/60 ${f === best ? 'ring-2 ring-gilt' : ''}`}>
                <p className="field-label">{f.stage}, {fmtDate(f.date)}</p>
                <p className="font-bold mt-1">v {f.opponent}</p>
                <div className="mt-4 flex items-center justify-between" style={{ transform: `rotate(${(i % 3) - 1}deg)` }}>
                  <span className="text-4xl font-black condensed tnum">{f.score ?? '—'}</span>
                  <Stamp verdict={f.verdict} size="sm" />
                </div>
                <p className="text-xs text-muted mt-2">{minutes(f.minutes)}</p>
              </a>
            </li>
          ))}
        </ol>
      </section>

      <section className="mx-auto max-w-6xl px-5 pb-14 grid gap-8 md:grid-cols-[400px_1fr] items-start">
        <div>
          <h2 className="text-xl font-extrabold">The whole tournament</h2>
          {s.qualifies && Object.keys(s.components).length > 0
            ? <Radar components={s.components} animate={false} />
            : <p className="text-sm text-muted mt-2">Fewer than 270 minutes, so there is no season comparison. Each match passport still stands.</p>}
        </div>
        {s.qualifies && (
          <div>
            <p className="text-sm text-muted mt-1">
              Tournament per-90 numbers compared with the {s.season_peer_size} {idx.group_names[s.group]}s who played at least 270 minutes.
              This compares a tournament with tournaments; the match passports compare a game with games.
            </p>
            <dl className="mt-4 grid grid-cols-2 sm:grid-cols-3 gap-4">
              <Total k="Goals" v={s.counts.goals} />
              <Total k="Assists" v={s.counts.assists} />
              <Total k="Non-penalty xG" v={s.counts.np_xg.toFixed(2)} />
              <Total k="Expected assists" v={s.counts.xa.toFixed(2)} />
              <Total k="Progressive passes" v={s.counts.progressive_passes} />
              <Total k="Tackles + interceptions" v={s.counts.tackles + s.counts.interceptions} />
            </dl>
            <SourceLine>StatsBomb Open Data, {comp}. Minutes include stoppage time.</SourceLine>
          </div>
        )}
      </section>
    </Shell>
  )
}

function Total({ k, v }) {
  return (
    <div className="border-b border-rule pb-2">
      <dt className="field-label">{k}</dt>
      <dd className="text-2xl font-black condensed tnum">{v}</dd>
    </div>
  )
}
