// CSS of the high-detail SVG pets (moved out of pixel.js in task 66).
const HD_STYLE_ID = 'vector-pets-hd-svg-styles';

export function ensureHdPetStyles() {
  if (typeof document === 'undefined' || document.getElementById(HD_STYLE_ID)) return;
  const style = document.createElement('style');
  style.id = HD_STYLE_ID;
  style.textContent = `
    .vpet-hd-svg {
      display: block;
      overflow: visible;
      will-change: transform;
    }
    /* Levitation & State Physics */
    .vpet-float-body {
      transform-origin: 50px 50px;
      animation: vpet-hd-float 3.2s cubic-bezier(.4,0,.2,1) infinite;
      will-change: transform;
    }
    @keyframes vpet-hd-float {
      0%, 100% { transform: translate3d(0, 0px, 0) scale(1); }
      50% { transform: translate3d(0, -4.5px, 0) scale(1.018, 0.988); }
    }
    .vpet-state-happy .vpet-float-body,
    .vpet-state-cheer .vpet-float-body {
      animation: vpet-hd-surge 0.78s cubic-bezier(.2,.8,.2,1) infinite;
    }
    @keyframes vpet-hd-surge {
      0%, 100% { transform: translate3d(0, 0px, 0) scale(1.03, 0.97); }
      45% { transform: translate3d(0, -8px, 0) scale(0.97, 1.05); }
    }
    .vpet-state-think .vpet-float-body {
      animation: vpet-hd-scanpose 2.4s ease-in-out infinite;
    }
    @keyframes vpet-hd-scanpose {
      0%, 100% { transform: rotate(-3.5deg) translate3d(0, -1px, 0); }
      50% { transform: rotate(3.5deg) translate3d(0, -4px, 0); }
    }
    .vpet-state-sleep .vpet-float-body {
      animation: vpet-hd-standby 4s ease-in-out infinite;
    }
    @keyframes vpet-hd-standby {
      0%, 100% { transform: translate3d(0, 2.5px, 0) scale(0.98); opacity: 0.86; }
      50% { transform: translate3d(0, -0.5px, 0) scale(1.01); opacity: 0.98; }
    }
    /* Continuous 60fps Rotational & Orbital Layers */
    .vpet-spin-slow-cw {
      transform-origin: 50px 50px;
      animation: vpet-hd-spin-cw 12s linear infinite;
      will-change: transform;
    }
    .vpet-spin-slow-ccw {
      transform-origin: 50px 50px;
      animation: vpet-hd-spin-ccw 16s linear infinite;
      will-change: transform;
    }
    .vpet-spin-med-cw {
      transform-origin: 50px 50px;
      animation: vpet-hd-spin-cw 6.5s linear infinite;
      will-change: transform;
    }
    .vpet-spin-med-ccw {
      transform-origin: 50px 50px;
      animation: vpet-hd-spin-ccw 8s linear infinite;
      will-change: transform;
    }
    .vpet-spin-fast-cw {
      transform-origin: 50px 50px;
      animation: vpet-hd-spin-cw 3.2s linear infinite;
      will-change: transform;
    }
    @keyframes vpet-hd-spin-cw {
      from { transform: rotate(0deg); }
      to { transform: rotate(360deg); }
    }
    @keyframes vpet-hd-spin-ccw {
      from { transform: rotate(360deg); }
      to { transform: rotate(0deg); }
    }
    /* Quantum & Relativistic Pulses */
    .vpet-pulse-aura {
      transform-origin: 50px 50px;
      animation: vpet-hd-pulse 2.6s ease-in-out infinite;
      will-change: transform, opacity;
    }
    .vpet-pulse-aura-fast {
      transform-origin: 50px 50px;
      animation: vpet-hd-pulse 1.4s ease-in-out infinite;
      will-change: transform, opacity;
    }
    @keyframes vpet-hd-pulse {
      0%, 100% { transform: scale(0.93); opacity: 0.22; }
      50% { transform: scale(1.09); opacity: 0.54; }
    }
    /* Nucleon Quantum Jitter inside Atomik */
    .vpet-nucleon-1 {
      transform-origin: 50px 50px;
      animation: vpet-hd-nj1 1.9s ease-in-out infinite;
      will-change: transform;
    }
    .vpet-nucleon-2 {
      transform-origin: 50px 50px;
      animation: vpet-hd-nj2 2.3s ease-in-out infinite;
      will-change: transform;
    }
    @keyframes vpet-hd-nj1 {
      0%, 100% { transform: translate3d(-1px, -1px, 0) scale(1); }
      50% { transform: translate3d(1.5px, 1px, 0) scale(1.06); }
    }
    @keyframes vpet-hd-nj2 {
      0%, 100% { transform: translate3d(1px, -1px, 0) scale(1.04); }
      50% { transform: translate3d(-1.5px, 1.2px, 0) scale(0.96); }
    }
    /* Cyber-Optic Shutter & Scan */
    .vpet-optic-scan {
      transform-origin: 50px 50px;
      animation: vpet-hd-optic 4.8s ease-in-out infinite;
      will-change: transform, opacity;
    }
    @keyframes vpet-hd-optic {
      0%, 40%, 100% { transform: translate3d(0, 0, 0) scaleY(1); }
      18%, 26% { transform: translate3d(1.8px, -0.5px, 0) scaleY(1); }
      62%, 70% { transform: translate3d(-1.8px, -0.5px, 0) scaleY(1); }
      93%, 95% { transform: translate3d(0, 0, 0) scaleY(0.08); }
    }
    /* Molecular Harmonic Vibration & Electron Transfer */
    .vpet-mol-arm-l {
      transform-origin: 50px 64px;
      animation: vpet-hd-mol-l 2.1s ease-in-out infinite;
      will-change: transform;
    }
    .vpet-mol-arm-r {
      transform-origin: 50px 64px;
      animation: vpet-hd-mol-r 2.1s ease-in-out infinite;
      will-change: transform;
    }
    @keyframes vpet-hd-mol-l {
      0%, 100% { transform: rotate(-5.5deg) scale(1); }
      50% { transform: rotate(6.5deg) translate3d(-1.5px, -2.5px, 0) scale(1.04); }
    }
    @keyframes vpet-hd-mol-r {
      0%, 100% { transform: rotate(5.5deg) scale(1); }
      50% { transform: rotate(-6.5deg) translate3d(1.5px, -2.5px, 0) scale(1.04); }
    }
    .vpet-bond-electron-l {
      animation: vpet-hd-el-l 1.2s ease-in-out infinite;
      will-change: transform, opacity;
    }
    .vpet-bond-electron-r {
      animation: vpet-hd-el-r 1.2s ease-in-out 0.6s infinite;
      will-change: transform, opacity;
    }
    @keyframes vpet-hd-el-l {
      0%, 100% { transform: translate3d(0, 0, 0) scale(0.8); opacity: 0.4; }
      50% { transform: translate3d(-22px, -28px, 0) scale(1.25); opacity: 1; }
    }
    @keyframes vpet-hd-el-r {
      0%, 100% { transform: translate3d(0, 0, 0) scale(0.8); opacity: 0.4; }
      50% { transform: translate3d(22px, -28px, 0) scale(1.25); opacity: 1; }
    }
    /* Tea Fluid & Volumetric Vapor */
    .vpet-steam-wisp {
      animation: vpet-hd-steam 2.3s ease-in-out infinite;
      will-change: transform, opacity;
    }
    .vpet-steam-wisp-2 {
      animation: vpet-hd-steam 2.3s ease-in-out 0.75s infinite;
      will-change: transform, opacity;
    }
    .vpet-steam-wisp-3 {
      animation: vpet-hd-steam 2.3s ease-in-out 1.5s infinite;
      will-change: transform, opacity;
    }
    @keyframes vpet-hd-steam {
      0% { transform: translate3d(0, 5px, 0) scale(0.82); opacity: 0; }
      40% { opacity: 0.75; }
      100% { transform: translate3d(0, -16px, 0) scale(1.18); opacity: 0; }
    }
    .vpet-liquid-slosh {
      transform-origin: 50px 52px;
      animation: vpet-hd-slosh 2.8s ease-in-out infinite;
      will-change: transform;
    }
    @keyframes vpet-hd-slosh {
      0%, 100% { transform: rotate(-2.5deg) scaleY(1); }
      50% { transform: rotate(2.5deg) scaleY(1.04); }
    }
    .vpet-bubble-up-1 {
      animation: vpet-hd-bub 1.8s ease-in infinite;
      will-change: transform, opacity;
    }
    .vpet-bubble-up-2 {
      animation: vpet-hd-bub 2.1s ease-in 0.6s infinite;
      will-change: transform, opacity;
    }
    .vpet-bubble-up-3 {
      animation: vpet-hd-bub 1.6s ease-in 1.1s infinite;
      will-change: transform, opacity;
    }
    @keyframes vpet-hd-bub {
      0% { transform: translate3d(0, 0, 0) scale(0.6); opacity: 0; }
      30% { opacity: 0.85; }
      100% { transform: translate3d(0, -20px, 0) scale(1.15); opacity: 0; }
    }
    /* Planet Cloud Parallax & Aurora */
    .vpet-cloud-band-1 {
      animation: vpet-hd-clouds-1 4.5s ease-in-out infinite;
      will-change: transform;
    }
    .vpet-cloud-band-2 {
      animation: vpet-hd-clouds-2 6s ease-in-out infinite;
      will-change: transform;
    }
    @keyframes vpet-hd-clouds-1 {
      0%, 100% { transform: translate3d(-5px, 0, 0); }
      50% { transform: translate3d(5px, 0, 0); }
    }
    @keyframes vpet-hd-clouds-2 {
      0%, 100% { transform: translate3d(5px, 0, 0); }
      50% { transform: translate3d(-5px, 0, 0); }
    }
    /* Comet Plasma Tail Waves */
    .vpet-comet-plume {
      transform-origin: 62px 38px;
      animation: vpet-hd-plume 1.1s ease-in-out infinite;
      will-change: transform, opacity;
    }
    .vpet-comet-plume-2 {
      transform-origin: 62px 38px;
      animation: vpet-hd-plume 1.4s ease-in-out 0.4s infinite;
      will-change: transform, opacity;
    }
    @keyframes vpet-hd-plume {
      0%, 100% { transform: scale(0.97, 0.94) rotate(-1.5deg); opacity: 0.82; }
      50% { transform: scale(1.06, 1.05) rotate(1.5deg) translate3d(-2px, 2px, 0); opacity: 1; }
    }
    /* Sigma Thruster & Hologram Ring */
    .vpet-thruster-pulse {
      transform-origin: 50px 84px;
      animation: vpet-hd-thrust 0.9s ease-in-out infinite;
      will-change: transform, opacity;
    }
    @keyframes vpet-hd-thrust {
      0%, 100% { transform: scaleX(0.88) scaleY(0.9); opacity: 0.55; }
      50% { transform: scaleX(1.12) scaleY(1.15); opacity: 0.95; }
    }
    @media (prefers-reduced-motion: reduce) {
      .vpet-hd-svg * {
        animation: none !important;
        transition: none !important;
      }
    }
    body.reduce-motion .vpet-hd-svg * {
      animation: none !important;
      transition: none !important;
    }
  `;
  document.head.appendChild(style);
}
