(() => {
  const els = document.querySelectorAll('[data-confirm]');
  for (const el of els) {
    el.addEventListener('click', (e) => {
      const msg = el.getAttribute('data-confirm') || 'Are you sure?';
      if (!window.confirm(msg)) e.preventDefault();
    });
  }
})();
