import { useState } from 'react'
import { api } from '../api.js'
import { LatencyBars, MetricBars } from '../components/charts.jsx'
import ExperimentDetail from '../components/ExperimentDetail.jsx'
import ExperimentTable from '../components/ExperimentTable.jsx'
import { Card, Empty, ErrorBanner, Field, Select, Spinner } from '../components/ui.jsx'
import { configLabel, experimentLabel, pct, useResource } from '../lib.js'

const SORTS = {
  mrr: { label: 'MRR', value: (e) => -e.metrics.mrr },
  recall: { label: 'Recall@K', value: (e) => -e.metrics.recall },
  precision: { label: 'Precision@K', value: (e) => -e.metrics.precision },
  latency: { label: 'Latency', value: (e) => e.metrics.latency_mean_ms },
  newest: { label: 'Newest', value: (e) => -e.id },
}

export default function Dashboard() {
  const testSets = useResource(api.listTestSets)
  const [chosenSet, setChosenSet] = useState(null)
  const testSetId = testSets.data?.some((t) => t.id === chosenSet) ? chosenSet : (testSets.data?.[0]?.id ?? null)

  const experiments = useResource(() => (testSetId ? api.listExperiments(testSetId) : Promise.resolve([])), [testSetId])
  const [method, setMethod] = useState('all')
  const [sort, setSort] = useState('mrr')
  const [detailId, setDetailId] = useState(null)

  if (testSets.loading) return <Spinner />
  if (!testSets.data?.length) {
    return (
      <>
        <ErrorBanner error={testSets.error} />
        <Empty>
          No experiments yet. Create a test set and run experiments on the <a className="text-indigo-600 underline" href="#evaluate">Evaluate</a> page, or run{' '}
          <code className="rounded bg-slate-100 px-1">python scripts/seed_demo.py</code> to load the demo.
        </Empty>
      </>
    )
  }

  const rows = (experiments.data || [])
    .filter((e) => method === 'all' || e.search_method === method)
    .sort((a, b) => SORTS[sort].value(a) - SORTS[sort].value(b))

  return (
    <div className="space-y-6">
      <ErrorBanner error={experiments.error} />

      {/* Filters live in one row above the charts and drive every view below. */}
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Test set" className="w-64">
          <Select
            value={testSetId ?? ''}
            onChange={(e) => {
              setChosenSet(Number(e.target.value))
              setDetailId(null)
            }}
            options={testSets.data.map((t) => ({ value: t.id, label: `${t.name} (${t.num_queries} queries)` }))}
          />
        </Field>
        <Field label="Search method" className="w-44">
          <Select
            value={method}
            onChange={(e) => setMethod(e.target.value)}
            options={[{ value: 'all', label: 'All methods' }, 'vector', 'bm25', 'hybrid']}
          />
        </Field>
        <Field label="Sort by" className="w-44">
          <Select value={sort} onChange={(e) => setSort(e.target.value)} options={Object.entries(SORTS).map(([value, s]) => ({ value, label: s.label }))} />
        </Field>
      </div>

      {experiments.loading ? (
        <Spinner />
      ) : rows.length === 0 ? (
        <Empty>No experiments for this selection.</Empty>
      ) : (
        <>
          <Highlights experiments={rows} />

          <div className="grid gap-6 xl:grid-cols-5">
            <Card title="Retrieval quality" className="xl:col-span-3">
              <MetricBars experiments={rows} onSelect={setDetailId} />
            </Card>
            <Card title="Mean retrieval latency" className="xl:col-span-2">
              <LatencyBars experiments={rows} onSelect={setDetailId} />
              <p className="mt-3 text-xs text-slate-400">Includes query embedding. Hover for p50/p95.</p>
            </Card>
          </div>

          <Card title={`All experiments (${rows.length})`}>
            <ExperimentTable experiments={rows} selectedId={detailId} onSelect={setDetailId} />
          </Card>

          {detailId && <ExperimentDetail key={detailId} experimentId={detailId} onClose={() => setDetailId(null)} />}
        </>
      )}
    </div>
  )
}

function Highlights({ experiments }) {
  const bestBy = (fn) => experiments.reduce((best, e) => (fn(e) > fn(best) ? e : best))
  const tiles = [
    { label: 'Best MRR', experiment: bestBy((e) => e.metrics.mrr), value: (e) => e.metrics.mrr.toFixed(3) },
    { label: 'Best Recall@K', experiment: bestBy((e) => e.metrics.recall), value: (e) => pct(e.metrics.recall) },
    { label: 'Fastest', experiment: bestBy((e) => -e.metrics.latency_mean_ms), value: (e) => `${e.metrics.latency_mean_ms} ms` },
  ]
  const splitQueries = Math.max(...experiments.map((e) => e.metrics.unanswerable_queries))
  const worst = experiments.find((e) => e.metrics.unanswerable_queries === splitQueries)

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {tiles.map(({ label, experiment, value }) => (
        <div key={label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-xs font-medium text-slate-500">{label}</p>
          <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{value(experiment)}</p>
          <p className="mt-1 truncate text-xs text-slate-600" title={experimentLabel(experiment)}>
            {experimentLabel(experiment)}
          </p>
          <p className="truncate text-xs text-slate-400">{configLabel(experiment)}</p>
        </div>
      ))}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <p className="text-xs font-medium text-slate-500">Answers split by chunking</p>
        <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">
          {splitQueries} <span className="text-sm font-normal text-slate-500">/ {worst.metrics.num_queries} queries</span>
        </p>
        <p className="mt-1 text-xs text-slate-600">
          {splitQueries > 0 ? `worst: ${worst.index_name} (${configLabel(worst)})` : 'Every answer fits inside a single chunk.'}
        </p>
      </div>
    </div>
  )
}
