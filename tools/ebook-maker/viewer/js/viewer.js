(function () {
  "use strict";
  var C = window.BOOK_CONFIG;
  var TEXT = window.BOOK_TEXT || [];
  var N = C.totalPages;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  // ---------- 모양 설정 (배경색, 가운데 음영) ----------
  function shade(hex, amt) { // amt: -1(검게) ~ 1(밝게)
    var m = /^#?([0-9a-f]{6})$/i.exec(hex || ""); if (!m) return hex;
    var n = parseInt(m[1], 16), c = [n >> 16, (n >> 8) & 255, n & 255].map(function (v) {
      v = amt < 0 ? v * (1 + amt) : v + (255 - v) * amt; return Math.max(0, Math.min(255, Math.round(v)));
    });
    return "rgb(" + c.join(",") + ")";
  }
  if (C.bgColor) {
    document.body.style.background = C.bgStyle === "solid" ? C.bgColor :
      "radial-gradient(ellipse at center, " + shade(C.bgColor, 0.25) + " 0%, " + C.bgColor + " 60%, " + shade(C.bgColor, -0.4) + " 100%)";
  }
  if (C.spineShadow != null) document.documentElement.style.setProperty("--spine", Math.max(0, Math.min(100, +C.spineShadow)) / 100);

  // ---------- 아이콘 ----------
  var P = 'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"';
  var ICON = {
    home: '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/>',
    toc: '<path d="M8 6h13M8 12h13M8 18h13"/><circle cx="3.5" cy="6" r="1"/><circle cx="3.5" cy="12" r="1"/><circle cx="3.5" cy="18" r="1"/>',
    thumbs: '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-5-5"/>',
    zoom: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-5-5M11 8v6M8 11h6"/>',
    first: '<path d="M18 6l-6 6 6 6M7 5v14"/>',
    prev: '<path d="M15 6l-6 6 6 6"/>',
    next: '<path d="M9 6l6 6-6 6"/>',
    last: '<path d="M6 6l6 6-6 6M17 5v14"/>',
    auto: '<polygon points="7,4 20,12 7,20" fill="currentColor" stroke="none"/>',
    pause: '<rect x="6" y="4" width="4" height="16" fill="currentColor" stroke="none"/><rect x="14" y="4" width="4" height="16" fill="currentColor" stroke="none"/>',
    sound: '<path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M16 9a4 4 0 010 6M18.5 6.5a8 8 0 010 11"/>',
    mute: '<path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M17 9l5 6M22 9l-5 6"/>',
    share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 13.5l6.8 4M15.4 6.5l-6.8 4"/>',
    download: '<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>',
    full: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    unfull: '<path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"/>'
  };
  function svg(name) { return '<svg viewBox="0 0 24 24" ' + P + '>' + ICON[name] + '</svg>'; }
  $$(".tb").forEach(function (b) { b.innerHTML = svg(b.dataset.act); });
  $("#navPrev").innerHTML = svg("prev");
  $("#navNext").innerHTML = svg("next");

  // ---------- 제목, 홈 ----------
  document.title = C.title;
  $("#bookTitle").textContent = C.title;
  var home = $("#btnHome");
  if (C.homeUrl) { home.href = C.homeUrl; home.innerHTML = svg("home"); } else home.remove();
  if (!C.downloadUrl) $('.tb[data-act="download"]').hidden = true;
  var fsOk = !!(document.documentElement.requestFullscreen || document.documentElement.webkitRequestFullscreen);
  if (!fsOk) $('.tb[data-act="full"]').hidden = true;
  $("#pageTotal").textContent = "/ " + N;

  // ---------- 페이지 만들기 ----------
  var bookEl = $("#book");
  var imgs = [];
  for (var i = 1; i <= N; i++) {
    var d = document.createElement("div");
    d.className = "page";
    d.dataset.density = (i === 1 || i === N) ? "hard" : "soft";
    var im = document.createElement("img");
    im.alt = i + " 페이지";
    im.dataset.src = C.pagePath + i + ".jpg";
    im.onload = function () { this.classList.add("loaded"); };
    var ph = document.createElement("div");
    ph.className = "ph"; ph.textContent = i + " 페이지 불러오는 중";
    d.appendChild(im); d.appendChild(ph);
    bookEl.appendChild(d);
    imgs.push(im);
  }
  function loadAround(idx) {
    for (var k = Math.max(0, idx - 2); k <= Math.min(N - 1, idx + 5); k++) {
      if (!imgs[k].src) imgs[k].src = imgs[k].dataset.src;
    }
  }

  var startPage = pageFromHash() || 1;
  loadAround(startPage - 1);

  var flip = new St.PageFlip(bookEl, {
    width: C.pageWidth, height: C.pageHeight,
    size: "stretch",
    minWidth: 380, maxWidth: C.pageWidth,
    minHeight: 200, maxHeight: C.pageHeight,
    autoSize: false,
    showCover: true,
    usePortrait: true,
    drawShadow: true,
    maxShadowOpacity: 0.5,
    flippingTime: 800,
    mobileScrollSupport: false,
    startPage: startPage - 1
  });
  flip.loadFromHTML($$(".page", bookEl));

  // ---------- 상태 ----------
  function cur() { return flip.getCurrentPageIndex(); }
  function landscape() { return flip.getOrientation() === "landscape"; }
  function visiblePages() {
    var idx = cur(), list = [idx];
    if (landscape() && idx > 0 && idx + 1 < N) {
      if (idx % 2 === 0) list.unshift(idx - 1); else list.push(idx + 1);
    }
    return list; // 0부터 시작하는 번호
  }
  function label() {
    var v = visiblePages();
    return v.length > 1 ? (v[0] + 1) + "-" + (v[1] + 1) : String(v[0] + 1);
  }
  function onChange() {
    var idx = cur();
    loadAround(idx);
    $("#pageInput").value = label();
    $("#navPrev").disabled = idx <= 0;
    $("#navNext").disabled = visiblePages().slice(-1)[0] >= N - 1;
    var p = visiblePages()[0] + 1;
    history.replaceState(null, "", "#p=" + p);
    markCurrent(visiblePages().map(function (x) { return x + 1; }));
  }
  flip.on("init", function () { $("#loading").classList.add("hide"); onChange(); });
  flip.on("flip", onChange);
  flip.on("changeOrientation", onChange);
  flip.on("changeState", function (e) {
    if (e.data === "flipping") { playFlip(); loadAround(cur() + (cur() > 0 ? 2 : 1)); }
  });
  setTimeout(function () { $("#loading").classList.add("hide"); }, 4000);

  function goto(page) {
    page = Math.max(1, Math.min(N, page | 0));
    var vis = visiblePages().map(function (x) { return x + 1; });
    if (vis.indexOf(page) >= 0) return;
    loadAround(page - 1);
    flip.flip(page - 1);
  }
  function pageFromHash() {
    var m = location.hash.match(/p=(\d+)/);
    return m ? Math.max(1, Math.min(N, +m[1])) : 0;
  }
  window.addEventListener("hashchange", function () { var p = pageFromHash(); if (p) goto(p); });

  // ---------- 툴바 ----------
  var actions = {
    toc: function () { openPanel("toc"); },
    thumbs: function () { openPanel("thumbs"); },
    search: function () { openPanel("search"); setTimeout(function () { $("#searchInput").focus(); }, 250); },
    zoom: function () { openZoom(); },
    first: function () { goto(1); },
    prev: function () { flip.flipPrev(); },
    next: function () { flip.flipNext(); },
    last: function () { goto(N); },
    auto: toggleAuto,
    sound: function () {
      soundOn = !soundOn;
      var b = $('.tb[data-act="sound"]'); b.innerHTML = svg(soundOn ? "sound" : "mute");
      toast(soundOn ? "넘김 소리 켜짐" : "넘김 소리 꺼짐");
    },
    share: openShare,
    download: function () { var a = document.createElement("a"); a.href = C.downloadUrl; a.download = ""; a.click(); },
    full: toggleFull
  };
  $$(".tb").forEach(function (b) { b.addEventListener("click", function () { actions[b.dataset.act](); }); });
  $("#navPrev").onclick = actions.prev;
  $("#navNext").onclick = actions.next;
  $("#pageForm").addEventListener("submit", function (e) {
    e.preventDefault();
    var n = parseInt($("#pageInput").value, 10);
    if (n) goto(n); else onChange();
    $("#pageInput").blur();
  });
  $("#pageInput").addEventListener("focus", function () { this.select(); });

  // ---------- 패널: 목차, 썸네일, 검색 ----------
  var panel = $("#panel");
  function openPanel(tab) {
    if (panel.classList.contains("open") && panel.dataset.tab === tab) { closePanel(); return; }
    panel.dataset.tab = tab;
    panel.classList.add("open");
    panel.setAttribute("aria-hidden", "false");
    $$(".tabs button").forEach(function (b) { b.classList.toggle("on", b.dataset.tab === tab); });
    $$(".panel-body section").forEach(function (s) { s.classList.toggle("on", s.dataset.pane === tab); });
    ["toc", "thumbs", "search"].forEach(function (t) { $('.tb[data-act="' + t + '"]').classList.toggle("on", t === tab); });
    if (tab === "thumbs") { var c = $("#thumbGrid a.cur"); if (c) c.scrollIntoView({ block: "center" }); }
  }
  function closePanel() {
    panel.classList.remove("open");
    panel.setAttribute("aria-hidden", "true");
    ["toc", "thumbs", "search"].forEach(function (t) { $('.tb[data-act="' + t + '"]').classList.remove("on"); });
  }
  $$(".tabs button").forEach(function (b) { b.onclick = function () { openPanel(b.dataset.tab); }; });
  $("#panelClose").onclick = closePanel;
  function smallScreen() { return window.innerWidth < 760; }

  // 목차
  var tocLinks = [];
  (function buildToc(items, ul) {
    items.forEach(function (it) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = "#p=" + it.page;
      a.innerHTML = "<em></em><span>" + it.page + "</span>";
      a.firstChild.textContent = it.title;
      a.style.fontStyle = "normal";
      a.firstChild.style.fontStyle = "normal";
      a.onclick = function (e) { e.preventDefault(); goto(it.page); if (smallScreen()) closePanel(); };
      a.dataset.page = it.page;
      tocLinks.push(a);
      li.appendChild(a);
      if (it.children) { var sub = document.createElement("ul"); buildToc(it.children, sub); li.appendChild(sub); }
      ul.appendChild(li);
    });
  })(C.toc || [], $("#tocList"));
  if (!C.toc || !C.toc.length) { $('[data-tab="toc"]').remove(); $('.tb[data-act="toc"]').hidden = true; }

  // 썸네일
  var thumbLinks = [];
  for (var t = 1; t <= N; t++) {
    var a = document.createElement("a");
    a.href = "#p=" + t;
    a.innerHTML = '<img loading="lazy" alt="" style="aspect-ratio:' + C.pageWidth + '/' + C.pageHeight + '" src="' + C.thumbPath + t + '.jpg"><div>' + t + "</div>";
    (function (p) { a.onclick = function (e) { e.preventDefault(); goto(p); if (smallScreen()) closePanel(); }; })(t);
    $("#thumbGrid").appendChild(a);
    thumbLinks.push(a);
  }
  function markCurrent(pages) {
    thumbLinks.forEach(function (a, k) { a.classList.toggle("cur", pages.indexOf(k + 1) >= 0); });
    var best = null;
    tocLinks.forEach(function (a) { a.classList.remove("cur"); if (+a.dataset.page <= pages[pages.length - 1]) best = a; });
    if (best) best.classList.add("cur");
  }

  // 검색
  function esc(s) { return s.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  $("#searchForm").addEventListener("submit", function (e) {
    e.preventDefault();
    var q = $("#searchInput").value.trim();
    var ul = $("#searchResults"); ul.innerHTML = "";
    if (q.length < 1) { $("#searchInfo").textContent = ""; return; }
    var ql = q.toLowerCase(), qs = ql.replace(/\s+/g, ""), total = 0, pagesHit = 0;
    TEXT.forEach(function (txt, k) {
      var low = txt.toLowerCase(), pos = low.indexOf(ql), hits = [];
      while (pos >= 0 && hits.length < 50) { hits.push(pos); pos = low.indexOf(ql, pos + ql.length); }
      var snippet;
      if (hits.length) {
        var s = Math.max(0, hits[0] - 30), en = Math.min(txt.length, hits[0] + ql.length + 40);
        snippet = (s > 0 ? "…" : "") + esc(txt.slice(s, hits[0])) + "<mark>" + esc(txt.substr(hits[0], ql.length)) + "</mark>" + esc(txt.slice(hits[0] + ql.length, en)) + (en < txt.length ? "…" : "");
      } else if (qs.length > 1 && low.replace(/\s+/g, "").indexOf(qs) >= 0) {
        hits = [0]; snippet = esc(txt.slice(0, 70)) + "…";
      } else return;
      total += hits.length; pagesHit++;
      var li = document.createElement("li");
      li.innerHTML = "<b>" + (k + 1) + "쪽</b>" + snippet;
      li.onclick = function () { goto(k + 1); if (smallScreen()) closePanel(); };
      ul.appendChild(li);
    });
    $("#searchInfo").textContent = pagesHit ? "‘" + q + "’ 검색 결과: " + pagesHit + "개 페이지, " + total + "건" : "‘" + q + "’에 대한 검색 결과가 없습니다.";
  });

  // ---------- 확대 보기 ----------
  var zoomEl = $("#zoom"), zc = $("#zoomCanvas"), zi = $("#zoomInner");
  var z = { s: 1, fit: 1, x: 0, y: 0, w: 0, h: 0 };
  function openZoom() {
    closePanel();
    var vis = visiblePages();
    zi.innerHTML = "";
    vis.forEach(function (k) {
      var im = new Image();
      im.src = C.pagePath + (k + 1) + ".jpg";
      im.style.width = C.pageWidth + "px"; im.style.height = C.pageHeight + "px";
      zi.appendChild(im);
    });
    z.w = C.pageWidth * vis.length; z.h = C.pageHeight;
    zi.style.width = z.w + "px"; zi.style.height = z.h + "px";
    zoomEl.classList.add("open"); zoomEl.setAttribute("aria-hidden", "false");
    var W = zc.clientWidth, H = zc.clientHeight;
    z.fit = Math.min(W / z.w, H / z.h) * 0.96;
    setZoom(Math.min(z.fit * 1.8, 1), W / 2, H / 2, true);
  }
  function closeZoom() { zoomEl.classList.remove("open"); zoomEl.setAttribute("aria-hidden", "true"); }
  function clamp() {
    var W = zc.clientWidth, H = zc.clientHeight, sw = z.w * z.s, sh = z.h * z.s;
    z.x = sw <= W ? (W - sw) / 2 : Math.min(0, Math.max(W - sw, z.x));
    z.y = sh <= H ? (H - sh) / 2 : Math.min(0, Math.max(H - sh, z.y));
  }
  function apply() { clamp(); zi.style.transform = "translate(" + z.x + "px," + z.y + "px) scale(" + z.s + ")"; $("#zoomLevel").textContent = Math.round(z.s / z.fit * 100) + "%"; }
  function setZoom(ns, cx, cy, center) {
    ns = Math.max(z.fit, Math.min(z.fit * 5, ns));
    if (center) { z.s = ns; z.x = (zc.clientWidth - z.w * ns) / 2; z.y = 0; }
    else { z.x = cx - (cx - z.x) * ns / z.s; z.y = cy - (cy - z.y) * ns / z.s; z.s = ns; }
    apply();
  }
  $$(".zoom-bar button").forEach(function (b) {
    b.onclick = function () {
      var W = zc.clientWidth / 2, H = zc.clientHeight / 2;
      if (b.dataset.z === "in") setZoom(z.s * 1.4, W, H);
      else if (b.dataset.z === "out") setZoom(z.s / 1.4, W, H);
      else closeZoom();
    };
  });
  zc.addEventListener("wheel", function (e) { e.preventDefault(); var r = zc.getBoundingClientRect(); setZoom(z.s * (e.deltaY < 0 ? 1.15 : 1 / 1.15), e.clientX - r.left, e.clientY - r.top); }, { passive: false });
  var ptrs = {}, last = null, pinch = null, moved = 0;
  zc.addEventListener("pointerdown", function (e) { zc.setPointerCapture(e.pointerId); ptrs[e.pointerId] = { x: e.clientX, y: e.clientY }; moved = 0; zc.classList.add("drag"); });
  zc.addEventListener("pointermove", function (e) {
    if (!ptrs[e.pointerId]) return;
    var prev = ptrs[e.pointerId]; ptrs[e.pointerId] = { x: e.clientX, y: e.clientY };
    var ids = Object.keys(ptrs);
    if (ids.length === 2) {
      var a = ptrs[ids[0]], b = ptrs[ids[1]], dist = Math.hypot(a.x - b.x, a.y - b.y);
      var r = zc.getBoundingClientRect();
      if (pinch) setZoom(z.s * dist / pinch, (a.x + b.x) / 2 - r.left, (a.y + b.y) / 2 - r.top);
      pinch = dist;
    } else {
      z.x += e.clientX - prev.x; z.y += e.clientY - prev.y; moved += Math.abs(e.clientX - prev.x) + Math.abs(e.clientY - prev.y); apply();
    }
  });
  function up(e) { delete ptrs[e.pointerId]; pinch = null; if (!Object.keys(ptrs).length) zc.classList.remove("drag"); }
  zc.addEventListener("pointerup", up); zc.addEventListener("pointercancel", up);
  zc.addEventListener("dblclick", function (e) { var r = zc.getBoundingClientRect(); if (z.s > z.fit * 1.05) setZoom(z.fit, 0, 0, true); else setZoom(z.s * 2.2, e.clientX - r.left, e.clientY - r.top); });
  bookEl.addEventListener("dblclick", openZoom);

  // ---------- 자동 넘기기 ----------
  var autoTimer = null;
  function toggleAuto() {
    var b = $('.tb[data-act="auto"]');
    if (autoTimer) { clearInterval(autoTimer); autoTimer = null; b.innerHTML = svg("auto"); b.classList.remove("on"); toast("자동 넘기기 중지"); return; }
    b.innerHTML = svg("pause"); b.classList.add("on"); toast("자동 넘기기 시작");
    autoTimer = setInterval(function () {
      if (visiblePages().slice(-1)[0] >= N - 1) { toggleAuto(); return; }
      flip.flipNext();
    }, (C.autoPlaySeconds || 4) * 1000);
  }

  // ---------- 넘김 소리 (Web Audio로 합성) ----------
  var soundOn = C.flipSound !== false, actx = null;
  if (!soundOn) $('.tb[data-act="sound"]').innerHTML = svg("mute");
  var flipAudio = null;
  if (C.flipSoundFile) { flipAudio = new Audio(C.flipSoundFile); flipAudio.preload = "auto"; }
  function playFlip() {
    if (!soundOn) return;
    if (flipAudio) { // 지정한 사운드 파일
      try { flipAudio.currentTime = 0; var pr = flipAudio.play(); if (pr && pr.catch) pr.catch(function () {}); } catch (err) {}
      return;
    }
    try {
      actx = actx || new (window.AudioContext || window.webkitAudioContext)();
      var len = 0.38, sr = actx.sampleRate, buf = actx.createBuffer(1, sr * len, sr), d = buf.getChannelData(0);
      for (var k = 0; k < d.length; k++) {
        var tt = k / d.length;
        d[k] = (Math.random() * 2 - 1) * Math.pow(Math.sin(Math.PI * Math.min(1, tt * 1.25)), 2) * (1 - tt);
      }
      var src = actx.createBufferSource(); src.buffer = buf;
      var f = actx.createBiquadFilter(); f.type = "bandpass"; f.frequency.value = 2200; f.Q.value = 0.6;
      var g = actx.createGain(); g.gain.value = 0.35;
      src.connect(f); f.connect(g); g.connect(actx.destination); src.start();
    } catch (err) { /* 소리를 낼 수 없는 환경 */ }
  }

  // ---------- 공유 ----------
  var shareEl = $("#share");
  function shareUrl() { var u = location.href.split("#")[0]; return $("#shareCur").checked ? u + "#p=" + (visiblePages()[0] + 1) : u; }
  function openShare() { $("#shareUrl").value = shareUrl(); shareEl.classList.add("open"); }
  $("#shareCur").onchange = function () { $("#shareUrl").value = shareUrl(); };
  $$("[data-s]").forEach(function (b) {
    b.onclick = function () {
      var u = encodeURIComponent(shareUrl()), tl = encodeURIComponent(C.title);
      switch (b.dataset.s) {
        case "copy":
          var inp = $("#shareUrl"); inp.select();
          (navigator.clipboard ? navigator.clipboard.writeText(inp.value) : Promise.reject()).then(function () { toast("링크를 복사했습니다"); }, function () { document.execCommand("copy"); toast("링크를 복사했습니다"); });
          break;
        case "mail": location.href = "mailto:?subject=" + tl + "&body=" + u; break;
        case "facebook": window.open("https://www.facebook.com/sharer/sharer.php?u=" + u, "_blank", "noopener"); break;
        case "x": window.open("https://twitter.com/intent/tweet?text=" + tl + "&url=" + u, "_blank", "noopener"); break;
        default: shareEl.classList.remove("open");
      }
    };
  });
  shareEl.addEventListener("click", function (e) { if (e.target === shareEl) shareEl.classList.remove("open"); });

  // ---------- 전체 화면 ----------
  function toggleFull() {
    var de = document.documentElement;
    if (document.fullscreenElement || document.webkitFullscreenElement) (document.exitFullscreen || document.webkitExitFullscreen).call(document);
    else (de.requestFullscreen || de.webkitRequestFullscreen).call(de);
  }
  document.addEventListener("fullscreenchange", function () { $('.tb[data-act="full"]').innerHTML = svg(document.fullscreenElement ? "unfull" : "full"); });

  // ---------- 키보드 ----------
  var tt;
  function toast(msg) { var el = $("#toast"); el.textContent = msg; el.classList.add("show"); clearTimeout(tt); tt = setTimeout(function () { el.classList.remove("show"); }, 1600); }
  document.addEventListener("keydown", function (e) {
    if (e.target.tagName === "INPUT") return;
    if (e.key === "Escape") { closeZoom(); closePanel(); shareEl.classList.remove("open"); return; }
    if (zoomEl.classList.contains("open")) return;
    if (e.key === "ArrowRight" || e.key === "PageDown") flip.flipNext();
    else if (e.key === "ArrowLeft" || e.key === "PageUp") flip.flipPrev();
    else if (e.key === "Home") goto(1);
    else if (e.key === "End") goto(N);
  });
})();
