// MTechify/frontend/js/main.js
/* ============================================
   MTechify Labs — Main Frontend Controller v3.0
   XSS-Safe · Dynamic Services & Pricing · Context-Aware MT Assistant
   ============================================ */

(() => {
  'use strict';

  // ---------- SMART API BASE ----------
  const isLocalHost = ['localhost', '127.0.0.1'].includes(window.location.hostname);
  const API_BASE = isLocalHost
    ? (window.location.port === '8001' ? window.location.origin : 'http://127.0.0.1:8001')
    : 'https://mtechify-labs.onrender.com';

  const WA_NUMBER = '923103888922';

  // ---------- DOM & SAFETY HELPERS ----------
  const $ = (sel, ctx = document) => ctx.querySelector(sel);
  const $$ = (sel, ctx = document) => [...ctx.querySelectorAll(sel)];

  function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function safeUrl(url) {
    if (!url) return '#';
    try {
      const parsed = new URL(url, window.location.origin);
      return ['http:', 'https:'].includes(parsed.protocol) ? parsed.href : '#';
    } catch {
      return '#';
    }
  }

  function waUrl(text) {
    return `https://wa.me/${WA_NUMBER}?text=${encodeURIComponent(text)}`;
  }

  function resolveIconClass(icon) {
    const val = (icon || '').trim();
    if (val.startsWith('fa-')) return val;
    const emojiFallback = {
      '🎨': 'fa-solid fa-pen-nib',
      '💻': 'fa-solid fa-code',
      '📊': 'fa-solid fa-server',
      '📱': 'fa-solid fa-bullhorn',
      '🤖': 'fa-solid fa-robot',
      '⚙️': 'fa-solid fa-gear',
      '🎬': 'fa-solid fa-clapperboard',
    };
    return emojiFallback[val] || 'fa-solid fa-sparkles';
  }

  // ---------- VISITOR ID & TRACKING ----------
  if (!localStorage.getItem('visitor_id')) {
    localStorage.setItem('visitor_id', `v_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`);
  }

  function trackVisitor() {
    if (sessionStorage.getItem('mt_tracked')) return;
    sessionStorage.setItem('mt_tracked', '1');
    const ua = navigator.userAgent || '';
    const device = /tablet|ipad/i.test(ua) ? 'tablet' : /mobile|android|iphone/i.test(ua) ? 'mobile' : 'desktop';
    const browser = /edg/i.test(ua) ? 'Edge' : /chrome/i.test(ua) ? 'Chrome' : /firefox/i.test(ua) ? 'Firefox' : /safari/i.test(ua) ? 'Safari' : 'Other';
    const os = /windows/i.test(ua) ? 'Windows' : /mac/i.test(ua) ? 'macOS' : /android/i.test(ua) ? 'Android' : /iphone|ipad|ios/i.test(ua) ? 'iOS' : 'Other';

    fetch(`${API_BASE}/api/track`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ page: location.pathname || '/', referrer: document.referrer || '', device, browser, os }),
    }).catch(() => {});
  }

  // ---------- TOAST NOTIFICATIONS ----------
  function showToast(message, type = 'success') {
    const existing = $('#toastNotif');
    if (existing) existing.remove();
    const bgMap = { success: '#16a34a', error: '#dc2626', info: '#d97706' };

    const toast = document.createElement('div');
    toast.id = 'toastNotif';
    toast.setAttribute('role', 'status');
    toast.style.cssText = `
      position:fixed;bottom:96px;left:50%;transform:translateX(-50%) translateY(16px);
      background:${bgMap[type] || bgMap.success};color:#fff;padding:13px 24px;
      border-radius:10px;font-size:0.88rem;font-weight:600;z-index:9999;
      box-shadow:0 10px 30px rgba(0,0,0,0.45);max-width:92vw;text-align:center;
      opacity:0;transition:all 0.25s ease;
    `;
    toast.textContent = message;
    document.body.appendChild(toast);

    requestAnimationFrame(() => {
      toast.style.opacity = '1';
      toast.style.transform = 'translateX(-50%) translateY(0)';
    });

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateX(-50%) translateY(16px)';
      setTimeout(() => toast.remove(), 260);
    }, 3800);
  }

  function setButtonLoading(btn, loading, label = 'Sending...') {
    if (!btn) return;
    if (loading) {
      btn._orig = btn.innerHTML;
      btn.disabled = true;
      btn.style.opacity = '0.65';
      btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${escapeHtml(label)}`;
    } else {
      btn.disabled = false;
      btn.style.opacity = '1';
      if (btn._orig) btn.innerHTML = btn._orig;
    }
  }

  // ---------- HEADER, SCROLL PROGRESS & MOBILE NAV ----------
  const header = $('#header');
  const scrollProgress = $('#scrollProgress');
  const navLinks = $$('.nav-link');
  const sections = $$('section[id]');
  const mobileMenuBtn = $('#mobileMenuBtn');
  const navMenu = $('#navMenu');

  function onScroll() {
    const y = window.scrollY;
    header?.classList.toggle('scrolled', y > 36);

    if (scrollProgress) {
      const docHeight = document.documentElement.scrollHeight - window.innerHeight;
      const pct = docHeight > 0 ? Math.min(100, (y / docHeight) * 100) : 0;
      scrollProgress.style.width = `${pct}%`;
    }

    let current = 'home';
    sections.forEach((sec) => {
      if (y >= sec.offsetTop - 160) current = sec.id;
    });
    navLinks.forEach((link) => {
      link.classList.toggle('active', link.getAttribute('href') === `#${current}`);
    });
  }

  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  if (mobileMenuBtn && navMenu) {
    mobileMenuBtn.addEventListener('click', () => {
      const open = navMenu.classList.toggle('active');
      mobileMenuBtn.classList.toggle('active', open);
      mobileMenuBtn.setAttribute('aria-expanded', String(open));
      document.body.style.overflow = open ? 'hidden' : '';
    });
    navLinks.forEach((link) => {
      link.addEventListener('click', () => {
        navMenu.classList.remove('active');
        mobileMenuBtn.classList.remove('active');
        mobileMenuBtn.setAttribute('aria-expanded', 'false');
        document.body.style.overflow = '';
      });
    });
  }

  // ---------- SCROLL ANIMATIONS & STAT COUNTERS ----------
  const revealObserver = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          revealObserver.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.08, rootMargin: '0px 0px -30px 0px' }
  );

  function observeReveal(nodes) {
    nodes.forEach((el) => {
      if (el.dataset.revealBound === '1') return;
      el.dataset.revealBound = '1';
      el.classList.add('fade-up');
      const rect = el.getBoundingClientRect();
      if (rect.top < window.innerHeight + 60) {
        el.classList.add('visible');
      } else {
        revealObserver.observe(el);
      }
    });
  }

  const statObserver = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const el = entry.target;
        const target = parseFloat(el.dataset.target);
        if (Number.isNaN(target)) return;
        const isDecimal = target % 1 !== 0;
        const duration = 1400;
        const start = performance.now();

        function tick(now) {
          const t = Math.min(1, (now - start) / duration);
          const eased = 1 - Math.pow(1 - t, 3);
          const val = eased * target;
          el.textContent = isDecimal ? val.toFixed(1) : String(Math.floor(val));
          if (t < 1) requestAnimationFrame(tick);
          else el.textContent = isDecimal ? target.toFixed(1) : String(target);
        }
        requestAnimationFrame(tick);
        statObserver.unobserve(el);
      });
    },
    { threshold: 0.4 }
  );

  $$('.stat-number').forEach((el) => statObserver.observe(el));

  // ---------- DYNAMIC SERVICES & PRICING CATALOG ----------
  const FALLBACK_SERVICES = [
    { service_key: 'graphic_design', service_name: 'Graphic Design & Branding', description: 'Logos, brand identity kits, business cards, banners, posters, and high-converting social creatives delivered same-day.', icon: 'fa-solid fa-pen-nib', is_active: 'active' },
    { service_key: 'video_editing', service_name: 'Video Editing & Reels', description: 'High-retention Reels, TikToks, YouTube Shorts, and Meta Ad videos with Urdu/English captions, SFX, and crisp pacing.', icon: 'fa-solid fa-clapperboard', is_active: 'active' },
    { service_key: 'social_media', service_name: 'Social Media Marketing', description: 'Complete Facebook, Instagram & TikTok management — monthly content calendars, Reels, Meta Ads lead campaigns & growth reports.', icon: 'fa-solid fa-bullhorn', is_active: 'active' },
    { service_key: 'web_development', service_name: 'Web Development', description: 'Fast, mobile-first business websites, landing pages, and e-commerce stores engineered to turn visitors into WhatsApp leads.', icon: 'fa-solid fa-code', is_active: 'coming_soon' },
    { service_key: 'erp_software', service_name: 'ERP, CRM & POS Software', description: 'Complete ERP, CRM & POS business management software — inventory control, fast billing, customer CRM, accounts & multi-branch reporting for SMEs.', icon: 'fa-solid fa-server', is_active: 'coming_soon' },
    { service_key: 'ai_automation', service_name: 'AI Automation & Agents', description: 'Custom AI chatbots, WhatsApp lead qualification bots, and smart business workflow automation that save hours every week.', icon: 'fa-solid fa-robot', is_active: 'coming_soon' },
  ];

  const FALLBACK_PACKAGES = [
    { service_key: 'graphic_design', package_name: 'Logo Only', price: 500, currency: 'PKR', description: 'Fast entry logo for new shops & startups', features: '["1 Custom Logo Concept","High-Res PNG + Vector File","2 Free Revisions","Same-Day Delivery (6–8 hrs)","Full Commercial Rights"]', is_popular: 0 },
    { service_key: 'graphic_design', package_name: 'Starter Branding', price: 1200, currency: 'PKR', description: 'Most popular — complete launch essentials', features: '["Logo + Business Card + Letterhead","PNG + PDF + Print-Ready Vector","Unlimited Revisions","Same-Day Delivery","Source Files Included"]', is_popular: 1 },
    { service_key: 'graphic_design', package_name: 'Complete Branding', price: 2000, currency: 'PKR', description: 'Full brand identity for growing businesses', features: '["Logo + Business Card + Letterhead","FB/IG Cover + Promo Banner","All Formats (PNG, PDF, SVG)","Brand Color & Font Guide","1 Month Free Support"]', is_popular: 0 },
    { service_key: 'graphic_design', package_name: 'Premium Identity Pack', price: 3500, currency: 'PKR', description: 'Complete agency-grade visual identity', features: '["Everything in Complete Branding","Social Media Kit (5 Templates)","Company Profile / Brochure Design","Priority 24–48 hr Turnaround","Dedicated Founder Support"]', is_popular: 0 },
    { service_key: 'video_editing', package_name: 'Single Promo Reel', price: 1200, currency: 'PKR', description: 'Trial edit for Reels, Shorts & TikToks', features: '["1 Vertical Video (up to 60s)","Dynamic Urdu/English Captions","Trending Audio & SFX Sync","2 Free Revisions","24-Hour Turnaround"]', is_popular: 0 },
    { service_key: 'video_editing', package_name: 'Starter Reels Pack (5 Videos)', price: 5000, currency: 'PKR', description: 'Save PKR 1,000 — ideal for weekly promos', features: '["5 Reels / TikTok / Ad Videos","Hook Optimization & Subtitles","Color Grading & Brand Overlay","2 Revisions per Video","3–5 Day Delivery"]', is_popular: 1 },
    { service_key: 'video_editing', package_name: 'Monthly Creator / Biz (12 Reels)', price: 11000, currency: 'PKR', description: '3 professionally edited Reels every week', features: '["12 Short-Form Videos / Month","Consistent Brand Style & Captions","1 High-Converting Meta Ad Cut","Dedicated WhatsApp Delivery","Priority Revisions"]', is_popular: 0 },
    { service_key: 'video_editing', package_name: 'Pro Growth Pack (20 Reels + 2 Ads)', price: 18000, currency: 'PKR', description: 'Full-throttle video engine for scaling brands', features: '["20 Short-Form Reels / Month","2 Direct-Response Meta Ad Videos","Custom Motion Graphics & Hooks","Thumbnail Frames Included","Dedicated Editor Queue"]', is_popular: 0 },
    { service_key: 'social_media', package_name: 'Starter Presence', price: 12000, currency: 'PKR/mo', description: 'Consistent brand presence (FB + IG)', features: '["8 Custom Static Posts / Month","4 Edited Reels / Month","Captions, Hashtags & Scheduling","Bio & Page Optimization","Ad Spend Separate (Client Account)"]', is_popular: 0 },
    { service_key: 'social_media', package_name: 'Business Growth', price: 22000, currency: 'PKR/mo', description: 'Best value — content + Meta Ads lead gen', features: '["12 Static Posts + 8 Reels / Month","Meta Ads Setup & Optimization","WhatsApp Lead Funnel Setup","Monthly Performance Report","FB + IG + TikTok (Ad Spend Separate)"]', is_popular: 1 },
    { service_key: 'social_media', package_name: 'Scale / E-Commerce Pro', price: 35000, currency: 'PKR/mo', description: 'Aggressive growth for e-com & multi-branch brands', features: '["15 Posts + 12 Reels / Month","Full Meta Ads Funnel + Retargeting","Competitor & Creative Testing","Bi-Weekly Strategy Calls","Priority Creative Turnaround"]', is_popular: 0 },
  ];

  const CALLOUT_BY_SERVICE = {
    graphic_design: {
      title: 'Agency-Grade Branding — Same-Day Delivery',
      desc: 'Traditional agencies charge PKR 15,000–80,000+ with week-long delays. Starter Branding (PKR 1,200) covers your Logo, Business Card & Letterhead same day.',
    },
    video_editing: {
      title: 'Scroll-Stopping Short-Form Reels & Direct-Response Ad Cuts',
      desc: 'Send raw mobile clips on WhatsApp — get hook-optimized Reels with crisp Urdu/English captions, SFX, and pacing within 24 hours.',
    },
    social_media: {
      title: 'Complete Content + Meta Ads Lead Management (Ad Spend Separate)',
      desc: 'Stop posting without inquiries. Every monthly plan pairs custom graphics, edited Reels, and conversion-focused Meta Ads management.',
    },
    web_development: {
      title: 'Fast, Mobile-First Websites — 40–60% Below Market Rates',
      desc: 'Built to convert Pakistani Facebook & Google visitors into instant WhatsApp inquiries in 2–7 days.',
    },
    erp_software: {
      title: 'ERP, CRM & POS Business Software — Built for Pakistani SMEs',
      desc: 'Automate your inventory, POS billing, customer CRM, and profit/expense reporting in one clean system. Free consultation & live demo available.',
    },
  };

  let allServices = [...FALLBACK_SERVICES];
  let allPackages = [...FALLBACK_PACKAGES];
  let activePricingService = 'graphic_design';

  function renderServices() {
    const grid = $('#servicesGrid');
    const heroPills = $('#heroServicePills');
    if (grid) {
      grid.innerHTML = allServices
        .map((svc, idx) => {
          const isLive = svc.is_active === 'active';
          const iconCls = resolveIconClass(svc.icon);
          const hasPackages = allPackages.some((p) => p.service_key === svc.service_key);
          const ctaHref = isLive && hasPackages ? '#pricing' : (svc.service_key === 'erp_software' || svc.service_key === 'web_development' ? '#upcoming' : waUrl(`Assalam o Alaikum MTechify Labs! I want details about ${svc.service_name}.`));
          const isExternal = ctaHref.startsWith('http');
          const ctaLabel = isLive
            ? (hasPackages ? 'View Live Packages' : 'Order on WhatsApp')
            : 'Explore Launch Preview';

          return `
            <article class="service-card ${isLive ? 'is-active' : 'is-soon'} ${idx === 0 ? 'is-featured' : ''}">
              <div class="service-card-top">
                <div class="service-icon"><i class="${escapeHtml(iconCls)}"></i></div>
                <span class="status-badge ${isLive ? 'live' : 'soon'}">
                  <i class="fa-solid fa-circle"></i> ${isLive ? 'Active Now' : 'Launching Soon'}
                </span>
              </div>
              <h3>${escapeHtml(svc.service_name)}</h3>
              <p>${escapeHtml(svc.description || '')}</p>
              <a href="${escapeHtml(ctaHref)}"
                 ${isLive && hasPackages ? `data-jump-service="${escapeHtml(svc.service_key)}"` : ''}
                 ${isExternal ? 'target="_blank" rel="noopener"' : ''}
                 class="service-link">
                ${escapeHtml(ctaLabel)} <i class="fa-solid fa-arrow-right"></i>
              </a>
            </article>
          `;
        })
        .join('');
      observeReveal($$('.service-card', grid));
    }

    if (heroPills) {
      heroPills.innerHTML = allServices
        .slice(0, 5)
        .map((svc) => {
          const isLive = svc.is_active === 'active';
          const target = isLive ? '#pricing' : '#upcoming';
          return `
            <a href="${target}" ${isLive ? `data-jump-service="${escapeHtml(svc.service_key)}"` : ''} class="studio-pill-row">
              <span><i class="${escapeHtml(resolveIconClass(svc.icon))}"></i> ${escapeHtml(svc.service_name)}</span>
              <em class="${isLive ? 'pill-live' : 'pill-soon'}">${isLive ? 'ACTIVE' : 'NEXT LAUNCH'}</em>
            </a>
          `;
        })
        .join('');
    }
  }

  function renderPricingTabs() {
    const tabsWrap = $('#pricingTabs');
    if (!tabsWrap) return;

    // Show tabs for all ACTIVE services that have packages (plus fallback to first 3)
    const tabServices = allServices.filter(
      (s) => s.is_active === 'active' && allPackages.some((p) => p.service_key === s.service_key)
    );
    const list = tabServices.length
      ? tabServices
      : allServices.filter((s) => allPackages.some((p) => p.service_key === s.service_key)).slice(0, 3);

    if (!list.some((s) => s.service_key === activePricingService) && list.length) {
      activePricingService = list[0].service_key;
    }

    tabsWrap.innerHTML = list
      .map((s) => {
        const isCurrent = s.service_key === activePricingService;
        return `
          <button type="button" class="pricing-tab ${isCurrent ? 'active' : ''}" data-service="${escapeHtml(s.service_key)}" role="tab" aria-selected="${isCurrent}">
            <i class="${escapeHtml(resolveIconClass(s.icon))}"></i> ${escapeHtml(s.service_name)}
          </button>
        `;
      })
      .join('');
  }

  function renderPricingCards(serviceKey) {
    activePricingService = serviceKey;
    const grid = $('#pricingGrid');
    if (!grid) return;

    $$('.pricing-tab').forEach((btn) => {
      const match = btn.dataset.service === serviceKey;
      btn.classList.toggle('active', match);
      btn.setAttribute('aria-selected', String(match));
    });

    const callout = CALLOUT_BY_SERVICE[serviceKey] || CALLOUT_BY_SERVICE.graphic_design;
    const ct = $('#calloutTitle');
    const cd = $('#calloutDesc');
    if (ct) ct.textContent = callout.title;
    if (cd) cd.textContent = callout.desc;

    const pkgs = allPackages.filter((p) => p.service_key === serviceKey);
    if (!pkgs.length) {
      grid.innerHTML = `<div class="pricing-skeleton"><p>Custom quote available for this service — <a href="${escapeHtml(waUrl('Assalam o Alaikum! I need a custom quote.'))}" target="_blank" rel="noopener" style="color:var(--navy-700);font-weight:700;text-decoration:underline;">WhatsApp us directly</a>.</p></div>`;
      return;
    }

    grid.innerHTML = pkgs
      .map((pkg) => {
        let features = [];
        try {
          const parsed = typeof pkg.features === 'string' ? JSON.parse(pkg.features || '[]') : pkg.features;
          if (Array.isArray(parsed)) features = parsed;
        } catch {
          features = [];
        }
        const curr = pkg.currency || 'PKR';
        const priceLabel = Number(pkg.price || 0).toLocaleString();
        const orderText = `Assalam o Alaikum MTechify Labs! I want to order the "${pkg.package_name}" package (${curr} ${priceLabel}).`;

        return `
          <div class="pricing-card ${pkg.is_popular ? 'popular' : ''} fade-up visible">
            ${pkg.is_popular ? '<div class="popular-badge">🔥 BEST VALUE</div>' : ''}
            <h3>${escapeHtml(pkg.package_name)}</h3>
            <p class="price-subtitle">${escapeHtml(pkg.description || '')}</p>
            <div class="price-amount"><small>${escapeHtml(curr)}</small>${escapeHtml(priceLabel)}</div>
            <ul class="pricing-features">
              ${features.map((f) => `<li><i class="fa-solid fa-check"></i><span>${escapeHtml(f)}</span></li>`).join('')}
            </ul>
            <a href="${escapeHtml(waUrl(orderText))}" target="_blank" rel="noopener" class="btn ${pkg.is_popular ? 'btn-primary' : 'btn-outline'} btn-block">
              <i class="fa-brands fa-whatsapp"></i> Order on WhatsApp
            </a>
          </div>
        `;
      })
      .join('');
  }

  // Event delegation for pricing tabs + "View Packages" jump links
  document.addEventListener('click', (e) => {
    const tabBtn = e.target.closest('.pricing-tab');
    if (tabBtn && tabBtn.dataset.service) {
      renderPricingCards(tabBtn.dataset.service);
      return;
    }
    const jumpLink = e.target.closest('[data-jump-service]');
    if (jumpLink) {
      const key = jumpLink.dataset.jumpService;
      if (key && allPackages.some((p) => p.service_key === key)) {
        renderPricingCards(key);
      }
    }
  });

  async function loadCatalog() {
    // Render instant fallback first so zero blank state on cold boot
    renderServices();
    renderPricingTabs();
    renderPricingCards(activePricingService);

    try {
      const [svcRes, pkgRes] = await Promise.all([
        fetch(`${API_BASE}/api/services`),
        fetch(`${API_BASE}/api/pricing`),
      ]);
      if (svcRes.ok) {
        const sData = await svcRes.json();
        if (Array.isArray(sData.services) && sData.services.length) {
          allServices = sData.services;
        }
      }
      if (pkgRes.ok) {
        const pData = await pkgRes.json();
        if (Array.isArray(pData.packages) && pData.packages.length) {
          allPackages = pData.packages;
        }
      }
      renderServices();
      renderPricingTabs();
      renderPricingCards(activePricingService);
    } catch {
      // Keep clean fallback catalog rendered
    }
  }

  // ---------- PORTFOLIO FILTER & LIGHTBOX ----------
  $$('.filter-chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      const filter = chip.dataset.filter;
      $$('.filter-chip').forEach((c) => c.classList.toggle('active', c === chip));
      $$('.portfolio-card').forEach((card) => {
        const show = filter === 'all' || card.dataset.category === filter;
        card.classList.toggle('hidden', !show);
      });
    });
  });

  const lightbox = $('#portfolioLightbox');
  const lightboxImg = $('#lightboxImg');
  const lightboxTitle = $('#lightboxTitle');
  const lightboxMeta = $('#lightboxMeta');
  const lightboxClose = $('#lightboxClose');

  function closeLightbox() {
    lightbox?.classList.remove('open');
    lightbox?.setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
  }

  $$('.portfolio-card').forEach((card) => {
    card.addEventListener('click', () => {
      if (!lightbox || !lightboxImg) return;
      lightboxImg.src = card.dataset.img || '';
      lightboxImg.alt = card.dataset.title || 'Project Preview';
      if (lightboxTitle) lightboxTitle.textContent = card.dataset.title || '';
      if (lightboxMeta) lightboxMeta.textContent = card.dataset.meta || '';
      lightbox.classList.add('open');
      lightbox.setAttribute('aria-hidden', 'false');
      document.body.style.overflow = 'hidden';
    });
  });

  lightboxClose?.addEventListener('click', closeLightbox);
  lightbox?.addEventListener('click', (e) => { if (e.target === lightbox) closeLightbox(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeLightbox(); });

  // ---------- APPROVED REVIEWS LOADER ----------
  async function loadReviews() {
    const grid = $('#reviewsGrid');
    if (!grid) return;
    try {
      const res = await fetch(`${API_BASE}/api/reviews`);
      if (!res.ok) return;
      const data = await res.json();
      const reviews = Array.isArray(data.reviews) ? data.reviews : [];
      if (!reviews.length) {
        grid.innerHTML = '';
        return;
      }
      grid.innerHTML = reviews
        .map((r) => {
          const stars = Math.max(1, Math.min(5, Number(r.rating) || 5));
          return `
            <article class="review-card fade-up visible">
              <div class="review-rating">${'★'.repeat(stars)}${'☆'.repeat(5 - stars)}</div>
              <p>"${escapeHtml((r.review_text || '').slice(0, 280))}"</p>
              <div class="review-author">
                <strong>${escapeHtml(r.client_name || 'Verified Client')}</strong>
                <small>Verified MTechify Client</small>
              </div>
            </article>
          `;
        })
        .join('');
    } catch {
      // Non-blocking
    }
  }

  // ---------- STAR RATING INPUT ----------
  const starWrap = $('#starRating');
  const ratingInput = $('#reviewRating');
  let selectedRating = 0;

  if (starWrap) {
    const starBtns = $$('button', starWrap);
    const paintStars = (val) => {
      starBtns.forEach((btn) => {
        const n = Number(btn.dataset.value);
        const on = n <= val;
        btn.classList.toggle('active', on);
        const icon = $('i', btn);
        if (icon) icon.className = on ? 'fa-solid fa-star' : 'fa-regular fa-star';
      });
    };
    starBtns.forEach((btn) => {
      btn.addEventListener('mouseenter', () => paintStars(Number(btn.dataset.value)));
      btn.addEventListener('click', () => {
        selectedRating = Number(btn.dataset.value);
        if (ratingInput) ratingInput.value = String(selectedRating);
        paintStars(selectedRating);
      });
    });
    starWrap.addEventListener('mouseleave', () => paintStars(selectedRating));
  }

  // ---------- FORMS (Honest Validation & Error Handling) ----------
  async function extractError(res, fallback) {
    try {
      const data = await res.json();
      if (typeof data.detail === 'string') return data.detail;
      if (Array.isArray(data.detail) && data.detail[0]?.msg) return data.detail[0].msg;
    } catch {}
    return fallback;
  }

  const contactForm = $('#contactForm');
  contactForm?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = $('button[type="submit"]', contactForm);
    const payload = {
      name: $('#name')?.value?.trim() || '',
      email: $('#email')?.value?.trim() || '',
      phone: $('#phone')?.value?.trim() || '',
      service: $('#service')?.value || '',
      message: $('#message')?.value?.trim() || '',
    };
    if (!payload.name || !payload.email || !payload.phone || !payload.service || !payload.message) {
      showToast('Please fill in all required fields.', 'error');
      return;
    }
    setButtonLoading(btn, true, 'Sending Inquiry...');
    try {
      const res = await fetch(`${API_BASE}/api/contact`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        showToast('Inquiry received! We will message you on WhatsApp within 1 hour.', 'success');
        contactForm.reset();
      } else {
        showToast(await extractError(res, 'Please check your details and try again.'), 'error');
      }
    } catch {
      showToast('Server temporarily unreachable — please message us directly on WhatsApp (+92 310 3888922).', 'info');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  const reviewForm = $('#reviewForm');
  reviewForm?.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (selectedRating < 1) {
      showToast('Please select a star rating first!', 'error');
      return;
    }
    const btn = $('button[type="submit"]', reviewForm);
    const payload = {
      client_name: $('#reviewName')?.value?.trim() || '',
      whatsapp: $('#reviewWhatsapp')?.value?.trim() || '',
      rating: selectedRating,
      review_text: $('#reviewText')?.value?.trim() || '',
    };
    if (payload.client_name.length < 2 || payload.review_text.length < 8) {
      showToast('Please enter your name and a brief review (8+ characters).', 'error');
      return;
    }
    setButtonLoading(btn, true, 'Submitting...');
    try {
      const res = await fetch(`${API_BASE}/api/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        showToast('Thank you! Your review has been submitted for approval.', 'success');
        reviewForm.reset();
        selectedRating = 0;
        if (ratingInput) ratingInput.value = '0';
        $$('#starRating button').forEach((b) => {
          b.classList.remove('active');
          const i = $('i', b);
          if (i) i.className = 'fa-regular fa-star';
        });
      } else {
        showToast(await extractError(res, 'Could not submit review.'), 'error');
      }
    } catch {
      showToast('Network error — please try again in a moment.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  const careersForm = $('#careersForm');
  careersForm?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = $('button[type="submit"]', careersForm);
    const payload = {
      full_name: $('#candidateName')?.value?.trim() || '',
      whatsapp: $('#candidateWhatsapp')?.value?.trim() || '',
      email: $('#candidateEmail')?.value?.trim() || '',
      expertise: $('#candidateExpertise')?.value || '',
      experience: $('#candidateExperience')?.value?.trim() || '',
      portfolio_link: $('#candidatePortfolio')?.value?.trim() || '',
      message: $('#candidateMessage')?.value?.trim() || '',
    };
    if (!payload.full_name || !payload.whatsapp || !payload.expertise || !payload.experience) {
      showToast('Please fill in all required fields (*).', 'error');
      return;
    }
    setButtonLoading(btn, true, 'Submitting Application...');
    try {
      const res = await fetch(`${API_BASE}/api/careers`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        showToast('Application submitted! We will review your portfolio within 48 hours.', 'success');
        careersForm.reset();
      } else {
        showToast(await extractError(res, 'Please check your application fields.'), 'error');
      }
    } catch {
      showToast('Network error — please try again or send your portfolio on WhatsApp.', 'error');
    } finally {
      setButtonLoading(btn, false);
    }
  });

  // ---------- SMART CHATBOT (MT ASSISTANT v3) ----------
  const chatToggle = $('#chatToggle');
  const chatBox = $('#chatBox');
  const chatClose = $('#chatClose');
  const chatReset = $('#chatReset');
  const chatMsgs = $('#msgs');
  const chatForm = $('#chatForm');
  const chatInput = $('#chatIn');
  const chatQuick = $('#chatQuickReplies');

  let chatOpen = false;
  let lastTopic = null;
  let chatHistory = [];

  function toggleChat(forceState) {
    chatOpen = typeof forceState === 'boolean' ? forceState : !chatOpen;
    chatBox?.classList.toggle('open', chatOpen);
    if (chatOpen) setTimeout(() => chatInput?.focus(), 220);
  }

  chatToggle?.addEventListener('click', (e) => { e.stopPropagation(); toggleChat(); });
  chatClose?.addEventListener('click', () => toggleChat(false));
  chatBox?.addEventListener('click', (e) => e.stopPropagation());
  document.addEventListener('click', (e) => {
    if (chatOpen && !chatBox?.contains(e.target) && !chatToggle?.contains(e.target)) {
      toggleChat(false);
    }
  });

  chatReset?.addEventListener('click', () => {
    lastTopic = null;
    chatHistory = [];
    if (chatMsgs) {
      chatMsgs.innerHTML = `<div class="bot-msg"><div class="msg-text">Chat reset! 👋 Ask me anything in English or Roman Urdu about Graphic Design, Video Editing, Social Media Marketing, Web Dev, or ERP, CRM &amp; POS Software.</div></div>`;
    }
    setQuickReplies(['Graphic Design Pricing', 'Video Editing Reels', 'Social Media Marketing', 'ERP / CRM / POS Software']);
  });

  function setQuickReplies(replies) {
    if (!chatQuick || !Array.isArray(replies) || !replies.length) return;
    chatQuick.innerHTML = '';
    replies.slice(0, 5).forEach((label) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.dataset.msg = label;
      btn.textContent = label;
      chatQuick.appendChild(btn);
    });
  }

  chatQuick?.addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-msg]');
    if (!btn) return;
    sendChat(btn.dataset.msg);
  });

  function appendUserBubble(text) {
    if (!chatMsgs) return;
    const div = document.createElement('div');
    div.className = 'user-msg';
    div.textContent = text;
    chatMsgs.appendChild(div);
    chatMsgs.scrollTop = chatMsgs.scrollHeight;
  }

  function appendBotBubble(data) {
    if (!chatMsgs) return;
    const wrap = document.createElement('div');
    wrap.className = 'bot-msg';

    const txt = document.createElement('div');
    txt.className = 'msg-text';
    txt.textContent = data.response || '';
    wrap.appendChild(txt);

    if (data.cta && data.cta.url && data.cta.label) {
      const a = document.createElement('a');
      a.className = 'bot-cta-btn';
      a.href = safeUrl(data.cta.url);
      a.target = '_blank';
      a.rel = 'noopener';
      a.innerHTML = `<i class="fa-brands fa-whatsapp"></i> ${escapeHtml(data.cta.label)}`;
      wrap.appendChild(a);
    }

    if (data.show_lead_form) {
      const formCard = document.createElement('form');
      formCard.className = 'chat-lead-card';
      const defaultTopic = (data.topic || 'General Inquiry').replace(/_/g, ' ');
      formCard.innerHTML = `
        <strong><i class="fa-solid fa-phone-volume"></i> Request Free Callback / Quote</strong>
        <input type="text" name="lead_name" placeholder="Your Name *" required maxlength="100">
        <input type="tel" name="lead_wa" placeholder="WhatsApp Number *" required maxlength="24">
        <input type="text" name="lead_details" placeholder="Brief requirement (e.g. ${escapeHtml(defaultTopic)})" required maxlength="300">
        <button type="submit">Send Request</button>
      `;
      formCard.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const fd = new FormData(formCard);
        const submitBtn = $('button[type="submit"]', formCard);
        setButtonLoading(submitBtn, true, 'Saving...');
        try {
          const res = await fetch(`${API_BASE}/api/lead`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              name: String(fd.get('lead_name') || '').trim(),
              whatsapp: String(fd.get('lead_wa') || '').trim(),
              inquiry_type: defaultTopic,
              details: String(fd.get('lead_details') || '').trim(),
            }),
          });
          if (res.ok) {
            formCard.innerHTML = '<strong style="color:#15803d;"><i class="fa-solid fa-circle-check"></i> Saved! Our team will WhatsApp you within 1 hour.</strong>';
          } else {
            showToast(await extractError(res, 'Please enter a valid 10+ digit WhatsApp number.'), 'error');
            setButtonLoading(submitBtn, false);
          }
        } catch {
          showToast('Offline right now — click the WhatsApp button above to chat immediately.', 'info');
          setButtonLoading(submitBtn, false);
        }
      });
      wrap.appendChild(formCard);
    }

    chatMsgs.appendChild(wrap);
    chatMsgs.scrollTop = chatMsgs.scrollHeight;
  }

  function showTyping() {
    if (!chatMsgs) return;
    const div = document.createElement('div');
    div.className = 'typing-indicator';
    div.id = 'typingIndicator';
    div.innerHTML = '<span></span><span></span><span></span>';
    chatMsgs.appendChild(div);
    chatMsgs.scrollTop = chatMsgs.scrollHeight;
  }

  function removeTyping() {
    $('#typingIndicator')?.remove();
  }

  // Word-boundary offline fallback (no "hi" inside "chahiye" bug!)
  function offlineSmartFallback(msg) {
    const m = msg.toLowerCase();
    if (/\b(video|reel|reels|editing|tiktok|shorts|youtube)\b/.test(m)) {
      return {
        response: '🎬 Video Editing & Reels:\n• Single Promo Reel: PKR 1,200 (24 hrs)\n• Starter 5-Reel Pack: PKR 5,000 🔥\n• Monthly 12 Reels: PKR 11,000/mo\n• Pro 20 Reels + 2 Ads: PKR 18,000/mo',
        topic: 'video_editing',
        quick_replies: ['Social Media Marketing', 'Graphic Design Pricing', 'Contact Info'],
        cta: { label: 'Book Video Editing on WhatsApp', url: waUrl('Assalam o Alaikum! I need Video Editing / Reels.') },
      };
    }
    if (/\b(social|smm|meta|facebook|instagram|marketing|page)\b/.test(m)) {
      return {
        response: '📱 Social Media Marketing (Ad spend separate):\n• Starter Presence: PKR 12,000/mo (8 posts + 4 Reels)\n• Business Growth: PKR 22,000/mo 🔥 (12 posts + 8 Reels + Meta Ads)\n• Scale Pro: PKR 35,000/mo',
        topic: 'social_media',
        quick_replies: ['Video Editing Reels', 'Graphic Design Pricing', 'Contact Info'],
        cta: { label: 'Start Social Media Growth', url: waUrl('Assalam o Alaikum! I need Social Media Marketing.') },
      };
    }
    if (/\b(logo|brand|branding|graphic|banner|poster|card|flyer)\b/.test(m)) {
      return {
        response: '🎨 Graphic Design (Same-day 6–8 hrs):\n• Logo Only: PKR 500\n• Starter Branding (Logo+Card+Letterhead): PKR 1,200 🔥\n• Complete Branding: PKR 2,000\n• Premium Identity Pack: PKR 3,500',
        topic: 'graphic_design',
        quick_replies: ['Video Editing Reels', 'Delivery Timeline', 'Contact Info'],
        cta: { label: 'Order Design on WhatsApp', url: waUrl('Assalam o Alaikum! I want to order Graphic Design.') },
      };
    }
    if (/\b(erp|crm|pos|inventory|billing|software|udhaar)\b/.test(m)) {
      return {
        response: '📊 ERP, CRM & POS Business Software by MTechify Labs:\nComplete business management software for Pakistani retail, wholesale & SMEs — fast POS billing, inventory & stock control, customer CRM/ledger, and P&L reporting. Free consultation & live demo available!',
        topic: 'erp_software',
        quick_replies: ['Contact Info', 'Web Development'],
        cta: { label: 'Book Free Software Consultation', url: waUrl('Assalam o Alaikum! I want a free consultation for ERP, CRM & POS business software.') },
      };
    }
    if (/\b(website|web|ecommerce|landing|shopify)\b/.test(m)) {
      return {
        response: '🌐 Web Development (Early-Bird Open):\n• Starter Landing Page: PKR 7,000\n• Business Website (3–5 pg): PKR 15,000 🔥\n• Premium Site: PKR 25,000\n• E-Commerce: PKR 40,000',
        topic: 'web_development',
        quick_replies: ['ERP / CRM / POS Software', 'Contact Info'],
        cta: { label: 'Reserve Web Dev Slot', url: waUrl('Assalam o Alaikum! I want a website quote.') },
      };
    }
    if (/\b(hello|hi|hey|salam|assalam|aoa)\b/.test(m)) {
      return {
        response: 'Assalam o Alaikum! 👋 Welcome to MTechify Labs. Ask about Graphic Design, Video Editing Reels, Social Media Marketing, Web Development, or ERP, CRM & POS Business Software!',
        quick_replies: ['Graphic Design Pricing', 'Video Editing Reels', 'Social Media Marketing', 'ERP / CRM / POS Software'],
      };
    }
    return {
      response: 'I can help with Graphic Design (PKR 500–3,500), Video Editing Reels (PKR 1,200+), Social Media Marketing (PKR 12,000/mo+), Web Development, and ERP, CRM & POS Business Software. WhatsApp us directly at +92 310 3888922!',
      quick_replies: ['Graphic Design Pricing', 'Video Editing Reels', 'Social Media Marketing', 'ERP / CRM / POS Software'],
      cta: { label: 'Chat Directly on WhatsApp', url: waUrl(`Assalam o Alaikum MTechify Labs! ${msg.slice(0, 120)}`) },
    };
  }

  async function sendChat(overrideText) {
    const message = (typeof overrideText === 'string' ? overrideText : chatInput?.value || '').trim();
    if (!message) return;
    if (chatInput) chatInput.value = '';

    appendUserBubble(message);
    chatHistory.push({ role: 'user', content: message });
    if (chatHistory.length > 10) chatHistory.shift();
    showTyping();

    try {
      const res = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: localStorage.getItem('visitor_id') || 'web',
          message,
          last_topic: lastTopic,
          history: chatHistory.slice(-6),
        }),
      });
      removeTyping();
      if (res.ok) {
        const data = await res.json();
        if (data.topic) lastTopic = data.topic;
        appendBotBubble(data);
        if (data.quick_replies?.length) setQuickReplies(data.quick_replies);
        chatHistory.push({ role: 'assistant', content: data.response || '' });
        return;
      }
      throw new Error('Chat API error');
    } catch {
      removeTyping();
      const fb = offlineSmartFallback(message);
      if (fb.topic) lastTopic = fb.topic;
      appendBotBubble(fb);
      if (fb.quick_replies?.length) setQuickReplies(fb.quick_replies);
    }
  }

  chatForm?.addEventListener('submit', (e) => {
    e.preventDefault();
    sendChat();
  });

  // ---------- INIT (Runs Exactly Once) ----------
  function init() {
    trackVisitor();
    loadCatalog();
    loadReviews();
    observeReveal($$('.spotlight-card, .portfolio-card, .process-card, .mission-founder-card, .pillar-card, .testimonial-card, .faq-item, .contact-tile, .stat-box'));
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, { once: true });
  } else {
    init();
  }
})();
