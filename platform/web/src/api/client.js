export async function apiRequest(path, token, options = {}) {
  const response = await fetch(path, {...options, headers: {
    'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json', ...options.headers,
  }});
  const payload = await response.json().catch(() => null);
  if (!response.ok) throw new Error(typeof payload?.detail === 'string' ? payload.detail : JSON.stringify(payload?.detail ?? response.status));
  return payload;
}

// Fetch streaming keeps the runtime token out of URLs and browser storage.
export async function watchRun(id, token, onRun, signal) {
  const response = await fetch(`/runs/${encodeURIComponent(id)}/events`, {
    headers: {Authorization: `Bearer ${token}`}, signal,
  });
  if (!response.ok || !response.body) throw new Error(`Stream unavailable (${response.status})`);
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = '';
  try {
    while (true) {
      const {value, done} = await reader.read();
      if (done) break;
      pending += decoder.decode(value, {stream: true});
      let boundary;
      while ((boundary = pending.indexOf('\n\n')) >= 0) {
        const block = pending.slice(0, boundary);
        pending = pending.slice(boundary + 2);
        const data = block.split('\n').find(line => line.startsWith('data: '));
        if (data) onRun(JSON.parse(data.slice(6)));
      }
    }
  } finally {reader.releaseLock();}
}
