/*
 * Editorial template behaviours (pages built with `template: editorial`).
 *   1. Lead image drifts and the headline fades as the page scrolls.
 *   3. .ed-statement: words fill in with scroll progress.
 *   4. .ed-steps: pinned steps, one lit at a time, with a progress rule.
 *   5. .ed-video[data-yt]: full-screen YouTube that plays muted while in
 *      view and pauses out of view; a text control turns sound on.
 * Everything respects prefers-reduced-motion.
 */
(function () {
  'use strict';
  var W = window, D = document;
  var reduce = W.matchMedia && W.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var vh = function () { return W.innerHeight || D.documentElement.clientHeight; };
  var tasks = [];

  // 1. Lead image
  var hero = D.querySelector('.article-longform-hero');
  if (hero) {
    var cue = D.createElement('span');
    cue.className = 'ed-cue';
    cue.setAttribute('aria-hidden', 'true');
    hero.appendChild(cue);
  }
  if (hero && !reduce) {
    var img = hero.querySelector('.article-longform-hero-img');
    var inner = hero.querySelector('.article-longform-hero-inner');
    tasks.push(function () {
      var y = W.scrollY, h = hero.offsetHeight;
      if (y > h * 1.2) return;
      if (img) img.style.transform = 'translate3d(0,' + (y * 0.32).toFixed(1) + 'px,0) scale(' + (1 + y / h * 0.06).toFixed(4) + ')';
      if (inner) {
        var k = Math.min(1, y / (h * 0.55));
        inner.style.opacity = (1 - k).toFixed(3);
        inner.style.transform = 'translate3d(0,' + (-y * 0.12).toFixed(1) + 'px,0)';
      }
      cue.style.opacity = y > 40 ? '0' : '';
    });
  }

  // 3. Statement: split into words, light them with scroll
  [].forEach.call(D.querySelectorAll('.ed-statement p'), function (p) {
    var words = p.textContent.trim().split(/\s+/);
    p.innerHTML = '';
    var spans = words.map(function (w, i) {
      var s = D.createElement('span');
      s.className = 'w';
      s.textContent = w;
      p.appendChild(s);
      if (i < words.length - 1) p.appendChild(D.createTextNode(' '));
      return s;
    });
    if (reduce) { spans.forEach(function (s) { s.classList.add('on'); }); return; }
    var band = p.closest('.ed-statement');
    tasks.push(function () {
      var r = band.getBoundingClientRect();
      var prog = (vh() * 0.85 - r.top) / (r.height * 0.75);
      var n = Math.round(Math.max(0, Math.min(1, prog)) * spans.length);
      spans.forEach(function (s, i) { s.classList.toggle('on', i < n); });
    });
  });

  // 4. Pinned steps
  [].forEach.call(D.querySelectorAll('.ed-steps'), function (box) {
    var steps = [].slice.call(box.querySelectorAll('.ed-step'));
    var bar = box.querySelector('.ed-steps-bar');
    if (reduce) { steps.forEach(function (s) { s.classList.add('on'); }); return; }
    tasks.push(function () {
      var r = box.getBoundingClientRect();
      var span = r.height - vh();
      var prog = span > 0 ? Math.max(0, Math.min(1, -r.top / span)) : 1;
      var idx = Math.min(steps.length - 1, Math.floor(prog * steps.length * 0.999));
      steps.forEach(function (s, i) { s.classList.toggle('on', i <= idx); });
      if (bar) bar.style.transform = 'scaleX(' + prog.toFixed(3) + ')';
    });
  });

  // 5. Full-screen video
  [].forEach.call(D.querySelectorAll('.ed-video[data-yt]'), function (box) {
    var id = box.getAttribute('data-yt');
    var frame = box.querySelector('.ed-video-frame');
    var btn = box.querySelector('.ed-video-sound');
    var iframe = null, muted = true, playing = false;
    function cmd(func, args) {
      if (iframe && iframe.contentWindow) {
        iframe.contentWindow.postMessage(JSON.stringify({ event: 'command', func: func, args: args || [] }), '*');
      }
    }
    function load() {
      if (iframe) return;
      iframe = D.createElement('iframe');
      iframe.title = box.getAttribute('data-title') || 'Video';
      iframe.allow = 'autoplay; encrypted-media; picture-in-picture';
      iframe.setAttribute('referrerpolicy', 'strict-origin-when-cross-origin');
      iframe.src = 'https://www.youtube-nocookie.com/embed/' + id +
        '?autoplay=1&mute=1&loop=1&playlist=' + id +
        '&controls=0&playsinline=1&rel=0&modestbranding=1&iv_load_policy=3&enablejsapi=1&origin=' +
        encodeURIComponent(location.origin);
      frame.appendChild(iframe);
      iframe.addEventListener('load', function () {
        setTimeout(function () { box.classList.add('is-playing'); }, 900);
      });
    }
    function play() { if (!iframe) load(); else cmd('playVideo'); playing = true; }
    function pause() { if (iframe) cmd('pauseVideo'); playing = false; }
    if (btn) {
      btn.addEventListener('click', function () {
        if (!iframe) load();
        muted = !muted;
        cmd(muted ? 'mute' : 'unMute');
        if (!muted) { cmd('setVolume', [80]); cmd('playVideo'); }
        btn.textContent = muted ? 'Sound on' : 'Sound off';
        btn.setAttribute('aria-pressed', muted ? 'false' : 'true');
      });
    }
    if (reduce || !('IntersectionObserver' in W)) {
      // No autoplay: the control starts it.
      if (btn) btn.textContent = 'Play with sound';
      return;
    }
    new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (e.intersectionRatio >= 0.5) play();
        else if (playing) pause();
      });
    }, { threshold: [0, 0.5] }).observe(box);
  });

  // 5b. Full-screen video from our own file: <figure class="ed-video" data-mp4="…">
  [].forEach.call(D.querySelectorAll('.ed-video[data-mp4]'), function (box) {
    var frame = box.querySelector('.ed-video-frame');
    var btn = box.querySelector('.ed-video-sound');
    box.classList.add('ed-video--file');
    var v = D.createElement('video');
    v.muted = true; v.loop = true; v.playsInline = true;
    v.setAttribute('muted', ''); v.setAttribute('playsinline', '');
    v.preload = 'none';
    if (box.getAttribute('data-poster')) v.poster = box.getAttribute('data-poster');
    v.setAttribute('aria-label', box.getAttribute('data-title') || 'Video');
    var loaded = false;
    function load() { if (!loaded) { v.src = box.getAttribute('data-mp4'); loaded = true; } }
    function play() {
      load();
      var p = v.play();
      if (p && p.catch) p.catch(function () {});
    }
    v.addEventListener('playing', function () { box.classList.add('is-playing'); });
    frame.appendChild(v);
    var userPaused = false;
    var pauseBtn = D.createElement('button');
    pauseBtn.type = 'button';
    pauseBtn.className = 'ed-video-sound ed-video-pause';
    function pauseLabel() { pauseBtn.textContent = v.paused ? 'Play' : 'Pause'; }
    v.addEventListener('play', pauseLabel);
    v.addEventListener('pause', pauseLabel);
    pauseBtn.addEventListener('click', function () {
      if (v.paused) { userPaused = false; play(); } else { userPaused = true; v.pause(); }
    });
    if (btn) btn.parentNode.insertBefore(pauseBtn, btn);
    pauseLabel();
    if (btn) {
      btn.addEventListener('click', function () {
        v.muted = !v.muted;
        if (!v.muted) { v.volume = 0.8; userPaused = false; play(); }
        btn.textContent = v.muted ? 'Sound on' : 'Sound off';
        btn.setAttribute('aria-pressed', v.muted ? 'false' : 'true');
      });
    }
    var saveData = navigator.connection && navigator.connection.saveData;
    if (reduce || saveData || !('IntersectionObserver' in W)) {
      if (btn) btn.textContent = 'Play with sound';
      return;
    }
    new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (e.intersectionRatio >= 0.5) { if (!userPaused) play(); }
        else if (!v.paused) v.pause();
      });
    }, { threshold: [0, 0.5] }).observe(box);
  });

  // Frame loop
  if (!tasks.length) return;
  var ticking = false;
  function run() { tasks.forEach(function (t) { t(); }); ticking = false; }
  W.addEventListener('scroll', function () {
    if (!ticking) { ticking = true; W.requestAnimationFrame(run); }
  }, { passive: true });
  W.addEventListener('resize', run, { passive: true });
  run();
})();
