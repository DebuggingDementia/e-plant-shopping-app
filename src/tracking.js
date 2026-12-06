import { api } from './api';
const KEY = 'paradise-nursery-analytics-choice';
let enabled = false;
let queue = [];
let timer = null;
let attempts = 0;
let generation = 0;
let initialized = false;
let initializing = null;
const blocked = () => navigator.doNotTrack === '1' || navigator.globalPrivacyControl === true;
export const trackingPreference = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
const savePreference = (choice) => { try { localStorage.setItem(KEY, choice); } catch { /* Storage may be unavailable; keep this tab's choice. */ } };
export const trackingBlocked = blocked;
export const currentRoute = () => {
  if (location.pathname.endsWith('/dashboard')) return 'dashboard';
  const view = new URLSearchParams(location.search).get('view');
  return ['catalog', 'checkout', 'account'].includes(view) ? view : 'home';
};
const campaign = () => {
  const params = new URLSearchParams(location.search);
  const result = {};
  for (const key of ['source', 'medium', 'campaign']) {
    const value = params.get(`utm_${key}`);
    if (value && /^[a-zA-Z0-9 _.-]{1,60}$/.test(value)) result[key] = value;
  }
  return result;
};
const schedule = (delay = 400) => { if (!timer) timer = setTimeout(() => { timer = null; flush(); }, delay); };
async function flush() {
  if (!enabled || !queue.length) return;
  const batch = queue.splice(0, 20);
  const run = generation;
  try {
    await api('analytics/events/', { method: 'POST', body: { events: batch }, keepalive: true });
    if (run === generation) { attempts = 0; if (queue.length) schedule(100); }
  } catch {
    if (run !== generation) return;
    attempts += 1;
    if (attempts <= 2) { queue = [...batch, ...queue].slice(0, 50); schedule(1000 * attempts); }
    else { attempts = 0; if (queue.length) schedule(5000); }
  }
}
export function track(kind, data = {}) {
  if (!enabled || blocked() || currentRoute() === 'dashboard') return;
  try { queue.push({ event_id: crypto.randomUUID(), kind, route: data.route || currentRoute(),
    ...(data.product_id ? { product_id: data.product_id } : {}),
    ...(data.category_slug ? { category_slug: data.category_slug } : {}),
    ...(Number.isInteger(data.query_length) ? { query_length: data.query_length } : {}),
    ...(Number.isInteger(data.result_count) ? { result_count: data.result_count } : {}),
    ...(Object.keys(campaign()).length ? { campaign: campaign() } : {}) });
  if (queue.length > 50) queue.shift();
  schedule(['checkout_started', 'add_to_cart', 'remove_from_cart'].includes(kind) ? 0 : 400);
  } catch { /* Analytics must never interrupt shopping. */ }
}
export async function setTrackingConsent(agree, route = currentRoute()) {
  if (agree && blocked()) throw new Error('Your browser tracking preference prevents analytics collection.');
  if (agree) {
    await api('analytics/consent/', { method: 'POST', body: { consent: true } });
    savePreference('yes'); enabled = true;
    if (route !== 'dashboard') track('page_view', { route });
  } else {
    enabled = false; queue = []; generation += 1;
    if (timer) { clearTimeout(timer); timer = null; }
    savePreference('no');
    try { await api('analytics/consent/', { method: 'POST', body: { consent: false } }); } catch { /* Keep collection stopped locally. */ }
  }
}
export async function initializeTracking() {
  if (initialized) return;
  if (initializing) return initializing;
  initializing = (async () => {
    if (trackingPreference() === 'yes' && !blocked()) await setTrackingConsent(true, currentRoute());
    initialized = true;
  })();
  try { await initializing; } finally { initializing = null; }
}
export function resetTrackingQueue() {
  generation += 1; queue = []; attempts = 0;
  if (timer) { clearTimeout(timer); timer = null; }
}
export async function deleteCurrentAnalytics() {
  resetTrackingQueue(); enabled = false;
  await api('analytics/delete/', { method: 'POST', body: {} });
  await setTrackingConsent(false);
}
window.addEventListener('storage', (event) => {
  if (event.key !== KEY) return;
  if (event.newValue === 'yes' && !blocked()) {
    enabled = true;
    track('page_view');
  } else {
    enabled = false;
    resetTrackingQueue();
  }
});
