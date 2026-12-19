(() => {
  'use strict';
  if (location.hostname !== 'mutapatimes.com' || !location.pathname.startsWith('/zh/') ||
      window.mtZhAnalytics) return;
  window.mtZhAnalytics = true;

  const key = 'mutapa_zh_analytics';
  const google = 'G-XQPRFK7JTB';
  const metricool = 'dbaabe219f100fc50d8ff7e765f5500d';
  let choice = null;
  try {
    choice = localStorage.getItem(key);
    if (!choice && localStorage.getItem('mutapa_cookie_consent') === '1') choice = 'yes';
  } catch (_) { /* Ask on this page when storage is unavailable. */ }

  function load(src, onload) {
    const script = document.createElement('script');
    script.async = true;
    script.src = src;
    if (onload) script.onload = onload;
    document.head.appendChild(script);
  }

  let started = false;
  function start() {
    if (started) return;
    started = true;
    window.dataLayer = window.dataLayer || [];
    function gtag() { window.dataLayer.push(arguments); }
    gtag('js', new Date());
    gtag('config', google);
    load('https://www.googletagmanager.com/gtag/js?id=' + google);
    load('https://tracker.metricool.com/resources/be.js', () => {
      if (window.beTracker) window.beTracker.t({hash: metricool});
    });
  }

  const panel = document.createElement('section');
  panel.setAttribute('aria-label', '访问统计设置');
  panel.style.cssText = 'position:fixed;bottom:12px;left:12px;right:12px;max-width:580px;margin:auto;z-index:10001;background:#fff;color:#202020;box-shadow:0 3px 28px #0003;border:1px solid #ccc;padding:16px;font:15px/1.6 system-ui;max-height:80vh;overflow:auto';
  panel.innerHTML = '我们希望使用 Google Analytics 和 Metricool 统计访问量和阅读情况。Google Analytics 会使用 Cookie。您可以随时在页脚更改选择。 <a href="/privacy" style="color:#931b20;text-decoration:underline">隐私政策</a><div></div>';
  const settings = document.createElement('button');
  settings.type = 'button';
  settings.textContent = '访问统计设置';
  settings.style.cssText = 'display:block;margin:8px auto;padding:8px 12px;background:transparent;color:inherit;font:14px system-ui;border:0;cursor:pointer;text-decoration:underline';
  settings.onclick = () => { panel.hidden = false; panel.querySelector('button').focus(); };
  (document.querySelector('footer .atlantic-foot-inner') || document.querySelector('footer') || document.body).appendChild(settings);
  for (const [value, label] of [['yes','允许统计'], ['no','拒绝统计']]) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.style.cssText = 'background:white;color:#76151a;border:1px solid currentColor;padding:8px 16px;margin:12px 12px 0 0;cursor:pointer;font:15px system-ui';
    button.onclick = () => {
      let saved = false;
      try { localStorage.setItem(key, value); saved = true; } catch (_) {}
      panel.hidden = true;
      if (value === 'yes') start();
      else if (started) {
        window['ga-disable-' + google] = true;
        if (saved) location.reload();
      }
    };
    panel.querySelector('div').appendChild(button);
  }
  panel.hidden = !!choice;
  document.body.appendChild(panel);
  if (choice === 'yes') start();
})();
