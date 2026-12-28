(function () {
  'use strict';

  const root = document.getElementById('productDetail');
  if (!root) return;
  const productId = Number(root.dataset.productId);
  const addBtn = document.getElementById('addCart');
  const buyBtn = document.getElementById('buyNow');
  const heroImg = document.getElementById('heroImg');
  const galleryVideoCta = document.getElementById('galleryVideoCta');
  const thumbs = document.getElementById('thumbs');

  const buyCard = document.getElementById('buyCard');
  let chosen = {
    color: (buyCard && buyCard.dataset.defaultColor) || '',
    size: (buyCard && buyCard.dataset.defaultSize) || '',
  };

  if (thumbs && heroImg) {
    thumbs.addEventListener('click', function (e) {
      const btn = e.target.closest('.thumb');
      if (!btn) return;
      heroImg.src = btn.dataset.src;
      thumbs.querySelectorAll('.thumb').forEach(function (t) {
        t.classList.toggle('active', t === btn);
      });
      if (galleryVideoCta) galleryVideoCta.hidden = !btn.dataset.video;
    });
  }

  document.querySelectorAll('.opt-color').forEach(function (b) {
    b.addEventListener('click', function () {
      document.querySelectorAll('.opt-color').forEach(function (x) {
        const on = x === b;
        x.classList.toggle('active', on);
        x.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      chosen.color = b.dataset.color || '';
    });
  });
  document.querySelectorAll('.opt-size').forEach(function (b) {
    b.addEventListener('click', function () {
      document.querySelectorAll('.opt-size').forEach(function (x) {
        const on = x === b;
        x.classList.toggle('active', on);
        x.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      chosen.size = b.dataset.size || '';
    });
  });

  function variantLabel() {
    if (chosen.color && chosen.size) return chosen.color + ' · ' + chosen.size;
    return chosen.size || chosen.color || '';
  }

  async function addCurrent() {
    const data = await PF.addToCart({ product_id: productId, variant: variantLabel(), qty: 1 });
    return data;
  }

  if (addBtn) {
    addBtn.addEventListener('click', async function () {
      if (addBtn.disabled) return;
      const original = addBtn.textContent;
      addBtn.disabled = true;
      addBtn.textContent = '…';
      try {
        await addCurrent();
        const label = variantLabel();
        PF.showToast('已加入购物车：' + (label || '商品'));
        PF.track('detail_add_cart', { product_id: productId, variant: label });
        addBtn.textContent = '已加入 ✓';
        setTimeout(function () { addBtn.textContent = original; addBtn.disabled = false; }, 1000);
      } catch (err) {
        addBtn.disabled = false;
        addBtn.textContent = original;
        PF.showToast(err.message || '加入购物车失败');
      }
    });
  }

  if (buyBtn) {
    buyBtn.addEventListener('click', async function () {
      if (buyBtn.disabled) return;
      buyBtn.disabled = true;
      try {
        await addCurrent();
        PF.track('buy_now_click', { product_id: productId, variant: variantLabel() });
        window.location.href = '/cart';
      } catch (err) {
        buyBtn.disabled = false;
        PF.showToast(err.message || '操作失败');
      }
    });
  }

  document.querySelectorAll('.addon').forEach(function (b) {
    b.addEventListener('click', async function () {
      if (b.disabled) return;
      b.disabled = true;
      try {
        const data = await PF.addToCart({
          product_id: Number(b.dataset.productId),
          variant: b.dataset.variant || '加价购',
          qty: 1,
        });
        PF.showToast('已加入购物车：' + (b.dataset.name || data.item_name || '配件'));
        PF.track('detail_addon_add', { product_id: b.dataset.productId });
      } catch (err) {
        PF.showToast(err.message || '加入购物车失败');
      } finally {
        b.disabled = false;
      }
    });
  });

  if (window.PF && typeof PF.track === 'function') {
    PF.track('detail_view', { product_id: productId });
  }

  /* ---------- 演示播放器（防卡粮 / 易清洗 / App 操作） ---------- */
  function runClip(cfg) {
    const stage = cfg.stage;
    if (!stage || !cfg.button || stage.classList.contains('playing')) return;
    stage.classList.add('playing');
    cfg.button.disabled = true;
    const label = cfg.button.querySelector('.lbl');
    if (label) label.textContent = cfg.playingLabel || '演示中…';
    PF.track(cfg.event, { product_id: productId });
    const started = performance.now();
    cfg.status.textContent = cfg.steps[0];
    if (cfg.bar) cfg.bar.style.width = '0%';
    clearInterval(stage._clipTimer);
    stage._clipTimer = setInterval(function () {
      const p = Math.min(1, (performance.now() - started) / cfg.duration);
      if (cfg.bar) cfg.bar.style.width = (p * 100) + '%';
      const idx = Math.min(cfg.steps.length - 1, Math.floor(p * cfg.steps.length));
      cfg.status.textContent = cfg.steps[idx];
      if (cfg.onStep) cfg.onStep(idx);
      if (p >= 1) {
        clearInterval(stage._clipTimer);
        stage.classList.remove('playing');
        cfg.button.disabled = false;
        if (label) label.textContent = cfg.doneLabel || '重播演示';
        cfg.status.textContent = cfg.finalText;
      }
    }, 80);
  }

  const kibbleStage = document.getElementById('kibbleStage');
  const kibbleBtn = document.getElementById('kibblePlay');
  if (kibbleStage && kibbleBtn) {
    const kibbleCfg = {
      stage: kibbleStage,
      button: kibbleBtn,
      status: document.getElementById('kibbleStatus'),
      bar: document.getElementById('kibbleBar'),
      duration: 4500,
      steps: ['红外感应：检测到宠物靠近', '螺旋出粮：低速推进，不挤压颗粒', '出粮称重：本次出粮 42g'],
      finalText: '演示完成 · 出粮顺畅，未检测到卡粮',
      playingLabel: '慢动作演示中…',
      doneLabel: '重播慢动作',
      event: 'detail_kibble_play',
    };
    kibbleBtn.addEventListener('click', function () { runClip(kibbleCfg); });
    if (galleryVideoCta) {
      galleryVideoCta.addEventListener('click', function () {
        const card = document.getElementById('kibbleDemoCard');
        if (card) card.scrollIntoView({ behavior: 'smooth', block: 'center' });
        setTimeout(function () { runClip(kibbleCfg); }, 380);
      });
    }
  }

  const cleanStage = document.getElementById('cleanStage');
  const cleanBtn = document.getElementById('cleanPlay');
  if (cleanStage && cleanBtn) {
    const cleanCfg = {
      stage: cleanStage,
      button: cleanBtn,
      status: document.getElementById('cleanStatus'),
      duration: 3600,
      steps: ['步骤 1：一键拆下粮仓与食盆', '步骤 2：清水冲洗，无死角', '步骤 3：放入洗碗机，一键完成'],
      finalText: '演示完成 · 支持洗碗机清洗',
      playingLabel: '清洗演示中…',
      doneLabel: '重播清洗演示',
      event: 'detail_clean_play',
    };
    cleanBtn.addEventListener('click', function () { runClip(cleanCfg); });
  }

  const appStage = document.getElementById('appDemo');
  const appPlay = document.getElementById('appPlay');
  if (appStage && appPlay) {
    const appLabels = Array.from(document.querySelectorAll('#appLabels span'));
    const appCfg = {
      stage: appStage,
      button: appPlay,
      status: document.getElementById('appStatus'),
      duration: 4500,
      steps: ['正在演示 <b>多宠数据</b>：每只宠物吃了多少一目了然', '正在演示 <b>喂食计划</b>：按体重和餐次分配', '正在演示 <b>卡粮提醒</b>：出粮异常即时推送'],
      finalText: '演示完成 · 已展示多宠数据、喂食计划、卡粮提醒',
      playingLabel: 'App 演示中…',
      doneLabel: '重播 App 演示',
      event: 'detail_app_play',
      onStep: function (idx) { appLabels.forEach(function (sp, i) { sp.classList.toggle('active', i === idx); }); },
    };
    appPlay.addEventListener('click', function () { runClip(appCfg); });
  }

  /* ---------- 隐私模式开关（持久化到后端会话/账户偏好） ---------- */
  const privacySwitch = document.getElementById('privacySwitch');
  const privacyCard = document.getElementById('privacyCard');
  const privacyLabel = document.getElementById('privacyLabel');
  const privacyDesc = document.getElementById('privacyDesc');
  const psState = document.getElementById('psState');
  const psPreviewText = document.getElementById('psPreviewText');
  const psStatus = document.getElementById('psStatus');
  let privacyOn = privacySwitch ? privacySwitch.getAttribute('aria-checked') === 'true' : true;

  function renderPrivacy() {
    if (!privacySwitch) return;
    privacySwitch.setAttribute('aria-checked', privacyOn ? 'true' : 'false');
    if (privacyCard) privacyCard.classList.toggle('off', !privacyOn);
    if (privacyLabel) privacyLabel.textContent = privacyOn ? '已开启' : '已关闭';
    if (privacyDesc) {
      privacyDesc.textContent = privacyOn
        ? '开启后摄像头仅在本地识别宠物，画面不上传云端；App 只展示进食量等必要数据。'
        : '关闭后画面会上传云端用于多宠识别；你仍可随时在账户的隐私设置中重新开启。';
    }
    if (psState) psState.textContent = privacyOn ? 'ON' : 'OFF';
    if (psPreviewText) psPreviewText.textContent = privacyOn ? '本地识别中' : '云端识别中';
    if (psStatus) psStatus.textContent = privacyOn ? '画面不上传云端' : '云端加密传输中';
  }

  if (privacySwitch) {
    privacySwitch.addEventListener('click', async function () {
      const next = !privacyOn;
      privacySwitch.disabled = true;
      try {
        const data = await PF.api('/api/preferences', { method: 'PUT', body: { privacy_mode: next } });
        privacyOn = !!(data.prefs && data.prefs.privacy_mode);
        PF.track('privacy_mode_toggle', { enabled: privacyOn });
        renderPrivacy();
        PF.showToast(privacyOn ? '隐私模式已开启' : '隐私模式已关闭');
      } catch (err) {
        PF.showToast(err.message || '保存失败');
      } finally {
        privacySwitch.disabled = false;
      }
    });
  }
  renderPrivacy();
})();