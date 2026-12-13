import { useRoute } from './lib.js'
import Home from './pages/Home.jsx'
import Match from './pages/Match.jsx'
import Passport from './pages/Passport.jsx'
import Season from './pages/Season.jsx'
import Compare from './pages/Compare.jsx'

export default function App() {
  const { page, args } = useRoute()
  if (page === 'match' && args[0]) return <Match id={args[0]} />
  if (page === 'p' && args[1]) return <Passport mid={args[0]} pid={args[1]} />
  if (page === 'season' && args[0]) return <Season pid={args[0]} />
  if (page === 'compare' && args[1]) return <Compare args={args} />
  return <Home />
}
