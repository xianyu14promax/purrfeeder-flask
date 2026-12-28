(function () {
  'use strict';

  const loginPanel = document.getElementById('panelLogin');
  const registerPanel = document.getElementById('panelRegister');
  const authTitle = document.getElementById('authTitle');
  const tabLogin = document.getElementById('tabLogin');
  const tabRegister = document.getElementById('tabRegister');
  if (!loginPanel || !registerPanel) return;

  function switchAuth(mode) {
    const login = mode !== 'register';
    tabLogin.classList.toggle('active', login);
    tabRegister.classList.toggle('active', !login);
    tabLogin.setAttribute('aria-selected', login ? 'true' : 'false');
    tabRegister.setAttribute('aria-selected', login ? 'false' : 'true');
    loginPanel.hidden = !login;
    registerPanel.hidden = login;
    if (authTitle) authTitle.textContent = login ? '登录您的账户' : '创建新账户';
    const msgL = document.getElementById('loginMsg');
    const msgR = document.getElementById('regMsg');
    if (msgL) msgL.textContent = '';
    if (msgR) msgR.textContent = '';
  }

  document.querySelectorAll('[data-auth-tab]').forEach(function (btn) {
    btn.addEventListener('click', function () { switchAuth(btn.dataset.authTab); });
  });
  document.querySelectorAll('[data-auth-link]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      e.preventDefault();
      switchAuth(a.dataset.authLink);
    });
  });
  if (window.location.hash === '#register') switchAuth('register');

  const demoFill = document.getElementById('demoFill');
  if (demoFill) {
    demoFill.addEventListener('click', function () {
      document.getElementById('zh').value = 'admin';
      document.getElementById('mm').value = '123456';
      PF.showToast('已填入演示账号，点击登录即可');
    });
  }

  const nextUrl = window.PF_NEXT_URL || '';
  function goNext() {
    window.location.href = nextUrl || '/account';
  }

  const loginForm = document.getElementById('loginForm');
  if (loginForm) {
    loginForm.addEventListener('submit', async function (e) {
      e.preventDefault();
      const account = document.getElementById('zh').value.trim();
      const password = document.getElementById('mm').value;
      const msg = document.getElementById('loginMsg');
      const btn = document.getElementById('loginSubmit');
      msg.className = 'form-msg';
      msg.textContent = '';
      if (!account || !password) {
        msg.textContent = '请输入账号和密码';
        return;
      }
      btn.disabled = true;
      const original = btn.textContent;
      btn.textContent = '登录中…';
      try {
        await PF.api('/api/auth/login', { method: 'POST', body: { account: account, password: password } });
        PF.track('login', { account: account });
        window.location.href = nextUrl || '/account';
      } catch (err) {
        msg.textContent = err.message || '账号或者密码不正确';
        btn.disabled = false;
        btn.textContent = original;
      }
    });
  }

  const registerForm = document.getElementById('registerForm');
  if (registerForm) {
    registerForm.addEventListener('submit', async function (e) {
      e.preventDefault();
      const name = document.getElementById('regName').value.trim();
      const email = document.getElementById('regEmail').value.trim();
      const pwd = document.getElementById('regPwd').value;
      const pwd2 = document.getElementById('regPwd2').value;
      const agree = document.getElementById('regAgree').checked;
      const msg = document.getElementById('regMsg');
      const btn = document.getElementById('registerSubmit');
      msg.className = 'reg-msg';
      msg.textContent = '';
      if (!name) { msg.textContent = '请填写昵称'; return; }
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { msg.textContent = '请输入有效的邮箱地址'; return; }
      if (pwd.length < 6) { msg.textContent = '密码至少 6 位'; return; }
      if (pwd !== pwd2) { msg.textContent = '两次输入的密码不一致'; return; }
      if (!agree) { msg.textContent = '请先阅读并同意服务条款与隐私政策'; return; }
      btn.disabled = true;
      const original = btn.textContent;
      btn.textContent = '创建中…';
      try {
        await PF.api('/api/auth/register', { method: 'POST', body: { name: name, email: email, password: pwd } });
        PF.track('register', { email: email });
        window.location.href = nextUrl || '/account';
      } catch (err) {
        msg.textContent = err.message || '注册失败';
        btn.disabled = false;
        btn.textContent = original;
      }
    });
  }

  const forgotBtn = document.getElementById('forgotBtn');
  if (forgotBtn) {
    forgotBtn.addEventListener('click', async function () {
      const account = document.getElementById('zh').value.trim();
      const msg = document.getElementById('loginMsg');
      if (!account) {
        msg.textContent = '请先输入要找回的账号或邮箱';
        document.getElementById('zh').focus();
        return;
      }
      try {
        const data = await PF.api('/api/auth/forgot', { method: 'POST', body: { account: account } });
        msg.className = 'form-msg ok';
        msg.textContent = data.message || '已发送找回提示';
        PF.showToast(data.message || '已发送找回提示', 2800);
      } catch (err) {
        msg.className = 'form-msg';
        msg.textContent = err.message || '账号不存在';
      }
    });
  }

  document.querySelectorAll('[data-social]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      PF.showToast(btn.dataset.social + ' 登录未配置 OAuth，请使用账号密码登录（演示账号 admin / 123456）', 2800);
    });
  });
})();