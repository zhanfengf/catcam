<script>
  export let state;
  export let preview;
  export let lang;
  export let busy;
  export let change;
  export let selectedPet;
  $: zh = lang === 'zh';
  $: keys = selectedPet === null ? ['peanut','sidecam','roll_roll','all'] :
    selectedPet === 'peanut' ? ['peanut','sidecam','all'] : ['roll_roll','all'];
  $: names = zh ? {peanut:'樓上連小鏡頭',sidecam:'樓上小鏡頭',roll_roll:'樓下',all:'全部鏡頭'} :
    {peanut:'Upstairs + PiP',sidecam:'Upstairs PiP',roll_roll:'Downstairs',all:'All cameras'};
</script>
<section>
  <strong>🔒 {zh ? '私隱模式' : 'Privacy mode'}</strong>
  {#if preview}<p><strong>{zh ? '此處只控制 Preview，正式版已封鎖嘅鏡頭無法喺此解鎖。' : 'Preview only. Production restrictions take priority.'}</strong></p>{/if}
  <p>{zh ? '主鏡頭關閉期間，該層暫停直播、錄影及訪客餵食。自動及 Admin 餵食照常。' : 'Closing a main camera pauses live video, recording and visitor feeding on that floor. Auto and admin feeding continue.'}</p>
  <div>
    {#each keys as key}
      {@const closed = key === 'all' ? state?.peanut && state?.roll_roll : state?.[key]}
      {@const locked = key === 'all' ? state?.inherited && Object.values(state.inherited).some(Boolean) : state?.inherited?.[key]}
      <button type="button" data-privacy={key} disabled={!state || busy || (locked && closed) || (key === 'sidecam' && state.peanut)}
        aria-pressed={!!closed} on:click={() => change(key,!closed,names[key])}>
        {names[key]} · {locked && closed ? zh ? '正式版已鎖定' : 'Locked by production' : state ? closed ? zh ? '恢復直播' : 'Resume' : zh ? '開啟私隱' : 'Hide' : '—'}
      </button>
    {/each}
  </div>
</section>
<style>
  section { padding:14px; background:var(--bg-soft); border:1px solid var(--line); border-radius:14px; margin:12px 0; }
  p { margin:6px 0 12px; font-size:14px; }
  div { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,205px),1fr)); gap:8px; }
  button { font:inherit; font-weight:bold; min-height:46px; padding:8px; border-radius:10px; cursor:pointer; color:var(--text); background:var(--bg); border:1px solid var(--line); }
  button[aria-pressed=true] { background:#171314; color:white; }
  button:disabled { opacity:.65; cursor:default; }
</style>
