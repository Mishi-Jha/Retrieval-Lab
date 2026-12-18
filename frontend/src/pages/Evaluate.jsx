import { useState } from 'react'
import { api } from '../api.js'
import ExperimentDetail from '../components/ExperimentDetail.jsx'
import {
  Badge,
  Button,
  Card,
  Empty,
  ErrorBanner,
  Field,
  Input,
  Spinner,
  TextArea,
} from '../components/ui.jsx'
import { configLabel, pct, useResource } from '../lib.js'

const METHODS = ['vector', 'bm25', 'hybrid']

export default function Evaluate() {
  const testSets = useResource(api.listTestSets)
  const documents = useResource(api.listDocuments)
  const indexes = useResource(api.listIndexes)
  const [chosenId, setSelectedId] = useState(null)
  const [error, setError] = useState(null)
  // Default to the newest test set until the user picks one.
  const selectedId = testSets.data?.some((t) => t.id === chosenId) ? chosenId : (testSets.data?.[0]?.id ?? null)

  return (
    <div className="space-y-6">
      <ErrorBanner error={error || testSets.error} onClose={() => setError(null)} />
      <div className="grid gap-6 lg:grid-cols-4">
        <TestSetList
          testSets={testSets.data || []}
          selectedId={selectedId}
          onSelect={setSelectedId}
          onChanged={(id) => {
            testSets.reload()
            setSelectedId(id)
          }}
          onError={setError}
        />
        <div className="space-y-6 lg:col-span-3">
          {selectedId ? (
            <TestSetEditor
              key={selectedId}
              testSetId={selectedId}
              documents={documents.data || []}
              indexes={(indexes.data || []).filter((i) => i.status === 'ready')}
              onChanged={testSets.reload}
              onError={setError}
            />
          ) : (
            <Card title="How evaluation works">
              <div className="space-y-2 text-sm text-slate-600">
                <p>Create a test set of questions and label what a correct answer looks like:</p>
                <ul className="list-disc space-y-1 pl-5">
                  <li>
                    <b>Expected phrases</b>: text the right chunk must contain, for example a key sentence fragment from the answer.
                  </li>
                  <li>
                    <b>Relevant documents</b>: optionally restrict relevance to specific source files.
                  </li>
                </ul>
                <p>Labels don't depend on how the documents are chunked, so you can fairly compare chunking strategies, models and search methods.</p>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}

function TestSetList({ testSets, selectedId, onSelect, onChanged, onError }) {
  const [name, setName] = useState('')

  async function create(e) {
    e.preventDefault()
    if (!name.trim()) return
    try {
      const created = await api.createTestSet({ name: name.trim() })
      setName('')
      onChanged(created.id)
    } catch (err) {
      onError(err)
    }
  }

  return (
    <Card title="Test sets">
      <form onSubmit={create} className="mb-4 flex gap-2">
        <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="New test set name" />
        <Button type="submit" disabled={!name.trim()}>
          Add
        </Button>
      </form>
      {testSets.length === 0 ? (
        <p className="text-sm text-slate-500">No test sets yet.</p>
      ) : (
        <ul className="space-y-1">
          {testSets.map((t) => (
            <li key={t.id}>
              <button
                type="button"
                onClick={() => onSelect(t.id)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm ${
                  t.id === selectedId ? 'bg-indigo-50 font-medium text-indigo-700' : 'hover:bg-slate-50'
                }`}
              >
                <span className="truncate">{t.name}</span>
                <span className="text-xs text-slate-500">{t.num_queries} q</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

function TestSetEditor({ testSetId, documents, indexes, onChanged, onError }) {
  const testSet = useResource(() => api.getTestSet(testSetId), [testSetId])
  const experiments = useResource(() => api.listExperiments(testSetId), [testSetId])
  const [detailId, setDetailId] = useState(null)

  if (testSet.loading) return <Spinner />
  if (!testSet.data) return <ErrorBanner error={testSet.error} />

  const docName = (id) => documents.find((d) => d.id === id)?.filename || `#${id}`

  async function removeQuery(queryId) {
    try {
      await api.deleteTestQuery(testSetId, queryId)
      testSet.reload()
      onChanged()
    } catch (e) {
      onError(e)
    }
  }

  async function removeSet() {
    if (!window.confirm(`Delete test set "${testSet.data.name}" and its experiments?`)) return
    try {
      await api.deleteTestSet(testSetId)
      window.location.reload()
    } catch (e) {
      onError(e)
    }
  }

  return (
    <>
      <Card
        title={`${testSet.data.name} · ${testSet.data.queries.length} queries`}
        actions={
          <Button size="sm" variant="danger" onClick={removeSet}>
            Delete set
          </Button>
        }
      >
        {testSet.data.queries.length === 0 ? (
          <Empty>Add labelled queries below.</Empty>
        ) : (
          <ul className="divide-y divide-slate-100">
            {testSet.data.queries.map((q) => (
              <li key={q.id} className="flex items-start justify-between gap-4 py-2">
                <div className="min-w-0 text-sm">
                  <p className="font-medium text-slate-800">{q.query}</p>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {q.expected_phrases.map((p) => (
                      <Badge key={p} tone="green">
                        “{p}”
                      </Badge>
                    ))}
                    {q.relevant_doc_ids.map((id) => (
                      <Badge key={id}>📄 {docName(id)}</Badge>
                    ))}
                  </div>
                </div>
                <Button size="sm" variant="danger" onClick={() => removeQuery(q.id)}>
                  Remove
                </Button>
              </li>
            ))}
          </ul>
        )}
        <AddQueryForm
          testSetId={testSetId}
          documents={documents}
          onAdded={() => {
            testSet.reload()
            onChanged()
          }}
          onError={onError}
        />
      </Card>

      <RunExperimentsForm
        testSetId={testSetId}
        indexes={indexes}
        disabled={testSet.data.queries.length === 0}
        onDone={experiments.reload}
        onError={onError}
      />

      <Card title="Experiments on this test set">
        {!experiments.data?.length ? (
          <Empty>No experiments yet.</Empty>
        ) : (
          <ExperimentTable experiments={experiments.data} selectedId={detailId} onSelect={setDetailId} />
        )}
      </Card>

      {detailId && <ExperimentDetail key={detailId} experimentId={detailId} onClose={() => setDetailId(null)} />}
    </>
  )
}

function AddQueryForm({ testSetId, documents, onAdded, onError }) {
  const [query, setQuery] = useState('')
  const [phrases, setPhrases] = useState('')
  const [docIds, setDocIds] = useState([])

  async function submit(e) {
    e.preventDefault()
    try {
      await api.addTestQuery(testSetId, {
        query: query.trim(),
        expected_phrases: phrases.split('\n').map((p) => p.trim()).filter(Boolean),
        relevant_doc_ids: docIds,
      })
      setQuery('')
      setPhrases('')
      setDocIds([])
      onAdded()
    } catch (err) {
      onError(err)
    }
  }

  const toggle = (id) => setDocIds(docIds.includes(id) ? docIds.filter((d) => d !== id) : [...docIds, id])

  return (
    <form onSubmit={submit} className="mt-4 space-y-3 rounded-lg bg-slate-50 p-4">
      <p className="text-xs font-semibold tracking-wide text-slate-500 uppercase">Add query</p>
      <Field label="Question">
        <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="What does BM25 stand for?" />
      </Field>
      <div className="grid gap-3 md:grid-cols-2">
        <Field label="Expected phrases (one per line)" hint="A chunk is relevant if it contains any of these.">
          <TextArea rows={3} value={phrases} onChange={(e) => setPhrases(e.target.value)} placeholder="Best Matching 25" />
        </Field>
        <div>
          <span className="mb-1 block text-xs font-medium text-slate-600">Relevant documents (optional)</span>
          <div className="max-h-28 space-y-1 overflow-auto rounded-lg border border-slate-200 bg-white p-2">
            {documents.map((d) => (
              <label key={d.id} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={docIds.includes(d.id)} onChange={() => toggle(d.id)} />
                <span className="truncate">{d.filename}</span>
              </label>
            ))}
            {!documents.length && <p className="text-xs text-slate-400">No documents.</p>}
          </div>
        </div>
      </div>
      <Button type="submit" disabled={!query.trim() || (!phrases.trim() && !docIds.length)}>
        Add query
      </Button>
    </form>
  )
}

function RunExperimentsForm({ testSetId, indexes, disabled, onDone, onError }) {
  const [indexIds, setIndexIds] = useState([])
  const [methods, setMethods] = useState(['vector', 'bm25', 'hybrid'])
  const [topK, setTopK] = useState(5)
  const [alpha, setAlpha] = useState(0.5)
  const [running, setRunning] = useState(false)

  const toggle = (list, setList, value) => setList(list.includes(value) ? list.filter((v) => v !== value) : [...list, value])
  const runs = indexIds.length * methods.length

  async function run() {
    setRunning(true)
    try {
      await api.runExperiments({ index_ids: indexIds, methods, test_set_id: testSetId, top_k: Number(topK), alpha: Number(alpha) })
      onDone()
    } catch (e) {
      onError(e)
    } finally {
      setRunning(false)
    }
  }

  return (
    <Card title="Run experiments">
      {indexes.length === 0 ? (
        <Empty>Build at least one index first.</Empty>
      ) : (
        <div className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <span className="mb-1 block text-xs font-medium text-slate-600">Indexes</span>
              <div className="max-h-40 space-y-1 overflow-auto rounded-lg border border-slate-200 p-2">
                {indexes.map((i) => (
                  <label key={i.id} className="flex items-center gap-2 text-sm">
                    <input type="checkbox" checked={indexIds.includes(i.id)} onChange={() => toggle(indexIds, setIndexIds, i.id)} />
                    <span className="truncate">
                      {i.name} <span className="text-xs text-slate-400">({configLabel(i)})</span>
                    </span>
                  </label>
                ))}
              </div>
            </div>
            <div className="space-y-3">
              <div>
                <span className="mb-1 block text-xs font-medium text-slate-600">Search methods</span>
                <div className="flex gap-4">
                  {METHODS.map((m) => (
                    <label key={m} className="flex items-center gap-2 text-sm">
                      <input type="checkbox" checked={methods.includes(m)} onChange={() => toggle(methods, setMethods, m)} />
                      {m}
                    </label>
                  ))}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Top K">
                  <Input type="number" min={1} max={50} value={topK} onChange={(e) => setTopK(e.target.value)} />
                </Field>
                <Field label="Hybrid α">
                  <Input type="number" min={0} max={1} step={0.1} value={alpha} onChange={(e) => setAlpha(e.target.value)} />
                </Field>
              </div>
            </div>
          </div>
          <Button onClick={run} disabled={disabled || running || runs === 0}>
            {running && <Spinner />} Run {runs} experiment{runs === 1 ? '' : 's'}
          </Button>
          {disabled && <p className="text-xs text-slate-500">Add queries to the test set first.</p>}
        </div>
      )}
    </Card>
  )
}

export function ExperimentTable({ experiments, selectedId, onSelect }) {
  const best = (key, higher = true) => {
    const values = experiments.map((e) => e.metrics[key])
    return higher ? Math.max(...values) : Math.min(...values)
  }
  const bests = { precision: best('precision'), recall: best('recall'), mrr: best('mrr'), latency_mean_ms: best('latency_mean_ms', false) }
  const cell = (e, key, format) => (
    <td className={`py-2 text-right tabular-nums ${e.metrics[key] === bests[key] && experiments.length > 1 ? 'font-semibold text-emerald-700' : ''}`}>
      {format(e.metrics[key])}
    </td>
  )

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="text-left text-xs text-slate-500">
          <tr>
            <th className="pb-2 font-medium">Index</th>
            <th className="pb-2 font-medium">Configuration</th>
            <th className="pb-2 font-medium">Method</th>
            <th className="pb-2 text-right font-medium">P@K</th>
            <th className="pb-2 text-right font-medium">R@K</th>
            <th className="pb-2 text-right font-medium">MRR</th>
            <th className="pb-2 text-right font-medium">Latency</th>
            <th className="pb-2 text-right font-medium">Split</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {experiments.map((e) => (
            <tr
              key={e.id}
              onClick={() => onSelect(e.id)}
              className={`cursor-pointer ${e.id === selectedId ? 'bg-indigo-50' : 'hover:bg-slate-50'}`}
            >
              <td className="py-2 font-medium text-slate-800">{e.index_name}</td>
              <td className="py-2 text-xs text-slate-500">{configLabel(e)}</td>
              <td className="py-2">
                {e.search_method}
                {e.alpha !== null && <span className="text-xs text-slate-400"> α={e.alpha}</span>}
                <span className="text-xs text-slate-400"> k={e.top_k}</span>
              </td>
              {cell(e, 'precision', pct)}
              {cell(e, 'recall', pct)}
              {cell(e, 'mrr', (v) => v.toFixed(3))}
              {cell(e, 'latency_mean_ms', (v) => `${v} ms`)}
              <td className="py-2 text-right tabular-nums text-slate-500">{e.metrics.unanswerable_queries}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-xs text-slate-400">
        Best value per metric in green. “Split” = queries whose answer no single chunk contains. Click a row for per-query details.
      </p>
    </div>
  )
}
