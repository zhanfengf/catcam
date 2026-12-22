<script>
  // Fixed positions keep the effect stable across Svelte updates; CSS handles
  // the animation without timers or work in the camera rendering loop.
  const flakes = Array.from({ length: 24 }, (_, index) => ({
    x: (index * 37 + 11) % 100,
    drift: ((index * 53) % 61) - 30,
    duration: 12 + ((index * 7) % 13),
    delay: -((index * 11) % 24),
    size: 2 + ((index * 3) % 4),
    opacity: 0.45 + ((index * 9) % 6) / 20
  }));
</script>

<div class="snowfall" aria-hidden="true">
  {#each flakes as flake}
    <span
      class="snowflake"
      style={`--x:${flake.x}%;--drift:${flake.drift}px;--duration:${flake.duration}s;--delay:${flake.delay}s;--size:${flake.size}px;--opacity:${flake.opacity}`}
    ></span>
  {/each}
</div>

<style>
  .snowfall {
    position: fixed;
    inset: 0;
    z-index: 10;
    overflow: hidden;
    pointer-events: none;
  }

  .snowflake {
    position: absolute;
    top: -10vh;
    left: var(--x);
    width: var(--size);
    height: var(--size);
    border-radius: 50%;
    background: rgba(245, 253, 255, var(--opacity));
    box-shadow: 0 0 3px rgba(47, 109, 120, 0.35);
    animation: fall var(--duration) linear infinite;
    animation-delay: var(--delay);
    will-change: transform;
  }

  @keyframes fall {
    from { transform: translate3d(0, 0, 0); }
    to { transform: translate3d(var(--drift), 120vh, 0); }
  }

  @media (max-width: 600px) {
    .snowflake:nth-child(n + 13) { display: none; }
  }

  @media (prefers-reduced-motion: reduce) {
    .snowfall { display: none; }
  }
</style>
