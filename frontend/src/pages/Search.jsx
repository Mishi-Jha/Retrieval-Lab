import { useState } from 'react'
import { api } from '../api.js'
import { Badge, Button, Card, Empty, ErrorBanner, Field, Highlight, Input, Select, Spinner } from '../components/ui.jsx'
import { configLabel, useResource } from '../lib.js'

const MAX_COLUMNS = 3
const METHOD_LABELS = { vector: 'Vector (semantic)', bm25: 'BM25 (keyword)', hybrid: 'Hybrid' }

export default function Search() {
  const indexes = useResource(api.listIndexes)
  const ready = (indexes.data || []).filter((i) => i.status === 'ready')

  const [query, setQuery] = useState('')
  const [topK, setTopK] = useState(5)
  const [chosenColumns, setColumns] = useState(null)
  const [results, setResults] = useState({})
  const [running, setRunning] = useState(false)

  // Until the user edits them, compare the newest ready index across all three search methods.
  const columns =
    chosenColumns ??
    (ready.length
      ? ['vector', 'bm25', 'hybrid'].map((method, i) => ({ key: i + 1, index_id: ready[0].id, method, alpha: 0.5 }))
      : [])

  const updateColumn = (key, patch) => setColumns(columns.map((c) => (c.key === key ? { ...c, ...patch } : c)))

  function addColumn() {
    const last = columns[columns.length - 1]
    setColumns([...columns, { ...(last || { index_id: ready[0]?.id, method: 'vector', alpha: 0.5 }), key: Date.now() }])
  }

  async function run(e) {
    e.preventDefault()
    if (!query.trim()) return
    setRunning(true)
    const entries = await Promise.all(
      columns.map(async (col) => {
        try {
          const body = { index_id: Number(col.index_id), query, method: col.method, top_k: Number(topK), alpha: Number(col.alpha) }
          return [col.key, { data: await api.search(body) }]
        } catch (error) {
          return [col.key, { error }]
        }
      }),
    )
    setResults(Object.fromEntries(entries))
    setRunning(false)
  }

  if (indexes.loading) return <Spinner />
  if (!ready.length) {
    return (
      <>
        <ErrorBanner error={indexes.error} />
        <Empty>
          No ready index yet. Upload documents and build an index on the <a className="text-indigo-600 underline" href="#indexes">Indexes</a> page.
        </Empty>
      </>
    )
  }

  const indexOptions = ready.map((i) => ({ value: i.id, label: `${i.name} — ${configLabel(i)}` }))
  const chunkFrequency = countChunks(Object.values(results))

  return (
    <div className="space-y-6">
      <Card>
        <form onSubmit={run} className="flex flex-wrap items-end gap-3">
          <Field label="Query" className="min-w-72 flex-1">
            <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ask something about your documents…" autoFocus />
          </Field>
          <Field label="Top K" className="w-24">
            <Input type="number" min={1} max={50} value={topK} onChange={(e) => setTopK(e.target.value)} />
          </Field>
          <Button type="submit" disabled={running || !query.trim() || !columns.length}>
            {running && <Spinner />} Search
          </Button>
        </form>
      </Card>

      <div className={`grid gap-4 ${['', 'lg:grid-cols-1', 'lg:grid-cols-2', 'lg:grid-cols-3'][columns.length]}`}>
        {columns.map((col, i) => {
          const index = ready.find((x) => x.id === Number(col.index_id))
          const result = results[col.key]
          return (
            <Card
              key={col.key}
              title={`Configuration ${String.fromCharCode(65 + i)}`}
              actions={
                columns.length > 1 && (
                  <Button size="sm" variant="ghost" onClick={() => setColumns(columns.filter((c) => c.key !== col.key))}>
                    Remove
                  </Button>
                )
              }
            >
              <div className="space-y-3">
                <Select value={col.index_id} onChange={(e) => updateColumn(col.key, { index_id: e.target.value })} options={indexOptions} />
                <Select
                  value={col.method}
                  onChange={(e) => updateColumn(col.key, { method: e.target.value })}
                  options={Object.entries(METHOD_LABELS).map(([value, label]) => ({ value, label }))}
                />
                {col.method === 'hybrid' && (
                  <Field label={`α = ${col.alpha} (vector weight; 1 − α for BM25)`}>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.1}
                      value={col.alpha}
                      onChange={(e) => updateColumn(col.key, { alpha: e.target.value })}
                      className="w-full accent-indigo-600"
                    />
                  </Field>
                )}
                {index && <p className="text-xs text-slate-500">{index.num_chunks} chunks in index</p>}
              </div>

              <div className="mt-4 border-t border-slate-100 pt-4">
                {!result ? (
                  <p className="text-sm text-slate-400">Run a query to see results.</p>
                ) : result.error ? (
                  <ErrorBanner error={result.error} />
                ) : (
                  <ResultList response={result.data} query={query} frequency={chunkFrequency} columnCount={columns.length} />
                )}
              </div>
            </Card>
          )
        })}
      </div>

      {columns.length < MAX_COLUMNS && (
        <Button variant="secondary" onClick={addColumn}>
          + Add configuration
        </Button>
      )}
    </div>
  )
}

function countChunks(results) {
  const counts = {}
  for (const r of results) for (const hit of r.data?.results || []) counts[hit.chunk_id] = (counts[hit.chunk_id] || 0) + 1
  return counts
}

function ResultList({ response, query, frequency, columnCount }) {
  if (!response.results.length) return <Empty>No matching chunks.</Empty>
  return (
    <div className="space-y-3">
      <p className="text-xs text-slate-500">
        {response.results.length} results in <span className="font-medium tabular-nums">{response.latency_ms} ms</span>
      </p>
      {response.results.map((hit) => (
        <ResultCard key={hit.chunk_id} hit={hit} query={query} sharedBy={columnCount > 1 ? frequency[hit.chunk_id] : 0} />
      ))}
    </div>
  )
}

function ResultCard({ hit, query, sharedBy }) {
  const [expanded, setExpanded] = useState(false)
  const long = hit.text.length > 320
  const text = expanded || !long ? hit.text : `${hit.text.slice(0, 320)}…`

  return (
    <article className="rounded-lg border border-slate-200 p-3">
      <div className="mb-2 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">{hit.rank}</span>
          <span className="text-sm font-semibold tabular-nums text-slate-900">{hit.score.toFixed(3)}</span>
        </div>
        <div className="flex gap-1">
          {hit.vector_score !== null && <Badge tone="indigo">vec {hit.vector_score.toFixed(3)}</Badge>}
          {hit.bm25_score !== null && <Badge tone="amber">bm25 {hit.bm25_score.toFixed(2)}</Badge>}
        </div>
      </div>
      <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
        <Highlight text={text} query={query} />
      </p>
      {long && (
        <button type="button" className="mt-1 text-xs font-medium text-indigo-600" onClick={() => setExpanded(!expanded)}>
          {expanded ? 'Show less' : 'Show full chunk'}
        </button>
      )}
      <footer className="mt-2 flex flex-wrap gap-x-3 text-xs text-slate-500">
        <span className="font-medium text-slate-600">{hit.filename}</span>
        <span>chunk #{hit.position}</span>
        <span>
          chars {hit.start_char}–{hit.end_char}
        </span>
        {sharedBy > 1 && <span className="text-emerald-700">also in {sharedBy - 1} other column(s)</span>}
      </footer>
    </article>
  )
}
