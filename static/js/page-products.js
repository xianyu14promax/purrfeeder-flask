(function () {
  'use strict';
  const app = document.getElementById('productApp');
  if (!app) return;

  const grid = document.getElementById('productGrid');
  const pagination = document.getElementById('pagination');
  const searchInput = document.getElementById('searchInput');
  const searchForm = document.getElementById('searchForm');
  const I18N = (window.PF_BOOTSTRAP && window.PF_BOOTSTRAP.t) || {};
  const state = {
    category: app.dataset.category || 'main',
    pet: app.dataset.pet || '全部',
    multi: app.dataset.multi || '全部',
    cap: app.dataset.cap || '全部',
    sort: app.dataset.sort || 'sales',
    order: app.dataset.order || 'desc',
    q: app.dataset.q || '',
    page: Number(app.dataset.page || 1),
    pages: Number(app.dataset.pages || 1),
  };
  let controller = null;
  let searchTimer = null;

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
    });
  }

  function queryParams(extra) {
    const p = new URLSearchParams();
    p.set('cat', state.category);
    if (state.pet && state.pet !== '全部') p.set('pet', state.pet);
    if (state.multi && state.multi !== '全部') p.set('multi', state.multi);
    if (state.cap && state.cap !== '全部') p.set('cap', state.cap);
    if (state.sort) p.set('sort', state.sort);
    if (state.order) p.set('order', state.order);
    if (state.q) p.set('q', state.q);
    p.set('page', String(state.page));
    if (extra) Object.keys(extra).forEach(function (k) { p.set(k, extra[k]); });
    return p;
  }

  function syncUrl() {
    const p = queryParams();
    const url = '/products?' + p.toString();
    try { history.replaceState(null, '', url); } catch (e) { /* ignore */ }
  }

  function syncControls() {
    app.dataset.sort = state.sort;
    app.dataset.order = state.order;
    app.dataset.category = state.category;

    document.querySelectorAll('#tabs .tab').forEach(function (tab) {
      tab.classList.toggle('active', tab.dataset.cat === state.category);
    });
    document.querySelectorAll('#sorts .sort-btn').forEach(function (btn) {
      const key = btn.dataset.sort;
      const active = key === state.sort;
      btn.classList.toggle('active', active);
      const arrow = btn.querySelector('.arrow');
      if (arrow) arrow.textContent = active ? (state.order === 'asc' ? '▲' : '▼') : '';
    });
    const petSel = document.getElementById('petFilter');
    const multiSel = document.getElementById('multiFilter');
    const capSel = document.getElementById('capFilter');
    if (petSel) petSel.value = state.pet;
    if (multiSel) multiSel.value = state.multi;
    if (capSel) capSel.value = state.cap;
  }

  function cardHtml(p) {
    const variant = (p.id === 1) ? '深青绿 · 3L' : '';
    const badge = p.badge ? '<span class="card-badge">' + esc(p.badge) + '</span>' : '';
    let stars = '';
    for (let i = 0; i < 5; i++) {
      stars += '<svg viewBox="0 0 24 24" fill="#E07A5F" aria-hidden="true"><path d="M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.9L12 17.8 5.8 21l1.2-6.9-5-4.9 6.9-1L12 2z"/></svg>';
    }
    const origin = p.origin_price ? ' <span class="price-origin">$' + Number(p.origin_price).toFixed(2) + '</span>' : '';
    return '<article class="card" data-product-id="' + p.id + '">' +
      '<a class="card-img" href="' + esc(p.url) + '" aria-label="' + esc(p.display_name) + '">' +
        '<img src="' + esc(p.img_url) + '" alt="' + esc(p.display_name) + '" loading="lazy">' + badge +
      '</a>' +
      '<a class="card-title" href="' + esc(p.url) + '">' + esc(p.display_name) + '</a>' +
      '<div class="card-price">$' + Number(p.price).toFixed(2) + origin + '</div>' +
      '<div class="stars" aria-label="评分 ' + p.rating + ' 分">' + stars +
        '<span class="rating-text">' + Number(p.rating).toFixed(1) + '</span></div>' +
      '<button class="add-cart" type="button" data-product-id="' + p.id + '" data-variant="' + esc(variant) + '">' +
        esc(I18N.add_cart || '加入购物车') + '</button>' +
    '</article>';
  }

  function renderPagination(page, pages) {
    if (!pagination) return;
    if (pages <= 1) { pagination.innerHTML = ''; return; }
    let html = '';
    html += '<button class="page-btn" type="button" data-page="prev"' + (page <= 1 ? ' disabled' : '') + '>' + esc(I18N.prev || '上一页') + '</button>';
    for (let i = 1; i <= pages; i++) {
      html += '<button class="page-btn' + (i === page ? ' active' : '') + '" type="button" data-page="' + i + '"' +
        (i === page ? ' aria-current="page"' : '') + '>' + i + '</button>';
    }
    html += '<button class="page-btn" type="button" data-page="next"' + (page >= pages ? ' disabled' : '') + '>' + esc(I18N.next || '下一页') + '</button>';
    pagination.innerHTML = html;
  }

  function render(data) {
    state.page = data.page;
    state.pages = data.pages;
    const items = data.items || [];
    grid.innerHTML = items.length ? items.map(cardHtml).join('') : '<p class="empty-state">' + esc(I18N.empty_products || '没有找到相关产品') + '</p>';
    renderPagination(data.page, data.pages);
    syncControls();
  }

  async function load(options) {
    options = options || {};
    if (controller) controller.abort();
    controller = new AbortController();
    grid.classList.add('is-loading');
    app.setAttribute('aria-busy', 'true');
    syncUrl();
    try {
      const res = await fetch('/api/products?' + queryParams().toString(), {
        signal: controller.signal,
        headers: { 'Accept': 'application/json' },
        credentials: 'same-origin',
      });
      const data = await res.json();
      if (!res.ok || !data.ok) throw new Error(data.error || I18N.network_error || '请求失败');
      render(data);
      if (options.scroll) app.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } catch (err) {
      if (err.name !== 'AbortError') {
        if (window.PF && PF.showToast) PF.showToast(err.message || I18N.network_error || '请求失败');
      }
    } finally {
      grid.classList.remove('is-loading');
      app.removeAttribute('aria-busy');
    }
  }

  document.querySelectorAll('#tabs .tab').forEach(function (tab) {
    tab.addEventListener('click', function (e) {
      e.preventDefault();
      state.category = tab.dataset.cat || 'main';
      state.q = '';
      state.page = 1;
      if (searchInput) searchInput.value = '';
      load();
    });
  });

  ['petFilter', 'multiFilter', 'capFilter'].forEach(function (id) {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener('change', function () {
      if (id === 'petFilter') state.pet = el.value;
      if (id === 'multiFilter') state.multi = el.value;
      if (id === 'capFilter') state.cap = el.value;
      state.page = 1;
      load();
    });
  });

  document.querySelectorAll('#sorts .sort-btn').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const key = btn.dataset.sort;
      if (state.sort === key) {
        state.order = state.order === 'asc' ? 'desc' : 'asc';
      } else {
        state.sort = key;
        state.order = key === 'price' ? 'asc' : 'desc';
      }
      state.page = 1;
      load();
    });
  });

  if (pagination) {
    pagination.addEventListener('click', function (e) {
      const btn = e.target.closest('[data-page]');
      if (!btn || btn.disabled) return;
      const val = btn.dataset.page;
      let target = state.page;
      if (val === 'prev') target = state.page - 1;
      else if (val === 'next') target = state.page + 1;
      else target = Number(val);
      if (!target || target < 1 || target > state.pages || target === state.page) return;
      e.preventDefault();
      state.page = target;
      load({ scroll: true });
    });
  }

  if (searchForm) {
    searchForm.addEventListener('submit', function (e) {
      e.preventDefault();
      const val = searchInput ? searchInput.value.trim() : '';
      state.q = val;
      state.page = 1;
      load();
      if (searchInput) searchInput.blur();
    });
  }
  if (searchInput) {
    searchInput.addEventListener('input', function () {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(function () {
        state.q = searchInput.value.trim();
        state.page = 1;
        load();
      }, 260);
    });
  }

  if (grid) {
    grid.addEventListener('click', async function (e) {
      const btn = e.target.closest('.add-cart');
      if (!btn || btn.disabled) return;
      e.preventDefault();
      const productId = Number(btn.dataset.productId);
      const variant = btn.dataset.variant || '';
      const original = btn.textContent;
      btn.disabled = true;
      btn.textContent = '…';
      try {
        if (!window.PF) throw new Error('页面脚本尚未就绪');
        const data = await PF.addToCart({ product_id: productId, variant: variant, qty: 1 });
        btn.textContent = I18N.added || '已加入 ✓';
        PF.showToast((I18N.cart_added_toast || '已加入购物车：') + (data.item_name || ''));
        setTimeout(function () { btn.textContent = original; btn.disabled = false; }, 1200);
      } catch (err) {
        btn.textContent = original;
        btn.disabled = false;
        PF.showToast(err.message || I18N.network_error || '加入购物车失败');
      }
    });
  }

  // Reflect initial URL state in controls; server already rendered the grid.
  syncControls();
})();