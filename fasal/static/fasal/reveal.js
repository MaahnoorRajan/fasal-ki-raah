/* Reveal page content as it enters the viewport; never block reading or focus. */
(() => {
  if (!('IntersectionObserver' in window) ||
      !window.matchMedia('(prefers-reduced-motion: no-preference)').matches) return;

  const groups = [
    ['.farm-services a', 'rise'],
    ['.farm-explainer > div', 'left'],
    ['.farm-explainer > img', 'right'],
    ['.farm-reasons > div', 'rise'],
    ['.farm-routes > h2, .farm-routes > p', 'rise'],
    ['.farm-route-grid > .pocket-card', 'rise'],
    ['.planner-heading, .planner-section > .demo-note, .planner-section > .example-links', 'rise'],
    ['.planner-section > .workspace > .panel', 'rise'],
    ['.plan-grid > .trip', 'rise'],
    ['.planner-faq > h2, .planner-faq > details', 'rise'],
    ['main.driver-page > .panel, main.driver-page > .practice, main.driver-page > .workspace > .panel', 'rise'],
    ['.auth-page > .panel, .auth-page > .driver-auth', 'rise'],
    ['main > section:not(.harvest-hero):not(.farm-explainer):not(.farm-routes):not(.planner-section):not(.planner-faq), main > .panel', 'rise'],
    ['.site-footer .footer-inner', 'rise']
  ];

  const seen = new Set();
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (entry.isIntersecting) reveal(entry.target);
      else reset(entry.target);
    }
  }, { threshold: 0, rootMargin: '32px 0px 32px 0px' });

  function reveal(element) {
    if (element.classList.contains('motion-resting') ||
        element.classList.contains('motion-visible')) return;
    element.classList.remove('motion-pending');
    element.classList.add('motion-visible');
  }

  function reset(element) {
    if (element.classList.contains('motion-pending') ||
        element.contains(document.activeElement)) return;
    element.classList.remove('motion-visible', 'motion-resting');
    element.classList.add('motion-pending');
  }

  for (const [selector, direction] of groups) {
    document.querySelectorAll(selector).forEach((element, index) => {
      if (seen.has(element)) return;
      seen.add(element);
      const bounds = element.getBoundingClientRect();
      // First-screen content starts visible, then participates on later scrolls.
      const initialState = bounds.top < window.innerHeight * 0.86 && bounds.bottom > 0
        ? 'motion-resting' : 'motion-pending';
      element.classList.add('scroll-reveal', initialState, `motion-${direction}`);
      element.style.setProperty('--motion-delay', `${Math.min(index % 4, 3) * 70}ms`);
      observer.observe(element);
    });
  }

  // Keyboard navigation and anchor links must never land on hidden content.
  document.addEventListener('focusin', (event) => {
    let element = event.target.closest('.motion-pending');
    while (element) {
      reveal(element);
      element = element.parentElement.closest('.motion-pending');
    }
  });
  function revealHashTarget() {
    if (!location.hash) return;
    let target;
    try { target = document.querySelector(location.hash); } catch { return; }
    while (target) {
      if (target.classList?.contains('motion-pending')) reveal(target);
      target = target.parentElement;
    }
  }
  window.addEventListener('hashchange', revealHashTarget);
  revealHashTarget();
})();

