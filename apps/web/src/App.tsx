import { useEffect, useState } from 'react'
import { api, apiForm } from './api'

type User = { id: string; email: string; name: string }
type Workspace = { id: string; name: string }
type KB = { id: string; name: string; description?: string }
type Doc = { id: string; filename: string; status: string; failure_reason?: string | null }
type Hit = { chunk_id: string; filename: string; text: string; score: number }

const tabs = ['Dashboard','Knowledge Bases','Search & Chat','Evaluations','Providers','Admin'] as const
type Tab = typeof tabs[number]

export default function App() {
  const [loading, setLoading] = useState(true)
  const [setupRequired, setSetupRequired] = useState(false)
  const [user, setUser] = useState<User | null>(null)
  const [workspace, setWorkspace] = useState<Workspace | null>(null)
  const [csrf, setCsrf] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [tab, setTab] = useState<Tab>('Dashboard')
  const [dark, setDark] = useState(false)

  const [kbs, setKbs] = useState<KB[]>([])
  const [selectedKb, setSelectedKb] = useState('')
  const [docs, setDocs] = useState<Doc[]>([])
  const [question, setQuestion] = useState('What is in the documents?')
  const [answer, setAnswer] = useState<any>(null)
  const [hits, setHits] = useState<Hit[]>([])
  const [conversations, setConversations] = useState<any[]>([])
  const [jobs, setJobs] = useState<any[]>([])
  const [audit, setAudit] = useState<any[]>([])
  const [providers, setProviders] = useState<any[]>([])
  const [datasets, setDatasets] = useState<any[]>([])
  const [runs, setRuns] = useState<any[]>([])
  const [health, setHealth] = useState<any>(null)

  async function refresh(kbId?: string) {
    const status = await api('/api/v1/auth/status')
    setSetupRequired(status.setup_required)
    if (status.setup_required) { setLoading(false); return }
    try {
      const me = await api('/api/v1/auth/me')
      setUser(me.user); setWorkspace(me.workspace); setCsrf(me.csrf_token || '')
      if (me.workspace) {
        const kbList = await api(`/api/v1/workspaces/${me.workspace.id}/knowledge-bases`)
        setKbs(kbList)
        const useKb = kbId || selectedKb || kbList[0]?.id || ''
        setSelectedKb(useKb)
        if (useKb) {
          const d = await api(`/api/v1/workspaces/${me.workspace.id}/knowledge-bases/${useKb}/documents`)
          setDocs(d)
        }
        try { setConversations(await api(`/api/v1/workspaces/${me.workspace.id}/conversations`)) } catch { /* optional */ }
        try { setJobs(await api(`/api/v1/workspaces/${me.workspace.id}/jobs`)) } catch { /* optional */ }
        try { setAudit(await api(`/api/v1/workspaces/${me.workspace.id}/audit-logs`)) } catch { /* optional */ }
        try { setProviders(await api(`/api/v1/workspaces/${me.workspace.id}/providers`)) } catch { /* optional */ }
        try { setDatasets(await api(`/api/v1/workspaces/${me.workspace.id}/evaluations/datasets`)) } catch { /* optional */ }
        try { setRuns(await api(`/api/v1/workspaces/${me.workspace.id}/evaluations/runs`)) } catch { /* optional */ }
      }
      try { setHealth(await api('/readyz')) } catch { /* optional */ }
    } catch {
      setUser(null)
    }
    setLoading(false)
  }

  useEffect(() => { refresh().catch(e => { setError(String(e)); setLoading(false) }) } // eslint-disable-next-line react-hooks/exhaustive-deps
  , [])

  useEffect(() => { document.documentElement.classList.toggle('dark', dark) }, [dark])

  async function doSetup(e: any) {
    e.preventDefault(); setError('')
    const f = new FormData(e.target)
    try {
      const r = await api('/api/v1/auth/setup', { method: 'POST', body: JSON.stringify({
        email: f.get('email'), password: f.get('password'), name: f.get('name'), workspace_name: f.get('workspace_name')
      })})
      setUser(r.user); setWorkspace(r.workspace); setCsrf(r.csrf_token || ''); setSetupRequired(false)
      await refresh()
    } catch (err: any) { setError(err.message) }
  }

  async function doLogin(e: any) {
    e.preventDefault(); setError('')
    const f = new FormData(e.target)
    try {
      const r = await api('/api/v1/auth/login', { method: 'POST', body: JSON.stringify({ email: f.get('email'), password: f.get('password') }) })
      setUser(r.user); setWorkspace(r.workspace); setCsrf(r.csrf_token || '')
      await refresh()
    } catch (err: any) { setError(err.message) }
  }

  async function logout() {
    if (!csrf) return
    await api('/api/v1/auth/logout', { method: 'POST', headers: { 'x-csrf-token': csrf } })
    setUser(null); setWorkspace(null); setCsrf(''); setAnswer(null); setHits([])
    await refresh()
  }

  async function createKb(e: any) {
    e.preventDefault(); if (!workspace) return
    const f = new FormData(e.target)
    const name = String(f.get('name') || '')
    const r = await api(`/api/v1/workspaces/${workspace.id}/knowledge-bases`, { method: 'POST', headers: { 'x-csrf-token': csrf }, body: JSON.stringify({ name }) })
    e.target.reset(); setNotice('Knowledge base created')
    await refresh(r.id)
  }

  async function upload(e: any) {
    e.preventDefault(); if (!workspace || !selectedKb) return
    const f = new FormData(e.target)
    await apiForm(`/api/v1/workspaces/${workspace.id}/knowledge-bases/${selectedKb}/documents`, f, csrf)
    e.target.reset(); setNotice('Document uploaded')
    await refresh(selectedKb)
  }

  async function search() {
    if (!workspace || !selectedKb || !question) return
    setError('')
    const r = await api(`/api/v1/workspaces/${workspace.id}/knowledge-bases/${selectedKb}/search`, { method: 'POST', headers: { 'x-csrf-token': csrf }, body: JSON.stringify({ query: question, mode: 'hybrid', top_k: 5 }) })
    setHits(r)
  }

  async function chat() {
    if (!workspace || !selectedKb || !question) return
    setError('')
    const r = await api(`/api/v1/workspaces/${workspace.id}/chat`, { method: 'POST', headers: { 'x-csrf-token': csrf }, body: JSON.stringify({ knowledge_base_id: selectedKb, question, top_k: 5 }) })
    setAnswer(r)
    await refresh(selectedKb)
  }

  async function createDataset(e: any) {
    e.preventDefault(); if (!workspace) return
    const f = new FormData(e.target)
    await api(`/api/v1/workspaces/${workspace.id}/evaluations/datasets`, { method:'POST', headers:{'x-csrf-token':csrf}, body: JSON.stringify({name: String(f.get('name')||'Dataset'), description: String(f.get('description')||'')}) })
    e.target.reset(); await refresh(selectedKb)
  }

  async function runEval(e: any) {
    e.preventDefault(); if (!workspace) return
    const f = new FormData(e.target)
    await api(`/api/v1/workspaces/${workspace.id}/evaluations/runs`, { method:'POST', headers:{'x-csrf-token':csrf}, body: JSON.stringify({dataset_id: f.get('dataset_id'), knowledge_base_id: f.get('knowledge_base_id'), top_k: 5, mode: 'hybrid'}) })
    setNotice('Evaluation run completed'); await refresh(selectedKb)
  }

  async function saveProvider(e: any) {
    e.preventDefault(); if (!workspace) return
    const f = new FormData(e.target)
    await api(`/api/v1/workspaces/${workspace.id}/providers`, { method:'POST', headers:{'x-csrf-token':csrf}, body: JSON.stringify({name: f.get('name'), kind: f.get('kind'), config: {base_url: f.get('base_url')||''}, secret: f.get('secret')||null, is_enabled: true}) })
    e.target.reset(); setNotice('Provider saved'); await refresh(selectedKb)
  }

  if (loading) return <div className="p-8">Loading...</div>

  if (!user) {
    return (
      <div className="min-h-screen bg-slate-50 p-8 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
        <div className="mx-auto max-w-md rounded-xl bg-white p-6 shadow dark:bg-slate-900">
          <h1 className="text-2xl font-bold">RAG Workspace</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{setupRequired ? 'First-run setup' : 'Sign in'}</p>
          {error && <div role="alert" className="mt-3 rounded bg-red-50 p-2 text-sm text-red-700">{error}</div>}
          {setupRequired ? (
            <form onSubmit={doSetup} className="mt-4 space-y-3" aria-label="setup-form">
              <label className="block text-sm">Name<input name="name" placeholder="Name" className="mt-1 w-full rounded border p-2 text-slate-900" /></label>
              <label className="block text-sm">Email<input name="email" placeholder="Email" type="email" className="mt-1 w-full rounded border p-2 text-slate-900" required /></label>
              <label className="block text-sm">Password<input name="password" placeholder="Password (min 8 chars)" type="password" className="mt-1 w-full rounded border p-2 text-slate-900" required /></label>
              <label className="block text-sm">Workspace<input name="workspace_name" placeholder="Workspace name" defaultValue="Default Workspace" className="mt-1 w-full rounded border p-2 text-slate-900" /></label>
              <button className="w-full rounded bg-slate-900 p-2 text-white">Create workspace</button>
            </form>
          ) : (
            <form onSubmit={doLogin} className="mt-4 space-y-3" aria-label="login-form">
              <label className="block text-sm">Email<input name="email" placeholder="Email" type="email" className="mt-1 w-full rounded border p-2 text-slate-900" required /></label>
              <label className="block text-sm">Password<input name="password" placeholder="Password" type="password" className="mt-1 w-full rounded border p-2 text-slate-900" required /></label>
              <button className="w-full rounded bg-slate-900 p-2 text-white">Login</button>
            </form>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <div className="mx-auto max-w-7xl space-y-4">
        <header className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white p-4 shadow-sm dark:bg-slate-900">
          <div>
            <h1 className="text-xl font-bold">RAG Workspace</h1>
            <p className="text-sm text-slate-600 dark:text-slate-300">{user.email} · {workspace?.name}</p>
          </div>
          <div className="flex gap-2">
            <button className="rounded border px-3 py-2 text-sm" onClick={() => setDark(v=>!v)} aria-label="toggle-theme">{dark ? 'Light mode' : 'Dark mode'}</button>
            <button className="rounded border px-3 py-2 text-sm" onClick={logout}>Logout</button>
          </div>
        </header>

        <nav className="flex flex-wrap gap-2" aria-label="Primary">
          {tabs.map(t => (
            <button key={t} onClick={() => setTab(t)} className={`rounded px-3 py-2 text-sm ${tab===t?'bg-slate-900 text-white':'bg-white dark:bg-slate-900 border'}`}>{t}</button>
          ))}
        </nav>

        {error && <div role="alert" className="rounded bg-red-50 p-2 text-sm text-red-700">{error}</div>}
        {notice && <div className="rounded bg-emerald-50 p-2 text-sm text-emerald-700">{notice}</div>}

        {tab === 'Dashboard' && (
          <section className="grid gap-4 md:grid-cols-4">
            <Card title="Knowledge bases" value={String(kbs.length)} />
            <Card title="Documents" value={String(docs.length)} />
            <Card title="Conversations" value={String(conversations.length)} />
            <Card title="Health" value={health?.status || 'unknown'} />
            <div className="md:col-span-4 rounded-xl bg-white p-4 shadow-sm dark:bg-slate-900">
              <h2 className="font-semibold">Getting started</h2>
              <ol className="mt-2 list-decimal pl-5 text-sm text-slate-700 dark:text-slate-300 space-y-1">
                <li>Create a knowledge base.</li>
                <li>Upload a PDF/DOCX/TXT/MD/CSV/HTML document.</li>
                <li>Ask a question in Search & Chat and review citations.</li>
                <li>Run an evaluation from the Evaluations page.</li>
              </ol>
            </div>
          </section>
        )}

        {tab === 'Knowledge Bases' && (
          <div className="grid gap-6 md:grid-cols-2">
            <section className="rounded-xl bg-white p-4 shadow-sm dark:bg-slate-900">
              <h2 className="font-semibold">Knowledge bases</h2>
              <form onSubmit={createKb} className="mt-3 flex gap-2">
                <label className="sr-only" htmlFor="kb-name">Knowledge base name</label>
                <input id="kb-name" name="name" placeholder="New knowledge base name" className="flex-1 rounded border p-2 text-slate-900" required />
                <button className="rounded bg-slate-900 px-3 py-2 text-white">Create</button>
              </form>
              <ul className="mt-3 space-y-2">
                {kbs.map(kb => (
                  <li key={kb.id}>
                    <button onClick={() => refresh(kb.id)} className={`w-full rounded border p-2 text-left ${selectedKb===kb.id?'border-slate-900 bg-slate-50 dark:bg-slate-800':'border-slate-200'}`}>{kb.name}</button>
                  </li>
                ))}
                {kbs.length===0 && <li className="text-sm text-slate-500">No knowledge bases yet.</li>}
              </ul>
            </section>
            <section className="rounded-xl bg-white p-4 shadow-sm dark:bg-slate-900">
              <h2 className="font-semibold">Upload document</h2>
              <p className="text-sm text-slate-500">Selected KB: {kbs.find(k=>k.id===selectedKb)?.name || 'none'}</p>
              <form onSubmit={upload} className="mt-3 space-y-2">
                <label className="block text-sm">File<input aria-label="file-upload" name="file" type="file" className="mt-1 w-full rounded border p-2 text-slate-900" required /></label>
                <button className="rounded bg-slate-900 px-3 py-2 text-white" disabled={!selectedKb}>Upload & ingest</button>
              </form>
              <ul className="mt-3 space-y-2">
                {docs.map(d => <li key={d.id} className="rounded border border-slate-200 p-2 text-sm"><span className="font-medium">{d.filename}</span> <span className="text-slate-500">({d.status})</span>{d.failure_reason && <div className="text-red-600">{d.failure_reason}</div>}</li>)}
                {docs.length===0 && <li className="text-sm text-slate-500">No documents yet.</li>}
              </ul>
            </section>
          </div>
        )}

        {tab === 'Search & Chat' && (
          <section className="rounded-xl bg-white p-4 shadow-sm dark:bg-slate-900">
            <h2 className="font-semibold">Retrieval playground & Chat</h2>
            <p className="text-sm text-slate-500">Knowledge base: {kbs.find(k=>k.id===selectedKb)?.name || 'select one in Knowledge Bases'}</p>
            <label className="mt-3 block text-sm">Question
              <textarea aria-label="question" value={question} onChange={e => setQuestion(e.target.value)} placeholder="Ask a question about your documents..." className="mt-1 w-full rounded border p-2 text-slate-900" rows={3} />
            </label>
            <div className="mt-2 flex gap-2">
              <button onClick={search} className="rounded border px-3 py-2" disabled={!selectedKb}>Search</button>
              <button onClick={chat} className="rounded bg-slate-900 px-3 py-2 text-white" disabled={!selectedKb}>Ask</button>
            </div>
            {hits.length>0 && (
              <div className="mt-4">
                <h3 className="font-medium">Retrieval hits</h3>
                <ul className="mt-2 space-y-2">{hits.map(h => <li key={h.chunk_id} className="rounded border p-2 text-sm"><div className="text-xs text-slate-500">{h.filename} · score {h.score.toFixed(4)}</div><div>{h.text}</div></li>)}</ul>
              </div>
            )}
            {answer && (
              <div className="mt-4 rounded border border-emerald-200 bg-emerald-50 p-3 text-slate-900">
                <h3 className="font-medium">Answer</h3>
                <p className="mt-1 whitespace-pre-wrap text-sm">{answer.answer}</p>
                {answer.citations?.length>0 && <div className="mt-2 text-xs text-slate-700">Citations: {answer.citations.map((c:any)=>c.citation_id+':'+c.source_label).join(', ')}</div>}
              </div>
            )}
            <div className="mt-6">
              <h3 className="font-medium">Recent conversations</h3>
              <ul className="mt-2 space-y-1 text-sm">{conversations.map(c => <li key={c.id} className="rounded border p-2">{c.title}</li>)}{conversations.length===0 && <li className="text-slate-500">No conversations yet.</li>}</ul>
            </div>
          </section>
        )}

        {tab === 'Evaluations' && (
          <section className="rounded-xl bg-white p-4 shadow-sm dark:bg-slate-900 space-y-4">
            <h2 className="font-semibold">Evaluations</h2>
            <form onSubmit={createDataset} className="flex flex-wrap gap-2 items-end">
              <label className="text-sm">Dataset name<input name="name" className="mt-1 rounded border p-2 text-slate-900" defaultValue="Smoke dataset" /></label>
              <label className="text-sm">Description<input name="description" className="mt-1 rounded border p-2 text-slate-900" defaultValue="" /></label>
              <button className="rounded bg-slate-900 px-3 py-2 text-white">Create dataset</button>
            </form>
            <form onSubmit={runEval} className="flex flex-wrap gap-2 items-end">
              <label className="text-sm">Dataset<select name="dataset_id" className="mt-1 rounded border p-2 text-slate-900">{datasets.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
              <label className="text-sm">Knowledge base<select name="knowledge_base_id" className="mt-1 rounded border p-2 text-slate-900">{kbs.map(k=><option key={k.id} value={k.id}>{k.name}</option>)}</select></label>
              <button className="rounded border px-3 py-2" disabled={!datasets.length || !kbs.length}>Run evaluation</button>
            </form>
            <div>
              <h3 className="font-medium">Runs</h3>
              <ul className="mt-2 space-y-2 text-sm">{runs.map(r => <li key={r.id} className="rounded border p-2"><div className="font-medium">{r.status}</div><div className="text-slate-500">cases: {r.summary?.cases ?? 0} · precision@k: {Number(r.summary?.metrics?.['precision@k'] ?? 0).toFixed(3)}</div></li>)}{runs.length===0 && <li className="text-slate-500">No runs yet.</li>}</ul>
            </div>
          </section>
        )}

        {tab === 'Providers' && (
          <section className="rounded-xl bg-white p-4 shadow-sm dark:bg-slate-900 space-y-4">
            <h2 className="font-semibold">Providers / Settings</h2>
            <p className="text-sm text-slate-500">Configure provider metadata. Secrets are write-only. Live external provider calls are not required for default mock mode.</p>
            <form onSubmit={saveProvider} className="grid gap-2 md:grid-cols-2">
              <label className="text-sm">Name<select name="name" className="mt-1 w-full rounded border p-2 text-slate-900"><option value="mock">mock</option><option value="openai_compatible">openai_compatible</option><option value="ollama">ollama</option><option value="gemini">gemini</option></select></label>
              <label className="text-sm">Kind<select name="kind" className="mt-1 w-full rounded border p-2 text-slate-900"><option value="generation">generation</option><option value="embedding">embedding</option></select></label>
              <label className="text-sm">Base URL<input name="base_url" className="mt-1 w-full rounded border p-2 text-slate-900" placeholder="https://..." /></label>
              <label className="text-sm">Secret (optional)<input name="secret" type="password" className="mt-1 w-full rounded border p-2 text-slate-900" /></label>
              <div className="md:col-span-2"><button className="rounded bg-slate-900 px-3 py-2 text-white">Save provider</button></div>
            </form>
            <div>
              <h3 className="font-medium">Configured providers</h3>
              <ul className="mt-2 space-y-2 text-sm">{providers.map(p => <li key={p.id} className="rounded border p-2">{p.name} ({p.kind}) · enabled={String(p.is_enabled)} · secret={p.has_secret?'set':'none'}</li>)}{providers.length===0 && <li className="text-slate-500">No provider configs yet (mock defaults apply).</li>}</ul>
            </div>
          </section>
        )}

        {tab === 'Admin' && (
          <section className="grid gap-4 md:grid-cols-2">
            <div className="rounded-xl bg-white p-4 shadow-sm dark:bg-slate-900">
              <h2 className="font-semibold">Jobs / Health</h2>
              <div className="mt-2 text-sm">API health: {health?.status || 'unknown'}</div>
              <ul className="mt-3 space-y-2 text-sm">{jobs.map(j => <li key={j.id} className="rounded border p-2">{j.status} · {j.stage} · doc {j.document_id.slice(0,8)}</li>)}{jobs.length===0 && <li className="text-slate-500">No jobs.</li>}</ul>
            </div>
            <div className="rounded-xl bg-white p-4 shadow-sm dark:bg-slate-900">
              <h2 className="font-semibold">Audit log</h2>
              <ul className="mt-3 space-y-2 text-sm">{audit.map(a => <li key={a.id} className="rounded border p-2"><span className="font-medium">{a.action}</span> <span className="text-slate-500">{a.resource_type}</span></li>)}{audit.length===0 && <li className="text-slate-500">No audit events or insufficient role.</li>}</ul>
            </div>
          </section>
        )}
      </div>
    </div>
  )
}

function Card({title, value}:{title:string; value:string}) {
  return (
    <div className="rounded-xl bg-white p-4 shadow-sm dark:bg-slate-900">
      <div className="text-sm text-slate-500 dark:text-slate-300">{title}</div>
      <div className="mt-1 text-2xl font-bold">{value}</div>
    </div>
  )
}
