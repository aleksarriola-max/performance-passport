import { useEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { reducedMotion } from './lib.js'

// Pitch is 105 x 68 m; the data uses a 0-100 grid on both axes, attacking left to right.
const L = 105, H = 68
const X = (x) => (x * L) / 100
const Y = (y) => (y * H) / 100

const STYLE = {
  kp: { stroke: '#7cc4ff', width: 0.9, label: 'Key pass' },
  pp: { stroke: '#7cc4ff', width: 0.45, label: 'Progressive pass', opacity: 0.75 },
  run: { stroke: '#c9a7ff', width: 0.5, dash: '1.4 1', label: 'Run with the ball' },
}

function Pitch() {
  const line = { fill: 'none', stroke: '#5d7a66', strokeWidth: 0.35 }
  return (
    <g>
      <rect x="0" y="0" width={L} height={H} {...line} />
      <line x1={L / 2} y1="0" x2={L / 2} y2={H} {...line} />
      <circle cx={L / 2} cy={H / 2} r="9.15" {...line} />
      <rect x="0" y={H / 2 - 20.16} width="16.5" height="40.32" {...line} />
      <rect x={L - 16.5} y={H / 2 - 20.16} width="16.5" height="40.32" {...line} />
      <rect x="0" y={H / 2 - 9.16} width="5.5" height="18.32" {...line} />
      <rect x={L - 5.5} y={H / 2 - 9.16} width="5.5" height="18.32" {...line} />
      <path d={`M 16.5 ${H / 2 - 7.3} A 9.15 9.15 0 0 1 16.5 ${H / 2 + 7.3}`} {...line} />
      <path d={`M ${L - 16.5} ${H / 2 - 7.3} A 9.15 9.15 0 0 0 ${L - 16.5} ${H / 2 + 7.3}`} {...line} />
    </g>
  )
}

function Mark({ e, fresh }) {
  const [kind, , x1, y1, x2, y2, xg] = e
  const ring = fresh ? <circle cx={X(x1)} cy={Y(y1)} r="2.6" fill="none" stroke="#fff" strokeWidth="0.3" opacity="0.8" /> : null
  if (STYLE[kind]) {
    const s = STYLE[kind]
    return (
      <g>
        <line x1={X(x1)} y1={Y(y1)} x2={X(x2)} y2={Y(y2)} stroke={s.stroke} strokeWidth={s.width}
          strokeDasharray={s.dash} opacity={s.opacity ?? 1} markerEnd={`url(#arrow-${kind})`} />
        {ring}
      </g>
    )
  }
  if (kind === 'shot' || kind === 'goal') {
    const r = 0.8 + 5 * Math.sqrt(xg || 0)
    return (
      <g>
        <circle cx={X(x1)} cy={Y(y1)} r={r} fill={kind === 'goal' ? '#ff6b6b' : 'none'}
          stroke={kind === 'goal' ? '#ff6b6b' : '#ffd166'} strokeWidth="0.5" />
        {ring}
      </g>
    )
  }
  if (kind === 'lost') {
    const cx = X(x1), cy = Y(y1)
    return <g stroke="#9aa5a0" strokeWidth="0.45"><line x1={cx - 0.9} y1={cy - 0.9} x2={cx + 0.9} y2={cy + 0.9} /><line x1={cx - 0.9} y1={cy + 0.9} x2={cx + 0.9} y2={cy - 0.9} />{ring}</g>
  }
  if (kind === 'drb') {
    const cx = X(x1), cy = Y(y1)
    return <g><path d={`M ${cx} ${cy - 1.1} L ${cx + 1.1} ${cy} L ${cx} ${cy + 1.1} L ${cx - 1.1} ${cy} Z`} fill="#6ee7a8" />{ring}</g>
  }
  return <g><circle cx={X(x1)} cy={Y(y1)} r="0.8" fill="#6ee7a8" />{ring}</g>
}

export default function PitchMap({ events, title }) {
  const end = Math.max(90, ...events.map((e) => e[1]))
  const [t, setT] = useState(end)
  const [playing, setPlaying] = useState(false)
  const tween = useRef(null)
  useEffect(() => { setT(end); setPlaying(false); tween.current?.kill() }, [events, end])
  useEffect(() => () => tween.current?.kill(), [])

  const play = () => {
    tween.current?.kill()
    if (reducedMotion()) { setT(end); return }
    const o = { v: 0 }
    setPlaying(true)
    tween.current = gsap.to(o, {
      v: end, duration: 9, ease: 'none',
      onUpdate: () => setT(o.v), onComplete: () => setPlaying(false),
    })
  }
  const pause = () => { tween.current?.kill(); setPlaying(false) }

  const shown = events.filter((e) => e[1] <= t)
  const counts = shown.reduce((a, e) => ({ ...a, [e[0]]: (a[e[0]] || 0) + 1 }), {})

  return (
    <figure className="rounded-lg overflow-hidden bg-[#0d1f14] text-[#e8efe9]">
      <figcaption className="px-4 pt-3 text-sm">{title}</figcaption>
      <svg viewBox={`-2 -2 ${L + 4} ${H + 6}`} className="w-full" role="img"
        aria-label={`Pitch map: ${events.length} key actions. ${counts.goal || 0} goals, ${(counts.shot || 0) + (counts.goal || 0)} shots, ${counts.kp || 0} key passes.`}>
        <defs>
          {Object.entries(STYLE).map(([k, s]) => (
            <marker key={k} id={`arrow-${k}`} viewBox="0 0 6 6" refX="5" refY="3" markerWidth="4" markerHeight="4" orient="auto-start-reverse">
              <path d="M0,0 L6,3 L0,6 z" fill={s.stroke} />
            </marker>
          ))}
        </defs>
        <Pitch />
        {shown.map((e, i) => <Mark key={i} e={e} fresh={playing && t - e[1] < 4} />)}
        <line x1={L / 2 - 8} y1={H + 2.6} x2={L / 2 + 8} y2={H + 2.6} stroke="#5d7a66" strokeWidth="0.35" markerEnd="url(#arrow-pp)" />
      </svg>
      <div className="flex items-center gap-3 px-4 pb-3">
        <button onClick={playing ? pause : play}
          className="rounded bg-gilt text-cover-2 font-bold text-sm px-3 py-1.5 min-w-[5.5rem]">
          {playing ? 'Pause' : 'Replay'}
        </button>
        <input type="range" min="0" max={end} step="0.5" value={t} aria-label="Match minute"
          onChange={(e) => { pause(); setT(Number(e.target.value)) }} className="flex-1 accent-[#cbb062]" />
        <span className="tnum text-sm w-10 text-right">{Math.round(t)}′</span>
      </div>
      <p className="px-4 pb-3 text-xs text-[#a8b8ad]">
        Solid arrows: passes (thick = key pass). Dashed: runs with the ball. Circles: shots, size = xG, filled = goal.
        Dots: duels and defensive actions won; diamonds: dribbles won; crosses: lost.
      </p>
    </figure>
  )
}
