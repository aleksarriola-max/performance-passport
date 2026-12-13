import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { VERDICT_CLASS, verdictLabel, reducedMotion, href, loadPlayers, fmtDate } from './lib.js'

// ---------------------------------------------------------------- page chrome
export function Shell({ children, source }) {
  return (
    <div className="min-h-screen flex flex-col">
      <header className="cover">
        <div className="mx-auto max-w-6xl px-5 py-3 flex items-center justify-between gap-4">
          <a href={href.home()} className="no-underline flex items-baseline gap-2">
            <span className="text-gilt text-lg font-black wide tracking-tight">Performance Passport</span>
          </a>
          <span className="hidden sm:inline text-sm text-white/70">FIFA World Cup 2018</span>
        </div>
      </header>
      <main className="flex-1 paper">{children}</main>
      <footer className="cover">
        <div className="mx-auto max-w-6xl px-5 py-6 flex flex-wrap items-center justify-between gap-4 text-sm text-white/75">
          <div>
            <p>A portfolio project by Aleks Arriola. Scores, xG and verdicts are computed for this site.</p>
            {source && <p className="text-white/55 text-xs mt-1">Built {source.built}, rating version {source.rating_version}.</p>}
          </div>
          <p className="text-xs text-white/55 max-w-sm">
            Match data: <a href="https://doi.org/10.6084/m9.figshare.c.4415000" className="underline">Soccer match event dataset</a>,
            Pappalardo et al. (2019), <a href="https://creativecommons.org/licenses/by/4.0/" className="underline">CC BY 4.0</a>. Adapted.
          </p>
        </div>
      </footer>
    </div>
  )
}

export function Loading({ error }) {
  return (
    <div className="mx-auto max-w-6xl px-5 py-16 text-muted">
      {error ? <p className="text-v-statement">{error}. Reload the page to try again.</p> : <p>Opening the passport office…</p>}
    </div>
  )
}

export function SourceLine({ children }) {
  return <p className="text-xs text-muted mt-3">{children}</p>
}

// ---------------------------------------------------------------- stamp
export function Stamp({ verdict, score, size = 'lg', animate = false }) {
  const ref = useRef(null)
  useLayoutEffect(() => {
    if (!animate || reducedMotion() || !ref.current) return
    const t = gsap.fromTo(ref.current, { scale: 1.9, opacity: 0, rotate: -18 },
      { scale: 1, opacity: 1, rotate: -6, duration: 0.42, ease: 'back.out(2.2)', delay: 1.15 })
    return () => t.kill()
  }, [animate, verdict])
  const cls = VERDICT_CLASS[verdict] || 'v-none'
  if (size === 'sm') {
    return <span className={`stamp stamp-sm ${cls}`}>{verdictLabel(verdict)}</span>
  }
  return (
    <span ref={ref} className={`stamp ${cls} text-2xl sm:text-3xl`}>
      <span>{verdictLabel(verdict)}</span>
      {score !== undefined && score !== null && (
        <span className="text-xs font-semibold mt-1 opacity-80 tnum">Passport score {score}</span>
      )}
    </span>
  )
}

// ---------------------------------------------------------------- score count-up
export function ScoreCount({ value }) {
  const [shown, setShown] = useState(reducedMotion() ? value : 0)
  useEffect(() => {
    if (value === null || value === undefined) return
    if (reducedMotion()) { setShown(value); return }
    const o = { v: 0 }
    const t = gsap.to(o, { v: value, duration: 1.1, ease: 'power2.out', onUpdate: () => setShown(Math.round(o.v)) })
    return () => t.kill()
  }, [value])
  if (value === null || value === undefined) return <span className="text-muted">—</span>
  return <span className="tnum">{shown}</span>
}

// ---------------------------------------------------------------- radar
export function Radar({ components, average, size = 300, animate = true, compare }) {
  const ref = useRef(null)
  const names = Object.keys(components)
  const n = names.length
  const W = size + 170
  const c = size / 2
  const cx = W / 2
  const R = size / 2 - 40
  const pt = (i, v) => {
    const a = -Math.PI / 2 + (2 * Math.PI * i) / n
    const r = (R * (v ?? 0)) / 100
    return [cx + r * Math.cos(a), c + r * Math.sin(a)]
  }
  const poly = (vals) => names.map((k, i) => pt(i, vals?.[k]).join(',')).join(' ')

  useLayoutEffect(() => {
    if (!animate || reducedMotion() || !ref.current) return
    const spokes = ref.current.querySelectorAll('[data-spoke]')
    const shape = ref.current.querySelector('[data-shape]')
    const tl = gsap.timeline()
    tl.fromTo(spokes, { attr: { 'stroke-dashoffset': R } }, { attr: { 'stroke-dashoffset': 0 }, duration: 0.18, stagger: 0.09, ease: 'none' })
      .fromTo(shape, { scale: 0, transformOrigin: `${cx}px ${c}px`, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.5, ease: 'power3.out' }, '-=0.1')
    return () => tl.kill()
  }, [animate, R, c, cx, names.join()])

  return (
    <svg ref={ref} viewBox={`0 0 ${W} ${size}`} className="w-full max-w-[420px]" role="img"
      aria-label={`Radar: ${names.map((k) => `${k} ${components[k] ?? 'missing'}`).join(', ')}`}>
      {[25, 50, 75, 100].map((v) => (
        <polygon key={v} points={poly(Object.fromEntries(names.map((k) => [k, v])))}
          fill="none" stroke="var(--color-rule)" strokeWidth={v === 50 ? 1.4 : 0.7} strokeDasharray={v === 50 ? '0' : '2 3'} />
      ))}
      {names.map((k, i) => {
        const [x, y] = pt(i, 100)
        return <line key={k} data-spoke x1={cx} y1={c} x2={x} y2={y} stroke="var(--color-rule)" strokeWidth="1" strokeDasharray={R} strokeDashoffset="0" />
      })}
      {average && <polygon points={poly(average)} fill="none" stroke="var(--color-muted)" strokeWidth="1.2" strokeDasharray="4 3" />}
      {compare && <polygon points={poly(compare)} fill="rgba(176,40,46,.12)" stroke="var(--color-v-statement)" strokeWidth="2" />}
      <polygon data-shape points={poly(components)} fill="rgba(15,59,46,.22)" stroke="var(--color-cover)" strokeWidth="2.2" />
      {names.map((k, i) => {
        const [x, y] = pt(i, 122)
        const anchor = Math.abs(x - cx) < 8 ? 'middle' : x > cx ? 'start' : 'end'
        return (
          <g key={k}>
            <text x={x} y={y - 4} textAnchor={anchor} fontSize="13" fill="var(--color-muted)" style={{ fontVariationSettings: '"wdth" 80' }}>{k}</text>
            <text x={x} y={y + 10} textAnchor={anchor} fontSize="15" fontWeight="700" fill="var(--color-ink)">{components[k] ?? '—'}</text>
          </g>
        )
      })}
    </svg>
  )
}

