import { useEffect, useState } from 'react'
import { api } from '../api.js'
import {
  Badge,
  Button,
  Card,
  Empty,
  ErrorBanner,
  Field,
  Input,
  Select,
  Spinner,
  StatusBadge,
} from '../components/ui.jsx'
import { configLabel, shortModel, useResource } from '../lib.js'

const STRATEGY_HELP = {
  fixed: 'Sliding windows of N characters. Ignores word and sentence boundaries.',
  recursive: 'Splits on paragraphs → lines → sentences → words, then merges pieces up to N characters.',
  sentence: 'Packs whole sentences into chunks of up to N characters.',
}

const PAGE_SIZE = 50

export default function Indexes() {
  const options = useResource(api.options)
  const documents = useResource(api.listDocuments)
  const indexes = useResource(api.listIndexes)
  const [error, setError] = useState(null)
  const [browsing, setBrowsing] = useState(null)

  // Poll while any index is still building.
  const building = indexes.data?.some((i) => i.status === 'building')
  useEffect(() => {
    if (!building) return
    const timer = setInterval(indexes.reload, 1500)
    return () => clearInterval(timer)
  }, [building, indexes.reload])

  async function remove(index) {
    if (!window.confirm(`Delete index "${index.name}" and its experiments?`)) return
    try {
      await api.deleteIndex(index.id)
      if (browsing?.id === index.id) setBrowsing(null)
      indexes.reload()
    } catch (e) {
      setError(e)
    }
  }

  return (
    <div className="space-y-6">
      <ErrorBanner error={error || indexes.error || options.error} onClose={() => setError(null)} />
      <div className="grid gap-6 lg:grid-cols-5">
        <CreateIndexForm
          className="lg:col-span-2"
          options={options.data}
          documents={documents.data || []}
          onCreated={indexes.reload}
          onError={setError}
        />

        <Card title={`Indexes (${indexes.data?.length ?? 0})`} className="lg:col-span-3">
          {indexes.loading ? (
            <Spinner />
          ) : !indexes.data?.length ? (
            <Empty>No indexes yet. Each index is one retrieval configuration you can query and evaluate.</Empty>
          ) : (
            <ul className="divide-y divide-slate-100">
              {indexes.data.map((index) => (
                <li key={index.id} className="flex items-start justify-between gap-4 py-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-slate-900">{index.name}</span>
                      <StatusBadge status={index.status} />
                    </div>
                    <div className="mt-1 flex flex-wrap gap-1.5 text-xs">
                      <Badge tone="indigo">{index.chunking_strategy}</Badge>
                      <Badge>size {index.chunk_size}</Badge>
                      <Badge>overlap {index.chunk_overlap}</Badge>
                      <Badge>{shortModel(index.embedding_model)}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      {index.document_ids.length} document(s)
                      {index.status === 'ready' && ` · ${index.num_chunks} chunks · built in ${index.build_seconds}s`}
                    </p>
                    {index.error && <p className="mt-1 text-xs text-rose-600">{index.error}</p>}
                  </div>
                  <div className="flex shrink-0 gap-1">
                    <Button size="sm" variant="secondary" disabled={index.status !== 'ready'} onClick={() => setBrowsing(index)}>
                      Chunks
                    </Button>
                    <Button size="sm" variant="danger" onClick={() => remove(index)}>
                      Delete
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {browsing && (
        <ChunkBrowser index={browsing} documents={documents.data || []} onClose={() => setBrowsing(null)} onError={setError} />
      )}
    </div>
  )
}

function CreateIndexForm({ options, documents, onCreated, onError, className }) {
  const [form, setForm] = useState({
    name: '',
    chunking_strategy: 'recursive',
    chunk_size: 500,
    chunk_overlap: 50,
    embedding_model: 'all-MiniLM-L6-v2',
  })
  const [selectedDocs, setSelectedDocs] = useState(null) // null = all documents
  const [submitting, setSubmitting] = useState(false)

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))
  const chosen = selectedDocs ?? documents.map((d) => d.id)

  function toggleDoc(id) {
    setSelectedDocs(chosen.includes(id) ? chosen.filter((d) => d !== id) : [...chosen, id])
  }

  async function submit(e) {
    e.preventDefault()
    setSubmitting(true)
    try {
      await api.createIndex({
        ...form,
        name: form.name.trim() || `${form.chunking_strategy}-${form.chunk_size} ${shortModel(form.embedding_model)}`,
        chunk_size: Number(form.chunk_size),
        chunk_overlap: Number(form.chunk_overlap),
        document_ids: chosen,
      })
      setForm((f) => ({ ...f, name: '' }))
      onCreated()
    } catch (err) {
      onError(err)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Card title="New index" className={className}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Name" hint="Optional. Defaults to a summary of the configuration.">
          <Input value={form.name} onChange={set('name')} placeholder="e.g. small chunks + MiniLM" />
        </Field>

        <Field label="Chunking strategy" hint={STRATEGY_HELP[form.chunking_strategy]}>
          <Select value={form.chunking_strategy} onChange={set('chunking_strategy')} options={options?.chunking_strategies || ['recursive']} />
        </Field>

        <div className="grid grid-cols-2 gap-3">
          <Field label="Chunk size (characters)">
            <Input type="number" min={20} max={20000} value={form.chunk_size} onChange={set('chunk_size')} />
          </Field>
          <Field label="Overlap (characters)">
            <Input type="number" min={0} value={form.chunk_overlap} onChange={set('chunk_overlap')} />
          </Field>
        </div>

        <Field label="Embedding model">
          <Select value={form.embedding_model} onChange={set('embedding_model')} options={options?.embedding_models || [form.embedding_model]} />
        </Field>

        <div>
          <span className="mb-1 block text-xs font-medium text-slate-600">
            Documents ({chosen.length}/{documents.length})
          </span>
          {documents.length === 0 ? (
            <p className="text-xs text-slate-500">Upload documents first.</p>
          ) : (
            <div className="max-h-40 space-y-1 overflow-auto rounded-lg border border-slate-200 p-2">
              {documents.map((doc) => (
                <label key={doc.id} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={chosen.includes(doc.id)} onChange={() => toggleDoc(doc.id)} />
                  <span className="truncate">{doc.filename}</span>
                </label>
              ))}
            </div>
          )}
        </div>

        <Button type="submit" disabled={submitting || chosen.length === 0} className="w-full">
          {submitting ? <Spinner /> : null} Build index
        </Button>
        <p className="text-xs text-slate-400">The first build with a model downloads it, which can take a minute.</p>
      </form>
    </Card>
  )
}

function ChunkBrowser({ index, documents, onClose, onError }) {
  const [documentId, setDocumentId] = useState('')

  const docOptions = [
    { value: '', label: 'All documents' },
    ...documents.filter((d) => index.document_ids.includes(d.id)).map((d) => ({ value: d.id, label: d.filename })),
  ]

  return (
    <Card
      title={`Chunks · ${index.name} (${configLabel(index)})`}
      actions={
        <>
          <div className="w-56">
            <Select value={documentId} onChange={(e) => setDocumentId(e.target.value)} options={docOptions} />
          </div>
          <Button size="sm" variant="ghost" onClick={onClose}>
            Close
          </Button>
        </>
      }
    >
      <ChunkList key={`${index.id}-${documentId}`} indexId={index.id} documentId={documentId} onError={onError} />
    </Card>
  )
}

/** Paged list of chunks; keyed by index + document filter so a new filter starts fresh. */
function ChunkList({ indexId, documentId, onError }) {
  const [chunks, setChunks] = useState(null)
  const [hasMore, setHasMore] = useState(false)

  useEffect(() => {
    let cancelled = false
    api
      .listChunks(indexId, { documentId, limit: PAGE_SIZE })
      .then((rows) => {
        if (cancelled) return
        setChunks(rows)
        setHasMore(rows.length === PAGE_SIZE)
      })
      .catch(onError)
    return () => {
      cancelled = true
    }
  }, [indexId, documentId, onError])

  async function load(offset) {
    try {
      const rows = await api.listChunks(indexId, { documentId, limit: PAGE_SIZE, offset })
      setChunks((current) => [...current, ...rows])
      setHasMore(rows.length === PAGE_SIZE)
    } catch (e) {
      onError(e)
    }
  }

  if (chunks === null) return <Spinner />
  return (
    <div className="space-y-2">
      {chunks.map((chunk) => (
        <div key={chunk.id} className="rounded-lg border border-slate-200 p-3">
          <div className="mb-1 flex flex-wrap gap-x-3 text-xs text-slate-500">
            <span className="font-medium text-slate-700">{chunk.filename}</span>
            <span>chunk #{chunk.position}</span>
            <span>
              chars {chunk.start_char}–{chunk.end_char}
            </span>
            <span>{chunk.text.length} chars</span>
          </div>
          <p className="whitespace-pre-wrap text-sm text-slate-700">{chunk.text}</p>
        </div>
      ))}
      {hasMore && (
        <Button variant="secondary" onClick={() => load(chunks.length)} className="w-full">
          Load more
        </Button>
      )}
      {chunks.length === 0 && <Empty>No chunks.</Empty>}
    </div>
  )
}
