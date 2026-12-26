import SignIn from './account/SignIn'
import AdminPage from './admin/AdminPage'
import { token } from './api'
import ChildApp from './child/ChildApp'
import DebugPage from './debug/DebugPage'
import ParentApp from './parent/ParentApp'

// One screen per URL. ponytail: plain path switch; add a router if screens gain sub-routes.
export default function App() {
  const path = window.location.pathname
  if (path.startsWith('/admin')) return <AdminPage /> // the owner's key, not an account
  if (!token()) return <SignIn parent={path.startsWith('/parent')} />
  if (path.startsWith('/parent')) return <ParentApp />
  if (path.startsWith('/debug')) return <DebugPage />
  return <ChildApp />
}
