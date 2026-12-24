<script>
  export let active;
  export let label = '';
  export let lang;
  $: camera = lang === 'zh' ? (label || '小') + '鏡頭' : label || 'Side camera';
</script>

<span class="screen">
  {#if active}
    <span class="card" role="img" aria-label={camera + (lang === 'zh' ? ' 私隱模式' : ' · Privacy mode')}>
      <span class="caption" class:english={lang !== 'zh'}>{camera}</span>
      <span class="title" lang="zh-HK">私<br />隱模式</span>
    </span>
  {:else}
    <span>{lang === 'zh' ? '確認鏡頭狀態中…' : 'Checking camera…'}</span>
  {/if}
</span>

<style>
  @font-face {
    font-family: 'Privacy Mincho';
    src: url('/fonts/privacy-tc-900.woff2') format('woff2');
    font-weight: 900;
    font-display: swap;
  }
  .screen {
    position: absolute;
    inset: 0;
    display: grid;
    place-items: center;
    background: #000;
    color: white;
    container-type: size;
  }
  .card {
    position: absolute;
    inset: 0;
    text-align: left;
    color: #f2edf2;
    font-family: 'Privacy Mincho', 'Songti TC', 'Noto Serif TC', serif;
    font-weight: 900;
    text-shadow: 0 0 .55cqw #ffc47085;
  }
  .caption, .title {
    position: absolute;
    left: 4cqw;
    transform-origin: left center;
    line-height: 1;
    white-space: nowrap;
  }
  .caption { top: 4cqh; font-size: 16cqh; transform: scaleX(1.23); }
  .caption.english { font: bold 14cqh/1 Georgia, serif; transform: none; }
  .title { bottom: 6cqh; font-size: 36cqh; transform: scaleX(1.46); }
</style>
