<script>
  import {getPrivacySchedule, savePrivacySchedule} from './api.js';
  export let state;
  export let preview;
  export let lang;
  export let busy;
  export let change;
  export let selectedPet;
  export let token;
  export let refresh;
  let saved = null, rows = [], baseline = '', saving = false, notice = '', request = 0;
  $: zh = lang === 'zh';
  $: keys = selectedPet === null ? ['peanut','sidecam','roll_roll','all'] :
    selectedPet === 'peanut' ? ['peanut','sidecam','all'] : ['roll_roll','all'];
  $: names = zh ? {peanut:'樓上連小鏡頭',sidecam:'樓上小鏡頭',roll_roll:'樓下',all:'全部鏡頭'} :
    {peanut:'Upstairs + PiP',sidecam:'Upstairs PiP',roll_roll:'Downstairs',all:'All cameras'};
  $: weekdays = zh ? ['一','二','三','四','五','六','日'] : ['Mo','Tu','We','Th','Fr','Sa','Su'];
  $: dirty = JSON.stringify(rows) !== baseline;
  $: stale = saved && baseline !== JSON.stringify(saved.schedule);
  $: invalid = rows.some(r => !r.days.length || !r.start || !r.end || r.start === r.end);
  $: if (token && state && state.revision !== saved?.revision && !saving) load(token, state.revision);

  function accept(data, reset) {
    if (reset || !saved || !dirty) {
      baseline = JSON.stringify(data.schedule);
      rows = JSON.parse(baseline);
    }
    saved = data;
  }
  async function load(key, revision, reset = false) {
    const id = ++request;
    try {
      const {httpOk, data} = await getPrivacySchedule(key);
      if (id !== request) return;
      if (!httpOk || !data.ok || data.revision !== revision) throw Error();
      accept(data, reset);
      notice = '';
    } catch {
      notice = zh ? '未能確認設定，請重新讀取。' : 'Settings unavailable. Reload to retry.';
    }
  }
  function toggleDay(i, day) {
    const days = rows[i].days;
    rows[i].days = days.includes(day) ? days.filter(d => d !== day) : [...days,day].sort();
  }
  async function save() {
    if (stale || !dirty || invalid || saving || !saved || !state || state.revision !== saved.revision) return;
    if (saved.automatic.length && !confirm(zh ? '修改生效中嘅時段可能即時恢復直播，確認儲存？' : 'Changing active windows may resume live video. Save?')) return;
    saving = true;
    notice = '';
    ++request;
    try {
      const {httpOk, data} = await savePrivacySchedule(token, saved.revision, rows);
      if (!httpOk || !data.ok) throw Error();
      accept(data, true);
      await refresh();
      if (state?.revision !== data.revision) throw Error();
      notice = zh ? '已儲存自動私隱時段。' : 'Schedule saved.';
    } catch {
      await refresh();
      notice = zh ? '未能確認儲存，請重新讀取核對。' : 'Save unconfirmed. Reload to check.';
    } finally { saving = false; }
  }
  function covers(ids,key) {
    return key === 'all' ? ids.includes('peanut') && ids.includes('roll_roll') :
      ids.includes(key) || (key === 'sidecam' && ids.includes('peanut'));
  }
