import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { configLabel, pct } from '../lib.js'
import { Badge, Button, Card, ErrorBanner, Spinner } from './ui.jsx'

/** Per-query drill-down for one experiment: what was retrieved and whether it was relevant.
 * Render with key={experimentId} so switching experiments starts from a clean state. */
export default function ExperimentDetail({ experimentId, onClose }) {
  const [experiment, setExperiment] = useState(null)
  const [error, setError] = useState(null)
  const [open, setOpen] = useState(null)

  useEffect(() => {
    api.getExperiment(experimentId).then(setExperiment).catch(setError)
  }, [experimentId])

  if (error) return <ErrorBanner error={error} />
  if (!experiment) return <Spinner />

  return (
    <Card
      title={`Per-query results · ${experiment.name}`}
      actions={
        onClose && (
          <Button size="sm" variant="ghost" onClick={onClose}>
            Close
          </Button>
        )
      }
    >
      <p className="mb-4 text-xs text-slate-500">
        {configLabel(experiment)} · {experiment.search_method}
        {experiment.alpha !== null && ` (α=${experiment.alpha})`} · top {experiment.top_k} · test set “{experiment.test_set_name}”
      </p>
      <table className="w-full text-sm">
        <thead className="text-left text-xs text-slate-500">
          <tr>
            <th className="pb-2 font-medium">Query</th>
            <th className="pb-2 text-right font-medium">P@K</th>
            <th className="pb-2 text-right font-medium">R@K</th>
            <th className="pb-2 text-right font-medium">RR</th>
            <th className="pb-2 text-right font-medium">Relevant chunks</th>
            <th className="pb-2 text-right font-medium">Latency</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {experiment.results.map((r) => (
            <QueryRow key={r.test_query_id} result={r} open={open === r.test_query_id} onToggle={() => setOpen(open === r.test_query_id ? null : r.test_query_id)} />
          ))}
        </tbody>
      </table>
    </Card>
  )
}

function QueryRow({ result, open, onToggle }) {
  const failed = result.reciprocal_rank === 0
  return (
    <>
      <tr onClick={onToggle} className="cursor-pointer hover:bg-slate-50">
        <td className="py-2 pr-3">
          <span className="mr-2 text-slate-400">{open ? '▾' : '▸'}</span>
          <span className={failed ? 'text-rose-700' : ''}>{result.query}</span>
          {result.num_relevant === 0 && (
            <span className="ml-2">
              <Badge tone="red">answer split by chunking</Badge>
            </span>
          )}
        </td>
        <td className="py-2 text-right tabular-nums">{pct(result.precision)}</td>
        <td className="py-2 text-right tabular-nums">{pct(result.recall)}</td>
        <td className="py-2 text-right tabular-nums">{result.reciprocal_rank.toFixed(2)}</td>
        <td className="py-2 text-right tabular-nums">{result.num_relevant}</td>
        <td className="py-2 text-right tabular-nums">{result.latency_ms} ms</td>
      </tr>
      {open && (
        <tr>
          <td colSpan={6} className="bg-slate-50 px-4 py-3">
            {result.num_relevant === 0 && (
              <p className="mb-2 text-xs text-rose-700">
                No chunk in this index contains an expected phrase in full, so no configuration of search can succeed. Try larger chunks or more overlap.
              </p>
            )}
            <ol className="space-y-2">
              {result.retrieved.map((hit) => (
                <li
                  key={hit.chunk_id}
                  className={`rounded-md border bg-white p-2 text-sm ${hit.relevant ? 'border-emerald-300' : 'border-slate-200'}`}
                >
                  <div className="mb-1 flex items-center gap-2 text-xs text-slate-500">
                    <span className="font-semibold text-slate-700">#{hit.rank}</span>
                    <Badge tone={hit.relevant ? 'green' : 'gray'}>{hit.relevant ? 'relevant' : 'not relevant'}</Badge>
                    <span>score {hit.score.toFixed(3)}</span>
                    <span>{hit.filename}</span>
                  </div>
                  <p className="text-slate-700">{hit.text}</p>
                </li>
              ))}
              {result.retrieved.length === 0 && <li className="text-xs text-slate-500">Nothing retrieved.</li>}
            </ol>
          </td>
        </tr>
      )}
    </>
  )
}
