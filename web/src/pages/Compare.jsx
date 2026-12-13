import { loadMatch, loadIndex, useData, href, minutes } from '../lib.js'
import { Shell, Loading, Stamp, Radar, PlayerSearch, SourceLine } from '../components.jsx'

const ROWS = [
  ['Minutes', (p) => minutes(p.minutes)],
  ['Goals', (p) => p.counts.goals],
  ['Assists', (p) => p.counts.assists],
  ['Non-penalty xG', (p) => p.counts.np_xg.toFixed(2)],
  ['Expected assists', (p) => p.counts.xa.toFixed(2)],
  ['Key passes', (p) => p.counts.key_passes],
  ['Passes completed', (p) => `${p.counts.passes_completed} of ${p.counts.passes}`],
  ['Progressive passes', (p) => p.counts.progressive_passes],
  ['Progressive carries', (p) => p.counts.progressive_carries],
  ['Dribbles completed', (p) => p.counts.dribbles_completed],
  ['Tackles + interceptions', (p) => p.counts.tackles + p.counts.interceptions],
  ['Ball recoveries', (p) => p.counts.recoveries],
]

export default function Compare({ args }) {
  const [m1, p1, m2, p2] = args
  const { data, error } = useData(
    () => Promise.all([loadIndex(), loadMatch(m1), m2 ? loadMatch(m2) : Promise.resolve(null)]), [m1, m2])
  if (!data) return <Shell><Loading error={error} /></Shell>
  const [idx, a, b] = data
  const A = a.passports.find((x) => String(x.player_id) === String(p1))
  const B = b?.passports.find((x) => String(x.player_id) === String(p2))
  const pick = (mid, pid) => { window.location.hash = href.compare(m1, p1, mid, pid).slice(1) }

  return (
    <Shell source={idx.source}>
      <section className="cover border-t border-white/10">
        <div className="mx-auto max-w-6xl px-5 py-8">
          <p className="text-sm text-white/70">Compare two passports, field by field</p>
          <h1 className="text-4xl font-black condensed leading-none mt-1">
            {A?.player}{B ? ` and ${B.player}` : ''}
          </h1>
        </div>
      </section>
      <section className="mx-auto max-w-6xl px-5 py-10">
        {!B && (
          <div className="max-w-xl">
            <p className="mb-4">Pick the second passport. Any player and any of their matches works.</p>
            <PlayerSearch onPick={pick} exclude={{ m: Number(m1), p: Number(p1) }} />
          </div>
        )}
        {A && B && <Table A={A} B={B} a={a} b={b} idx={idx} />}
      </section>
    </Shell>
  )
}

function Table({ A, B, a, b, idx }) {
  const sameGroup = A.group === B.group
  const bothGK = A.group === 'GK' && B.group === 'GK'
  const mixedGK = (A.group === 'GK') !== (B.group === 'GK')
  const head = (P, M) => (
    <div>
      <a href={href.passport(P.match_id, P.player_id)} className="font-extrabold text-lg">{P.player}</a>
      <p className="text-sm text-muted">{P.team} v {P.opponent}, {M.match.stage}</p>
      <p className="text-sm text-muted">{idx.group_names[P.group]}</p>
      <div className="mt-3 flex items-center gap-4">
        <span className="text-6xl font-black condensed tnum">{P.score ?? '—'}</span>
        <Stamp verdict={P.verdict} size="sm" />
      </div>
    </div>
  )
  return (
    <div>
      {!sameGroup && (
        <p className="mb-6 rounded-md border border-v-quiet/40 bg-white/40 p-3 text-sm">
          Different positions: each score is ranked against its own position ({idx.group_names[A.group]} and {idx.group_names[B.group]}), so the scores are not on the same scale. The raw numbers below are.
        </p>
      )}
      <div className="grid grid-cols-[1fr_1fr] gap-x-6 gap-y-2 sm:grid-cols-[12rem_1fr_1fr]">
        <div className="hidden sm:block" />
        {head(A, a)}
        {head(B, b)}
      </div>

      {!mixedGK && (sameGroup || !bothGK) && (
        <div className="mt-8 grid gap-6 sm:grid-cols-[12rem_1fr] items-center">
          <div className="text-sm text-muted">
            <p><span className="inline-block w-3 h-3 align-middle bg-cover mr-2" />{A.player}</p>
            <p className="mt-1"><span className="inline-block w-3 h-3 align-middle bg-v-statement mr-2" />{B.player}</p>
          </div>
          <Radar components={A.components} compare={B.components} animate={false} />
        </div>
      )}
      {mixedGK && <p className="mt-6 text-sm text-muted">A goalkeeper can only be compared with a goalkeeper on the radar, because the components are different.</p>}

      <table className="mt-8 w-full text-sm tnum">
        <thead>
          <tr className="text-left border-b-2 border-ink">
            <th className="py-2 font-semibold">Field</th>
            <th className="py-2 font-semibold text-right">{A.player}</th>
            <th className="py-2 font-semibold text-right">{B.player}</th>
          </tr>
        </thead>
        <tbody>
          {ROWS.map(([k, f]) => (
            <tr key={k} className="border-b border-rule">
              <td className="py-2">{k}</td>
              <td className="py-2 text-right font-semibold">{f(A)}</td>
              <td className="py-2 text-right font-semibold">{f(B)}</td>
            </tr>
          ))}
          {sameGroup && Object.keys(A.components).map((c) => (
            <tr key={c} className="border-b border-rule">
              <td className="py-2">{c} percentile</td>
              <td className="py-2 text-right font-semibold">{A.components[c] ?? '—'}</td>
              <td className="py-2 text-right font-semibold">{B.components[c] ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <SourceLine>Same fields, same order, for both players. StatsBomb Open Data.</SourceLine>
      <p className="mt-4 text-sm"><a href={href.compare(A.match_id, A.player_id)} className="font-semibold text-cover">Pick a different second passport</a></p>
    </div>
  )
}
