import { useEffect, useState } from 'react';
import { useCommerce } from './commerce';
import { api } from './api';
import { formatPrice } from './catalog';
import './AccountPage.css';

const base = import.meta.env.BASE_URL;
const addressFields = [['label', 'Label'], ['recipient_name', 'Recipient name'], ['line1', 'Address line 1'], ['line2', 'Address line 2'], ['city', 'City'], ['region', 'Province or state'], ['postal_code', 'Postal code'], ['country', 'Two-letter country code'], ['phone', 'Phone (optional)']];
const blankAddress = Object.fromEntries(addressFields.map(([key]) => [key, '']));
function Fields({ fields, values, onChange }) { return fields.map(([name, label, type = 'text']) => <label className="account-field" key={name}>{label}<input required={!['label', 'line2', 'phone', 'first_name', 'last_name'].includes(name)} type={type} value={values[name] ?? ''} onChange={(event) => onChange({ ...values, [name]: event.target.value })} /></label>); }
function Status({ error, message }) { return <>{error && <p className="form-error" role="alert">{error}</p>}{message && <p className="form-success" role="status">{message}</p>}</>; }

function AuthForms({ onNavigate, action, token }) {
  const { signIn } = useCommerce();
  const [values, setValues] = useState({ email: '', password: '', first_name: '', last_name: '', new_password: '' });
  const [error, setError] = useState(''); const [message, setMessage] = useState(''); const [busy, setBusy] = useState(false);
  const submit = async (event) => {
    event.preventDefault(); setBusy(true); setError(''); setMessage('');
    try {
      if (action === 'login' || action === 'register') { await signIn(action, values); onNavigate('overview'); }
      else if (action === 'reset') { await api('auth/password/reset/confirm/', { method: 'POST', body: { token, new_password: values.new_password } }); setMessage('Password updated. You can sign in now.'); }
      else if (action === 'verify' || action === 'change') { await api(`auth/email/${action === 'verify' ? 'verify' : 'change'}/confirm/`, { method: 'POST', body: { token } }); setMessage(action === 'verify' ? 'Email verified.' : 'Email address updated.'); }
      else { const data = await api('auth/password/reset/', { method: 'POST', body: { email: values.email } }); setMessage(data.message); }
    } catch (failure) { setError(failure.message); } finally { setBusy(false); }
  };
  const title = { login: 'Welcome back.', register: 'Join the nursery.', reset_request: 'Reset your password.', reset: 'Choose a new password.', verify: 'Verify your email.', change: 'Confirm your new email.' }[action] || 'Welcome back.';
  return <main id="main" className="account-page page-gutter"><div className="account-auth"><p className="eyebrow">Paradise Nursery / Your account</p><h1>{title}</h1><p className="account-lede">Keep your plants, addresses, and unpaid demo orders together.</p><form onSubmit={submit}><Status error={error} message={message} />{['login', 'register', 'reset_request'].includes(action) && <Fields fields={[["email", "Email", "email"]]} values={values} onChange={setValues} />}{action === 'register' && <Fields fields={[["first_name", "First name"], ["last_name", "Last name"]]} values={values} onChange={setValues} />}{['login', 'register'].includes(action) && <Fields fields={[["password", "Password", "password"]]} values={values} onChange={setValues} />}{action === 'reset' && <Fields fields={[["new_password", "New password", "password"]]} values={values} onChange={setValues} />}<button className="button button--dark account-submit" disabled={busy} type="submit">{busy ? 'Working…' : ({ login: 'Sign in', register: 'Create account', reset_request: 'Send reset link', reset: 'Update password', verify: 'Verify email', change: 'Confirm email' }[action] || 'Continue')}</button></form><div className="account-auth__links"><a href={`${base}?view=account&section=register`} onClick={(event) => onNavigate('register', event)}>Create an account</a><a href={`${base}?view=account&section=login`} onClick={(event) => onNavigate('login', event)}>Sign in</a><a href={`${base}?view=account&section=reset_request`} onClick={(event) => onNavigate('reset_request', event)}>Forgot password?</a></div></div></main>;
}

