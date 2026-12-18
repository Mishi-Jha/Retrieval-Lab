import { useEffect, useState } from 'react'
import Dashboard from './pages/Dashboard.jsx'
import Documents from './pages/Documents.jsx'
import Evaluate from './pages/Evaluate.jsx'
import Indexes from './pages/Indexes.jsx'
import Search from './pages/Search.jsx'

const PAGES = [
  { id: 'documents', label: 'Documents', component: Documents },
  { id: 'indexes', label: 'Indexes', component: Indexes },
  { id: 'search', label: 'Search', component: Search },
  { id: 'evaluate', label: 'Evaluate', component: Evaluate },
  { id: 'dashboard', label: 'Dashboard', component: Dashboard },
]

function currentPage() {
  const id = window.location.hash.slice(1)
  return PAGES.some((p) => p.id === id) ? id : 'documents'
}

export default function App() {
  const [page, setPage] = useState(currentPage)

  useEffect(() => {
    const onHashChange = () => setPage(currentPage())
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  const Page = PAGES.find((p) => p.id === page).component

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center gap-8 px-6">
          <div className="py-4">
            <h1 className="text-base font-semibold text-slate-900">Retrieval Lab</h1>
            <p className="text-xs text-slate-500">Why did my RAG system retrieve that?</p>
          </div>
          <nav className="flex gap-1 self-stretch">
            {PAGES.map((p) => (
              <a
                key={p.id}
                href={`#${p.id}`}
                className={`flex items-center border-b-2 px-3 text-sm font-medium ${
                  p.id === page
                    ? 'border-indigo-600 text-indigo-700'
                    : 'border-transparent text-slate-500 hover:text-slate-800'
                }`}
              >
                {p.label}
              </a>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-6 py-8">
        <Page />
      </main>
    </div>
  )
}
