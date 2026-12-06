export function csrfToken() {
  return decodeURIComponent(document.cookie.match(/(?:^|; )csrftoken=([^;]*)/)?.[1] || '');
}

export async function api(path, { method = 'GET', body, ...options } = {}) {
  const response = await fetch(`/api/${path.replace(/^\//, '')}`, {
    ...options, method, credentials: 'same-origin',
    headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...(method !== 'GET' ? { 'X-CSRFToken': csrfToken() } : {}), ...options.headers },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw Object.assign(new Error(data.error || `Request failed (${response.status})`), { status: response.status, data });
  return data;
}

export async function apiUpload(path, formData) {
  const response = await fetch(`/api/${path.replace(/^\//, '')}`, {
    method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': csrfToken() }, body: formData,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw Object.assign(new Error(data.error || `Request failed (${response.status})`), { status: response.status, data });
  return data;
}
