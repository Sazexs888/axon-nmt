const atom = document.querySelector('[data-atom]');
if (atom) {
  const pause = (paused) => atom.classList.toggle('atom-paused', paused);
  const observer = 'IntersectionObserver' in window
    ? new IntersectionObserver(([entry]) => pause(!entry.isIntersecting), {threshold: 0.05})
    : null;
  observer?.observe(atom);
  document.addEventListener('visibilitychange', () => pause(document.hidden));
  atom.addEventListener('pointerdown', () => {
    if (document.documentElement.dataset.reduceMotion === 'true' || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    atom.classList.remove('atom-excited');
    void atom.offsetWidth;
    atom.classList.add('atom-excited');
  }, {passive:true});
}
