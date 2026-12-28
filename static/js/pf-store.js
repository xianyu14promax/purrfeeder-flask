(function () {
  'use strict';

  const BOOT = window.PF_BOOTSTRAP || {};
  const state = {
    user: BOOT.user || null,
    cart: BOOT.cart || { items: [], count: 0, subtotal: 0, discount: 0, total: 0, coupon: null },
    subscription: BOOT.subscription || null,
    prefs: BOOT.prefs || { privacy_mode: true, pay_pref: 'paypal', cookie_choice: '' },
    lang: BOOT.lang || 'zh',
  };

  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function money(v) {
    return '$' + (Math.round(Number(v || 0) * 100) / 100).toFixed(2);
  }

  async function api(url, options) {
    options = options || {};
    const opts = {
      method: options.method || 'GET',
      credentials: 'same-origin',
      headers: Object.assign({ 'Accept': 'application/json' }, options.headers || {}),
    };
    if (options.body !== undefined) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = typeof options.body === 'string' ? options.body : JSON.stringify(options.body);
    }
    const res = await fetch(url, opts);
    let data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (!res.ok || (data && data.ok === false)) {
      const msg = (data && data.error) || ('请求失败（' + res.status + '）');
      const err = new Error(msg);
      err.status = res.status;
      throw err;
    }
    return data || { ok: true };
  }

  let toastTimer = null;
  function showToast(msg, ms) {
    const toast = document.getElementById('toast');
    if (!toast) return;
    toast.textContent = msg;
    toast.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toast.classList.remove('show'); }, ms || 2100);
  }

  function setCart(cart) {
    if (!cart) return;
    state.cart = cart;
    syncCartUI();
  }

  function syncCartUI() {
    const count = state.cart.count || 0;
    document.querySelectorAll('#cartCount, #cartBadge, .cart-count').forEach(function (el) {
      el.textContent = count;
      el.style.display = count > 0 ? '' : 'none';
    });
  }

  function lineKey(id, variant) {
    return String(id) + '|' + (variant || '');
  }

  function getCart() {
    return (state.cart.items || []).map(function (it) {
      return {
        id: it.product_id,
        cart_item_id: it.id,
        name: it.name,
        variant: it.variant,
        price: it.price,
        img: it.img,
        img_url: it.img_url,
        qty: it.qty,
        key: lineKey(it.product_id, it.variant),
      };
    });
  }

  async function addToCart(item) {
    const payload = {
      product_id: item.product_id || item.id,
      variant: item.variant || '',
      qty: item.qty || 1,
    };
    const data = await api('/api/cart/items', { method: 'POST', body: payload });
    setCart(data.cart);
    const added = (data.cart.items || []).find(function (it) {
      return Number(it.product_id) === Number(payload.product_id) && (it.variant || '') === (payload.variant || '');
    });
    window.dispatchEvent(new CustomEvent('pf:cart-change', { detail: data.cart }));
    return { cart: data.cart, item_name: added ? added.name : '' };
  }

  function resolveCartItem(key) {
    const items = state.cart.items || [];
    if (typeof key === 'number') {
      return items.find(function (it) { return it.id === key; }) || null;
    }
    const s = String(key || '');
    if (s.indexOf('|') >= 0) {
      const parts = s.split('|');
      const pid = Number(parts[0]);
      const variant = parts.slice(1).join('|');
      return items.find(function (it) {
        return Number(it.product_id) === pid && (it.variant || '') === variant;
      }) || null;
    }
    return items.find(function (it) { return it.id === Number(s); }) || null;
  }

  async function setQty(key, qty) {
    const item = resolveCartItem(key);
    if (!item) throw new Error('购物车商品不存在');
    const data = await api('/api/cart/items/' + item.id, { method: 'PATCH', body: { qty: qty } });
    setCart(data.cart);
    window.dispatchEvent(new CustomEvent('pf:cart-change', { detail: data.cart }));
    return data.cart;
  }

  async function removeLine(key) {
    const item = resolveCartItem(key);
    if (!item) return state.cart;
    const data = await api('/api/cart/items/' + item.id, { method: 'DELETE' });
    setCart(data.cart);
    window.dispatchEvent(new CustomEvent('pf:cart-change', { detail: data.cart }));
    return data.cart;
  }

  async function clearCart() {
    const items = (state.cart.items || []).slice();
    for (const it of items) {
      await api('/api/cart/items/' + it.id, { method: 'DELETE' });
    }
    setCart({ items: [], count: 0, item_count: 0, subtotal: 0, discount: 0, total: 0, coupon: null, coupon_code: '' });
    window.dispatchEvent(new CustomEvent('pf:cart-change', { detail: state.cart }));
  }

  function isSubscribed() {
    return !!(state.subscription && state.subscription.active);
  }

  async function subscribe(email) {
    const data = await api('/api/newsletter', { method: 'POST', body: { email: email } });
    state.subscription = data.subscription;
    return data.subscription;
  }

  async function unsubscribe(email) {
    await api('/api/newsletter', { method: 'DELETE', body: { email: email || (state.user && state.user.email) || '' } });
    state.subscription = null;
    return true;
  }

  function track(event, params) {
    try {
      fetch('/api/track', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ event: event, params: params || {} }),
        keepalive: true,
      }).catch(function () {});
    } catch (e) { /* ignore */ }
  }

  function cookieConsentMarkup() {
    return '<div class="cookie-card" role="dialog" aria-modal="false" aria-labelledby="cookieTitle">' +
      '<div class="cookie-copy"><strong id="cookieTitle">我们重视你的隐私</strong>' +
      '<p>我们使用 Cookie 来记住购物车、分析流量并改善体验。你可以接受全部 Cookie，或只保留网站运行所必需的必要 Cookie。</p></div>' +
      '<div class="cookie-actions">' +
        '<button type="button" class="cookie-btn ghost" data-cookie="essential">仅必要</button>' +
        '<button type="button" class="cookie-btn primary" data-cookie="all">全部接受</button>' +
        '<a class="cookie-link" href="/policy#cookies">隐私政策</a>' +
      '</div></div>';
  }

  function openCookieConsent(force) {
    const choice = state.prefs.cookie_choice || '';
    if (!force && choice) return;
    let banner = document.getElementById('cookieBanner');
    if (!banner) {
      banner = document.createElement('div');
      banner.id = 'cookieBanner';
      banner.className = 'cookie-banner';
      banner.innerHTML = cookieConsentMarkup();
      document.body.appendChild(banner);
      banner.addEventListener('click', async function (e) {
        const btn = e.target.closest('[data-cookie]');
        if (!btn) return;
        const val = btn.dataset.cookie;
        try {
          const data = await api('/api/preferences', { method: 'PUT', body: { cookie_choice: val } });
          state.prefs = data.prefs || state.prefs;
          banner.remove();
          showToast(val === 'all' ? '已接受全部 Cookie' : '已保存：仅必要 Cookie');
        } catch (err) {
          showToast(err.message || '保存失败');
        }
      });
    }
    banner.style.display = '';
    // Re-bind is harmless because old element was removed; a fresh element gets fresh listener.
    if (!banner.dataset.bound) {
      banner.dataset.bound = '1';
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    syncCartUI();
    var header = document.querySelector('.site-header');
    var menuBtn = document.querySelector('.menu-btn');
    var nav = document.querySelector('.main-nav');
    if (header && menuBtn && nav) {
      menuBtn.addEventListener('click', function () {
        var open = nav.classList.toggle('open');
        menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
      document.addEventListener('click', function (e) {
        if (window.innerWidth <= 760 && !header.contains(e.target)) {
          nav.classList.remove('open');
          menuBtn.setAttribute('aria-expanded', 'false');
        }
      });
      document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
          nav.classList.remove('open');
          menuBtn.setAttribute('aria-expanded', 'false');
        }
      });
    }
    // Cookie banner only for guests who haven't chosen yet.
    if (!state.user && !state.prefs.cookie_choice) {
      setTimeout(function () { openCookieConsent(false); }, 700);
    }
  });

  window.PF = {
    api: api,
    esc: esc,
    money: money,
    showToast: showToast,
    lineKey: lineKey,
    getCart: getCart,
    addToCart: addToCart,
    setQty: setQty,
    removeLine: removeLine,
    clearCart: clearCart,
    isSubscribed: isSubscribed,
    subscribe: subscribe,
    unsubscribe: unsubscribe,
    track: track,
    openCookieConsent: openCookieConsent,
    getState: function () { return state; },
    setCart: setCart,
  };
})();