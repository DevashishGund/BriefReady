document.querySelectorAll('form').forEach(form=>{form.addEventListener('submit',()=>{const btn=form.querySelector('button[type="submit"],button:not([type])');if(btn && !btn.dataset.noLoading){btn.dataset.original=btn.innerHTML;btn.disabled=true;btn.innerHTML='Please wait…';}});});
// Reveal homepage sections as they enter the viewport.
document.addEventListener('DOMContentLoaded', () => {
  const items = document.querySelectorAll('.reveal-on-scroll');
  if (!('IntersectionObserver' in window)) {
    items.forEach(item => item.classList.add('is-visible'));
    return;
  }
  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('is-visible');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12 });
  items.forEach(item => observer.observe(item));
});

// Auto-refresh project and dashboard pages when the other person changes something.
if (/^\/(dashboard|project\/\d+)$/.test(location.pathname)) {
  let typing = false, last = null;
  document.addEventListener('input', () => typing = true);
  const check = async () => {
    try {
      if (!document.hidden && !typing) {
        const res = await fetch(location.href, {cache: 'no-store'});
        const page = new DOMParser().parseFromString(await res.text(), 'text/html');
        page.querySelectorAll('.alert-dismissible').forEach(a => a.remove());
        const now = page.querySelector('main').innerHTML;
        if (res.ok && last !== null && now !== last && !typing) return location.reload();
        last = now;
      }
    } catch (e) { /* offline or server waking up: try again */ }
    setTimeout(check, 5000);
  };
  check();
}
