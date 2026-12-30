// Story image: the article's own photograph as a 4:5 card in the house social style.
(() => {
  const hero = document.querySelector('.article-longform-hero-img');
  if (!hero || new URL(hero.src, location.href).origin !== location.origin) return;
  const text = selector => document.querySelector(selector)?.textContent.trim().replace(/\s+/g,' ') || '';
  const title = text('.article-longform-title');
  if (!title) return;
  const tools = document.createElement('div');
  tools.className = 'edition-tools';
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = 'Save story image';
  tools.append(button);
  document.querySelector('.article-body')?.before(tools);
  // App builds before 5001 lack the photo library permission; saving an image would close the app.
  const shell = window.Capacitor;
  if (shell && shell.isNativePlatform && shell.isNativePlatform()) {
    tools.hidden = true;
    const info = shell.Plugins && shell.Plugins.App && shell.Plugins.App.getInfo;
    if (info) shell.Plugins.App.getInfo().then(i => { if (Number(i.build) >= 5001) tools.hidden = false; }).catch(() => {});
  }

  const W = 1080, H = 1350, FI = 54, MM = 96;
  const RED = '#e23e44', WHITE = '#ffffff', SOFT = '#dcd6d0';
  // The site maps roman Playfair to Georgia and Inter to Arial; the card uses the real faces, as on social.
  const SERIF = '"MT Card Serif", Georgia, serif', SANS = '"MT Card Sans", Arial, sans-serif';
  async function face(alias, family, style, weight) {
    const css = await (await fetch(`https://fonts.googleapis.com/css2?family=${family}:${style === 'italic' ? 'ital,wght@1,' : 'wght@'}${weight}&display=block`)).text();
    const urls = [...css.matchAll(/\/\* latin \*\/[^}]*?url\(([^)]+)\)/g)].map(m => m[1]);
    const url = urls[0] || (css.match(/url\(([^)]+)\)/) || [])[1];
    if (!url) return;
    const f = new FontFace(alias, `url(${url})`, { style, weight: String(weight) });
    document.fonts.add(await f.load());
  }
  let fontsReady;
  const loadFonts = () => fontsReady ||= Promise.allSettled([
    face('MT Card Serif', 'Playfair+Display', 'normal', 400),
    face('MT Card Serif', 'Playfair+Display', 'italic', 400),
    face('MT Card Sans', 'Inter', 'normal', 400),
    face('MT Card Sans', 'Inter', 'normal', 500),
  ]);

  function wrap(ctx, value, width) {
    const lines = [];
    for (const word of value.split(' ')) {
      const last = lines.length - 1;
      if (last < 0 || ctx.measureText(lines[last] + ' ' + word).width > width) lines.push(word);
      else lines[last] += ' ' + word;
    }
    return lines;
  }

  function cover(ctx, img, w, h, fy) {
    const s = Math.max(w / img.naturalWidth, h / img.naturalHeight);
    const dw = img.naturalWidth * s, dh = img.naturalHeight * s;
    ctx.drawImage(img, (w - dw) / 2, Math.min(0, Math.max(h - dh, h * fy - dh * fy)), dw, dh);
  }

  // Drawn ahead of the tap: phones only open the share sheet straight from a tap.
  let made;
  const name = location.pathname.split('/').pop().replace(/\.html$/, '') + '.jpg';
  let ready = null;
  const make = () => made ||= draw().then(f => (ready = f)).catch(e => { made = null; throw e; });

  async function draw() {
    await loadFonts();
    const img = new Image();
    img.src = hero.src;  // the full-size photograph, not the phone crop
    await img.decode();
    const canvas = document.createElement('canvas');
    canvas.width = W; canvas.height = H;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#111'; ctx.fillRect(0, 0, W, H);
    cover(ctx, img, W, H, 0.4);

    // Headline block, measured first so the shade sits under it.
    const tag = text('.article-longform-tag').split('·').pop().trim();
    const partner = text('.article-partner-line');
    let size = 76, lines;
    do { ctx.font = `400 ${size}px ${SERIF}`; lines = wrap(ctx, title, W - 2 * MM); size -= 2; }
    while (lines.length * size * 1.1 > 330 && size > 40);
    size += 2;
    const lh = Math.round(size * 1.1);
    const yEnd = H - 150 - (partner ? 44 : 0);
    let y = yEnd - lines.length * lh;
    const top = Math.max(0, y - (tag ? 130 : 60) - 200);
    const g = ctx.createLinearGradient(0, top, 0, H);
    g.addColorStop(0, 'rgba(0,0,0,0)');
    g.addColorStop(0.35, 'rgba(0,0,0,0.5)');
    g.addColorStop(1, 'rgba(0,0,0,0.62)');
    ctx.fillStyle = g; ctx.fillRect(0, top, W, H - top);
    const t = ctx.createLinearGradient(0, 0, 0, 200);
    t.addColorStop(0, 'rgba(0,0,0,0.45)'); t.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = t; ctx.fillRect(0, 0, W, 200);

    ctx.textBaseline = 'top'; ctx.textAlign = 'left';
    if (tag) { ctx.font = `400 30px ${SERIF}`; ctx.fillStyle = WHITE; ctx.fillText(tag, MM, y - 54); }
    ctx.font = `400 ${size}px ${SERIF}`; ctx.fillStyle = WHITE;
    for (const line of lines) { ctx.fillText(line, MM, y); y += lh; }
    if (partner) {
      ctx.font = `400 24px ${SANS}`; ctx.fillStyle = SOFT;
      ctx.fillText(partner, MM, y + 14, W - 2 * MM);
    }
    const credit = text('.article-longform-credit').replace(/^.*?Photo:\s*/i, '');
    if (credit) {
      ctx.font = `400 17px ${SANS}`; ctx.fillStyle = SOFT; ctx.textAlign = 'right';
      ctx.fillText(credit, W - MM, H - 92, W - 2 * MM);
    }

    // Red hairline frame: wordmark in the top rule, web address in the bottom rule.
    ctx.strokeStyle = RED; ctx.lineWidth = 2; ctx.fillStyle = WHITE;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    const rule = (yy, label, font) => {
      ctx.font = font;
      const half = ctx.measureText(label).width / 2 + 26;
      ctx.beginPath();
      ctx.moveTo(FI, yy); ctx.lineTo(W / 2 - half, yy);
      ctx.moveTo(W / 2 + half, yy); ctx.lineTo(W - FI, yy);
      ctx.stroke();
      ctx.fillText(label, W / 2, yy);
    };
    rule(FI, 'The Mutapa Times', `italic 400 44px ${SERIF}`);
    rule(H - FI, 'mutapatimes.com', `500 32px ${SANS}`);
    ctx.beginPath();
    ctx.moveTo(FI, FI); ctx.lineTo(FI, H - FI);
    ctx.moveTo(W - FI - 1, FI); ctx.lineTo(W - FI - 1, H - FI);
    ctx.stroke();

    const blob = await new Promise((ok, no) => canvas.toBlob(b => b ? ok(b) : no(new Error('blob')), 'image/jpeg', 0.92));
    return new File([blob], name, { type: 'image/jpeg' });
  }

  // Full-screen image: press and hold to save, where sharing files is not possible.
  function show(file) {
    const url = URL.createObjectURL(file);
    const box = document.createElement('div');
    box.className = 'edition-sheet';
    box.innerHTML = '<img alt=""><button type="button">Close</button>';
    box.querySelector('img').src = url;
    const close = () => { box.remove(); URL.revokeObjectURL(url); };
    box.querySelector('button').onclick = close;
    box.onclick = e => { if (e.target === box) close(); };
    document.body.append(box);
  }

  function download(file) {
    const link = document.createElement('a');
    link.download = name;
    link.href = URL.createObjectURL(file);
    document.body.append(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 4000);
  }

  const phone = matchMedia('(pointer: coarse)').matches;
  const cap = window.Capacitor;
  const app = !!(cap && cap.isNativePlatform && cap.isNativePlatform());

  async function deliver(file) {
    if (phone && navigator.canShare?.({ files: [file] })) {
      try { await navigator.share({ files: [file] }); return; }
      catch (e) { if (e && e.name === 'AbortError') return; }
    }
    if (phone || app) show(file); else download(file);
  }

  // Start drawing once the button is near the screen, or on first touch.
  if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); make().catch(() => {}); } }, { rootMargin: '600px' });
    io.observe(button);
  }
  button.addEventListener('pointerdown', () => make().catch(() => {}), { passive: true });

  button.onclick = async () => {
    button.disabled = true;
    try { await deliver(ready || await make()); }  // ready: share is called inside the tap
    catch { button.textContent = 'Image unavailable. Try again'; }
    finally { button.disabled = false; }
  };
})();
