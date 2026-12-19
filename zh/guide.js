
'use strict';
const notice = document.querySelector('#notice');
let timer;
for (const button of document.querySelectorAll('[data-copy]')) {
  button.hidden = false;
  button.addEventListener('click', async () => {
    const target = document.getElementById(button.dataset.copy);
    try {
      await navigator.clipboard.writeText(target.innerText);
      notice.textContent = '已复制';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(target);
      const selection = getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      notice.textContent = '请手动复制选中的文字';
    }
    clearTimeout(timer);
    timer = setTimeout(() => notice.textContent = '', 2500);
  });
}
const form = document.getElementById('cost');
if (form) {
  form.addEventListener('submit', e => e.preventDefault());
  form.addEventListener('input', () => {
    const out = document.getElementById('total');
    const values = Array.from(form.querySelectorAll('input'), el => Math.round(Number(el.value) * 100));
    const [rent,deposit,monthly,fee] = values;
    const first = rent + deposit + monthly + fee;
    if (!form.checkValidity() || !Number.isSafeInteger(first)) {
      out.textContent = '请输入有效金额，最多两位小数。';
      return;
    }
    const amount = n => (n / 100).toLocaleString('zh-CN', {minimumFractionDigits:2});
    out.textContent = '首次付款 ' + amount(first) + ' · 以后每月 ' + amount(rent+monthly);
  });
}
