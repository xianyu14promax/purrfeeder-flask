(function () {
  'use strict';

  const $ = function (id) { return document.getElementById(id); };
  const app = $('acctApp');
  const boot = window.PF_BOOTSTRAP || {};
  if (!app || !boot.user) return;

  const user = boot.user;

  /* ---------- 侧栏高亮 ---------- */
  const acctLinks = Array.from(document.querySelectorAll('.acct-nav a'));
  function setActiveByHash() {
    const hash = window.location.hash || '#orders';
    let matched = false;
    acctLinks.forEach(function (a) {
      const on = a.getAttribute('href') === hash;
      a.classList.toggle('active', on);
      if (on) matched = true;
    });
    if (!matched && acctLinks[0]) {
      acctLinks.forEach(function (a) { a.classList.remove('active'); });
      acctLinks[0].classList.add('active');
    }
  }
  acctLinks.forEach(function (a) {
    a.addEventListener('click', function () {
      acctLinks.forEach(function (x) { x.classList.toggle('active', x === a); });
    });
  });
  window.addEventListener('hashchange', setActiveByHash);
  setActiveByHash();

  /* ---------- 退出登录 ---------- */
  const logoutBtn = $('acctLogout');
  if (logoutBtn) {
    logoutBtn.addEventListener('click', async function () {
      logoutBtn.disabled = true;
      try {
        await PF.api('/api/auth/logout', { method: 'POST', body: {} });
        window.location.href = '/';
      } catch (err) {
        logoutBtn.disabled = false;
        PF.showToast(err.message || '退出失败');
      }
    });
  }

  /* ---------- 退换 / 保修申请 ---------- */
  const returnForm = $('returnForm');
  if (returnForm) {
    returnForm.addEventListener('submit', async function (e) {
      e.preventDefault();
      const orderEl = $('returnOrder');
      const typeEl = $('returnType');
      const reasonEl = $('returnReason');
      const orderNo = orderEl.value;
      const reason = reasonEl.value.trim();
      orderEl.classList.toggle('invalid', !orderNo);
      reasonEl.classList.toggle('invalid', reason.length < 4);
      if (!orderNo || reason.length < 4) {
        PF.showToast('请选择订单并填写不少于 4 个字的申请原因');
        if (!orderNo) orderEl.focus(); else reasonEl.focus();
        return;
      }
      const btn = $('returnSubmit');
      btn.disabled = true;
      const original = btn.textContent;
      btn.textContent = '提交中…';
      try {
        const data = await PF.api('/api/returns', {
          method: 'POST',
          body: { order_no: orderNo, type: typeEl.value, reason: reason },
        });
        const r = data['return'];
        const box = $('returnsList');
        const empty = box.querySelector('.acct-empty');
        if (empty) empty.remove();
        box.insertAdjacentHTML('afterbegin',
          '<div class="return-item"><b>' + PF.esc(r.return_no) + '</b> · ' + PF.esc(r.type) +
          ' · <span style="color:var(--ink);font-weight:700">' + PF.esc(r.status) + '</span><br>' +
          '订单 ' + PF.esc(r.order_no || orderNo) + ' · ' + PF.esc((r.created_at || '').slice(0, 16)) + '<br>' +
          '原因：' + PF.esc(r.reason) + '</div>');
        reasonEl.value = '';
        PF.showToast('申请已提交：' + r.return_no);
      } catch (err) {
        PF.showToast(err.message || '提交失败');
      } finally {
        btn.disabled = false;
        btn.textContent = original;
      }
    });
  }

  /* ---------- 地址与支付偏好 ---------- */
  const addressForm = $('acctAddressForm');
  if (addressForm) {
    const ids = ['fName', 'fPhone', 'fEmail', 'fCountry', 'fState', 'fCity', 'fZip', 'fAddr'];
    ids.forEach(function (id) {
      const el = $(id);
      if (el) ['input', 'change'].forEach(function (ev) {
        el.addEventListener(ev, function () { el.classList.remove('invalid'); });
      });
    });
    addressForm.addEventListener('submit', async function (e) {
      e.preventDefault();
      const data = {};
      ids.forEach(function (id) { data[id] = $(id).value.trim(); });
      const msg = $('addressMsg');
      msg.className = 'form-msg';
      msg.textContent = '';
      let firstBad = null;
      ids.forEach(function (id) {
        let ok = !!data[id];
        if (id === 'fEmail') ok = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data[id]);
        if (id === 'fPhone') ok = /^[+\d][\d\s-]{6,}$/.test(data[id]);
        $(id).classList.toggle('invalid', !ok);
        if (!ok && !firstBad) firstBad = $(id);
      });
      if (firstBad) {
        msg.textContent = '请检查带 * 的必填信息（邮箱与电话需格式正确）';
        firstBad.focus();
        return;
      }
      const payEl = addressForm.querySelector('input[name="payPref"]:checked');
      data.pay_pref = payEl ? payEl.value : 'paypal';
      const btn = $('addressSubmit');
      btn.disabled = true;
      const original = btn.textContent;
      btn.textContent = '保存中…';
      try {
        await PF.api('/api/profile', { method: 'PUT', body: data });
        msg.className = 'form-msg ok';
        msg.textContent = '地址与支付偏好已保存';
        PF.showToast('已保存');
      } catch (err) {
        msg.textContent = err.message || '保存失败';
        PF.showToast(err.message || '保存失败');
      } finally {
        btn.disabled = false;
        btn.textContent = original;
      }
    });
  }

  /* ---------- 隐私模式 ---------- */
  const privacySwitch = $('acctPrivacySwitch');
  const privacyLabel = $('acctPrivacyLabel');
  let privacyOn = privacySwitch ? privacySwitch.getAttribute('aria-checked') === 'true' : true;
  function syncPrivacy() {
    if (!privacySwitch) return;
    privacySwitch.setAttribute('aria-checked', privacyOn ? 'true' : 'false');
    if (privacyLabel) privacyLabel.textContent = privacyOn ? '已开启' : '已关闭';
  }
  if (privacySwitch) {
    privacySwitch.addEventListener('click', async function () {
      const next = !privacyOn;
      privacySwitch.disabled = true;
      try {
        const data = await PF.api('/api/preferences', { method: 'PUT', body: { privacy_mode: next } });
        privacyOn = !!(data.prefs && data.prefs.privacy_mode);
        syncPrivacy();
        PF.track('privacy_mode_toggle', { enabled: privacyOn, location: 'account' });
        PF.showToast(privacyOn ? '隐私模式已开启' : '隐私模式已关闭');
      } catch (err) {
        PF.showToast(err.message || '保存失败');
      } finally {
        privacySwitch.disabled = false;
      }
    });
  }
  syncPrivacy();

  /* ---------- 邮件订阅 ---------- */
  const subSwitch = $('acctSubSwitch');
  const subLabel = $('acctSubLabel');
  let subscribed = !!(boot.subscription && boot.subscription.active);
  function syncSub() {
    if (!subSwitch) return;
    subSwitch.setAttribute('aria-checked', subscribed ? 'true' : 'false');
    if (subLabel) subLabel.textContent = subscribed ? '已订阅' : '未订阅';
  }
  if (subSwitch) {
    subSwitch.addEventListener('click', async function () {
      subSwitch.disabled = true;
      try {
        if (subscribed) {
          await PF.unsubscribe(user.email);
          subscribed = false;
          PF.showToast('已取消邮件订阅');
        } else {
          await PF.subscribe(user.email);
          subscribed = true;
          PF.showToast('已订阅：' + user.email);
        }
        syncSub();
      } catch (err) {
        PF.showToast(err.message || '操作失败');
      } finally {
        subSwitch.disabled = false;
      }
    });
  }
  syncSub();

  /* ---------- Cookie 偏好 ---------- */
  const cookieBtn = $('acctCookieBtn');
  if (cookieBtn) {
    cookieBtn.addEventListener('click', function () {
      PF.openCookieConsent(true);
    });
  }
})();