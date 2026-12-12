// StockRoom UI behaviour: count-up numbers, auto-hiding toasts, filters and shortcuts.
(function () {
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // 1. Count-up animation for numbers marked with data-count.
  const fmt = (v, decimals) => v.toLocaleString('en-PH', {
    minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  document.querySelectorAll('[data-count]').forEach((el) => {
    const target = parseFloat(el.dataset.count) || 0;
    const decimals = parseInt(el.dataset.decimals || '0', 10);
    const prefix = el.dataset.prefix || '';
    if (reduce || target === 0) { el.textContent = prefix + fmt(target, decimals); return; }
    const duration = 1100, start = performance.now() + 150;
    const tick = (now) => {
      const t = Math.min(Math.max((now - start) / duration, 0), 1);
      const eased = 1 - Math.pow(1 - t, 4);               // ease-out quart
      el.textContent = prefix + fmt(target * eased, decimals);
      if (t < 1) requestAnimationFrame(tick);
    };
    el.textContent = prefix + fmt(0, decimals);
    requestAnimationFrame(tick);
  });

  // 2. Success toasts hide themselves after 4 s; errors stay until closed.
  document.querySelectorAll('.toast-success').forEach((t) => setTimeout(() => {
    t.classList.add('hide'); setTimeout(() => t.remove(), 350);
  }, 4000));

  // 3. Product filters submit as soon as a dropdown changes.
  document.querySelectorAll('form[data-autosubmit] select').forEach((s) =>
    s.addEventListener('change', () => s.form.submit()));

  // 4. Press "/" anywhere to jump to the search box.
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) {
      e.preventDefault(); document.querySelector('.search input')?.focus();
    }
  });

  // 5. Ripple effect on buttons.
  document.querySelectorAll('.btn').forEach((b) => b.addEventListener('pointerdown', (e) => {
    if (reduce) return;
    const r = b.getBoundingClientRect(), s = document.createElement('span');
    s.className = 'ripple';
    s.style.left = (e.clientX - r.left) + 'px'; s.style.top = (e.clientY - r.top) + 'px';
    b.appendChild(s); setTimeout(() => s.remove(), 600);
  }));
})();

// 6. Quantity slider: keep the range slider and the number box in sync,
//    and paint the filled part of the track.
document.querySelectorAll('input.slider[data-sync]').forEach((range) => {
  const box = document.getElementById(range.dataset.sync);
  const paint = () => {
    const pct = (range.value - range.min) * 100 / (range.max - range.min);
    range.style.setProperty('--fill', pct + '%');
  };
  range.addEventListener('input', () => { box.value = range.value; paint(); });
  box.addEventListener('input', () => {
    const v = parseInt(box.value || '1', 10);
    if (v > +range.max) range.max = v;
    range.value = v; paint();
  });
  paint();
});
