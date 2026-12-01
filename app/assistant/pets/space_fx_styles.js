// CSS of the space effects (moved out of space_fx.js in task 66; only transform/opacity animations).
const STYLE_ID = 'vector-pets-space-fx-styles';

export function ensureSpaceFxStyles() {
  if (typeof document === 'undefined' || document.getElementById(STYLE_ID)) return;
  const style = document.createElement('style');
  style.id = STYLE_ID;
  style.textContent = `
    .vpet-fx-stage {
      position: relative;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      isolation: isolate;
      padding: 10px;
      pointer-events: none;
    }
    .vpet-layer-back {
      position: absolute;
      inset: 0;
      z-index: 1;
      pointer-events: none;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .vpet-layer-pet {
      position: relative;
      z-index: 2;
      display: inline-flex;
      animation: vpet-breathe 2.8s cubic-bezier(.4,0,.2,1) infinite;
      will-change: transform;
      filter: drop-shadow(0 4px 8px rgba(15, 23, 42, 0.22));
    }
    .vpet-layer-front {
      position: absolute;
      inset: 0;
      z-index: 3;
      pointer-events: none;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    @keyframes vpet-breathe {
      0%, 100% { transform: translate3d(0, 0px, 0) scale(1); }
      50% { transform: translate3d(0, -3.5px, 0) scale(1.03, 0.98); }
    }
    .vpet-state-happy .vpet-layer-pet,
    .vpet-state-cheer .vpet-layer-pet {
      animation: vpet-joy-jump 0.65s var(--ease-out, cubic-bezier(.2,.8,.2,1)) infinite;
    }
    @keyframes vpet-joy-jump {
      0%, 100% { transform: translate3d(0, 0, 0) scale(1.04, 0.96); }
      45% { transform: translate3d(0, -8px, 0) scale(0.96, 1.06); }
    }
    .vpet-state-think .vpet-layer-pet {
      animation: vpet-think-tilt 1.8s ease-in-out infinite;
    }
    @keyframes vpet-think-tilt {
      0%, 100% { transform: rotate(-4deg) translate3d(0, -1px, 0); }
      50% { transform: rotate(4deg) translate3d(0, -3px, 0); }
    }
    .vpet-state-sleep .vpet-layer-pet {
      animation: vpet-sleep-pulse 3.4s ease-in-out infinite;
    }
    @keyframes vpet-sleep-pulse {
      0%, 100% { transform: translate3d(0, 2px, 0) scale(1, 0.96); opacity: 0.9; }
      50% { transform: translate3d(0, 0px, 0) scale(1.02, 0.99); opacity: 1; }
    }
    /* Sonechko & Black Hole Rotating Vector Halo */
    .vpet-halo-cw {
      position: absolute;
      width: 112%;
      height: 112%;
      animation: vpet-spin-cw 9s linear infinite;
      will-change: transform, opacity;
    }
    .vpet-halo-ccw {
      position: absolute;
      width: 122%;
      height: 122%;
      animation: vpet-spin-ccw 13s linear infinite;
      will-change: transform, opacity;
    }
    @keyframes vpet-spin-cw {
      from { transform: rotate(0deg); }
      to { transform: rotate(360deg); }
    }
    @keyframes vpet-spin-ccw {
      from { transform: rotate(360deg); }
      to { transform: rotate(0deg); }
    }
    /* Stardust & Floating Glyphs */
    .vpet-stardust-dot {
      position: absolute;
      width: 4px;
      height: 4px;
      background: var(--warning, #fbbf24);
      box-shadow: 0 0 0 1px var(--pet-outline, #0f172a);
      animation: vpet-twinkle 1.6s steps(3, end) infinite;
      will-change: transform, opacity;
    }
    .vpet-stardust-dot:nth-child(even) {
      background: var(--accent-2, #2dd4bf);
      animation-duration: 2.2s;
    }
    @keyframes vpet-twinkle {
      0%, 100% { opacity: 0.18; transform: scale(0.7); }
      50% { opacity: 0.95; transform: scale(1.2); }
    }
    /* Rising Steam & Floating Math Glyphs */
    .vpet-float-wisp {
      position: absolute;
      font-family: monospace;
      font-weight: 800;
      font-size: 10px;
      color: var(--accent-2, #2dd4bf);
      text-shadow: 1px 1px 0 var(--pet-outline, #0f172a);
      animation: vpet-rise-fade 2.2s var(--ease-out, ease-out) infinite;
      will-change: transform, opacity;
    }
    @keyframes vpet-rise-fade {
      0% { opacity: 0; transform: translate3d(0, 6px, 0) scale(0.7); }
      35% { opacity: 0.92; }
      100% { opacity: 0; transform: translate3d(0, -22px, 0) scale(1.15); }
    }
    /* Comet Streaming Ions */
    .vpet-comet-ion {
      position: absolute;
      width: 5px;
      height: 5px;
      background: var(--accent-2, #38bdf8);
      box-shadow: 0 0 0 1px var(--pet-outline, #0f172a);
      animation: vpet-ion-stream 1.1s linear infinite;
      will-change: transform, opacity;
    }
    @keyframes vpet-ion-stream {
      0% { opacity: 0.95; transform: translate3d(6px, -6px, 0) scale(1); }
      100% { opacity: 0; transform: translate3d(-24px, 20px, 0) scale(0.4); }
    }
    /* Orbiting Satellite / Electron */
    .vpet-satellite {
      position: absolute;
      left: 50%;
      top: 50%;
      width: 6px;
      height: 6px;
      margin: -3px 0 0 -3px;
      background: var(--accent-2, #2dd4bf);
      box-shadow: 0 0 0 1.5px var(--pet-outline, #0f172a);
      will-change: transform, opacity;
    }
    .vpet-satellite.vpet-sat-secondary {
      background: var(--warning, #fbbf24);
      width: 5px;
      height: 5px;
    }
    .vpet-salute-star,
    .vpet-reward-particle {
      position: absolute;
      left: 50%;
      top: 50%;
      pointer-events: none;
      font-family: monospace;
      font-weight: 800;
      font-size: 11px;
      line-height: 1;
      color: var(--success, #10b981);
      text-shadow: 1px 1px 0 var(--pet-outline, #0f172a);
      transition: transform 680ms var(--ease-out, cubic-bezier(.2,.8,.2,1)),
                  opacity 680ms steps(4, end);
      will-change: transform, opacity;
    }
    @media (prefers-reduced-motion: reduce) {
      .vpet-layer-pet,
      .vpet-halo-cw,
      .vpet-halo-ccw,
      .vpet-stardust-dot,
      .vpet-float-wisp,
      .vpet-comet-ion,
      .vpet-satellite,
      .vpet-salute-star,
      .vpet-reward-particle {
        animation: none !important;
        transition: none !important;
      }
    }
    body.reduce-motion .vpet-layer-pet,
    body.reduce-motion .vpet-halo-cw,
    body.reduce-motion .vpet-halo-ccw,
    body.reduce-motion .vpet-stardust-dot,
    body.reduce-motion .vpet-float-wisp,
    body.reduce-motion .vpet-comet-ion,
    body.reduce-motion .vpet-satellite,
    body.reduce-motion .vpet-salute-star,
    body.reduce-motion .vpet-reward-particle {
      animation: none !important;
      transition: none !important;
    }
  `;
  document.head.appendChild(style);
}
