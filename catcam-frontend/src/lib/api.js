const API_BASE = import.meta.env.VITE_API_BASE ?? '';

const petPath = (petId) => petId === 'peanut' ? '/pets/peanut' : '';

let presenceId;
function presenceHeaders() {
  if (typeof document === 'undefined' || document.hidden) return {};
  if (!presenceId) {
    try {
      const key = 'catcam_presence_id';
      presenceId = localStorage.getItem(key) || crypto.randomUUID();
      localStorage.setItem(key, presenceId);
    } catch {
      presenceId = crypto.randomUUID();
    }
  }
  return { 'X-CatCam-Presence': presenceId };
}

export async function getStatus(petId = 'roll_roll') {
  const r = await fetch(`${API_BASE}${petPath(petId)}/status`, {
    cache: 'no-store', headers: presenceHeaders()
  });
  if (!r.ok) throw new Error(`status ${r.status}`);
  return r.json();
}

export async function getRecordings(petId = 'roll_roll') {
  const r = await fetch(`${API_BASE}${petPath(petId)}/recordings`, { cache: 'no-store' });
  if (!r.ok) throw new Error(`recordings ${r.status}`);
  return r.json();
}

export async function getActivity(petId = 'roll_roll') {
  const r = await fetch(`${API_BASE}${petPath(petId)}/activity`, { cache: 'no-store' });
  if (!r.ok) throw new Error(`activity ${r.status}`);
  return r.json();
}

export async function feed(petId = 'roll_roll') {
  const r = await fetch(`${API_BASE}${petPath(petId)}/feed`, { method: 'POST' });
  let data = {};
  try {
    data = await r.json();
  } catch (e) {

  }
  return { httpOk: r.ok, status: r.status, data };
}

async function signAdminRequest(token, method, path) {
  const timestamp = Math.floor(Date.now() / 1000).toString();
  const message = `${method}:${path}:${timestamp}`;
  const key = await crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(token),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign']
  );
  const sigBuf = await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(message));
  const signature = Array.from(new Uint8Array(sigBuf))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
  return { timestamp, signature };
}

export async function adminFeed(token, petId = 'roll_roll') {
  const path = `${petPath(petId)}/admin/feed`;
  const { timestamp, signature } = await signAdminRequest(token, 'POST', path);
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: {
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    }
  });
  let data = {};
  try {
    data = await r.json();
  } catch (e) {

  }
  return { httpOk: r.ok, status: r.status, data };
}

export async function adminFeedTest(token, petId = 'roll_roll') {
  const path = `${petPath(petId)}/admin/feed-test`;
  const { timestamp, signature } = await signAdminRequest(token, 'POST', path);
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: {
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    }
  });
  let data = {};
  try {
    data = await r.json();
  } catch (e) {

  }
  return { httpOk: r.ok, status: r.status, data };
}

export async function adminWetFood(token, petId = 'roll_roll') {
  const path = `${petPath(petId)}/admin/wet-food`;
  const { timestamp, signature } = await signAdminRequest(token, 'POST', path);
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: {
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    }
  });
  let data = {};
  try {
    data = await r.json();
  } catch (e) {

  }
  return { httpOk: r.ok, status: r.status, data };
}

