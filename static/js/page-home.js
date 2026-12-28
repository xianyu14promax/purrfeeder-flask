(function () {
  'use strict';

  const grid = document.getElementById('productGrid');
  if (grid) {
    grid.addEventListener('click', async function (e) {
      const btn = e.target.closest('.add-cart');
      if (!btn || btn.disabled) return;
      const original = btn.textContent;
      btn.disabled = true;
      btn.textContent = '…';
      try {
        const data = await PF.addToCart({
          product_id: Number(btn.dataset.productId),
          variant: btn.dataset.variant || '',
          qty: 1,
        });
        PF.showToast('已加入购物车：' + (data.item_name || '商品'));
        btn.textContent = '已加入 ✓';
        setTimeout(function () { btn.textContent = original; btn.disabled = false; }, 1200);
      } catch (err) {
        btn.textContent = original;
        btn.disabled = false;
        PF.showToast(err.message || '加入购物车失败');
      }
    });
  }

  /* ---------- KOL 实测弹层（原来只有 toast，现在打开可关闭卡片） ---------- */
  const kolButtons = document.querySelectorAll('.kol-media');
  let dialog = null;
  function closeDialog() {
    if (dialog) { dialog.remove(); dialog = null; }
  }
  function openDialog(btn) {
    closeDialog();
    dialog = document.createElement('div');
    dialog.className = 'kol-dialog-backdrop';
    dialog.innerHTML = '<div class="kol-dialog" role="dialog" aria-modal="true" aria-label="' + PF.esc(btn.dataset.title || '实测说明') + '">' +
      '<button type="button" class="kol-dialog-close" aria-label="关闭">×</button>' +
      '<span class="kol-dialog-eyebrow">KOL 实测摘要</span>' +
      '<h3>' + PF.esc(btn.dataset.title || '实测视频') + '</h3>' +
      '<p>“' + PF.esc(btn.dataset.quote || '') + '”</p>' +
      '<p class="kol-dialog-note">当前为课程演示站：已记录播放事件，完整视频素材尚未接入。</p>' +
      '<button type="button" class="btn-primary kol-dialog-ok">知道了</button>' +
    '</div>';
    document.body.appendChild(dialog);
    dialog.addEventListener('click', function (e) {
      if (e.target === dialog || e.target.closest('.kol-dialog-close') || e.target.closest('.kol-dialog-ok')) {
        closeDialog();
      }
    });
  }
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeDialog();
  });
  kolButtons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      PF.track('kol_video_play', { kol: btn.dataset.kol });
      openDialog(btn);
    });
  });

  /* ---------- 邮件订阅（后端数据库） ---------- */
  const nlForm = document.getElementById('newsletterForm');
  const nlEmail = document.getElementById('newsletterEmail');
  const nlMsg = document.getElementById('newsletterMsg');
  const nlBtn = document.getElementById('newsletterBtn');
  if (nlForm) {
    nlForm.addEventListener('submit', async function (e) {
      e.preventDefault();
      const email = nlEmail.value.trim();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        nlMsg.textContent = '请输入有效的邮箱地址，例如 name@example.com';
        nlMsg.className = 'newsletter-msg err';
        nlEmail.focus();
        return;
      }
      nlBtn.disabled = true;
      const original = nlBtn.textContent;
      nlBtn.textContent = '提交中…';
      try {
        const sub = await PF.subscribe(email);
        nlMsg.textContent = '订阅成功！通知邮箱：' + sub.email;
        nlMsg.className = 'newsletter-msg ok';
        nlBtn.textContent = '已订阅 ✓';
        PF.showToast('订阅成功');
      } catch (err) {
        nlMsg.textContent = err.message || '订阅失败，请稍后重试';
        nlMsg.className = 'newsletter-msg err';
        nlBtn.textContent = original;
      } finally {
        nlBtn.disabled = false;
      }
    });
  }
})();