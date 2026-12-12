// All data is static JSON built by the pipeline (pipeline/export.py).
const BASE = `${import.meta.env.BASE_URL}data`

const cache = new Map()
async function get(path) {
  if (!cache.has(path)) {
    cache.set(path, fetch(`${BASE}/${path}`).then((r) => {
      if (!r.ok) throw new Error(`${path}: ${r.status}`)
      return r.json()
    }))
  }
  return cache.get(path)
}

export const COMPETITIONS = [{ key: '43_106', label: 'FIFA World Cup 2022' }]
export const loadIndex = (comp) => get(`${comp}/index.json`)
export const loadMatch = (comp, id) => get(`${comp}/match/${id}.json`)
export const loadPlayers = (comp) => get(`${comp}/players.json`)
