// --- MENU BEHAVIOR ---
const menuBtn = document.querySelector('[data-menu-btn]');
const nav = document.querySelector('[data-nav]');
if (menuBtn && nav) {
  menuBtn.addEventListener('click', () => {
    const isOpen = nav.classList.toggle('open');
    menuBtn.setAttribute('aria-expanded', String(isOpen));
  });
  nav.querySelectorAll('a').forEach((a) =>
    a.addEventListener('click', () => {
      nav.classList.remove('open');
      menuBtn.setAttribute('aria-expanded', 'false');
    })
  );
}

let allProjects = [];
let activeProjectCategory = 'All';
let allCerts = [];
let activeCertCategory = 'All';

// --- INITIALIZATION ---
document.addEventListener('DOMContentLoaded', () => {
  initTheme();
  loadServices();
  loadProjects();
  loadReviews();
  loadCerts();
  setupContactForm();
  setupBookingForm();
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    closeLightbox();
    closeBookingModal();
  }
});

// --- THEME (DARK / LIGHT) ---
function initTheme() {
  const saved = localStorage.getItem('dataloom-theme');
  const preferred =
    saved || (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
  applyTheme(preferred);
}

function toggleTheme() {
  const current = document.documentElement.getAttribute('data-theme') || 'dark';
  const next = current === 'dark' ? 'light' : 'dark';
  localStorage.setItem('dataloom-theme', next);
  applyTheme(next);
}

function applyTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
  const btn = document.getElementById('theme-toggle');
  if (btn) {
    btn.textContent = theme === 'light' ? '🌙' : '☀️';
    btn.setAttribute('aria-label', theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme');
  }
  document.querySelectorAll('.brand-logo').forEach((img) => {
    img.src =
      theme === 'light'
        ? '/assets/logo/dataloom-mark-light.svg'
        : '/assets/logo/dataloom-mark-dark.svg';
  });
}

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') closeLightbox();
});

// --- SERVICES LOADER ---
async function loadServices() {
  const grid = document.getElementById('services-grid');
  if (!grid) return;

  try {
    const res = await fetch('/api/cms/services');
    const data = await res.json();
    const services = data.items || [];
    grid.innerHTML = services
      .map(
        (s) => `
      <article class="card service-card">
        <div class="service-top">
          <span class="pill">${escapeHtml(s.badge)}</span>
          <span class="service-timeline">Timeline: ${escapeHtml(s.timeline)}</span>
        </div>
        <h3>${escapeHtml(s.title)}</h3>
        <p class="service-summary">${escapeHtml(s.summary)}</p>
        <ul class="service-deliverables">
          ${(s.deliverables || []).map((d) => `<li>${escapeHtml(d)}</li>`).join('')}
        </ul>
        <div class="service-footer">
          <button type="button" class="btn small primary" onclick="selectServiceQuote('${escapeAttr(s.id)}')">Get a quote</button>
        </div>
      </article>
    `
      )
      .join('');
  } catch (err) {
    grid.innerHTML = '<p class="muted">Unable to load services right now.</p>';
  }
}

function selectServiceQuote(serviceId) {
  const select = document.querySelector('[data-contact-form] select[name="service"]');
  const contactSection = document.getElementById('contact');
  if (select) {
    select.value = serviceId;
  }
  if (contactSection) {
    contactSection.scrollIntoView({ behavior: 'smooth' });
  }
}

// --- PROJECTS & CASE STUDIES LOADER ---
async function loadProjects() {
  try {
    const res = await fetch('/api/cms/projects');
    const data = await res.json();
    allProjects = data.items || [];
    renderFeaturedCaseStudies();
    renderProjectFilters();
    renderMoreProjects();
  } catch (err) {
    const csList = document.getElementById('case-studies-list');
    if (csList) csList.innerHTML = '<p class="muted">Unable to load case studies.</p>';
  }
}

