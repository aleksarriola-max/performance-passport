import { useEffect, useState } from 'react'

// ---------------------------------------------------------------- data
const BASE = `${import.meta.env.BASE_URL}data`
const cache = new Map()
function get(path) {
  if (!cache.has(path)) {
    cache.set(path, fetch(`${BASE}/${path}`).then((r) => {
      if (!r.ok) throw new Error(`Could not load ${path} (${r.status})`)
      return r.json()
    }))
  }
  return cache.get(path)
}

export const COMP_KEYS = ['World_Cup', 'European_Championship', 'England', 'Spain', 'Italy', 'Germany', 'France']
export const DEFAULT_COMP = 'World_Cup'
let current = DEFAULT_COMP
export const currentComp = () => current

// Missing counts mean zero: the exporter only publishes non-zero counts.
const zeroCounts = (c) => new Proxy(c || {}, { get: (t, k) => (k in t ? t[k] : 0) })
function withCounts(p) {
  return { ...p, counts: zeroCounts(p.counts) }
}

export const loadCompetitions = () => get('competitions.json')
export const loadIndex = (c = current) => get(`${c}/index.json`)
export const loadMatch = (id, c = current) => get(`${c}/match/${id}.json`).then((m) => ({ ...m, passports: m.passports.map(withCounts) }))
export const loadPlayer = (pid, c = current) => get(`${c}/players/${pid}.json`).then((p) => ({ ...p, season: { ...p.season, counts: zeroCounts(p.season.counts) } }))
export const loadPlayersIndex = (c = current) => get(`${c}/players_index.json`)

export function useData(fn, deps) {
  const [state, set] = useState({ data: null, error: null })
  useEffect(() => {
    let live = true
    set({ data: null, error: null })
    fn().then((data) => live && set({ data, error: null }))
      .catch((e) => live && set({ data: null, error: e.message }))
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return state
}

// ---------------------------------------------------------------- routing (hash, works on GitHub Pages)
// #/<competition>/<page>/<args>; links from before competitions existed default to the World Cup.
function parse() {
  let parts = (window.location.hash.replace(/^#\/?/, '') || '').split('/').filter(Boolean)
  let comp = DEFAULT_COMP
  if (parts[0] && (COMP_KEYS.includes(parts[0]) || parts[0].startsWith('AF_'))) { comp = parts[0]; parts = parts.slice(1) }
  current = comp
  return { comp, page: parts[0] || 'home', args: parts.slice(1) }
}
export function useRoute() {
  const [r, set] = useState(parse)
  useEffect(() => {
    const on = () => { set(parse()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return r
}
const base = (c) => `#/${c || current}`
export const href = {
  home: (c) => base(c),
  match: (m, c) => `${base(c)}/match/${m}`,
  passport: (m, p, c) => `${base(c)}/p/${m}/${p}`,
  season: (p, c) => `${base(c)}/season/${p}`,
  compare: (m1, p1, m2, p2, c) => (m2 ? `${base(c)}/compare/${m1}/${p1}/${m2}/${p2}` : `${base(c)}/compare/${m1}/${p1}`),
}

// ---------------------------------------------------------------- words
export const VERDICT_CLASS = {
  'STATEMENT GAME': 'v-statement',
  EXCELLENT: 'v-excellent',
  SOLID: 'v-solid',
  'QUIET GAME': 'v-quiet',
  'OFF DAY': 'v-off',
  'NOT RATED': 'v-none',
}
export const verdictLabel = (v) => ({
  'STATEMENT GAME': 'Statement game', EXCELLENT: 'Excellent', SOLID: 'Solid',
  'QUIET GAME': 'Quiet game', 'OFF DAY': 'Off day', 'NOT RATED': 'Not rated',
}[v] || v)

export const reducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

export function fmtStat(kind, v) {
  if (v === null || v === undefined) return null
  if (kind === 'pct') return `${Math.round(v)}%`
  if (kind === 'p90') return `${v.toFixed(2)} per 90`
  return v.toFixed(2)
}

export const minutes = (m) => `${Math.round(m)}′`

export const initials = (name) => name.split(/[\s-]+/).filter(Boolean).map((w) => w[0]).slice(0, 2).join('').toUpperCase()

export function fmtDate(d) {
  return new Date(`${d}T12:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

// Machine-readable zone, passport style: 44 chars per line, < as filler.
export function mrz(p, match, comp) {
  const clean = (s) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toUpperCase().replace(/[^A-Z0-9]+/g, '<')
  const pad = (s) => (s + '<'.repeat(44)).slice(0, 44)
  const names = (p.player_full_name || p.player).split(' ')
  const l1 = pad(`P<${clean(p.team).slice(0, 3)}${clean(names.slice(-1)[0])}<<${clean(names.slice(0, -1).join(' '))}`)
  const l2 = pad(`${String(p.match_id)}<${String(p.player_id)}<${p.group}<${String(p.score ?? 0).padStart(3, '0')}<${clean(comp)}<${match.date.replaceAll('-', '')}`)
  return [l1, l2]
}