// ---------------------------------------------------------------- percentile bar
export function Bar({ value, tone = 'var(--color-cover)' }) {
  return (
    <div className="h-2 rounded-full bg-field overflow-hidden" aria-hidden="true">
      {value !== null && value !== undefined && (
        <div className="h-full rounded-full" style={{ width: `${Math.max(2, value)}%`, background: tone }} />
      )}
    </div>
  )
}

// ---------------------------------------------------------------- form trend
export function FormTrend({ form, current }) {
  const pts = form.filter((f) => f.score !== null)
  if (pts.length < 2) return <p className="text-sm text-muted">Only one rated match so far.</p>
  const W = 320, H = 90, pad = 10
  const x = (i) => pad + (i * (W - 2 * pad)) / (pts.length - 1)
  const y = (v) => H - pad - (v * (H - 2 * pad)) / 100
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full max-w-md" role="img"
      aria-label={`Scores this tournament: ${pts.map((p) => `${p.opponent} ${p.score}`).join(', ')}`}>
      <line x1={pad} x2={W - pad} y1={y(50)} y2={y(50)} stroke="var(--color-rule)" strokeDasharray="3 3" />
      <polyline points={pts.map((p, i) => `${x(i)},${y(p.score)}`).join(' ')} fill="none" stroke="var(--color-cover)" strokeWidth="2" />
      {pts.map((p, i) => (
        <a key={p.match_id} href={`#/p/${p.match_id}/${current.player_id}`}>
          <circle cx={x(i)} cy={y(p.score)} r={p.match_id === current.match_id ? 6 : 3.5}
            fill={p.match_id === current.match_id ? 'var(--color-v-statement)' : 'var(--color-cover)'}>
            <title>{`${p.opponent}, ${fmtDate(p.date)}: ${p.score}`}</title>
          </circle>
        </a>
      ))}
    </svg>
  )
}

// ---------------------------------------------------------------- MRZ strip
export function Mrz({ lines }) {
  return (
    <div className="font-mrz text-[11px] sm:text-sm leading-relaxed tracking-[.12em] text-ink/80 overflow-x-auto whitespace-pre border-t border-rule pt-3 mt-6" aria-hidden="true">
      {lines.join('\n')}
    </div>
  )
}

// ---------------------------------------------------------------- player search (for compare)
export function PlayerSearch({ onPick, exclude }) {
  const [q, setQ] = useState('')
  const [players, setPlayers] = useState(null)
  useEffect(() => { loadPlayers().then((d) => setPlayers(d.players)) }, [])
  const norm = (s) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
  const hits = players && q.length >= 2
    ? Object.entries(players).filter(([, p]) => norm(p.player).includes(norm(q))).slice(0, 8)
    : []
  return (
    <div>
      <label className="field-label block mb-1" htmlFor="ps">Find a player</label>
      <input id="ps" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Type a name, e.g. Modrić"
        className="w-full rounded-md border border-rule bg-white/70 px-3 py-2" autoComplete="off" />
      {!players && q.length >= 2 && <p className="text-sm text-muted mt-2">Loading players…</p>}
      {players && q.length >= 2 && hits.length === 0 && <p className="text-sm text-muted mt-2">No player matches “{q}”.</p>}
      <ul className="mt-3 space-y-3">
        {hits.map(([pid, p]) => (
          <li key={pid}>
            <p className="font-semibold">{p.player} <span className="font-normal text-muted">{p.team}</span></p>
            <div className="flex flex-wrap gap-2 mt-1">
              {p.form.filter((f) => f.score !== null && !(exclude && exclude.m === f.match_id && exclude.p === Number(pid))).map((f) => (
                <button key={f.match_id} onClick={() => onPick(f.match_id, pid)}
                  className="text-sm rounded border border-rule bg-white/60 px-2 py-1 hover:bg-white">
                  v {f.opponent} <span className="tnum font-semibold">{f.score}</span>
                </button>
              ))}
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