function renderProjectGallery(p) {
  if (!p.images || !p.images.length) return '';
  if (p.images.length === 1) {
    return `
      <div class="case-media">
        <button type="button" class="gallery-thumb single" onclick="openProjectLightbox('${escapeAttr(p.id)}', 0)" aria-label="Enlarge ${escapeAttr(p.title)} screenshot">
          <img src="${escapeAttr(p.images[0])}" alt="${escapeAttr(p.title)} preview" loading="lazy" />
        </button>
      </div>
    `;
  }
  return `
    <div class="project-gallery">
      ${p.images
        .map(
          (src, idx) => `
        <button type="button" class="gallery-thumb" onclick="openProjectLightbox('${escapeAttr(p.id)}', ${idx})" aria-label="View ${escapeAttr(p.title)} image ${idx + 1}">
          <img src="${escapeAttr(src)}" alt="${escapeAttr(p.title)} screenshot ${idx + 1}" loading="lazy" />
        </button>
      `
        )
        .join('')}
    </div>
  `;
}

function renderProjectFiles(p) {
  if (!p.files || !p.files.length) return '';
  return `
    <div class="project-files">
      ${p.files
        .map((f) => {
          const meta = [f.type, f.size].filter(Boolean).join(' · ');
          return `<a class="btn small ghost file-download-btn" href="${escapeAttr(f.path)}" download>⬇ ${escapeHtml(f.title)}${meta ? ` (${escapeHtml(meta)})` : ''}</a>`;
        })
        .join('')}
    </div>
  `;
}

function renderPowerBiEmbed(p) {
  if (!p.powerBiEmbedUrl) return '';
  return `
    <div class="pbi-embed-wrap">
      <iframe title="${escapeAttr(p.title)} Power BI Report" src="${escapeAttr(p.powerBiEmbedUrl)}" loading="lazy" allowfullscreen="true"></iframe>
    </div>
  `;
}

function renderProjectLinks(p) {
  const btns = [
    p.github ? `<a class="btn small ghost" href="${escapeAttr(p.github)}" target="_blank" rel="noreferrer">GitHub ↗</a>` : '',
    p.liveUrl ? `<a class="btn small ghost" href="${escapeAttr(p.liveUrl)}" target="_blank" rel="noreferrer">Live Demo ↗</a>` : '',
    p.videoUrl ? `<a class="btn small ghost" href="${escapeAttr(p.videoUrl)}" target="_blank" rel="noreferrer">Watch Video ↗</a>` : '',
  ].filter(Boolean);
  return btns.length ? `<div class="case-links">${btns.join('')}</div>` : '';
}

function openProjectLightbox(projectId, imgIdx) {
  const p = allProjects.find((item) => item.id === projectId);
  if (!p || !p.images || !p.images[imgIdx]) return;

  const lb = document.getElementById('cert-lightbox');
  const img = document.getElementById('lightbox-img');
  const title = document.getElementById('lightbox-title');
  const sub = document.getElementById('lightbox-sub');
  const link = document.getElementById('lightbox-link');

  if (!lb) return;
  img.src = p.images[imgIdx];
  img.alt = `${p.title} image ${imgIdx + 1}`;
  title.textContent = p.title;
  sub.textContent = p.images.length > 1 ? `${p.category} · Image ${imgIdx + 1} of ${p.images.length}` : `${p.category} · ${p.date}`;
  if (p.liveUrl || p.github) {
    link.href = p.liveUrl || p.github;
    link.textContent = p.liveUrl ? 'Open Live ↗' : 'View on GitHub ↗';
    link.style.display = 'inline-flex';
  } else {
    link.style.display = 'none';
  }
  lb.hidden = false;
  document.body.style.overflow = 'hidden';
}

function renderFeaturedCaseStudies() {
  const container = document.getElementById('case-studies-list');
  if (!container) return;

  const featured = allProjects.filter((p) => p.featured);
  container.innerHTML = featured
    .map(
      (p) => `
      <article class="card case-study-card">
        <div class="case-study-body">
          <div class="case-study-meta">
            <span class="pill">${escapeHtml(p.category)}</span>
            <span class="case-date">${escapeHtml(p.date)}</span>
          </div>
          <h3>${escapeHtml(p.title)}</h3>
          <p class="case-summary">${escapeHtml(p.summary)}</p>

          <div class="case-details-grid">
            <div class="case-detail">
              <strong>Problem</strong>
              <p>${escapeHtml(p.problem)}</p>
            </div>
            <div class="case-detail">
              <strong>Approach</strong>
              <p>${escapeHtml(p.approach)}</p>
            </div>
            <div class="case-detail">
              <strong>Result</strong>
              <p>${escapeHtml(p.result)}</p>
            </div>
          </div>

          <div class="project-tags">
            ${(p.stack || []).map((t) => `<span class="tag-pill">${escapeHtml(t)}</span>`).join('')}
          </div>

          ${renderProjectFiles(p)}
          ${renderProjectLinks(p)}
          ${renderPowerBiEmbed(p)}
        </div>
        ${renderProjectGallery(p)}
      </article>
    `
    )
    .join('');
}