function Profile() {
  const { user, refreshSession } = useCommerce();
  const [values, setValues] = useState({ first_name: user.first_name, last_name: user.last_name });
  const [error, setError] = useState(''); const [message, setMessage] = useState('');
  const save = async (event) => { event.preventDefault(); try { await api('auth/profile/', { method: 'PATCH', body: values }); await refreshSession(); setMessage('Profile saved.'); setError(''); } catch (failure) { setError(failure.message); } };
  return <section className="account-section"><h2>Profile</h2><p>Your verified address is used to sign in. To change it, open Password & security.</p><form onSubmit={save}><Fields fields={[["first_name", "First name"], ["last_name", "Last name"]]} values={values} onChange={setValues} /><p className="account-readonly">Email: {user.email}</p><Status error={error} message={message} /><button className="button button--dark" type="submit">Save profile</button></form></section>;
}

function Addresses() {
  const [addresses, setAddresses] = useState([]); const [editing, setEditing] = useState(null); const [values, setValues] = useState(blankAddress); const [error, setError] = useState(''); const [message, setMessage] = useState('');
  const load = async () => { try { setAddresses(await api('addresses/')); setError(''); } catch (failure) { setError(failure.message); } };
  useEffect(() => { load(); }, []);
  const save = async (event) => { event.preventDefault(); try { await api(editing ? `addresses/${editing}/` : 'addresses/', { method: editing ? 'PATCH' : 'POST', body: values }); setValues(blankAddress); setEditing(null); setMessage('Address saved.'); await load(); } catch (failure) { setError(failure.message); } };
  const remove = async (id) => { try { await api(`addresses/${id}/`, { method: 'DELETE' }); await load(); } catch (failure) { setError(failure.message); } };
  return <section className="account-section"><h2>Delivery addresses</h2><Status error={error} message={message} /><div className="account-address-list">{addresses.map((address) => <article key={address.id} className="account-address"><h3>{address.label || address.recipient_name} {address.is_default && <small>Default</small>}</h3><p>{address.recipient_name}<br />{address.line1}{address.line2 && `, ${address.line2}`}<br />{address.city}, {address.region} {address.postal_code}<br />{address.country}</p><div className="account-actions"><button type="button" onClick={() => { setEditing(address.id); setValues(address); }}>Edit</button><button type="button" onClick={() => remove(address.id)} aria-label={`Remove address ${address.label || address.recipient_name}`}>Remove</button></div></article>)}</div><h3>{editing ? 'Edit address' : 'Add an address'}</h3><form onSubmit={save} className="account-form-grid"><Fields fields={addressFields} values={values} onChange={setValues} /><label className="account-check"><input type="checkbox" checked={!!values.is_default} onChange={(event) => setValues({ ...values, is_default: event.target.checked })} /> Set as default</label><div className="account-form-actions"><button className="button button--dark" type="submit">Save address</button>{editing && <button type="button" onClick={() => { setEditing(null); setValues(blankAddress); }}>Cancel</button>}</div></form></section>;
}

function Orders({ onNavigate, orderId, placed }) {
  const [orders, setOrders] = useState([]); const [detail, setDetail] = useState(null); const [error, setError] = useState('');
  useEffect(() => { api('orders/').then(setOrders).catch((failure) => setError(failure.message)); }, []);
  useEffect(() => { if (orderId) api(`orders/${orderId}/`).then(setDetail).catch((failure) => setError(failure.message)); else setDetail(null); }, [orderId]);
  return <section className="account-section"><h2>{detail ? 'Order details' : 'Order history'}</h2>{placed && <p className="form-success" role="status">Order placed. This is an unpaid demo order; no payment was collected.</p>}<Status error={error} />{detail ? <><p><strong>Order {detail.id}</strong><br />{new Date(detail.created_at).toLocaleDateString()} · {detail.status} · Unpaid demo order</p><div className="order-lines">{detail.items.map((item) => <div key={item.product_id}><span>{item.name} × {item.quantity}</span><strong>{formatPrice(item.line_total, item.currency)}</strong></div>)}</div><p className="order-total">Subtotal: {formatPrice(detail.subtotal, detail.currency)}</p><h3>Delivery address</h3><p>{Object.values(detail.delivery_address).filter(Boolean).join(', ')}</p><button type="button" className="text-button" onClick={() => onNavigate('orders')}>Back to orders</button></> : orders.length ? <div className="account-order-list">{orders.map((order) => <button key={order.id} type="button" onClick={() => onNavigate('orders', null, order.id)}><span><strong>{new Date(order.created_at).toLocaleDateString()}</strong><small>{order.id}</small></span><span>{order.status}<br />{formatPrice(order.subtotal, order.currency)}</span></button>)}</div> : <p>No orders yet. Your unpaid demo orders will appear here after checkout.</p>}</section>;
}