async function signedAdminRequest(token, method, path, body, signedPath = path) {
  const { timestamp, signature } = await signAdminRequest(token, method, signedPath);
  const r = await fetch(`${API_BASE}${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    },
    ...(body ? { body: JSON.stringify(body) } : {})
  });
  let data = {};
  try { data = await r.json(); } catch (e) { /* Show the HTTP error below. */ }
  return { httpOk: r.ok, status: r.status, data };
}

export const adminGetWetReservation = (token, petId = 'roll_roll') =>
  signedAdminRequest(token, 'GET', `${petPath(petId)}/admin/wet-food-reservation`);
export const adminSaveWetReservation = (token, date, start, end, petId = 'roll_roll') =>
  signedAdminRequest(token, 'POST', `${petPath(petId)}/admin/wet-food-reservation`, { date, start, end });
export const adminCancelWetReservation = (token, date, petId = 'roll_roll') =>
  signedAdminRequest(token, 'POST', `${petPath(petId)}/admin/wet-food-reservation/cancel`, { date });

export async function adminSetAnnouncement(token, text) {
  const { timestamp, signature } = await signAdminRequest(token, 'POST', '/admin/announcement');
  const r = await fetch(`${API_BASE}/admin/announcement`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    },
    body: JSON.stringify({ text })
  });
  let data = {};
  try {
    data = await r.json();
  } catch (e) {

  }
  return { httpOk: r.ok, status: r.status, data };
}

export async function adminSetCooldown(token, cooldownMinutes) {
  const { timestamp, signature } = await signAdminRequest(token, 'POST', '/admin/cooldown');
  const r = await fetch(`${API_BASE}/admin/cooldown`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    },
    body: JSON.stringify({ cooldown_minutes: cooldownMinutes })
  });
  let data = {};
  try {
    data = await r.json();
  } catch (e) {

  }
  return { httpOk: r.ok, status: r.status, data };
}

export async function adminSetAutoFeed(token, windows, petId = 'roll_roll') {
  const path = `${petPath(petId)}/admin/auto-feed`;
  const { timestamp, signature } = await signAdminRequest(token, 'POST', path);
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    },
    body: JSON.stringify({ windows })
  });
  let data = {};
  try {
    data = await r.json();
  } catch (e) {

  }
  return { httpOk: r.ok, status: r.status, data };
}

export async function adminSetCatsAway(token, active, petId) {
  const path = `${petPath(petId)}/admin/fasting`;
  const { timestamp, signature } = await signAdminRequest(token, 'PATCH', path);
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    },
    body: JSON.stringify({ cats_away: active })
  });
  let data = {};
  try {
    data = await r.json();
  } catch (e) {

  }
  return { httpOk: r.ok, status: r.status, data };
}

export async function adminSetFasting(token, reason, petId = 'roll_roll') {
  const path = `${petPath(petId)}/admin/fasting`;
  const { timestamp, signature } = await signAdminRequest(token, 'POST', path);
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    },
    body: JSON.stringify({ reason })
  });
  let data = {};
  try {
    data = await r.json();
  } catch (e) {

  }
  return { httpOk: r.ok, status: r.status, data };
}

export async function adminClearFasting(token, petId = 'roll_roll') {
  const path = `${petPath(petId)}/admin/fasting/clear`;
  const { timestamp, signature } = await signAdminRequest(token, 'POST', path);
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: {
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    }
  });
  let data = {};
  try {
    data = await r.json();
  } catch (e) {

  }
  return { httpOk: r.ok, status: r.status, data };
}

export async function adminHistory(token, petId = 'roll_roll') {
  const path = `${petPath(petId)}/admin/history`;
  const { timestamp, signature } = await signAdminRequest(token, 'GET', path);
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'GET',
    headers: {
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    }
  });
  let data = {};
  try {
    data = await r.json();
  } catch (e) {

  }
  return { httpOk: r.ok, status: r.status, data };
}

export async function adminOnlineCount(token) {
  const path = '/admin/online';
  const { timestamp, signature } = await signAdminRequest(token, 'GET', path);
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'GET', cache: 'no-store',
    headers: {
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    }
  });
  let data = {};
  try { data = await r.json(); } catch { /* Show unavailable count. */ }
  return { httpOk: r.ok, status: r.status, data };
}

export async function adminFeedEvents(token, petId, offset = 0) {
  const path = '/admin/feed-events';
  const { timestamp, signature } = await signAdminRequest(token, 'GET', path);
  const params = new URLSearchParams({ pet_id: petId, offset: String(offset) });
  const r = await fetch(`${API_BASE}${path}?${params}`, {
    cache: 'no-store',
    headers: { 'X-Admin-Timestamp': timestamp, 'X-Admin-Signature': signature }
  });
  let data = {};
  try { data = await r.json(); } catch (e) { /* Show the HTTP error below. */ }
  return { httpOk: r.ok, status: r.status, data };
}

export async function adminSetFeedEventEaters(token, eventId, eaterIds, restoreDefault = false) {
  const path = '/admin/feed-event-eaters';
  const { timestamp, signature } = await signAdminRequest(token, 'POST', path);
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    },
    body: JSON.stringify({ event_id: eventId, eater_ids: eaterIds, restore_default: restoreDefault })
  });
  let data = {};
  try { data = await r.json(); } catch (e) { /* Show the HTTP error below. */ }
  return { httpOk: r.ok, status: r.status, data };
}

export async function cameraPrivacy() {
  const res = await fetch(`${API_BASE}/privacy`, {cache: 'no-store', signal: AbortSignal.timeout(5000)});
  if (!res.ok) throw Error('Privacy status unavailable');
  return res.json();
}

export const setCameraPrivacy = (token, key, close, revision) =>
  signedAdminRequest(token, 'POST', `/admin/privacy/${key}/${close ? 'close' : 'open'}/${revision}`);

export const getPrivacySchedule = token =>
  signedAdminRequest(token, 'GET', '/admin/privacy/schedule');

export async function savePrivacySchedule(token, revision, rows) {
  const path = `/admin/privacy/schedule/${revision}`;
  const bytes = new TextEncoder().encode(JSON.stringify(rows));
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  const hash = Array.from(digest, byte => byte.toString(16).padStart(2, '0')).join('');
  return signedAdminRequest(token, 'POST', path, rows, path + ':' + hash);
}