function renderProjectFilters() {
  const filterBar = document.getElementById('project-filters');
  if (!filterBar) return;

  const nonFeatured = allProjects.filter((p) => !p.featured);
  const categories = ['All', ...new Set(nonFeatured.map((p) => p.category))];

  filterBar.innerHTML = categories
    .map(
      (cat) => `
    <button type="button"
      class="filter-btn ${cat === activeProjectCategory ? 'active' : ''}"
      onclick="setProjectFilter('${escapeAttr(cat)}')"
      role="tab"
      aria-selected="${cat === activeProjectCategory}">
      ${escapeHtml(cat)}
    </button>
  `
    )
    .join('');
}

function setProjectFilter(category) {
  activeProjectCategory = category;
  renderProjectFilters();
  renderMoreProjects();
}

function renderMoreProjects() {
  const grid = document.getElementById('more-projects-grid');
  if (!grid) return;

  const items = allProjects.filter(
    (p) => !p.featured && (activeProjectCategory === 'All' || p.category === activeProjectCategory)
  );

  if (items.length === 0) {
    grid.innerHTML = '<p class="muted">No projects in this category yet.</p>';
    return;
  }

  grid.innerHTML = items
    .map(
      (p) => `
      <article class="card project-card">
        <div class="case-study-meta">
          <span class="pill">${escapeHtml(p.category)}</span>
          <span class="case-date">${escapeHtml(p.date)}</span>
        </div>
        <h3 style="margin:10px 0 8px;">${escapeHtml(p.title)}</h3>
        <p style="color:var(--muted); margin:0 0 10px;">${escapeHtml(p.summary)}</p>
        <p style="color:var(--text); font-size:13px; margin:0 0 12px;"><strong>Outcome:</strong> ${escapeHtml(p.result)}</p>
        ${renderProjectGallery(p)}
        <div class="project-tags">
          ${(p.stack || []).map((t) => `<span class="tag-pill">${escapeHtml(t)}</span>`).join('')}
        </div>
        ${renderProjectFiles(p)}
        ${renderProjectLinks(p)}
        ${renderPowerBiEmbed(p)}
      </article>
    `
    )
    .join('');
}

// --- CONTACT FORM SUBMISSION ---
function setupContactForm() {
  const form = document.querySelector('[data-contact-form]');
  const note = document.querySelector('[data-form-note]');
  if (!form) return;

  const submitBtn = form.querySelector('button[type="submit"]');

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const formData = new FormData(form);

    const name = String(formData.get('name') || '').trim();
    const email = String(formData.get('email') || '').trim();
    const service = String(formData.get('service') || '').trim();
    const budget = String(formData.get('budget') || '').trim();
    const message = String(formData.get('message') || '').trim();
    const website = String(formData.get('website') || '').trim();

    if (name.length < 2) {
      setFormNote(note, 'Please enter your name (at least 2 characters).', 'error');
      return;
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
      setFormNote(note, 'Please enter a valid email address.', 'error');
      return;
    }
    if (!service) {
      setFormNote(note, 'Please select a project type.', 'error');
      return;
    }
    if (message.length < 10) {
      setFormNote(note, 'Please include at least 10 characters describing your project.', 'error');
      return;
    }

    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = 'Sending...';
    }
    setFormNote(note, 'Sending your inquiry...', 'pending');

    try {
      const res = await fetch('/api/contact', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, email, service, budget, message, website }),
      });
      const data = await res.json();

      if (res.ok && data.success) {
        setFormNote(note, data.message || 'Inquiry sent! I will reply within 24 hours.', 'success');
        form.reset();
      } else {
        setFormNote(
          note,
          data.error || 'Could not send via form. Please email amankesarwani0928@gmail.com directly.',
          'error'
        );
      }
    } catch (err) {
      setFormNote(
        note,
        'Network error. Please use the direct email or WhatsApp button on the left.',
        'error'
      );
    } finally {
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Send Inquiry';
      }
    }
  });
}

