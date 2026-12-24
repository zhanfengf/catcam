<script>
  import AwayButton from '$lib/AwayButton.svelte';
  import { onMount } from 'svelte';
  import {
    adminFeed, adminFeedTest, adminWetFood, adminGetWetReservation,
    adminSaveWetReservation, adminCancelWetReservation, adminSetAutoFeed,
    adminSetFasting, adminClearFasting, adminHistory, adminFeedEvents,
    adminSetFeedEventEaters
  } from './api.js';

  export let pet;
  export let token;
  export let status;
  export let t;
  export let onRefresh;
  export let onToast;
  export let onLock;
  export let revision = 0;

  let busy = '';
  let error = '';
  let reservations = [];
  let reservationDraft = null;
  let autoDraft = null;
  let history = null;
  let events = null;
  let eventsHasMore = false;
  let eventsLoading = false;
  let eaterDrafts = {};
  let seenRevision = 0;

  $: if (revision > seenRevision) {
    seenRevision = revision;
    loadReservations();
  }

  $: petName = pet === 'peanut' ? t.cameraUpstairs : t.cameraDownstairs;
  $: if (status && reservationDraft === null) {
    reservationDraft = { date: status.server_time?.slice(0, 10) ?? '', start: '18:30', end: '19:30' };
  }
  $: if (status && autoDraft === null) {
    autoDraft = (status.auto_feed_windows ?? []).map((window) => {
      const [start, end] = window.split('-');
      return { start, end };
    });
  }

  onMount(() => {
    loadReservations();
    loadHistory();
    loadEvents(true);
  });

  function fail(data, fallback) {
    error = data?.message || fallback;
    onToast('err', error);
    if (data?.reason === 'unauthorized') onLock();
  }

  async function loadReservations() {
    if (!token) return;
    try {
      const { httpOk, data } = await adminGetWetReservation(token, pet);
      if (httpOk && data.ok) reservations = data.reservations ?? [];
      else if (data.reason === 'unauthorized') onLock();
    } catch { /* Keep the current list until the next refresh. */ }
  }

  async function loadHistory() {
    if (!token) return;
    history = null;
    try {
      const { httpOk, data } = await adminHistory(token, pet);
      if (httpOk && data.ok) history = data.petkit_log ?? [];
      else if (data.reason === 'unauthorized') onLock();
      else history = [];
    } catch { history = []; }
  }

  async function loadEvents(reset = true) {
    if (!token || eventsLoading || (!reset && !eventsHasMore)) return;
    eventsLoading = true;
    try {
      const offset = reset ? 0 : (events?.length ?? 0);
      const { httpOk, data } = await adminFeedEvents(token, pet, offset);
      if (httpOk && data.ok) {
        events = reset ? data.events : [...(events ?? []), ...data.events];
        eventsHasMore = data.has_more;
        eaterDrafts = Object.fromEntries(events.map((event) => [event.id, [...event.eaters]]));
      } else if (data.reason === 'unauthorized') onLock();
    } catch { error = t.eaterSaveFailed; }
    eventsLoading = false;
  }

  async function runFeed(kind) {
    if (busy || !token) return;
    busy = kind;
    error = '';
    const call = kind === 'force' ? adminFeed : kind === 'test' ? adminFeedTest : adminWetFood;
    try {
      const { httpOk, data } = await call(token, pet);
      if (httpOk && data.ok) {
        const fallback = kind === 'force' ? t.adminFedFallback : kind === 'test' ? t.adminTestFallback : t.wetFoodFallback;
        onToast(data.reservation_cancelled ? 'warn' : 'ok',
          data.reservation_cancelled ? t.wetReservationCancelledByFeed : data.message || fallback);
        await Promise.all([onRefresh(), loadReservations(), loadHistory(), loadEvents(true)]);
      } else fail(data, t.wrongPwFallback);
    } catch { fail(null, t.connErr); }
    busy = '';
  }

  async function saveReservation() {
    if (busy || !token || !reservationDraft) return;
    busy = 'reservation';
    error = '';
    try {
      const { httpOk, data } = await adminSaveWetReservation(
        token, reservationDraft.date, reservationDraft.start, reservationDraft.end, pet
      );
      if (httpOk && data.ok) {
        onToast('ok', t.wetReservationSaved);
        await Promise.all([onRefresh(), loadReservations()]);
      } else fail(data, t.autoFeedSaveFail);
    } catch { fail(null, t.connErr); }
    busy = '';
  }

  async function cancelReservation(date) {
    if (busy || !token) return;
    busy = 'reservation';
    error = '';
    try {
      const { httpOk, data } = await adminCancelWetReservation(token, date, pet);
      if (httpOk && data.ok) {
        onToast('ok', t.wetReservationCancelled);
        await Promise.all([onRefresh(), loadReservations()]);
      } else fail(data, t.autoFeedSaveFail);
    } catch { fail(null, t.connErr); }
    busy = '';
  }

  async function saveAutoFeed() {
    if (busy || !token) return;
    error = '';
    const windows = [];
    for (const row of autoDraft ?? []) {
      if (!row.start || !row.end || row.start >= row.end || row.end > '22:59') {
        error = t.autoFeedInvalid;
        return;
      }
      const window = `${row.start}-${row.end}`;
      if (windows.includes(window)) { error = t.autoFeedDuplicate; return; }
      windows.push(window);
    }
    busy = 'auto';
    try {
      const { httpOk, data } = await adminSetAutoFeed(token, windows, pet);
      if (httpOk && data.ok) {
        autoDraft = (data.auto_feed_windows ?? []).map((window) => {
          const [start, end] = window.split('-');
          return { start, end };
        });
        const deferred = data.starts_tomorrow ?? [];
        onToast('ok', deferred.length ? t.autoFeedStartsTomorrow(deferred) : t.autoFeedSaved);
        await onRefresh();
      } else fail(data, t.autoFeedSaveFail);
    } catch { fail(null, t.connErr); }
    busy = '';
  }

  async function setFasting(start) {
    if (busy || !token) return;
    busy = 'fasting';
    error = '';
    try {
      const { httpOk, data } = await (start
        ? adminSetFasting(token, '', pet) : adminClearFasting(token, pet));
      if (httpOk && data.ok) {
        onToast('ok', start ? t.fastingStarted : t.fastingCleared);
        await onRefresh();
      } else fail(data, start ? t.fastingStartFail : t.fastingClearFail);
    } catch { fail(null, t.connErr); }
    busy = '';
  }

  const eaterPets = ['roll_roll', 'peanut'];
  function eaterNames(ids) {
    return (ids || []).map((id) => id === 'peanut' ? t.petPeanut : id === 'roll_roll' ? t.petRoll : id).join('＋');
  }
  function sameEaters(a, b) {
    return JSON.stringify([...(a || [])].sort()) === JSON.stringify([...(b || [])].sort());
  }
  function setEater(event, id, checked) {
    const current = eaterDrafts[event.id] || event.eaters;
    // An empty draft is valid while switching cats, but cannot be saved.
    const next = checked ? [...new Set([...current, id])] : current.filter((eater) => eater !== id);
    eaterDrafts = { ...eaterDrafts, [event.id]: next };
  }

  async function saveEaters(event, restore = false) {
    const ids = restore ? [event.pet_id] : eaterDrafts[event.id];
    if (busy || !token || (!restore && (!ids?.length || sameEaters(ids, event.eaters)))) return;
    busy = 'eaters';
    try {
      const { httpOk, data } = await adminSetFeedEventEaters(token, event.id, ids, restore);
      if (httpOk && data.ok) {
        events = events.map((item) => item.id === event.id ? data.event : item);
        eaterDrafts = { ...eaterDrafts, [event.id]: [...data.event.eaters] };
        onToast('ok', t.eaterSaved);
        onRefresh();
      } else fail(data, t.eaterSaveFailed);
    } catch { fail(null, t.connErr); }
    busy = '';
  }

  function formatPetkitTime(ts) {
    if (!ts) return '';
    return new Date(ts + '+08:00').toLocaleString('zh-HK', {
      timeZone: 'Asia/Hong_Kong', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false
    });
  }
