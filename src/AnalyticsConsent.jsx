import { useEffect, useRef, useState } from 'react';
import { currentRoute, deleteCurrentAnalytics, setTrackingConsent, trackingBlocked, trackingPreference } from './tracking';
import './AnalyticsConsent.css';
export default function AnalyticsConsent() {
  const [choice, setChoice] = useState(trackingPreference);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const dialog = useRef(null);
  useEffect(() => { if (!open) return; const before = document.activeElement; const node = dialog.current; node?.showModal(); return () => { if (node?.open) node.close(); before?.focus(); }; }, [open]);
  const choose = async (agree) => { setBusy(true); setError(''); try { await setTrackingConsent(agree, currentRoute()); setChoice(agree ? 'yes' : 'no'); setOpen(false); } catch (failure) { setError(failure.message); } finally { setBusy(false); } };
  const remove = async () => { setBusy(true); setError(''); try { await deleteCurrentAnalytics(); setChoice('no'); setOpen(false); } catch (failure) { setError(failure.message); } finally { setBusy(false); } };
  return <>
    {choice === null && !trackingBlocked() && <aside className="analytics-banner" aria-label="Analytics choice"><p>May we count pseudonymous visits and shopping steps to understand how the nursery is used? No form entries or payment details are collected.</p><div><button type="button" onClick={() => choose(false)} disabled={busy}>No thanks</button><button type="button" onClick={() => choose(true)} disabled={busy}>Allow analytics</button></div>{error && <p role="alert">{error}</p>}</aside>}
    <button className="analytics-preferences" type="button" onClick={() => setOpen(true)}>Analytics preferences</button>
    {open && <dialog ref={dialog} className="analytics-dialog" aria-labelledby="analytics-title" onCancel={() => setOpen(false)}><h2 id="analytics-title">Analytics preferences</h2><p>Choose whether Paradise Nursery can record pseudonymous page views and shopping steps. You can delete this browser’s current analytics session here.</p><p>Current choice: <strong>{choice === 'yes' ? 'Allowed' : choice === 'no' ? 'Declined' : 'Not chosen'}</strong></p>{trackingBlocked() && <p>Your browser tracking preference prevents collection.</p>}{error && <p className="form-error" role="alert">{error}</p>}<div className="analytics-dialog__actions"><button type="button" onClick={() => setOpen(false)}>Close</button><button type="button" disabled={busy} onClick={() => choose(false)}>Decline</button><button type="button" disabled={busy || trackingBlocked()} onClick={() => choose(true)}>Allow analytics</button>{choice === 'yes' && <button type="button" disabled={busy} onClick={remove}>Delete current session</button>}</div></dialog>}
  </>;
}