function setFormNote(el, text, status) {
  if (!el) return;
  el.textContent = text;
  el.className = `form-note ${status}`;
}

// --- BOOK A FREE CALL (GOOGLE MEET + EMAIL) ---
function openBookingModal() {
  const modal = document.getElementById('book-call-modal');
  const dateInput = document.getElementById('book-date');
  if (dateInput && !dateInput.value) {
    const today = new Date().toISOString().split('T')[0];
    dateInput.min = today;
    dateInput.value = today;
  }
  if (modal) {
    modal.hidden = false;
    document.body.style.overflow = 'hidden';
  }
}

function closeBookingModal() {
  const modal = document.getElementById('book-call-modal');
  if (!modal || modal.hidden) return;
  modal.hidden = true;
  document.body.style.overflow = '';
}

function setupBookingForm() {
  const form = document.getElementById('book-call-form');
  const note = document.getElementById('book-call-note');
  const gcalBox = document.getElementById('book-call-gcal');
  const gcalLink = document.getElementById('book-gcal-link');
  if (!form) return;

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const fd = new FormData(form);
    const payload = Object.fromEntries(fd.entries());
    setFormNote(note, 'Scheduling your call...', 'pending');
    if (gcalBox) gcalBox.style.display = 'none';

    try {
      const res = await fetch('/api/book-call', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setFormNote(note, data.message, 'success');
        if (gcalBox && gcalLink && data.calendarUrl) {
          gcalLink.href = data.calendarUrl;
          gcalBox.style.display = 'block';
        }
      } else {
        setFormNote(note, data.error || 'Could not schedule call.', 'error');
      }
    } catch {
      setFormNote(note, 'Network error. Please try again or email amankesarwani0928@gmail.com.', 'error');
    }
  });
}

function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function escapeAttr(str) {
  return escapeHtml(str);
}

// --- CERTIFICATES & LIGHTBOX ---
async function loadCerts() {
  const grid = document.getElementById('certs-grid');
  if (!grid) return;

  try {
    const res = await fetch('/api/cms/certificates');
    const data = await res.json();
    const certs = data.items || [];
    allCerts = certs.sort((a, b) => String(b.date).localeCompare(String(a.date)));
    renderCertFilters();
    renderCerts();
  } catch {
    grid.innerHTML = '<p class="muted">Unable to load certifications.</p>';
  }
}

function renderCertFilters() {
  const bar = document.getElementById('cert-filters');
  if (!bar) return;

  const categories = ['All', ...new Set(allCerts.map((c) => c.category).filter(Boolean))];
  bar.innerHTML = categories
    .map(
      (cat) => `
    <button type="button"
      class="filter-btn ${cat === activeCertCategory ? 'active' : ''}"
      onclick="setCertFilter('${escapeAttr(cat)}')"
      role="tab"
      aria-selected="${cat === activeCertCategory}">
      ${escapeHtml(cat)}
    </button>
  `
    )
    .join('');
}

function setCertFilter(category) {
  activeCertCategory = category;
  renderCertFilters();
  renderCerts();
}

function renderCerts() {
  const grid = document.getElementById('certs-grid');
  if (!grid) return;

  const items =
    activeCertCategory === 'All'
      ? allCerts
      : allCerts.filter((c) => c.category === activeCertCategory);

  grid.innerHTML = items
    .map((c, idx) => {
      const credLink = c.credentialUrl
        ? `<a class="cert-cred-link" href="${escapeAttr(c.credentialUrl)}" target="_blank" rel="noreferrer" onclick="event.stopPropagation()">Verify ↗</a>`
        : '';
      return `
      <article class="card cert-image-card" tabindex="0" role="button" aria-label="View ${escapeAttr(c.title)} certificate"
        onclick="openLightbox(${idx})"
        onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();openLightbox(${idx});}">
        <div class="cert-thumb">
          <img src="${escapeAttr(c.image)}" alt="${escapeAttr(c.title)} certificate" loading="lazy" />
        </div>
        <div class="cert-body">
          <span class="cert-title">${escapeHtml(c.title)}</span>
          <span class="cert-issuer">${escapeHtml(c.issuer)}</span>
          <div class="cert-foot">
            <span class="cert-date">${escapeHtml(c.date)}</span>
            ${credLink}
          </div>
        </div>
      </article>
    `;
    })
    .join('');
}

