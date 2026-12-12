import { useCallback, useEffect, useState } from 'react';
import './App.css';

async function api(path, options = {}) {
  const response = await fetch(`/api${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options.headers },
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Request failed.');
  return data;
}

const emptyCookie = { cookie_name: '', quantity: '', store_id: '' };
const emptyFilters = { store_id: '', min_quantity: '', max_quantity: '' };

function App() {
  const [tab, setTab] = useState('Inventory');
  const [stores, setStores] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [customerStore, setCustomerStore] = useState('');
  const [cookies, setCookies] = useState([]);
  const [purchases, setPurchases] = useState([]);
  const [report, setReport] = useState(null);
  const [filters, setFilters] = useState(emptyFilters);
  const [appliedFilters, setAppliedFilters] = useState(emptyFilters);
  const [form, setForm] = useState(emptyCookie);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [order, setOrder] = useState({ store_id: '', customer_id: '', cookie_id: '', quantity: '1' });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const load = useCallback(async () => {
    const query = new URLSearchParams(Object.entries(appliedFilters).filter(([, value]) => value !== ''));
    const [nextStores, nextCookies, nextPurchases, nextReport] = await Promise.all([
      api('/stores'), api('/cookies'), api('/purchases'), api(`/report?${query}`),
    ]);
    setStores(nextStores); setCookies(nextCookies);
    setPurchases(nextPurchases); setReport(nextReport);
  }, [appliedFilters]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(load).catch((err) => { if (active) setError(`${err.message} Check that Flask is running on port 5000.`); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [load]);

  useEffect(() => {
    if (!order.store_id) return;
    let active = true;
    const query = new URLSearchParams({ store_id: order.store_id });
    api(`/customers?${query}`).then((rows) => {
      if (active) {
        setCustomers(rows);
        setCustomerStore(order.store_id);
      }
    }).catch((err) => {
      if (active) setError(err.message);
    });
    return () => { active = false; };
  }, [order.store_id]);

  async function mutate(action, success) {
    setBusy(true); setError(''); setNotice('');
    try {
      const result = await action();
      setNotice(typeof success === 'function' ? success(result) : success);
      try { await load(); }
      catch { setError('Your change was saved, but the screen could not refresh. Use Refresh data to retry.'); }
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  function saveCookie(event) {
    event.preventDefault();
    mutate(async () => {
      await api(editing === null ? '/cookies' : `/cookies/${editing}`, {
        method: editing === null ? 'POST' : 'PUT', body: JSON.stringify(form),
      });
      setForm(emptyCookie); setEditing(null);
    }, editing === null ? 'Cookie added to inventory.' : 'Cookie updated. Reports have been refreshed.');
  }

  function editCookie(cookie) {
    setEditing(cookie.cookie_id); setDeleting(null);
    setForm({ cookie_name: cookie.cookie_name, quantity: String(cookie.quantity), store_id: String(cookie.store_id) });
    setError(''); setNotice('');
    document.getElementById('cookie-name')?.focus();
  }

  const storeOptions = stores.map((store) => <option key={store.store_id} value={store.store_id}>{store.address}</option>);
  const summary = report?.summary;
  const disabled = busy || loading;

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Cookie Counter home"><span className="brand-icon" aria-hidden="true">◌</span> Cookie Counter<span className="brand-tag">STORE MANAGEMENT</span></a>
        <span className="project-tag">CS 348 / Stage 3</span>
      </header>
      <main>
        <div className="page-heading"><div><p className="eyebrow">A LITTLE ORDER FOR YOUR COOKIE SHOP</p><h1>Good cookies. Better records.</h1><p>Manage your shelves, record purchases, and see what’s in stock.</p></div>
          <button className="secondary" disabled={disabled} onClick={() => mutate(async () => {}, 'Data refreshed.')}>Refresh data</button>
        </div>
        <nav className="tabs" aria-label="Main sections">{['Inventory', 'Reports', 'Purchases'].map((name) => <button key={name} className={tab === name ? 'active' : ''} aria-current={tab === name ? 'page' : undefined} onClick={() => setTab(name)}>{name}</button>)}</nav>
        {error && <div role="alert" className="message error">{error}</div>}
        {notice && <div role="status" className="message success">{notice}</div>}
        {loading && <p role="status" className="loading">Loading store data…</p>}

        {tab === 'Inventory' && <div className="inventory-layout">
          <section className="panel form-panel"><p className="eyebrow">THE COOKIE SHELF</p><h2>{editing === null ? 'Add a cookie' : 'Edit cookie'}</h2><p className="muted">One cookie record tracks one variety at one store.</p>
            <form onSubmit={saveCookie}>
              <label htmlFor="cookie-name">Cookie name</label><input id="cookie-name" required maxLength={100} placeholder="e.g. Chocolate Chip" value={form.cookie_name} onChange={(e) => setForm({ ...form, cookie_name: e.target.value })} />
              <label htmlFor="cookie-store">Store</label><select id="cookie-store" required value={form.store_id} onChange={(e) => setForm({ ...form, store_id: e.target.value })}><option value="">Choose a store</option>{storeOptions}</select>
              <label htmlFor="cookie-quantity">Quantity in stock</label><input id="cookie-quantity" type="number" min="0" max="2147483647" step="1" required placeholder="0" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} />
              <button className="primary" disabled={disabled}>{busy ? 'Saving…' : editing === null ? 'Add to inventory' : 'Save changes'}</button>
              {editing !== null && <button type="button" className="secondary" disabled={busy} onClick={() => { setEditing(null); setForm(emptyCookie); }}>Cancel editing</button>}
            </form>
          </section>
          <section className="panel"><div className="section-heading"><div><h2>Current inventory</h2><p className="muted">All varieties, across all stores.</p></div><span className="count">{cookies.length} records</span></div>
            <div className="table-wrap"><table><thead><tr><th>Cookie</th><th>Store</th><th>In stock</th><th>Actions</th></tr></thead><tbody>
              {cookies.map((cookie) => <tr key={cookie.cookie_id}><td><strong>{cookie.cookie_name}</strong><small>#{cookie.cookie_id}</small></td><td>{cookie.address}</td><td><span className={`stock ${cookie.quantity === 0 ? 'out' : ''}`}>{cookie.quantity}</span></td><td><div className="actions"><button className="text-button" disabled={disabled} onClick={() => editCookie(cookie)}>Edit<span className="sr-only"> {cookie.cookie_name} at {cookie.address}</span></button><button className="text-button danger" disabled={disabled} onClick={() => setDeleting(cookie.cookie_id)}>Delete<span className="sr-only"> {cookie.cookie_name} at {cookie.address}</span></button></div>
                {deleting === cookie.cookie_id && <div className="delete-confirm"><p>Delete this cookie? Purchase history prevents deletion.</p><button className="danger-button" disabled={disabled} onClick={() => mutate(async () => { await api(`/cookies/${cookie.cookie_id}`, { method: 'DELETE' }); setDeleting(null); if (editing === cookie.cookie_id) { setEditing(null); setForm(emptyCookie); } }, 'Cookie deleted. Reports have been refreshed.')}>Confirm delete</button><button className="text-button" disabled={busy} onClick={() => setDeleting(null)}>Cancel</button></div>}
              </td></tr>)}
              {!loading && cookies.length === 0 && <tr><td colSpan="4" className="empty">Your shelf is empty. Add your first cookie.</td></tr>}
            </tbody></table></div>
          </section>
        </div>}

        {tab === 'Reports' && <>
          <section className="panel"><div className="section-heading"><div><h2>Inventory report</h2><p className="muted">Filter by current stock. Sales totals cover all recorded purchases for the matching cookies.</p></div></div>
            <form className="filter-form" onSubmit={(e) => { e.preventDefault(); setError(''); setLoading(true); setAppliedFilters({ ...filters }); }}>
              <div><label htmlFor="report-store">Store</label><select id="report-store" value={filters.store_id} onChange={(e) => setFilters({ ...filters, store_id: e.target.value })}><option value="">All stores</option>{storeOptions}</select></div>
              <div><label htmlFor="min-stock">Minimum stock</label><input id="min-stock" type="number" min="0" max="2147483647" step="1" placeholder="No minimum" value={filters.min_quantity} onChange={(e) => setFilters({ ...filters, min_quantity: e.target.value })} /></div>
              <div><label htmlFor="max-stock">Maximum stock</label><input id="max-stock" type="number" min={filters.min_quantity || '0'} max="2147483647" step="1" placeholder="No maximum" value={filters.max_quantity} onChange={(e) => setFilters({ ...filters, max_quantity: e.target.value })} /></div>
              <button className="primary" disabled={disabled}>Generate report</button><button type="button" className="secondary" disabled={disabled} onClick={() => { setFilters(emptyFilters); setLoading(true); setAppliedFilters({ ...emptyFilters }); setError(''); }}>Reset</button>
            </form>
          </section>
          <div className="stats">{[['Cookie records', summary?.cookie_count], ['Cookies in stock', summary?.total_quantity], ['Average stock', summary?.average_quantity], ['Units sold', summary?.units_sold], ['Failed purchases', summary?.failed_attempts]].map(([label, value]) => <div className="stat" key={label}><span>{label}</span><strong>{value ?? '—'}</strong></div>)}</div>
          <section className="panel"><div className="section-heading"><div><h2>Matching cookies</h2><p className="muted">Results use the last generated filters and refresh after inventory changes.</p></div></div>
            <div className="table-wrap"><table><thead><tr><th>Cookie</th><th>Store</th><th>In stock</th><th>Units sold</th><th>Failed purchases</th></tr></thead><tbody>{report?.rows.map((row) => <tr key={row.cookie_id}><td><strong>{row.cookie_name}</strong></td><td>{row.address}</td><td>{row.quantity}</td><td>{row.units_sold}</td><td>{row.failed_attempts}</td></tr>)}{!loading && !report?.rows.length && <tr><td colSpan="5" className="empty">No cookies match these filters.</td></tr>}</tbody></table></div>
          </section>
        </>}

        {tab === 'Purchases' && <div className="inventory-layout">
          <section className="panel form-panel"><p className="eyebrow">AT THE COUNTER</p><h2>Record a purchase</h2><p className="muted">Successful purchases reduce stock. Insufficient stock is recorded as a failed attempt.</p>
            <form onSubmit={(e) => { e.preventDefault(); mutate(() => api('/purchases', { method: 'POST', body: JSON.stringify(order) }), (result) => result.message); }}>
              <label htmlFor="purchase-store">Store</label><select id="purchase-store" required value={order.store_id} onChange={(e) => { setCustomerStore(''); setError(''); setOrder({ ...order, store_id: e.target.value, cookie_id: '', customer_id: '' }); }}><option value="">Choose a store</option>{storeOptions}</select>
              <label htmlFor="purchase-customer">Customer</label><select id="purchase-customer" required disabled={!order.store_id || customerStore !== order.store_id} value={order.customer_id} onChange={(e) => setOrder({ ...order, customer_id: e.target.value })}><option value="">Choose a customer</option>{customerStore === order.store_id && customers.map((c) => <option key={c.customer_id} value={c.customer_id}>{c.customer_name}</option>)}</select>
              <label htmlFor="purchase-cookie">Cookie</label><select id="purchase-cookie" required disabled={!order.store_id} value={order.cookie_id} onChange={(e) => setOrder({ ...order, cookie_id: e.target.value })}><option value="">Choose a cookie</option>{cookies.filter((c) => String(c.store_id) === order.store_id).map((c) => <option key={c.cookie_id} value={c.cookie_id}>{c.cookie_name} ({c.quantity} in stock)</option>)}</select>
              <label htmlFor="purchase-quantity">Quantity</label><input id="purchase-quantity" type="number" min="1" max="2147483647" step="1" required value={order.quantity} onChange={(e) => setOrder({ ...order, quantity: e.target.value })} />
              <button className="primary" disabled={disabled || customerStore !== order.store_id}>{busy ? 'Recording…' : 'Record purchase'}</button>
            </form>
          </section>
          <section className="panel"><div className="section-heading"><div><h2>Purchase history</h2><p className="muted">Every attempt, with its outcome.</p></div><span className="count">{purchases.length} records</span></div><div className="table-wrap"><table><thead><tr><th>Purchase / customer</th><th>Cookie / store</th><th>Qty</th><th>Outcome</th></tr></thead><tbody>{purchases.map((p) => <tr key={p.purchase_id}><td><strong>{p.customer_name}</strong><small>Purchase #{p.purchase_id}</small></td><td>{p.cookie_name}<small>{p.address}</small></td><td>{p.quantity}</td><td><span className={`badge ${p.successful ? 'completed' : 'failed'}`}>{p.successful ? 'Successful' : 'Failed'}</span></td></tr>)}{!loading && purchases.length === 0 && <tr><td colSpan="4" className="empty">No purchases yet. Record one to get started.</td></tr>}</tbody></table></div></section>
        </div>}
        <footer>Cookie Counter <span>React + Flask + SQLite</span></footer>
      </main>
    </div>
  );
}

export default App;
