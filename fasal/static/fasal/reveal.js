(() => {
  if (!('IntersectionObserver' in window) ||
      !window.matchMedia('(prefers-reduced-motion: no-preference)').matches) return;

  const sections = document.querySelectorAll(
    'main > section:not(.harvest-hero), main > nav.farm-services, main.driver-page > .workspace > .panel'
  );
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      entry.target.classList.remove('reveal-pending');
      observer.unobserve(entry.target);
    });
  }, { threshold: 0.05, rootMargin: '0px 0px -24px 0px' });

  sections.forEach((section) => {
    if (section.getBoundingClientRect().top < window.innerHeight * 0.9) return;
    section.classList.add('reveal-section', 'reveal-pending');
    observer.observe(section);
  });
})();
