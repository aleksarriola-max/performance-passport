import { useState } from 'react'
import { loadIndex, useData, href, fmtDate, currentComp } from '../lib.js'
import { Shell, Loading, Stamp, SourceLine } from '../components.jsx'

const STAGE_ORDER = ['Final', '3rd Place Final', 'Semi-finals', 'Quarter-finals', 'Round of 16', 'Group Stage']

export default function Home() {
  const comp = currentComp()
  const { data: idx, error } = useData(() => loadIndex(comp), [comp])
  const [day, setDay] = useState(null)
  if (!idx) return <Shell><Loading error={error} /></Shell>

  const league = idx.competition.kind === 'league' || idx.competition.kind === 'league-lite'
  const byStage = {}
  for (const m of idx.matches) (byStage[m.stage] ||= []).push(m)
  const final = idx.matches.find((m) => m.stage === 'Final')
  const dayNum = (d) => Number((d.match(/\d+/) || [0])[0])
  const days = league ? Object.keys(byStage).sort((a, b) => dayNum(b) - dayNum(a)) : []
  const shownStages = league ? [day && byStage[day] ? day : days[0]] : STAGE_ORDER.filter((s) => byStage[s])
  const title = `${idx.competition.name} ${idx.competition.season}`

  return (
    <Shell source={idx.source}>
      <section className="cover border-t border-white/10">
        <div className="mx-auto max-w-6xl px-5 pt-12 pb-16 grid grid-cols-1 gap-10 md:grid-cols-[1.25fr_1fr] items-end">
          <div className="min-w-0">
            <h1 className="text-5xl sm:text-7xl font-black condensed leading-[.92] tracking-tight">
              How did this player actually play?
            </h1>
            <p className="mt-5 max-w-xl text-lg text-white/80">
              Every player in every match of the {title} has a passport: a score, the numbers behind it,
              and a verdict stamped on the page. {idx.competition.matches} matches, every player rated against
              others who played the same position in the same competition.
            </p>
            {final && (
              <a href={href.match(final.match_id)}
                className="mt-7 inline-block rounded-md bg-gilt text-cover-2 font-bold px-5 py-3 no-underline hover:brightness-105">
                Open the final: {final.home} {final.home_score}–{final.away_score} {final.away}
              </a>
            )}
          </div>
          <BestCard p={idx.best_passports.find((b) => b.verdict === 'STATEMENT GAME') || idx.best_passports[0]} />
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 py-12">
        <h2 className="text-2xl font-extrabold">Best passports, {title}</h2>
        <p className="text-muted text-sm mt-1">Players with at least 45 minutes. Each position’s best performances score 100; ties are broken by the full weighted score.</p>
        <ol className="mt-6 grid grid-cols-1 gap-x-8 gap-y-1 sm:grid-cols-2">
          {idx.best_passports.slice(0, 10).map((p, i) => (
            <li key={`${p.match_id}-${p.player_id}`} className="min-w-0">
              <a href={href.passport(p.match_id, p.player_id)}
                className="no-underline flex items-center gap-4 py-3 border-b border-rule hover:bg-white/40 px-1 rounded-sm">
                <span className="w-6 text-muted tnum text-sm">{i + 1}</span>
                <span className="text-3xl font-black condensed tnum w-12">{p.score}</span>
                <span className="flex-1 min-w-0">
                  <span className="block font-semibold truncate">{p.player}</span>
                  <span className="block text-sm text-muted truncate">{p.team} v {p.opponent}, {p.stage}</span>
                </span>
                <span className="hidden sm:block"><Stamp verdict={p.verdict} size="sm" /></span>
              </a>
            </li>
          ))}
        </ol>
      </section>

      <section className="mx-auto max-w-6xl px-5 pb-16">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 className="text-2xl font-extrabold">Every match</h2>
          {league && (
            <label className="text-sm flex items-center gap-2">
              <span className="text-muted">Matchday</span>
              <select value={shownStages[0]} onChange={(e) => setDay(e.target.value)}
                className="rounded-md border border-rule bg-white/70 px-2 py-1.5">
                {days.map((d) => <option key={d} value={d}>{d.replace('Matchday ', '')}</option>)}
              </select>
            </label>
          )}
        </div>
        {shownStages.map((stage) => (
          <div key={stage} className="mt-8">
            <h3 className="text-sm font-bold text-muted condensed">{stage}</h3>
            <ul className="mt-2">
              {byStage[stage].map((m) => (
                <li key={m.match_id}>
                  <a href={href.match(m.match_id)}
                    className="no-underline grid grid-cols-[5.5rem_1fr] sm:grid-cols-[6.5rem_1fr_auto] gap-x-4 gap-y-1 items-center py-3 border-b border-rule hover:bg-white/40 px-1 rounded-sm">
                    <span className="text-sm text-muted tnum">{fmtDate(m.date)}</span>
                    <span className="font-semibold">
                      {m.home} <span className="tnum">{m.home_score}–{m.away_score}</span> {m.away}
                    </span>
                    {m.best && (
                      <span className="col-start-2 sm:col-start-auto text-sm text-muted flex items-center gap-2">
                        Best passport: <span className="text-ink font-semibold">{m.best.player}</span>
                        <span className="tnum font-bold text-ink">{m.best.score}</span>
                      </span>
                    )}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        ))}
        <SourceLine>{idx.competition.name} {idx.competition.season}, {idx.competition.first} to {idx.competition.last}.</SourceLine>
      </section>
    </Shell>
  )
}

function BestCard({ p }) {
  if (!p) return null
  return (
    <a href={href.passport(p.match_id, p.player_id)} className="no-underline block paper text-ink rounded-lg p-6 shadow-[0_18px_40px_-20px_rgba(0,0,0,.7)] md:rotate-[1.5deg] md:hover:rotate-0 transition-transform">
      <p className="field-label">Passport · {p.stage}</p>
      <p className="text-2xl font-extrabold mt-1">{p.player}</p>
      <p className="text-sm text-muted">{p.team} v {p.opponent}</p>
      <div className="mt-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="field-label">Passport score</p>
          <p className="text-7xl font-black condensed tnum leading-none">{p.score}</p>
        </div>
        <Stamp verdict={p.verdict} />
      </div>
    </a>
  )
}
