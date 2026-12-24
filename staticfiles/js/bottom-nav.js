(() => {
  'use strict';
  const nav = document.querySelector('.bottom-nav');
  if (!nav) return;
  const links = Array.from(nav.querySelectorAll('a[data-nav]'));
  const home = new URL(links.find(link => link.dataset.nav === 'home').href);
  const about = new URL(links.find(link => link.dataset.nav === 'about').href);

  function setActive(name) {
    links.forEach(link => {
      if (link.dataset.nav === name) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });
  }
  function fromLocation() {
    if (location.pathname === about.pathname) return 'about';
    if (location.pathname === home.pathname) {
      if (location.hash === '#services') return 'services';
      if (location.hash === '#due-reminders') return 'reminders';
      return 'home';
    }
    try {
      const target = new URL(new URL(location.href).searchParams.get('next') || '', location.origin);
      if (target.origin === location.origin && target.pathname === home.pathname && target.hash === '#due-reminders') return 'reminders';
    } catch (_) { /* Unknown destination: no menu item is current. */ }
    return null;
  }
  nav.addEventListener('click', event => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest('a[data-nav]');
    if (link && nav.contains(link)) setActive(link.dataset.nav);
  });
  window.addEventListener('hashchange', () => setActive(fromLocation()));
  window.addEventListener('popstate', () => setActive(fromLocation()));
  window.addEventListener('pageshow', () => setActive(fromLocation()));
  setActive(fromLocation());
})();
