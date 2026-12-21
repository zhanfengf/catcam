const API_BASE = import.meta.env.VITE_API_BASE ?? '';

const petPath = (petId) => petId === 'peanut' ? '/pets/peanut' : '';

export async function getStatus(petId = 'roll_roll') {
  const r = await fetch(`${API_BASE}${petPath(petId)}/status`, { cache: 'no-store' });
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

export async function adminFeed(token) {
  const { timestamp, signature } = await signAdminRequest(token, 'POST', '/admin/feed');
  const r = await fetch(`${API_BASE}/admin/feed`, {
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

export async function adminFeedTest(token) {
  const { timestamp, signature } = await signAdminRequest(token, 'POST', '/admin/feed-test');
  const r = await fetch(`${API_BASE}/admin/feed-test`, {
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

export async function adminWetFood(token) {
  const { timestamp, signature } = await signAdminRequest(token, 'POST', '/admin/wet-food');
  const r = await fetch(`${API_BASE}/admin/wet-food`, {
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

async function wetReservationRequest(token, method, path, body) {
  const { timestamp, signature } = await signAdminRequest(token, method, path);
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

export const adminGetWetReservation = (token) =>
  wetReservationRequest(token, 'GET', '/admin/wet-food-reservation');
export const adminSaveWetReservation = (token, date, start, end) =>
  wetReservationRequest(token, 'POST', '/admin/wet-food-reservation', { date, start, end });
export const adminCancelWetReservation = (token, date) =>
  wetReservationRequest(token, 'POST', '/admin/wet-food-reservation/cancel', { date });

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

export async function adminSetAutoFeed(token, windows) {
  const { timestamp, signature } = await signAdminRequest(token, 'POST', '/admin/auto-feed');
  const r = await fetch(`${API_BASE}/admin/auto-feed`, {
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

export async function adminSetFasting(token, reason) {
  const { timestamp, signature } = await signAdminRequest(token, 'POST', '/admin/fasting');
  const r = await fetch(`${API_BASE}/admin/fasting`, {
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

export async function adminClearFasting(token) {
  const { timestamp, signature } = await signAdminRequest(token, 'POST', '/admin/fasting/clear');
  const r = await fetch(`${API_BASE}/admin/fasting/clear`, {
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

export async function adminHistory(token) {
  const { timestamp, signature } = await signAdminRequest(token, 'GET', '/admin/history');
  const r = await fetch(`${API_BASE}/admin/history`, {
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

export async function adminSetFeedEventEaters(token, eventId, eaterMode) {
  const path = '/admin/feed-event-eaters';
  const { timestamp, signature } = await signAdminRequest(token, 'POST', path);
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Admin-Timestamp': timestamp,
      'X-Admin-Signature': signature
    },
    body: JSON.stringify({ event_id: eventId, eater_mode: eaterMode })
  });
  let data = {};
  try { data = await r.json(); } catch (e) { /* Show the HTTP error below. */ }
  return { httpOk: r.ok, status: r.status, data };
}
