<script>
  import { adminSetCatsAway } from './api.js';
  export let token;
  export let pet;
  export let status;
  export let t;
  export let onRefresh;
  export let onToast;
  export let onLock;
  export let disabled = false;
  export let overview = false;
  let saving = false;

  async function toggle() {
    if (saving || !token || status?.pet_id !== pet) return;
    saving = true;
    try {
      const { httpOk, data } = await adminSetCatsAway(token, !status.cats_away, pet);
      if (httpOk && data.ok) {
        onToast('ok', data.cats_away ? t.awayOn : t.awayOff);
        await onRefresh();
      } else if (data.reason === 'unauthorized') onLock();
      else onToast('err', t.fastingStartFail);
    } catch {
      onToast('err', t.connErr);
    } finally {
      saving = false;
    }
  }
</script>

<button type="button" class:overview aria-pressed={!!status?.cats_away}
  disabled={disabled || saving || status?.pet_id !== pet || typeof status?.cats_away !== 'boolean'}
  on:click={toggle}>
  {saving ? t.fastingStarting : status?.cats_away ? t.awayClear : t.awayTitle}
</button>
<style>
  button { width: 100%; min-height: 44px; padding: 10px; margin-top: 8px; border-radius: 12px;
    border: 1px solid var(--line); background: var(--bg-soft); color: var(--text);
    font: inherit; font-weight: 700; cursor: pointer; }
  button.overview { margin-top: 0; padding: 12px; padding-inline-start: calc(12px + 1em); text-align: left; font-size: 15px; }
  button[aria-pressed=true] { background: #ac1616; color: white; }
  button:disabled { opacity: .55; cursor: default; }
</style>