function Security() {
  const { user, refreshSession } = useCommerce();
  const [password, setPassword] = useState({ current_password: '', new_password: '' });
  const [email, setEmail] = useState({ email: '', password: '' });
  const [error, setError] = useState(''); const [message, setMessage] = useState('');
  const request = async (path, body) => { try { const data = await api(path, { method: 'POST', body }); setMessage(data.message); setError(''); await refreshSession(); } catch (failure) { setError(failure.message); } };
  return <section className="account-section"><h2>Password & security</h2><Status error={error} message={message} /><div className="security-grid"><div><h3>Email verification</h3><p>{user.email_verified ? 'Your email is verified.' : 'Your email is not verified yet.'}</p>{!user.email_verified && <button type="button" className="text-button" onClick={() => request('auth/email/verify/resend/', {})}>Resend verification email</button>}</div><form onSubmit={(event) => { event.preventDefault(); request('auth/password/change/', password); }}><h3>Change password</h3><Fields fields={[["current_password", "Current password", "password"], ["new_password", "New password", "password"]]} values={password} onChange={setPassword} /><button className="button button--dark" type="submit">Update password</button></form><form onSubmit={(event) => { event.preventDefault(); request('auth/email/change/', email); }}><h3>Change email</h3><p>The current address stays in place until you confirm the new one.</p><Fields fields={[["email", "New email", "email"], ["password", "Current password", "password"]]} values={email} onChange={setEmail} /><button className="button button--dark" type="submit">Send confirmation</button></form></div></section>;
}

export default function AccountPage({ section = 'overview', token, onNavigate, onShop, orderId, placed }) {
  const { user, ready, signOut, mergeReport, cartError } = useCommerce();
  const [error, setError] = useState('');
  if (!ready) return <main id="main" className="account-page page-gutter"><p>Loading your account…</p></main>;
  if (!user || ['reset', 'verify', 'change'].includes(section)) return <AuthForms key={section} action={section === 'overview' ? 'login' : section} token={token} onNavigate={onNavigate} />;
  const tabs = [['overview', 'Overview'], ['profile', 'Profile'], ['addresses', 'Addresses'], ['orders', 'Orders'], ['security', 'Password & security']];
  return <main id="main" className="account-page page-gutter"><div className="account-intro"><p className="eyebrow">Paradise Nursery / Your account</p><h1>Room to <em>come back to.</em></h1><p>Welcome, {user.first_name || user.email}. Your plants and details live here.</p></div><div className="account-layout"><nav className="account-nav" aria-label="Account sections">{tabs.map(([key, label]) => <a key={key} href={`${base}?view=account&section=${key}`} onClick={(event) => onNavigate(key, event)} aria-current={section === key ? 'page' : undefined}>{label}</a>)}<button type="button" onClick={async () => { try { await signOut(); onNavigate('login'); } catch (failure) { setError(failure.message); } }}>Sign out</button></nav><div className="account-content"><Status error={error || cartError} />{mergeReport?.unavailable?.length > 0 && <p role="status" className="form-error">Some guest cart items could not be added because they are unavailable or exceed stock: {mergeReport.unavailable.map((item) => `${item.id} (${item.reason})`).join(', ')}.</p>}{section === 'overview' && <section className="account-section"><h2>Your nursery</h2><p>Browse the collection, keep a personal cart, and review your unpaid demo orders here.</p><div className="account-overview-links"><button type="button" onClick={onShop}>Explore plants</button><button type="button" onClick={() => onNavigate('orders')}>View orders</button></div></section>}{section === 'profile' && <Profile />}{section === 'addresses' && <Addresses />}{section === 'orders' && <Orders onNavigate={onNavigate} orderId={orderId} placed={placed} />}{section === 'security' && <Security />}</div></div></main>;
}
