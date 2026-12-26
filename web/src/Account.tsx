import { useState, type FormEvent } from 'react'
import { ApiError, api } from './api'
import { useApp } from './app-context'
import { RuleFields } from './parts'

export function MyRules() {
  const { me, saveMe, logOut, toast } = useApp()
  const [draft, setDraft] = useState(me)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const save = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await saveMe(draft)
      toast('Saved. Every dish was checked again.')
    } catch (e) { setError((e as ApiError).message) }
    setBusy(false)
  }
  return (
    <div className="page"><div>
      <div><h1>My rules</h1><p className="lead">These are enforced by code on every order, on this site and through any connected assistant.</p></div>
      <form className="panel form" style={{ width: 'min(100%,620px)' }} onSubmit={save}>
        <label>Name<input required maxLength={60} value={draft.name} onChange={e => setDraft({ ...draft, name: e.target.value })} /></label>
        <label>Delivery address<input required maxLength={200} value={draft.address} onChange={e => setDraft({ ...draft, address: e.target.value })} /></label>
        <RuleFields rules={draft} onChange={rules => setDraft({ ...draft, ...rules, address: rules.city === draft.city ? draft.address : `${rules.city} centre` })} />
        {error && <p className="err" role="alert">{error}</p>}
        <button className="btn go wide" disabled={busy}>Save rules</button>
      </form>
      <p className="ends"><span className="note">{me.email ? `Signed in as ${me.email}` : 'You are using a guest account. Logging out ends it.'}</span><button className="btn sm" onClick={() => logOut()}>Log out</button></p>
    </div></div>
  )
}

const TOOLS: Record<string, object> = {
  search_restaurants: { query: 'dosa', max_price: 300, max_eta_minutes: 40 }, get_menu: { restaurant_id: 'R001' },
  add_to_cart: { dish_id: 'D0001', quantity: 1 }, view_cart: {}, preview_order: {},
  place_order: { confirmation_id: 'cnf_made_up' }, track_order: {}, cancel_order: {},
}

export function Connect() {
  const { toast } = useApp()
  const [token, setToken] = useState('')
  const [client, setClient] = useState('Cursor')
  const [tool, setTool] = useState('search_restaurants')
  const [args, setArgs] = useState(JSON.stringify(TOOLS.search_restaurants, null, 1))
  const [result, setResult] = useState('The result appears here.')
  const url = location.origin + '/mcp', shown = token || 'YOUR_TOKEN'
  const setup: Record<string, string> = {
    Cursor: JSON.stringify({ mcpServers: { twiggy: { url, headers: { Authorization: `Bearer ${shown}` } } } }, null, 2),
    'Claude Code': `claude mcp add --transport http twiggy ${url} --header "Authorization: Bearer ${shown}"`,
    'MCP Inspector': `npx @modelcontextprotocol/inspector\n\nTransport: Streamable HTTP\nURL: ${url}\nHeader: Authorization = Bearer ${shown}`,
  }
  const create = async () => {
    try { setToken((await api<{ token: string }>('POST', '/mcp-token')).token) } catch (e) { toast((e as ApiError).message) }
  }
  /** Calls the real MCP endpoint, exactly as an assistant would. */
  const run = async (event: FormEvent) => {
    event.preventDefault()
    let parsed: unknown
    try { parsed = JSON.parse(args || '{}') } catch { return setResult('The arguments are not valid JSON.') }
    setResult('Running')
    try {
      const reply = await fetch('/mcp', {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' },
        body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: tool, arguments: parsed } }),
      })
      const { result, error } = await reply.json()
      setResult(error ? error.message : result.isError ? result.content[0].text : JSON.stringify(result.structuredContent, null, 1))
    } catch { setResult('Could not reach the MCP server.') }
  }
  return (
    <div className="page"><div>
      <div><h1>Use Twiggy from your own assistant</h1><p className="lead">The same 8 tools and the same rules, whichever assistant is asking.</p></div>
      <div className="split">
        <section className="panel"><h2>1. Get your token</h2><p className="note" style={{ marginBottom: 12 }}>It lets an assistant order as you, so treat it like a password. Creating a new one stops the old one.</p>
          {token && <pre>{token}</pre>}<button className="btn go" onClick={create}>{token ? 'Create a new token' : 'Create token'}</button></section>
        <section className="panel"><h2>2. Connect a client</h2>
          <label>Client<select value={client} onChange={e => setClient(e.target.value)}>{Object.keys(setup).map(c => <option key={c}>{c}</option>)}</select></label><pre>{setup[client]}</pre></section>
      </div>
      <section className="panel"><h2>3. Try a tool</h2><p className="note" style={{ marginBottom: 12 }}>This calls the real MCP server and uses your real cart.</p>
        <form className="split" onSubmit={run}>
          <div className="form">
            <label>Tool<select value={tool} onChange={e => { setTool(e.target.value); setArgs(JSON.stringify(TOOLS[e.target.value], null, 1)) }}>{Object.keys(TOOLS).map(t => <option key={t}>{t}</option>)}</select></label>
            <label>Arguments, JSON<textarea rows={6} style={{ font: '14px/1.5 ui-monospace,Consolas,monospace' }} value={args} onChange={e => setArgs(e.target.value)} /></label>
            <button className="btn go" disabled={!token}>{token ? 'Run tool' : 'Create a token first'}</button>
          </div>
          <pre style={{ margin: 0, maxHeight: 340 }}>{result}</pre>
        </form></section>
    </div></div>
  )
}
