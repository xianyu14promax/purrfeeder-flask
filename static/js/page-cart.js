(function () {
  'use strict';

  const $ = function (id) { return document.getElementById(id); };
  const cartList = $('cartList');
  const page = $('cartPage');
  if (!cartList || !page) return;

  let cart = (window.PF_BOOTSTRAP && PF_BOOTSTRAP.cart) || { items: [], count: 0, subtotal: 0, discount: 0, total: 0, coupon: null, coupon_code: '' };
  let selectedPay = (window.PF_BOOTSTRAP && PF_BOOTSTRAP.prefs && PF_BOOTSTRAP.prefs.pay_pref) || 'paypal';
  const money = function (n) { return PF.money(n); };
  const esc = function (s) { return PF.esc(s); };

  function itemsHtml() {
    if (!cart.items.length) {
      return '<div class="cart-empty"><b>购物车还是空的</b>' +
        '<p>把喜欢的喂食器或配件加入购物车，再回来结算。</p>' +
        '<a class="btn-primary" href="/products">去逛逛产品</a></div>';
    }
    return cart.items.map(function (it) {
      return '<article class="cart-item" data-item-id="' + it.id + '">' +
        '<img class="thumb" src="' + esc(it.img_url) + '" alt="' + esc(it.name) + '">' +
        '<div class="item-info">' +
          '<div class="item-name">' + esc(it.name) + '</div>' +
          '<div class="item-variant">' + esc(it.variant || '默认款') + '</div>' +
          '<div class="item-price-row">' +
            '<span class="item-price">' + money(it.line_total) + '</span>' +
            '<div class="qty">' +
              '<input type="number" min="1" max="99" value="' + it.qty + '" aria-label="数量" data-act="qty">' +
              '<button class="qty-btn" type="button" data-act="inc" aria-label="增加数量">+</button>' +
              '<button class="qty-btn" type="button" data-act="dec" aria-label="减少数量">−</button>' +
            '</div>' +
          '</div>' +
        '</div>' +
        '<button class="remove-btn" type="button" data-act="remove" aria-label="删除该商品">' +
          '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6.5h16M9.5 6.5V4.5h5v2M6.5 6.5 7.5 20h9l1-13.5M10 10v6.5M14 10v6.5"/></svg>' +
        '</button>' +
      '</article>';
    }).join('');
  }

  function renderSummary() {
    $('cartTitleCount').textContent = cart.count || 0;
    $('itemCount').textContent = cart.count || 0;
    $('subtotal').textContent = money(cart.subtotal);
    $('totalVal').textContent = money(cart.total);
    const row = $('discountRow');
    if (cart.discount > 0) {
      row.style.display = 'flex';
      $('discountVal').textContent = '-' + money(cart.discount);
    } else {
      row.style.display = 'none';
    }
    const hint = $('couponHint');
    if (cart.coupon) {
      hint.className = 'coupon-hint ok';
      hint.textContent = '已应用 ' + cart.coupon.label;
    } else {
      hint.className = 'coupon-hint';
      hint.textContent = '可用优惠码：PURR10、WELCOME';
    }
    const couponInput = $('couponInput');
    if (couponInput && document.activeElement !== couponInput) couponInput.value = cart.coupon_code || '';
    $('checkoutBtn').disabled = !cart.items.length;
  }

  function renderAll() {
    cartList.innerHTML = itemsHtml();
    renderSummary();
  }

  function setCart(next) {
    if (!next) return;
    cart = next;
    PF.setCart(cart);
    renderAll();
  }

  /* ---------- 数量 / 删除 ---------- */
  async function updateQty(itemId, qty) {
    qty = parseInt(qty, 10);
    if (isNaN(qty) || qty < 1) qty = 1;
    if (qty > 99) qty = 99;
    try {
      const data = await PF.api('/api/cart/items/' + itemId, { method: 'PATCH', body: { qty: qty } });
      setCart(data.cart);
    } catch (err) {
      PF.showToast(err.message || '更新数量失败');
      renderAll();
    }
  }

  cartList.addEventListener('click', async function (e) {
    const btn = e.target.closest('button[data-act]');
    if (!btn) return;
    const itemEl = btn.closest('.cart-item');
    if (!itemEl) return;
    const itemId = Number(itemEl.dataset.itemId);
    const item = cart.items.find(function (x) { return x.id === itemId; });
    if (!item) return;
    const act = btn.dataset.act;
    if (act === 'inc') { btn.disabled = true; await updateQty(itemId, item.qty + 1); }
    if (act === 'dec') { btn.disabled = true; await updateQty(itemId, Math.max(1, item.qty - 1)); }
    if (act === 'remove') {
      btn.disabled = true;
      try {
        const data = await PF.api('/api/cart/items/' + itemId, { method: 'DELETE' });
        setCart(data.cart);
        PF.showToast('已从购物车移除');
      } catch (err) {
        btn.disabled = false;
        PF.showToast(err.message || '删除失败');
      }
    }
  });

  cartList.addEventListener('change', function (e) {
    if (!e.target.matches('input[type="number"]')) return;
    const itemEl = e.target.closest('.cart-item');
    if (!itemEl) return;
    updateQty(Number(itemEl.dataset.itemId), e.target.value);
  });

  /* ---------- 加价购 ---------- */
  document.querySelectorAll('.upsell-add').forEach(function (btn) {
    btn.addEventListener('click', async function () {
      if (btn.disabled) return;
      btn.disabled = true;
      try {
        const data = await PF.api('/api/cart/items', {
          method: 'POST',
          body: { product_id: Number(btn.dataset.productId), variant: btn.dataset.variant || '加价购', qty: 1 },
        });
        setCart(data.cart);
        PF.showToast('已加入购物车：' + (btn.dataset.name || '配件'));
      } catch (err) {
        PF.showToast(err.message || '加购失败');
      } finally {
        btn.disabled = false;
      }
    });
  });

  /* ---------- 优惠码 ---------- */
  let couponTask = null;
  function applyCoupon() {
    if (couponTask) return couponTask;
    couponTask = doApplyCoupon().finally(function () { couponTask = null; });
    return couponTask;
  }
  async function doApplyCoupon() {
    const input = $('couponInput');
    const hint = $('couponHint');
    const raw = input.value.trim().toUpperCase();
    if (!raw) {
      if (!cart.coupon_code) {
        hint.className = 'coupon-hint';
        hint.textContent = '可用优惠码：PURR10、WELCOME';
        return;
      }
      try {
        const data = await PF.api('/api/cart/coupon', { method: 'DELETE' });
        setCart(data.cart);
        input.value = '';
        PF.showToast('优惠码已清除');
      } catch (err) {
        PF.showToast(err.message || '操作失败');
      }
      return;
    }
    if (raw === cart.coupon_code) {
      hint.className = 'coupon-hint ok';
      hint.textContent = '已应用 ' + (cart.coupon ? cart.coupon.label : raw);
      return;
    }
    input.disabled = true;
    try {
      const data = await PF.api('/api/cart/coupon', { method: 'POST', body: { code: raw } });
      setCart(data.cart);
      input.value = data.cart.coupon_code || raw;
      PF.showToast(data.message || '优惠码已生效');
    } catch (err) {
      // 保留用户输入，显示错误但不改动已生效的优惠
      hint.className = 'coupon-hint err';
      hint.textContent = err.message || '优惠码无效';
    } finally {
      input.disabled = false;
    }
  }
  $('couponInput').addEventListener('keydown', function (e) {
    if (e.key === 'Enter') { e.preventDefault(); applyCoupon(); }
  });
  $('couponInput').addEventListener('blur', function () { applyCoupon(); });

  /* ---------- 支付方式 ---------- */
  $('payGrid').addEventListener('click', function (e) {
    const btn = e.target.closest('.pay-option');
    if (!btn) return;
    selectedPay = btn.dataset.pay || 'paypal';
    document.querySelectorAll('.pay-option').forEach(function (b) {
      const on = b === btn;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    PF.api('/api/preferences', { method: 'PUT', body: { pay_pref: selectedPay } }).catch(function () {});
  });

  /* ---------- 提交订单 ---------- */
  const FIELD_IDS = ['fName', 'fPhone', 'fEmail', 'fCountry', 'fState', 'fCity', 'fZip', 'fAddr'];
  function collectFields() {
    const data = {};
    FIELD_IDS.forEach(function (id) { data[id] = $(id).value.trim(); });
    return data;
  }
  function validField(id, value) {
    if (!value) return false;
    if (id === 'fEmail') return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
    if (id === 'fPhone') return /^[+\d][\d\s-]{6,}$/.test(value);
    return true;
  }
  FIELD_IDS.forEach(function (id) {
    const f = $(id);
    f.addEventListener('input', function () { f.classList.remove('invalid'); });
    f.addEventListener('change', function () { f.classList.remove('invalid'); });
  });

  $('checkoutBtn').addEventListener('click', async function () {
    if (!cart.items.length) {
      PF.showToast('购物车是空的，先去挑选商品吧');
      return;
    }
    // 用户输入优惠码后直接点结算时，等待优惠码请求落库后再下单，避免漏掉折扣
    const rawCoupon = $('couponInput').value.trim().toUpperCase();
    if (rawCoupon !== (cart.coupon_code || '')) {
      await applyCoupon();
    }
    const fields = collectFields();
    let firstBad = null;
    FIELD_IDS.forEach(function (id) {
      const bad = !validField(id, fields[id]);
      $(id).classList.toggle('invalid', bad);
      if (bad && !firstBad) firstBad = $(id);
    });
    if (firstBad) {
      $('cartMsg').textContent = '请检查带 * 的必填信息（邮箱与电话需格式正确）';
      PF.showToast('请填写完整的收货信息');
      firstBad.focus();
      return;
    }
    $('cartMsg').textContent = '';
    const btn = $('checkoutBtn');
    btn.disabled = true;
    btn.textContent = '提交中…';
    try {
      const data = await PF.api('/api/orders', {
        method: 'POST',
        body: {
          fName: fields.fName, fPhone: fields.fPhone, fEmail: fields.fEmail,
          fCountry: fields.fCountry, fState: fields.fState, fCity: fields.fCity,
          fZip: fields.fZip, fAddr: fields.fAddr,
          payment_method: selectedPay,
        },
      });
      const order = data.order;
      setCart(data.cart);
      $('orderNo').textContent = order.order_no;
      $('modalTotal').textContent = money(order.total) + ' · ' + order.payment_name;
      $('modalEmailLine').textContent = '订单确认邮件已发送至 ' + order.email + '（演示）';
      $('overlay').classList.add('show');
      PF.track('purchase', { transaction_id: order.order_no, value: order.total, payment_type: order.payment_name });
    } catch (err) {
      $('cartMsg').textContent = err.message || '提交订单失败';
      PF.showToast(err.message || '提交订单失败');
    } finally {
      btn.disabled = !cart.items.length;
      btn.textContent = '去结算';
    }
  });

  /* ---------- 弹窗 ---------- */
  function closeModal(go) {
    $('overlay').classList.remove('show');
    if (go === 'orders') window.location.href = '/account#orders';
    if (go === 'shop') window.location.href = '/products';
  }
  $('modalClose').addEventListener('click', function () { closeModal('shop'); });
  $('modalOk').addEventListener('click', function () { closeModal('orders'); });
  $('overlay').addEventListener('click', function (e) {
    if (e.target === $('overlay')) $('overlay').classList.remove('show');
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') $('overlay').classList.remove('show');
  });

  renderAll();
  if (cart.items.length) {
    PF.track('begin_checkout', { value: cart.subtotal, items: cart.items.length });
  }
})();