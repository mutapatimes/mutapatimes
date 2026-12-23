/*
 * The Mutapa Times - Articles
 * Fetches and renders original markdown articles from content/articles/
 * Used by articles.html (listing) and article.html (single view)
 */

(function () {
  var GITHUB_REPO = "mutapatimes/mutapatimes";
  var GITHUB_BRANCH = "main";
  // Multi-edition: region.js sets these; identity / "content" at the ZW root,
  // "content/za" under /za. Content lives at a region SUFFIX (content/za), so
  // same-origin content fetches use mtContentDir (absolute), NOT mtUrl.
  var mtUrl = window.mtUrl || function (p) { return p; };
  var mtContentDir = window.MT_CONTENT_DIR || "content";
  var ARTICLES_API = "https://api.github.com/repos/" + GITHUB_REPO + "/contents/" + mtContentDir + "/articles?ref=" + GITHUB_BRANCH;
  var ARTICLES_RAW = "https://raw.githubusercontent.com/" + GITHUB_REPO + "/" + GITHUB_BRANCH + "/" + mtContentDir + "/articles/";
  var ARTICLES_PATH = "/" + mtContentDir + "/articles/";

  // Simple frontmatter parser: splits --- delimited YAML header from markdown body
  function parseFrontmatter(raw) {
    var match = raw.match(/^---\s*\n([\s\S]*?)\n---\s*\n([\s\S]*)$/);
    if (!match) return { meta: {}, body: raw };
    var meta = {};
    var lines = match[1].split("\n");
    for (var i = 0; i < lines.length; i++) {
      var colon = lines[i].indexOf(":");
      if (colon === -1) continue;
      var key = lines[i].substring(0, colon).trim();
      var val = lines[i].substring(colon + 1).trim();
      // Strip surrounding quotes
      if ((val.charAt(0) === '"' && val.charAt(val.length - 1) === '"') ||
          (val.charAt(0) === "'" && val.charAt(val.length - 1) === "'")) {
        val = val.substring(1, val.length - 1);
      }
      meta[key] = val;
    }
    return { meta: meta, body: match[2] };
  }

  // Minimal markdown to HTML converter (handles common patterns)
  function markdownToHtml(md) {
    var html = md;
    // Headings
    html = html.replace(/^#### (.+)$/gm, "<h4>$1</h4>");
    html = html.replace(/^### (.+)$/gm, "<h3>$1</h3>");
    html = html.replace(/^## (.+)$/gm, "<h2>$1</h2>");
    html = html.replace(/^# (.+)$/gm, "<h1>$1</h1>");
    // Bold and italic
    html = html.replace(/\*\*\*(.+?)\*\*\*/g, "<strong><em>$1</em></strong>");
    html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    html = html.replace(/\*(.+?)\*/g, "<em>$1</em>");
    // Images
    html = html.replace(/!\[([^\]]*)\]\(([^)]+)\)/g, '<img src="$2" alt="$1" class="article-body-img">');
    // Links
    html = html.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    // Unordered lists
    html = html.replace(/^- (.+)$/gm, "<li>$1</li>");
    html = html.replace(/((?:<li>.*<\/li>\n?)+)/g, "<ul>$1</ul>");
    // Horizontal rules
    html = html.replace(/^---$/gm, "<hr>");
    // Blockquotes
    html = html.replace(/^> (.+)$/gm, "<blockquote>$1</blockquote>");
    // Paragraphs: wrap remaining lines separated by blank lines
    html = html.replace(/\n\n+/g, "\n</p>\n<p>\n");
    html = "<p>\n" + html + "\n</p>";
    // Clean up empty paragraphs and paragraphs wrapping block elements
    html = html.replace(/<p>\s*<\/p>/g, "");
    html = html.replace(/<p>\s*(<h[1-4]>)/g, "$1");
    html = html.replace(/(<\/h[1-4]>)\s*<\/p>/g, "$1");
    html = html.replace(/<p>\s*(<ul>)/g, "$1");
    html = html.replace(/(<\/ul>)\s*<\/p>/g, "$1");
    html = html.replace(/<p>\s*(<blockquote>)/g, "$1");
    html = html.replace(/(<\/blockquote>)\s*<\/p>/g, "$1");
    html = html.replace(/<p>\s*(<hr>)\s*<\/p>/g, "$1");
    html = html.replace(/<p>\s*(<hr>)/g, "$1");
    return html;
  }

  // Format date for display
  function formatArticleDate(dateStr) {
    if (!dateStr) return "";
    var d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    var months = ["January", "February", "March", "April", "May", "June",
                  "July", "August", "September", "October", "November", "December"];
    return months[d.getMonth()] + " " + d.getDate() + ", " + d.getFullYear();
  }

  // Fetch JSON helper
  function fetchJSON(url, callback) {
    var xhr = new XMLHttpRequest();
    xhr.open("GET", url, true);
    xhr.onreadystatechange = function () {
      if (xhr.readyState === 4) {
        if (xhr.status === 200) {
          try { callback(null, JSON.parse(xhr.responseText)); }
          catch (e) { callback(e, null); }
        } else {
          callback(new Error("HTTP " + xhr.status), null);
        }
      }
    };
    xhr.send();
  }

  // Fetch raw text helper
  function fetchText(url, callback) {
    var xhr = new XMLHttpRequest();
    xhr.open("GET", url, true);
    xhr.onreadystatechange = function () {
      if (xhr.readyState === 4) {
        if (xhr.status === 200) {
          callback(null, xhr.responseText);
        } else {
          callback(new Error("HTTP " + xhr.status), null);
        }
      }
    };
    xhr.send();
  }

  // ---- Articles listing page (articles.html) ----
  var ARTICLES_PER_PAGE = 12;
  var _allArticlesMeta = [];
  var _articlesPage = 1;
  var _articlesCat = "all";
  var _articlesSort = "newest";
  var _articlesSearch = "";

  // Cap how many recent articles we hydrate. With ~5000 .md files in the
  // repo, fetching them all at page-load time was the bug — and the GitHub
  // contents API silently truncates at 1000 alphabetically (= oldest first),
  // so the listing was permanently stuck in early 2026.
  var ARTICLES_RECENT_CAP = 200;

  function renderArticlesList() {
    var container = document.getElementById("articles-list");
    if (!container) return;
    // The Feature Story banner is rendered by /js/feature-story.js into
    // any #feature-story-slot element on the page.
    fetchLocalArticles(container);
  }

  // Primary loader: read content/articles/index.json (always fresh — committed
  // by fetch_news.py). New format is an array of metadata objects so one
  // fetch is enough. Old format was an array of filenames which forced 200
  // extra XHRs — that was the bug behind "no articles found" on slow
  // connections (concurrency-capped XHRs would silently fail).
  function isEmbassyBrief(a) {
    return a.collection === "france-zimbabwe" || a.collection === "switzerland-zimbabwe";
  }

  function fetchLocalArticles(container) {
    var originals = container.dataset.source === "original";
    var feed = originals ? "/content/articles/originals.json" : "/" + mtContentDir + "/articles/index.json";
    fetchJSON(feed, function (err, data) {
      if (err || !data || !data.length) {
        if (container.querySelector('.original-index')) return;
        container.innerHTML = '<p class="articles-empty">No articles yet. Check back soon.</p>';
        return;
      }

      // New (object) format — one fetch, render immediately.
      if (typeof data[0] === "object") {
        // Wire reposts older than 45 days are not published (see
        // scripts/trim_pages_artifact.py), so don't link to them.
        var wireCutoff = new Date(Date.now() - 45 * 864e5).toISOString().slice(0, 10);
        _allArticlesMeta = data.filter(function (a) {
          return isEmbassyBrief(a) || a.source_type !== "wire" || String(a.date || "").slice(0, 10) >= wireCutoff;
        });
        initArticlesControls(container);
        applyArticlesFilters(container);
        return;
      }

      // Legacy fallback (array of .md filenames). Same code path as before.
      var files = data.filter(function (f) { return /\.md$/.test(f); });
      files.sort(function (a, b) { return b.localeCompare(a); });
      files = files.slice(0, ARTICLES_RECENT_CAP);
      var pending = files.length;
      var articles = [];
      files.forEach(function (filename) {
        fetchText(ARTICLES_PATH + filename, function (err2, raw) {
          if (!err2 && raw) {
            var parsed = parseFrontmatter(raw);
            parsed.meta.filename = filename;
            parsed.meta.slug = filename.replace(/\.md$/, "");
            articles.push(parsed.meta);
          }
          pending--;
          if (pending === 0) {
            _allArticlesMeta = articles;
            initArticlesControls(container);
            applyArticlesFilters(container);
          }
        });
      });
    });
  }

  function initArticlesControls(container) {
    var format = document.getElementById("original-format");
    if (format) {
      format.addEventListener("change", function () {
        _articlesPage = 1;
        applyArticlesFilters(container);
      });
    }
    // Category chips
    var chips = document.querySelectorAll(".articles-chip");
    for (var i = 0; i < chips.length; i++) {
      chips[i].addEventListener("click", function () {
        for (var j = 0; j < chips.length; j++) chips[j].classList.remove("active");
        this.classList.add("active");
        _articlesCat = this.getAttribute("data-cat");
        _articlesPage = 1;
        applyArticlesFilters(container);
      });
    }

    // Sort dropdown
    var sortEl = document.getElementById("articles-sort");
    if (sortEl) {
      sortEl.addEventListener("change", function () {
        _articlesSort = this.value;
        _articlesPage = 1;
        applyArticlesFilters(container);
      });
    }

    // Search
    var searchEl = document.getElementById("articles-search");
    if (searchEl) {
      // Pre-populate from ?q=… URL param (drawer search submits here)
      try {
        var qParam = new URLSearchParams(window.location.search).get("q");
        if (qParam) {
          searchEl.value = qParam;
          _articlesSearch = qParam.toLowerCase().trim();
          _articlesPage = 1;
          applyArticlesFilters(container);
        }
      } catch (e) {}
      var debounceTimer;
      searchEl.addEventListener("input", function () {
        clearTimeout(debounceTimer);
        var val = this.value;
        debounceTimer = setTimeout(function () {
          _articlesSearch = val.toLowerCase().trim();
          _articlesPage = 1;
          applyArticlesFilters(container);
        }, 250);
      });
    }
  }

  function applyArticlesFilters(container) {
    var filtered = _allArticlesMeta.slice();

    // Source filter — the Originals hub sets data-source="original" on the
    // list container so it renders only our own journalism, not the wires.
    var src = container && container.getAttribute && container.getAttribute("data-source");
    if (src) {
      filtered = filtered.filter(function (a) { return (a.source_type || "") === src; });
    }

    // Category filter
    if (_articlesCat !== "all") {
      filtered = filtered.filter(function (a) {
        return a.category && a.category.toLowerCase() === _articlesCat.toLowerCase();
      });
    }

    var format = document.getElementById("original-format");
    if (format && format.value) {
      filtered = filtered.filter(function (a) { return a.format === format.value; });
    }
    var featured = document.querySelector(".original-picks");
    if (featured) featured.hidden = Boolean(_articlesSearch || _articlesCat !== "all" ||
      (format && format.value) || _articlesPage > 1 || _articlesSort !== "newest");
    // Search filter
    if (_articlesSearch) {
      filtered = filtered.filter(function (a) {
        var haystack = ((a.title || "") + " " + (a.summary || "") + " " + (a.author || "") + " " + (a.category || "") + " " + (a.format || "")).toLowerCase();
        return haystack.indexOf(_articlesSearch) !== -1;
      });
    }

    // Sort
    if (_articlesSort === "newest") {
      filtered.sort(function (a, b) { return new Date(b.date || 0) - new Date(a.date || 0); });
    } else if (_articlesSort === "oldest") {
      filtered.sort(function (a, b) { return new Date(a.date || 0) - new Date(b.date || 0); });
    } else if (_articlesSort === "az") {
      filtered.sort(function (a, b) { return (a.title || "").localeCompare(b.title || ""); });
    } else if (_articlesSort === "za") {
      filtered.sort(function (a, b) { return (b.title || "").localeCompare(a.title || ""); });
    }

    // Count — render into the in-list count div and the page-hero eyebrow.
    var countText = filtered.length + " article" + (filtered.length !== 1 ? "s" : "")
      + (_articlesCat !== "all" ? " in " + _articlesCat : "")
      + (_articlesSearch ? ' matching "' + _articlesSearch + '"' : "");
    var countEl = document.getElementById("articles-count");
    if (countEl) countEl.textContent = countText;
    var countMeta = document.getElementById("articlesCountMeta");
    if (countMeta) countMeta.textContent = countText;

    // Pagination
    var totalPages = Math.max(1, Math.ceil(filtered.length / ARTICLES_PER_PAGE));
    if (_articlesPage > totalPages) _articlesPage = totalPages;
    var start = (_articlesPage - 1) * ARTICLES_PER_PAGE;
    var pageItems = filtered.slice(start, start + ARTICLES_PER_PAGE);

    renderList(container, pageItems);
    renderArticlesPagination(totalPages, filtered.length);
  }

  function renderArticlesPagination(totalPages, totalItems) {
    var pag = document.getElementById("articles-pagination");
    if (!pag) return;
    if (totalPages <= 1) { pag.innerHTML = ""; return; }

    var html = "";
    // Prev
    html += '<button class="articles-page-btn' + (_articlesPage <= 1 ? ' disabled' : '') + '" data-page="' + (_articlesPage - 1) + '"' + (_articlesPage <= 1 ? ' disabled' : '') + '>&laquo; Prev</button>';

    // Page numbers
    var startPage = Math.max(1, _articlesPage - 2);
    var endPage = Math.min(totalPages, startPage + 4);
    if (endPage - startPage < 4) startPage = Math.max(1, endPage - 4);

    if (startPage > 1) {
      html += '<button class="articles-page-btn" data-page="1">1</button>';
      if (startPage > 2) html += '<span class="articles-page-dots">&hellip;</span>';
    }
    for (var i = startPage; i <= endPage; i++) {
      html += '<button class="articles-page-btn' + (i === _articlesPage ? ' active' : '') + '" data-page="' + i + '">' + i + '</button>';
    }
    if (endPage < totalPages) {
      if (endPage < totalPages - 1) html += '<span class="articles-page-dots">&hellip;</span>';
      html += '<button class="articles-page-btn" data-page="' + totalPages + '">' + totalPages + '</button>';
    }

    // Next
    html += '<button class="articles-page-btn' + (_articlesPage >= totalPages ? ' disabled' : '') + '" data-page="' + (_articlesPage + 1) + '"' + (_articlesPage >= totalPages ? ' disabled' : '') + '>Next &raquo;</button>';

    pag.innerHTML = html;

    // Bind page buttons
    var btns = pag.querySelectorAll(".articles-page-btn:not(.disabled)");
    for (var j = 0; j < btns.length; j++) {
      btns[j].addEventListener("click", function () {
        _articlesPage = parseInt(this.getAttribute("data-page"), 10);
        var container = document.getElementById("articles-list");
        applyArticlesFilters(container);
        // Scroll to top of articles list
        var listTop = container.getBoundingClientRect().top + window.pageYOffset - 80;
        window.scrollTo({ top: listTop, behavior: "smooth" });
      });
    }
  }

  function renderList(container, articles) {
    if (!articles.length) {
      container.innerHTML = '<p class="articles-empty">No articles match your filters.</p>';
      return;
    }
    var html = "";
    for (var i = 0; i < articles.length; i++) {
      var a = articles[i];
      var dateStr = formatArticleDate(a.date);
      var isWire = a.source_type === "wire";
      var categoryHtml = a.category
        ? '<span class="article-card-category">' + escapeHtml(a.category) + '</span>'
        : '';
      var cardCls = 'article-card article-card--text' + (a.longform ? ' is-longform' : '');
      var path = isWire && a.outbound && /^https?:\/\//.test(a.source_url) ? a.source_url : /^\/(za\/)?articles\/[\w.-]+\.html$/.test(a.url || "") ?
        a.url : mtUrl('/articles/' + encodeURIComponent(a.slug) + ".html");
      html += '<a href="' + escapeHtml(path) + '" class="' + cardCls + '">';
      if (document.body.dataset.section && (!isWire || isEmbassyBrief(a)) && /^\/img\//.test(a.image || '')) {
        html += '<img class="archive-photo" alt="" loading="lazy" src="' + escapeHtml(a.image) + '">';
      }
      html += '<div class="article-card-body">';
      if (a.format || a.longform) {
        html += '<span class="long-read-badge">' + escapeHtml(a.format || "Long read") + '</span>';
      }
      html += categoryHtml;
      html += '<h3 class="article-card-title">' + escapeHtml(a.title || "Untitled") + '</h3>';
      html += '<p class="article-card-summary">' + escapeHtml(a.summary || "") + '</p>';
      html += '<div class="article-card-meta">';
      if (a.partner) html += '<span>In partnership with ' + escapeHtml(a.partner) + '</span>';
      if (a.author) html += '<span>' + escapeHtml(a.author) + '</span>';
      if (dateStr) html += '<span>' + dateStr + '</span>';
      if (a.longform && a.read_minutes) html += '<span>' + a.read_minutes + ' min read</span>';
      html += '</div>';
      html += '</div></a>';
    }
    container.innerHTML = html;
  }

  // ---- Single article view (article.html) ----
  function renderSingleArticle() {
    var container = document.getElementById("article-content");
    if (!container) return;

    var params = new URLSearchParams(window.location.search);
    var slug = params.get("slug");
    if (!slug) {
      container.innerHTML = '<p>Article not found. <a href="articles">Back to articles</a></p>';
      return;
    }

    var filename = slug + ".md";
    // Try remote raw content first, fall back to local path
    fetchText(ARTICLES_RAW + filename, function (err, raw) {
      if (err || !raw) {
        fetchText(ARTICLES_PATH + filename, function (err2, raw2) {
          if (err2 || !raw2) {
            container.innerHTML = '<p>Article not found. <a href="articles">Back to articles</a></p>';
            return;
          }
          displayArticle(container, raw2);
        });
        return;
      }
      displayArticle(container, raw);
    });
  }

  var BASE_URL = "https://mutapatimes.com";

  // Update OG and Twitter meta tags dynamically
  function updateMetaTags(meta) {
    var slug = new URLSearchParams(window.location.search).get("slug") || "";
    var pageUrl = BASE_URL + "/article.html?slug=" + encodeURIComponent(slug);
    var title = (meta.title || "Article") + " | The Mutapa Times";
    var desc = meta.summary || "";
    var imgUrl = meta.image || BASE_URL + "/img/banner.png";

    // Update canonical
    var canonical = document.querySelector('link[rel="canonical"]');
    if (canonical) canonical.setAttribute("href", pageUrl);

    // OG tags
    var ogMap = {
      "og:title": meta.title || "Article",
      "og:description": desc,
      "og:image": imgUrl,
      "og:url": pageUrl
    };
    for (var prop in ogMap) {
      var el = document.querySelector('meta[property="' + prop + '"]');
      if (el) el.setAttribute("content", ogMap[prop]);
    }

    // Twitter tags
    var twMap = {
      "twitter:title": meta.title || "Article",
      "twitter:description": desc,
      "twitter:image": imgUrl
    };
    for (var name in twMap) {
      var el2 = document.querySelector('meta[name="' + name + '"]');
      if (el2) el2.setAttribute("content", twMap[name]);
    }
  }

  // Inject NewsArticle schema.org JSON-LD
  function injectArticleSchema(meta) {
    var slug = new URLSearchParams(window.location.search).get("slug") || "";
    var schema = {
      "@context": "https://schema.org",
      "@type": "NewsArticle",
      "headline": meta.title || "",
      "description": meta.summary || "",
      "url": BASE_URL + "/article.html?slug=" + encodeURIComponent(slug),
      "mainEntityOfPage": {
        "@type": "WebPage",
        "@id": BASE_URL + "/article.html?slug=" + encodeURIComponent(slug)
      },
      "publisher": {
        "@type": "Organization",
        "name": "The Mutapa Times",
        "logo": {
          "@type": "ImageObject",
          "url": BASE_URL + "/img/logo.png"
        }
      },
      "inLanguage": "en"
    };

    if (meta.image) {
      schema.image = { "@type": "ImageObject", "url": meta.image };
    }
    if (meta.author) {
      schema.author = { "@type": "Person", "name": meta.author };
    }
    if (meta.date) {
      var d = new Date(meta.date);
      if (!isNaN(d.getTime())) {
        schema.datePublished = d.toISOString();
        schema.dateModified = d.toISOString();
      }
    }
    if (meta.category) {
      schema.articleSection = meta.category;
    }

    var script = document.createElement("script");
    script.type = "application/ld+json";
    script.textContent = JSON.stringify(schema);
    document.head.appendChild(script);

    // Breadcrumb schema
    var breadcrumb = {
      "@context": "https://schema.org",
      "@type": "BreadcrumbList",
      "itemListElement": [
        { "@type": "ListItem", "position": 1, "name": "Home", "item": BASE_URL + "/" },
        { "@type": "ListItem", "position": 2, "name": "Articles", "item": BASE_URL + "/articles.html" },
        { "@type": "ListItem", "position": 3, "name": meta.title || "Article", "item": BASE_URL + "/article.html?slug=" + encodeURIComponent(slug) }
      ]
    };
    var script2 = document.createElement("script");
    script2.type = "application/ld+json";
    script2.textContent = JSON.stringify(breadcrumb);
    document.head.appendChild(script2);
  }

  // Build share buttons HTML for articles
  function articleShareButtons(meta) {
    var slug = new URLSearchParams(window.location.search).get("slug") || "";
    var rawUrl = BASE_URL + "/article.html?slug=" + encodeURIComponent(slug);
    var url = encodeURIComponent(rawUrl + '&utm_source=mutapatimes&utm_medium=article_share&utm_campaign=reader_share');
    var text = encodeURIComponent((meta.title || "Article") + " \u2014 The Mutapa Times \ud83c\uddff\ud83c\uddfc");
    var waText = encodeURIComponent((meta.title || "Article") + '\n\n' + rawUrl + '?utm_source=mutapatimes&utm_medium=whatsapp&utm_campaign=reader_share' + '\n\nvia The Mutapa Times \u2014 Zimbabwe news from 100+ sources \ud83c\uddff\ud83c\uddfc');
    return '<div class="article-share">'
      + '<span class="article-share-label">Share this article</span>'
      + '<div class="share-group">'
      + '<a href="https://api.whatsapp.com/send?text=' + waText + '" target="_blank" rel="noopener" class="whatsapp-btn" title="Share on WhatsApp" data-share-title="' + escapeHtml(meta.title || "Article") + '" data-share-url="' + escapeHtml(rawUrl) + '">'
      + '<svg viewBox="0 0 24 24" width="14" height="14"><path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413z" fill="currentColor"/></svg>'
      + '</a>'
      + '<a href="https://twitter.com/intent/tweet?url=' + url + '&text=' + text + '&via=mutapatimes" target="_blank" rel="noopener" class="share-btn" title="Share on X">'
      + '<svg viewBox="0 0 24 24" width="14" height="14"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" fill="currentColor"/></svg>'
      + '</a>'
      + '<a href="https://www.facebook.com/sharer/sharer.php?u=' + url + '" target="_blank" rel="noopener" class="share-btn" title="Share on Facebook">'
      + '<svg viewBox="0 0 24 24" width="14" height="14"><path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z" fill="currentColor"/></svg>'
      + '</a>'
      + '<a href="https://www.linkedin.com/sharing/share-offsite/?url=' + url + '" target="_blank" rel="noopener" class="share-btn" title="Share on LinkedIn">'
      + '<svg viewBox="0 0 24 24" width="14" height="14"><path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 01-2.063-2.065 2.064 2.064 0 112.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" fill="currentColor"/></svg>'
      + '</a>'
      + '</div></div>';
  }

  function displayArticle(container, raw) {

      var parsed = parseFrontmatter(raw);
      var meta = parsed.meta;
      var bodyHtml = markdownToHtml(parsed.body);
      var dateStr = formatArticleDate(meta.date);

      // Update page title and meta
      document.title = (meta.title || "Article") + " | The Mutapa Times";
      var metaDesc = document.querySelector('meta[name="description"]');
      if (metaDesc) metaDesc.setAttribute("content", meta.summary || "");

      // Update OG/Twitter meta tags and inject schema
      updateMetaTags(meta);
      injectArticleSchema(meta);

      var html = '<nav class="article-breadcrumb" aria-label="Breadcrumb">'
        + '<a href="/">Home</a> <span aria-hidden="true">/</span> '
        + '<a href="articles">Articles</a> <span aria-hidden="true">/</span> '
        + '<span>' + escapeHtml(meta.title || "Article") + '</span>'
        + '</nav>';
      html += '<div class="article-header">';
      if (meta.category) {
        html += '<span class="article-category-tag">' + escapeHtml(meta.category) + '</span>';
      }
      html += '<h1 class="article-title">' + escapeHtml(meta.title || "Untitled") + '</h1>';
      html += '<div class="article-meta">';
      if (meta.author) html += '<span class="article-author">By ' + escapeHtml(meta.author) + '</span>';
      if (dateStr) html += '<time class="article-date" datetime="' + (meta.date || '') + '">' + dateStr + '</time>';
      html += '</div>';
      html += '</div>';

      if (meta.image) {
        html += '<img src="' + escapeHtml(meta.image) + '" alt="' + escapeHtml(meta.title || '') + '" class="article-hero-img">';
      }

      // Editorial sponsor strip — between hero image and article body.
      html += '<aside class="ad-slot ad-slot--strip" data-slot="article-top" data-slot-size="1080x80" aria-hidden="true"><div class="ad-slot__inner"></div></aside>';

      // Inject the body, then attempt to insert an inline rectangle slot
      // after roughly the third paragraph (long-form bodies only). This
      // is a placeholder mid-body break — invisible until a partner fills it.
      var inlineSlot = '<aside class="ad-slot ad-slot--inline" data-slot="article-inline" data-slot-size="640x360" aria-hidden="true"><div class="ad-slot__inner"></div></aside>';
      var pCount = (bodyHtml.match(/<p>/g) || []).length;
      if (pCount >= 6) {
        var idx = 0;
        var injected = bodyHtml.replace(/<\/p>\s*<p>/g, function (m) {
          idx++;
          return idx === 3 ? "</p>" + inlineSlot + "<p>" : m;
        });
        bodyHtml = injected;
      }

      html += '<div class="article-body">' + bodyHtml + '</div>';

      // Page-bottom leaderboard slot.
      html += '<aside class="ad-slot ad-slot--leaderboard" data-slot="article-bottom" data-slot-size="720x120" aria-hidden="true"><div class="ad-slot__inner"></div></aside>';

      html += articleShareButtons(meta);
      html += '<div class="article-back"><a href="/articles">&larr; All articles</a></div>';

      container.innerHTML = html;
  }

  // Escape HTML entities
  function escapeHtml(str) {
    var div = document.createElement("div");
    div.appendChild(document.createTextNode(str));
    return div.innerHTML;
  }

  // Detect which page we're on and render accordingly
  if (document.getElementById("articles-list")) {
    renderArticlesList();
  } else if (document.getElementById("article-content")) {
    // Redirect old ?slug= URLs to new static /articles/{slug}.html pages
    var params = new URLSearchParams(window.location.search);
    var slug = params.get("slug");
    if (slug) {
      window.location.replace("articles/" + encodeURIComponent(slug) + ".html");
    } else {
      renderSingleArticle();
    }
  }
})();
