import { loadMatch, loadIndex, useData, href, fmtDate, minutes, initials } from '../lib.js'
import { Shell, Loading, Stamp, SourceLine } from '../components.jsx'

export default function Match({ id }) {
  const { data, error } = useData(() => Promise.all([loadMatch(id), loadIndex()]), [id])
  if (!data) return <Shell><Loading error={error} /></Shell>
  const [m, idx] = data
  const { match } = m
  const teams = [match.home, match.away]

  return (
    <Shell source={m.source}>
      <section className="cover border-t border-white/10">
        <div className="mx-auto max-w-6xl px-5 py-10">
          <a href={href.home()} className="text-sm text-white/70">All matches</a>
          <p className="mt-4 text-white/70 text-sm">{match.stage}, {fmtDate(match.date)}{match.stadium ? `, ${match.stadium}` : ''}</p>
          <h1 className="mt-1 text-4xl sm:text-6xl font-black condensed leading-none">
            {match.home} <span className="tnum text-gilt">{match.home_score}–{match.away_score}</span> {match.away}
          </h1>
          {match.penalties && (
            <p className="mt-2 text-white/80">
              {match.penalties[0] > match.penalties[1] ? match.home : match.away} won {Math.max(...match.penalties)}–{Math.min(...match.penalties)} on penalties
            </p>
          )}
        </div>
      </section>
      <section className="mx-auto max-w-6xl px-5 py-10 grid gap-10 md:grid-cols-2">
        {teams.map((t) => {
          const rows = m.passports.filter((p) => p.team === t)
          return (
            <div key={t}>
              <h2 className="text-xl font-extrabold">{t}</h2>
              <Lineup title="Starting XI" rows={rows.filter((p) => p.started)} idx={idx} />
              <Lineup title="Substitutes who played" rows={rows.filter((p) => !p.started)} idx={idx} />
            </div>
          )
        })}
      </section>
      <div className="mx-auto max-w-6xl px-5 pb-12">
        <SourceLine>Minutes include stoppage time; penalty shoot-outs are not included. Positions are worked out from where each player actually played.</SourceLine>
      </div>
    </Shell>
  )
}

function Lineup({ title, rows, idx }) {
  if (!rows.length) return null
  return (
    <div className="mt-5">
      <h3 className="text-sm font-bold text-muted condensed">{title}</h3>
      <ul className="mt-1">
        {rows.sort((a, b) => (b.score ?? -1) - (a.score ?? -1)).map((p) => (
          <li key={p.player_id}>
            <a href={href.passport(p.match_id, p.player_id)}
              className="no-underline grid grid-cols-[2rem_1fr_auto_auto] items-center gap-3 py-2.5 border-b border-rule hover:bg-white/40 px-1 rounded-sm">
              <span className="text-muted text-xs text-right font-bold">{initials(p.player)}</span>
              <span className="min-w-0">
                <span className="block font-semibold truncate">{p.player}</span>
                <span className="block text-xs text-muted">{idx.group_names[p.group]}, {minutes(p.minutes)}</span>
              </span>
              <span className="text-2xl font-black condensed tnum w-10 text-right">{p.score ?? '—'}</span>
              <span className="w-28 flex justify-end"><Stamp verdict={p.verdict} size="sm" /></span>
            </a>
          </li>
        ))}
      </ul>
    </div>
  )
}