function openLightbox(filteredIdx) {
  const items =
    activeCertCategory === 'All'
      ? allCerts
      : allCerts.filter((c) => c.category === activeCertCategory);
  const cert = items[filteredIdx];
  if (!cert) return;

  const lb = document.getElementById('cert-lightbox');
  const img = document.getElementById('lightbox-img');
  const title = document.getElementById('lightbox-title');
  const sub = document.getElementById('lightbox-sub');
  const link = document.getElementById('lightbox-link');

  if (!lb) return;
  img.src = cert.image;
  img.alt = `${cert.title} certificate`;
  title.textContent = cert.title;
  sub.textContent = `${cert.issuer} · ${cert.date}`;
  if (cert.credentialUrl) {
    link.href = cert.credentialUrl;
    link.style.display = 'inline-flex';
  } else {
    link.style.display = 'none';
  }
  lb.hidden = false;
  document.body.style.overflow = 'hidden';
}

function closeLightbox() {
  const lb = document.getElementById('cert-lightbox');
  if (!lb || lb.hidden) return;
  lb.hidden = true;
  document.body.style.overflow = '';
}

// --- REVIEWS (SUPABASE + JSON-LD) ---
async function loadReviews() {
  const grid = document.getElementById('reviews-grid');
  if (!grid) return;

  try {
    const res = await fetch('/api/reviews');
    const data = await res.json();
    const reviews = data.reviews || [];

    if (!reviews.length) {
      grid.innerHTML = `
        <div class="card" style="grid-column: 1 / -1;">
          <p class="muted" style="margin:0;">Client reviews are being added. Worked with me recently? <a href="/leave-review" style="color:var(--accent); text-decoration:underline;">Leave a review here</a>.</p>
        </div>
      `;
      return;
    }

    grid.innerHTML = reviews
      .map((r) => {
        const stars = '★'.repeat(r.rating) + '☆'.repeat(5 - r.rating);
        const avatar = r.photo_url
          ? `<img class="review-avatar" src="${escapeAttr(r.photo_url)}" alt="${escapeAttr(r.name)}" loading="lazy" />`
          : `<div class="review-avatar review-initials">${escapeHtml((r.name || 'C').charAt(0).toUpperCase())}</div>`;
        return `
        <article class="card review-card">
          <div class="review-stars" aria-label="${r.rating} out of 5 stars">${stars}</div>
          <p class="review-text">“${escapeHtml(r.text)}”</p>
          <div class="review-author">
            ${avatar}
            <div>
              <strong>${escapeHtml(r.name)}</strong>
              <span>${escapeHtml([r.company, r.project].filter(Boolean).join(' · '))}</span>
            </div>
          </div>
        </article>
      `;
      })
      .join('');

    injectReviewsJsonLd(reviews);
  } catch {
    grid.innerHTML = '<p class="muted">Unable to load reviews right now.</p>';
  }
}

function injectReviewsJsonLd(reviews) {
  if (!reviews.length) return;
  const avg = (reviews.reduce((sum, r) => sum + Number(r.rating || 5), 0) / reviews.length).toFixed(1);
  const schema = {
    '@context': 'https://schema.org',
    '@type': 'ProfessionalService',
    name: 'Dataloom',
    url: 'https://aman-dataloom.vercel.app',
    aggregateRating: {
      '@type': 'AggregateRating',
      ratingValue: avg,
      reviewCount: String(reviews.length),
    },
    review: reviews.map((r) => ({
      '@type': 'Review',
      author: { '@type': 'Person', name: r.name },
      reviewRating: { '@type': 'Rating', ratingValue: String(r.rating), bestRating: '5' },
      reviewBody: r.text,
    })),
  };
  const script = document.createElement('script');
  script.type = 'application/ld+json';
  script.textContent = JSON.stringify(schema);
  document.head.appendChild(script);
}

function escapeAttr(str) {
  return escapeHtml(str);
}