</script>
<section>
  <strong>🔒 {zh ? '私隱模式' : 'Privacy mode'}</strong>
  {#if preview}<p><strong>{zh ? '只控制 Preview，唔會關閉正式版直播。' : 'Preview only. This does not close public streams.'}</strong></p>{/if}
  <p>{zh ? '主鏡頭關閉期間，該層暫停直播、錄影及訪客餵食。自動及 Admin 餵食照常。' : 'Closing a main camera pauses video, recording and visitor feeding on that floor. Auto and admin feeding continue.'}</p>
  <p class="legend">{zh ? '綠燈表示私隱已生效。全部鏡頭都受保護時，「全部鏡頭」先會亮綠燈。' : 'Green means privacy is active. All cameras lights up only when every camera is protected.'}</p>
  <div class="locks">
    {#each keys as key}
      {@const ready = state && saved && saved.revision === state.revision}
      {@const protectedNow = ready && (key === 'all' ? state.peanut && state.sidecam && state.roll_roll : state[key])}
      {@const manual = saved && covers(saved.manual,key)}
      {@const auto = saved && covers(saved.automatic,key)}
      {@const inherited = state?.inherited && covers(Object.keys(state.inherited).filter(k=>state.inherited[k]),key)}
      {@const parent = key === 'sidecam' && saved?.manual.includes('peanut')}
      <button type="button" data-privacy={key} class:lit={protectedNow}
        disabled={!state || !saved || saved.revision !== state.revision || busy || saving || parent}
        aria-description={!ready ? (zh ? '狀態未確認' : 'Unconfirmed') :
          inherited ? (zh ? '正式版已鎖定' : 'Production lock') :
          auto ? (zh ? '自動私隱生效中' : 'Scheduled privacy active') :
          protectedNow ? (zh ? '私隱已生效' : 'Privacy active') : undefined}
        aria-pressed={!!manual} on:click={() => change(key,!manual,names[key])}>
        <span class="camera-name"><span class="lamp" aria-hidden="true"></span>{names[key]}</span>
        {parent ? zh ? '跟隨樓上' : 'Linked to upstairs' : manual ? zh ? '解除手動私隱' : 'Remove manual lock' : zh ? '開啟手動私隱' : 'Lock manually'}
      </button>
    {/each}
  </div>
  <details>
    <summary>🕒 {zh ? '自動私隱模式' : 'Scheduled privacy'}{saved ? ' (' + saved.schedule.filter(r=>r.enabled).length + ')' : ''}</summary>
    <p>{zh ? '香港時間，星期按開始日計。時段完結會自動恢復，手動私隱或其他時段仍生效就繼續黑屏。' : 'Hong Kong time. Select start days. Video resumes at the end unless another lock applies.'}</p>
    <fieldset disabled={saving || !saved || !state || stale}>
      {#each rows as row,i}
        <article>
          <header>
            <label><input type="checkbox" bind:checked={row.enabled} /> {zh ? '啟用' : 'Enable'}</label>
            <button type="button" on:click={()=>rows=rows.filter((_,j)=>i!==j)}>{zh ? '移除時段' : 'Remove'}</button>
          </header>
          <select aria-label={zh ? '鏡頭' : 'Camera'} bind:value={row.camera}>
            {#each Object.entries(names) as [k,name]}<option value={k}>{name}</option>{/each}
          </select>
          <div class="times">
            <label>{zh ? '開始' : 'Start'}<input type="time" bind:value={row.start} /></label>
            <label>{zh ? '結束' : 'End'}{row.start > row.end && row.end ? zh ? '（翌日）' : ' (+1 day)' : ''}<input type="time" bind:value={row.end} /></label>
          </div>
          <div class="days">
            {#each weekdays as day,d}
              <button type="button" aria-pressed={row.days.includes(d)} on:click={()=>toggleDay(i,d)}>{day}</button>
            {/each}
          </div>
        </article>
      {/each}
      {#if invalid}<p role="alert">{zh ? '請選至少一日，開始及結束時間須填寫且不可相同。' : 'Select a day and two different times.'}</p>{/if}
      <div class="actions">
        <button type="button" on:click={()=>rows=[...rows,{camera:selectedPet || 'all',start:'23:00',end:'07:00',days:[0,1,2,3,4,5,6],enabled:true}]}>{zh ? '＋ 新增時段' : '+ Add window'}</button>
        <button type="button" class="save" disabled={busy || invalid || !dirty || saved?.revision !== state?.revision} on:click={save}>{zh ? '儲存時段' : 'Save windows'}</button>
      </div>
    </fieldset>
  </details>
  {#if stale || notice}<p role="status">{stale ? zh ? '時段已喺另一頁更改，請重新讀取。' : 'Schedule changed elsewhere. Reload.' : notice}</p>{/if}
  {#if stale || (!saved && notice) || (notice && dirty)}
    <button type="button" disabled={!state || saving} on:click={()=>load(token,state.revision,true)}>{zh ? '重新讀取並放棄草稿' : 'Reload and discard draft'}</button>
  {/if}
</section>
<style>
  section { width:100%; min-width:0; padding:14px; background:#fff; border:1px solid var(--line); border-radius:14px; margin:12px 0; }
  p { margin:6px 0 12px; font-size:14px; }
  .locks,.actions,.times,.days { display:grid; gap:8px; grid-template-columns:repeat(2,minmax(0,1fr)); }
  .locks { grid-template-columns:repeat(auto-fit,minmax(min(100%,205px),1fr)); }
  button, select, input[type=time] { box-sizing:border-box; min-width:0; min-height:44px; padding:8px; border-radius:10px; color:var(--text); background:#fff; border:1px solid var(--line); font:inherit; }
  button,summary { cursor:pointer; font-weight:700; }
  .legend { font-size:13px; }
  .camera-name { margin-bottom:4px; display:flex; align-items:center; justify-content:center; gap:10px; }
  .lamp { flex:none; width:11px; height:11px; border-radius:50%; background:#98a1aa; box-shadow:0 0 0 3px #98a1aa26; }
  .locks button.lit {
    background:var(--ok-tint); color:var(--ok); opacity:1;
  }
  .days button[aria-pressed=true] {
    background:var(--accent); border-color:var(--accent); color:var(--on-accent); opacity:1;
  }
  .lit .lamp { background:#159b50; box-shadow:0 0 0 3px #159b5026,0 0 8px #159b5066; }
  .actions button { background:var(--bg-soft); }
  .actions .save { border:none; color:white; background:var(--gradient-teal-orange); }
  button:disabled,fieldset:disabled { opacity:.6; cursor:default; }
  summary { margin-top:14px; padding:10px 0; }
  fieldset { min-width:0; margin:0; padding:0; border:0; }
  article { padding:10px; background:var(--bg-soft); border:1px solid var(--line); border-radius:12px; margin-bottom:10px; }
  header { display:flex; align-items:center; justify-content:space-between; margin-bottom:8px; }
  select,input[type=time] { display:block; width:100%; max-width:100%; font-size:16px; }
  input[type=time] { appearance:none; -webkit-appearance:none; }
  .times { margin:10px 0; }
  label { min-width:0; }
  .days { grid-template-columns:repeat(7,minmax(0,1fr)); gap:3px; }
  .days button { padding:0; font-size:14px; }
</style>
