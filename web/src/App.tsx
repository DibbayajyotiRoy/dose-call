import ChildApp from './child/ChildApp'
import DebugPage from './debug/DebugPage'
import ParentApp from './parent/ParentApp'

// Three screens, one per URL. ponytail: plain path switch; add a router if screens gain sub-routes.
export default function App() {
  const path = window.location.pathname
  if (path.startsWith('/parent')) return <ParentApp />
  if (path.startsWith('/debug')) return <DebugPage />
  return <ChildApp />
}
