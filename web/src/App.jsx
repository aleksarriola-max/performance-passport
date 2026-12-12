import { useEffect, useState } from 'react'
import { COMPETITIONS, loadIndex } from './data.js'

// Phase 1 shell: proves the static data loads end to end.
// The match centre, passport, compare and season pages are Phases 2-4.

function Source({ source }) {
  if (!source) return null
  return (
    <p className="text-xs text-neutral-500">
      Data: StatsBomb Open Data, commit {source.commit.slice(0, 7)}, ingested {source.ingested}.
      Rating {source.rating_version}.
    </p>
  )
}

export default function App() {
  const comp = COMPETITIONS[0].key
  const [index, setIndex] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    loadIndex(comp).then(setIndex).catch((e) => setError(e.message))
  }, [comp])

  return (
    <main className="mx-auto max-w-5xl px-4 py-10">
      <h1 className="text-4xl font-bold tracking-tight">How did this player actually play?</h1>
      <p className="mt-2 text-neutral-400">
        One passport per player, per match, from real StatsBomb event data.
      </p>

      {error && <p className="mt-8 text-red-400">Could not load data: {error}</p>}
      {!index && !error && <p className="mt-8 text-neutral-500">Loading…</p>}

      {index && (
        <>
          <section className="mt-10">
            <h2 className="text-xl font-semibold">
              {index.competition.name} {index.competition.season}
            </h2>
            <p className="text-sm text-neutral-400">
              {index.competition.matches} matches, {index.competition.first} to {index.competition.last}
            </p>
          </section>

          <section className="mt-8">
            <h3 className="font-semibold">Best passports of the tournament</h3>
            <ul className="mt-3 grid gap-2 sm:grid-cols-2">
              {index.best_passports.slice(0, 6).map((p) => (
                <li key={`${p.match_id}-${p.player_id}`} className="rounded border border-neutral-800 p-3">
                  <span className="text-2xl font-bold tabular-nums">{p.score}</span>{' '}
                  <span className="font-medium">{p.player}</span>
                  <div className="text-xs text-neutral-400">
                    {p.verdict} · {p.team} v {p.opponent} · {p.stage}
                  </div>
                </li>
              ))}
            </ul>
          </section>

          <section className="mt-8">
            <h3 className="font-semibold">Matches</h3>
            <ul className="mt-3 divide-y divide-neutral-800">
              {index.matches.map((m) => (
                <li key={m.match_id} className="flex flex-wrap items-baseline justify-between gap-2 py-2 text-sm">
                  <span>
                    <span className="text-neutral-500">{m.date}</span>{' '}
                    {m.home} {m.home_score}–{m.away_score} {m.away}
                  </span>
                  {m.best && (
                    <span className="text-neutral-400">
                      Best: {m.best.player} {m.best.score} ({m.best.verdict})
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </section>

          <footer className="mt-12 border-t border-neutral-800 pt-4">
            <Source source={index.source} />
          </footer>
        </>
      )}
    </main>
  )
}