</script>

<section class="panel" aria-label={`${petName} Admin`}>
  <h2>{petName} · Admin</h2>
  <div class="stat">{t.fedToday}：<strong>{status?.fed_today ?? '—'} {t.times}</strong></div>
  <div class="actions">
    <button disabled={!!busy} on:click={() => runFeed('force')}>{busy === 'force' ? t.adminFeedFeeding : t.adminFeedReady}</button>
    <button disabled={!!busy} on:click={() => runFeed('test')}>{busy === 'test' ? t.adminTestFeeding : t.adminTestReady}</button>
    <button disabled={!!busy} on:click={() => runFeed('wet')}>{busy === 'wet' ? t.wetFoodFeeding : t.wetFoodReady}</button>
  </div>

  <details class="group">
    <summary>{t.wetReservationTitle}（{reservations.length}）</summary>
    <p>{t.wetReservationHint}</p>
    {#if reservationDraft}
      <div class="fields">
        <label>{t.wetReservationDate}<input type="date" min={status?.server_time?.slice(0, 10)} bind:value={reservationDraft.date} /></label>
        <label>{t.wetReservationStart}<input type="time" step="60" bind:value={reservationDraft.start} /></label>
        <label>{t.wetReservationEnd}<input type="time" step="60" bind:value={reservationDraft.end} /></label>
      </div>
      <button class="save" disabled={!!busy} on:click={saveReservation}>{t.wetReservationSave}</button>
    {/if}
    {#each reservations as reservation (reservation.id)}
      <div class="reservation">
        <span>{reservation.meal_date}　{reservation.starts_at.slice(11, 16)}–{reservation.ends_at.slice(11, 16)}</span>
        <button type="button" disabled={!!busy} on:click={() => (reservationDraft = { date: reservation.meal_date, start: reservation.starts_at.slice(11, 16), end: reservation.ends_at.slice(11, 16) })}>{t.wetReservationEdit}</button>
        <button type="button" disabled={!!busy} on:click={() => cancelReservation(reservation.meal_date)}>{t.wetReservationCancel}</button>
      </div>
    {:else}<p>{t.wetReservationEmpty}</p>{/each}
  </details>

  <details class="group">
    <summary>{t.autoFeedSectionTitle}（{autoDraft?.length ?? 0}）</summary>
    <p>{t.autoFeedHint}</p>
    {#each autoDraft ?? [] as row, index}
      <div class="auto-row">
        <label>{t.autoFeedStartLabel}<input type="time" max="22:58" step="60" bind:value={row.start} /></label>
        <label>{t.autoFeedEndLabel}<input type="time" max="22:59" step="60" bind:value={row.end} /></label>
        <button type="button" class="remove" aria-label={`${t.autoFeedRemoveBtn} ${index + 1}`} disabled={!!busy} on:click={() => (autoDraft = autoDraft.filter((_, i) => i !== index))}>−</button>
      </div>
    {:else}<p>{t.autoFeedEmpty}</p>{/each}
    <button class="secondary" disabled={!!busy || (autoDraft?.length ?? 0) >= 10} on:click={() => (autoDraft = [...(autoDraft ?? []), { start: '07:00', end: '07:30' }])}>＋ {t.autoFeedAddBtn}</button>
    <button class="save" disabled={!!busy} on:click={saveAutoFeed}>{busy === 'auto' ? t.autoFeedSaving : t.autoFeedSaveBtn}</button>
  </details>

  <details class="group">
    <summary>{t.fastingSectionTitle}</summary>
    <div class="actions">
      <button disabled={!!busy} on:click={() => setFasting(true)}>{t.fastingStartBtn}</button>
      <button disabled={!!busy} on:click={() => setFasting(false)}>{t.fastingClearBtn}</button>
    </div>
  </details>

  <AwayButton overview {pet} {token} {status} {t} {onRefresh} {onToast} {onLock} disabled={!!busy} />

  <details class="group">
    <summary>{t.historyTitle}</summary>
    <div class="head"><button aria-label={t.historyRefresh} on:click={loadHistory}>↻</button></div>
    <p>{t.historyNote}</p>
    {#if history === null}<p>{t.historyLoading}</p>
    {:else if history.length === 0}<p>{t.historyEmpty}</p>
    {:else}<ul>{#each history as ts}<li>{formatPetkitTime(ts)}</li>{/each}</ul>{/if}
  </details>

  <details class="group">
    <summary>{t.eaterEditTitle}</summary>
    <div class="head"><button aria-label={t.eaterRefresh} on:click={() => loadEvents(true)}>↻</button></div>
    <p>{t.eaterEditHint}</p>
    {#if events === null}<p>{t.activityLoading}</p>
    {:else if events.length === 0}<p>{t.eaterEmpty}</p>
    {:else}
      {#each events as event (event.id)}
        <div class="event">
          <strong>{event.fed_at.slice(0, 16).replace('T', ' ')} · {event.source === 'admin_wet_food' ? '🥫🐟' : '🍚'}</strong>
          <span>{event.eater_basis === 'default' ? t.eaterDefault(eaterNames(event.eaters)) : t.eaterMarked(eaterNames(event.eaters))}</span>
          <div class="event-controls">
            {#each eaterPets as eaterId}
              <label class="eater-choice"><input type="checkbox" checked={(eaterDrafts[event.id] || event.eaters).includes(eaterId)} on:change={(e) => setEater(event, eaterId, e.currentTarget.checked)} />{eaterId === 'peanut' ? t.petPeanut : t.petRoll}</label>
            {/each}
            <button disabled={!!busy || !eaterDrafts[event.id]?.length || sameEaters(eaterDrafts[event.id], event.eaters)} on:click={() => saveEaters(event)}>{t.eaterSave}</button>
            <button disabled={!!busy || (event.eater_basis === 'default' && sameEaters(event.eaters, [event.pet_id]))} on:click={() => saveEaters(event, true)}>{t.eaterRestore}</button>
          </div>
        </div>
      {/each}
      {#if eventsHasMore}<button class="secondary" disabled={eventsLoading} on:click={() => loadEvents(false)}>{t.eaterLoadMore}</button>{/if}
    {/if}
  </details>

  {#if error}<p class="error" role="alert">{error}</p>{/if}
</section>

<style>
  .panel { min-width: 0; display: flex; flex-direction: column; gap: 10px; padding: 16px; border: 1px solid var(--line); border-radius: 16px; background: var(--card-solid); }
  h2 { margin: 0; font-size: 20px; }
  h3 { margin: 0; font-size: 15px; }
  p { margin: 4px 0 8px; font-size: 12px; color: var(--text-dim); }
  .stat { font-size: 13px; color: var(--text-dim); }
  .stat strong { color: var(--text); }
  .actions { display: grid; gap: 7px; }
  button { min-height: 38px; padding: 7px 10px; border: 1px solid var(--line); border-radius: 9px; background: var(--bg-soft); color: var(--text); cursor: pointer; font-weight: 700; }
  button:disabled { opacity: .55; cursor: default; }
  .actions button, .save { width: 100%; border: none; color: white; background: var(--gradient-teal-orange); }
  .save { margin-top: 7px; }
  .secondary { width: 100%; margin-top: 6px; }
  .group { min-width: 0; padding: 12px; border: 1px solid var(--line); border-radius: 12px; background: var(--bg-soft); }
  .group summary { cursor: pointer; font-size: 15px; font-weight: 700; }
  .group[open] summary { margin-bottom: 8px; }
  .fields { display: grid; gap: 7px; }
  .fields label, .auto-row label { display: grid; min-width: 0; gap: 4px; color: var(--text-dim); font-size: 12px; font-weight: 700; }
  input, select { box-sizing: border-box; width: 100%; min-width: 0; max-width: 100%; padding: 9px; border: 1px solid var(--line); border-radius: 8px; background: var(--card-solid); color: var(--text); font: inherit; }
  .auto-row { display: grid; grid-template-columns: minmax(0,1fr) minmax(0,1fr) 36px; align-items: end; gap: 6px; margin: 8px 0; }
  .auto-row .remove { min-height: 37px; padding: 0; }
  .reservation { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; margin: 8px 0; font-size: 12px; }
  .reservation span { flex: 1 0 100%; }
  .head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .head button { min-height: 28px; }
  ul { margin: 8px 0 0; padding-left: 18px; font-size: 13px; }
  .event { display: grid; gap: 5px; padding: 9px 0; border-top: 1px solid var(--line); font-size: 12px; }
  .event-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; }
  .eater-choice { display: inline-flex; align-items: center; gap: 4px; }
  .eater-choice input { width: auto; }
  .error { color: var(--err); }
</style>
