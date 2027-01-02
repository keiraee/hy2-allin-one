/* HY2 AIO Landing & Release Site — interactive zero-dependency script */
(function () {
  'use strict';

  var STORAGE_KEY = 'color-scheme';
  var metaScheme = document.querySelector('meta[name="color-scheme"]');
  var mediaDark = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  var reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var latestTagEl = document.querySelector('.release-badge');
  var latestTag = latestTagEl ? latestTagEl.textContent.trim() : 'v2.1.3';

  // InsightFlare analytics helper (non-blocking, queued until script ready, silent on adblock)
  var pendingEvents = [];
  function track(name, props) {
    if (!name) return;
    var payload = props && typeof props === 'object' ? props : {};
    try {
      var api = window.insightflare;
      if (api && typeof api.track === 'function') {
        api.track(name, payload);
        return;
      }
      if (pendingEvents.length < 20) pendingEvents.push([name, payload]);
    } catch (e) {}
  }
  function flushPendingEvents() {
    try {
      var api = window.insightflare;
      if (!api || typeof api.track !== 'function' || !pendingEvents.length) return;
      while (pendingEvents.length) {
        var item = pendingEvents.shift();
        api.track(item[0], item[1]);
      }
    } catch (e) {}
  }
  window.addEventListener('load', function () {
    flushPendingEvents();
    if (pendingEvents.length) setTimeout(flushPendingEvents, 800);
  });
  document.addEventListener('click', function (ev) {
    var el = ev.target.closest ? ev.target.closest('[data-track]') : null;
    if (!el) return;
    var props = {};
    var ds = el.dataset || {};
    Object.keys(ds).forEach(function (k) {
      if (k.indexOf('track') === 0 && k.length > 5 && ds[k] !== '') {
        props[k[5].toLowerCase() + k.slice(6)] = ds[k];
      }
    });
    track(el.getAttribute('data-track'), props);
  }, { capture: true, passive: true });

  function systemScheme() {
    return mediaDark && mediaDark.matches ? 'dark' : 'light';
  }
  function currentScheme() {
    var content = metaScheme ? metaScheme.getAttribute('content') : '';
    if (content === 'dark' || content === 'light') return content;
    return systemScheme();
  }
  function applySchemeMeta(value) {
    if (metaScheme) metaScheme.setAttribute('content', value || 'light dark');
  }

  var themeBtn = document.getElementById('themeToggle');
  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      var next = currentScheme() === 'dark' ? 'light' : 'dark';
      track('theme_toggle', { theme: next });
      try {
        if (next === systemScheme()) {
          localStorage.removeItem(STORAGE_KEY);
          applySchemeMeta('light dark');
        } else {
          localStorage.setItem(STORAGE_KEY, next);
          applySchemeMeta(next);
        }
      } catch (e) {
        applySchemeMeta(next);
      }
    });
  }
  window.addEventListener('storage', function (ev) {
    if (ev.key !== STORAGE_KEY) return;
    applySchemeMeta(ev.newValue === 'dark' || ev.newValue === 'light' ? ev.newValue : 'light dark');
  });

  // Scroll progress bar + active nav link
  var progressEl = document.getElementById('scrollProgress');
  var navLinks = Array.prototype.slice.call(document.querySelectorAll('#navLinks a[data-nav]'));
  var ticking = false;

  function updateScrollProgress() {
    ticking = false;
    if (!progressEl) return;
    var max = document.documentElement.scrollHeight - window.innerHeight;
    var ratio = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
    progressEl.style.transform = 'scaleX(' + ratio.toFixed(4) + ')';
  }
  window.addEventListener('scroll', function () {
    if (!ticking) {
      ticking = true;
      window.requestAnimationFrame(updateScrollProgress);
    }
  }, { passive: true });
  updateScrollProgress();

  if ('IntersectionObserver' in window && navLinks.length) {
    var navObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var id = entry.target.id;
        navLinks.forEach(function (a) {
          a.classList.toggle('is-active', a.getAttribute('data-nav') === id);
        });
      });
    }, { rootMargin: '-32% 0px -56% 0px', threshold: 0 });
    navLinks.forEach(function (a) {
      var sec = document.getElementById(a.getAttribute('data-nav'));
      if (sec) navObserver.observe(sec);
    });
  }

  // Scroll reveal (progressive enhancement — also reveal elements above fold or skipped via anchor)
  if (!reducedMotion && 'IntersectionObserver' in window) {
    var reveals = Array.prototype.slice.call(document.querySelectorAll('.reveal'));
    function revealVisible() {
      var vh = window.innerHeight || 900;
      reveals.forEach(function (el) {
        if (el.classList.contains('is-visible')) return;
        if (el.getBoundingClientRect().top <= vh + 40) el.classList.add('is-visible');
      });
    }
    document.documentElement.classList.add('has-reveal');
    var revObs = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          revObs.unobserve(entry.target);
        }
      });
    }, { rootMargin: '40px 0px -20px 0px', threshold: 0 });
    reveals.forEach(function (el) { revObs.observe(el); });
    window.addEventListener('scroll', revealVisible, { passive: true });
    revealVisible();
  }

  // Count-up KPI numbers on load
  if (!reducedMotion) {
    document.querySelectorAll('[data-count]').forEach(function (el) {
      var target = parseInt(el.getAttribute('data-count'), 10);
      if (!target || target <= 1) return;
      var start = performance.now();
      var dur = 620;
      el.textContent = '0';
      function step(now) {
        var t = Math.min(1, (now - start) / dur);
        var eased = 1 - Math.pow(1 - t, 3);
        el.textContent = String(Math.round(target * eased));
        if (t < 1) requestAnimationFrame(step);
      }
      setTimeout(function () { requestAnimationFrame(step); }, 220);
    });
  }

  // 3D hero tilt + glare
  var tiltWrap = document.getElementById('heroTilt');
  var heroFrame = tiltWrap ? tiltWrap.querySelector('.hero-frame') : null;
  if (!reducedMotion && tiltWrap && heroFrame && window.matchMedia('(hover: hover)').matches) {
    tiltWrap.addEventListener('pointermove', function (ev) {
      var r = tiltWrap.getBoundingClientRect();
      var px = (ev.clientX - r.left) / r.width;
      var py = (ev.clientY - r.top) / r.height;
      var rx = (0.5 - py) * 6;
      var ry = (px - 0.5) * 7;
      heroFrame.classList.add('is-tilting');
      heroFrame.style.transform = 'rotateX(' + rx.toFixed(2) + 'deg) rotateY(' + ry.toFixed(2) + 'deg)';
      heroFrame.style.setProperty('--gx', (px * 100).toFixed(1) + '%');
      heroFrame.style.setProperty('--gy', (py * 100).toFixed(1) + '%');
    });
    tiltWrap.addEventListener('pointerleave', function () {
      heroFrame.classList.remove('is-tilting');
      heroFrame.style.transform = 'rotateX(0deg) rotateY(0deg)';
    });
  }

  // Live ticker badge on hero chrome
  var tickerEl = document.getElementById('heroTicker');
  if (tickerEl && !reducedMotion) {
    var ticks = ['UDP 8443', 'TCP 8443', 'TLS 1.3', 'QUIC 5s'];
    var ti = 0;
    setInterval(function () {
      ti = (ti + 1) % ticks.length;
      tickerEl.classList.add('is-flip');
      setTimeout(function () {
        tickerEl.textContent = ticks[ti];
        tickerEl.classList.remove('is-flip');
      }, 180);
    }, 2800);
  }

  // Cursor spotlight on Bento cards
  if (!reducedMotion && window.matchMedia('(hover: hover)').matches) {
    document.querySelectorAll('.spotlight').forEach(function (card) {
      card.addEventListener('pointermove', function (ev) {
        var r = card.getBoundingClientRect();
        card.style.setProperty('--mx', (ev.clientX - r.left).toFixed(1) + 'px');
        card.style.setProperty('--my', (ev.clientY - r.top).toFixed(1) + 'px');
      });
    });
  }

  // Toast & Copy
  var toastEl = document.getElementById('toast');
  var toastTimer = null;
  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('show'); }, 1800);
  }

  var activeCmdKey = 'install';
  function copyText(text, btn, onResult) {
    function markDone(ok) {
      if (typeof onResult === 'function') onResult(ok);
      showToast(ok ? '已复制' : '请手动复制');
      if (!ok || !btn) return;
      var label = btn.querySelector('span');
      var orig = label ? label.textContent : '';
      btn.classList.add('copied');
      if (label) label.textContent = '已复制';
      setTimeout(function () {
        btn.classList.remove('copied');
        if (label && orig) label.textContent = orig;
      }, 1300);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { markDone(true); }).catch(fallbackCopy);
    } else {
      fallbackCopy();
    }
    function fallbackCopy() {
      try {
        var ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.left = '-9999px';
        document.body.appendChild(ta);
        ta.select();
        var copied = document.execCommand('copy');
        document.body.removeChild(ta);
        markDone(copied !== false);
      } catch (err) {
        markDone(false);
      }
    }
  }

  document.addEventListener('click', function (ev) {
    var tBtn = ev.target.closest('[data-copy-target]');
    if (tBtn) {
      var targetId = tBtn.getAttribute('data-copy-target');
      var src = document.getElementById(targetId);
      if (src) {
        var copyLabel = targetId === 'heroCmd' ? 'hero_cmd' : ('cmd_' + activeCmdKey);
        copyText(src.textContent.trim(), tBtn, function (ok) {
          track('copy_text', { label: copyLabel, version: latestTag, ok: ok });
        });
      }
      return;
    }
    var rBtn = ev.target.closest('[data-copy-raw]');
    if (rBtn) {
      var shaFile = rBtn.getAttribute('data-sha-file');
      copyText((rBtn.getAttribute('data-copy-raw') || '').replace(/\\n/g, '\n'), rBtn, function (ok) {
        track('copy_sha256', shaFile ? { scope: 'file', file: shaFile, version: latestTag, ok: ok } : { scope: 'all', version: latestTag, ok: ok });
      });
      return;
    }
    var hBtn = ev.target.closest('.checksum-hash');
    if (hBtn) {
      var row = hBtn.closest('.checksum-row');
      var fileEl = row ? row.querySelector('.checksum-file') : null;
      copyText(hBtn.getAttribute('data-full-hash') || hBtn.textContent.trim(), null, function (ok) {
        track('copy_sha256', { scope: 'file', file: fileEl ? fileEl.textContent.trim() : '', version: latestTag, ok: ok });
      });
    }
  });

  // Mini Heatmap cells generator
  var miniHeat = document.getElementById('miniHeat');
  if (miniHeat) {
    var levels = [
      '', 'l1', 'l1', 'l2', 'l1', 'l2', 'l3', 'l2',
      '', '', 'l1', 'l2', 'l3', 'l3', 'l2', 'l1',
      '', 'l1', 'l2', 'l2', 'l3', 'pk', 'l3', 'l1',
      '', 'l1', 'l1', 'l2', 'l2', 'l3', 'l2', 'l1'
    ];
    levels.forEach(function (cls, idx) {
      var cell = document.createElement('i');
      if (cls) cell.className = cls;
      cell.style.setProperty('--h', String(idx % 8));
      miniHeat.appendChild(cell);
    });
  }

  // Bento Widget 1: Interactive HY2 / VLESS toggle
  var protoWidget = document.getElementById('protoWidget');
  var protoHint = document.getElementById('protoHint');
  if (protoWidget && protoHint) {
    var state = { hy2: true, vless: true };
    protoWidget.addEventListener('click', function (ev) {
      var btn = ev.target.closest('.proto-switch');
      if (!btn) return;
      var key = btn.getAttribute('data-proto');
      state[key] = !state[key];
      btn.classList.toggle('on', state[key]);
      btn.setAttribute('aria-pressed', state[key] ? 'true' : 'false');
      var st = btn.querySelector('.p-state');
      if (st) st.textContent = state[key] ? '运行' : '已停';
      track('proto_toggle', { proto: key, enabled: state[key] });
      if (state.hy2 && state.vless) protoHint.textContent = '订阅输出：2 个节点（手动切换）';
      else if (state.hy2) protoHint.textContent = '订阅输出：仅 HY2（VLESS 已隐藏）';
      else if (state.vless) protoHint.textContent = '订阅输出：仅 VLESS（HY2 已隐藏）';
      else protoHint.textContent = '订阅输出：无可用节点（服务全关）';
    });
  }

  // Bento Widget 4: Client snippet switcher
  var CLIENT_SNIPPETS = {
    clash:
      'rule-providers:\n' +
      '  geosite-apple-cn: { format: mrs, url: /rules/apple-cn.mrs }\n' +
      '  geosite-cn:       { format: mrs, url: /rules/cn.mrs }\n' +
      '  geoip-cn:         { format: mrs, url: /rules/geoip-cn.mrs }',
    singbox:
      '"dns": {\n' +
      '  "strategy": "ipv4_only",\n' +
      '  "servers": [{ "type": "https", "server": "1.1.1.1", "detour": "proxy" }],\n' +
      '  "rules": [{ "query_type": ["HTTPS","SVCB"], "action": "predefined" }]\n' +
      '}',
    v2ray:
      'hysteria2://pass@node.example.org:8443/?sni=www.amazon.sg&obfs=salamander\n' +
      'vless://uuid@node.example.org:8443?security=reality&sni=www.apple.com&flow=xtls-rprx-vision'
  };
  var clientCode = document.getElementById('miniClientCode');
  var clientTabs = document.querySelector('.mini-client-tabs');
  if (clientTabs && clientCode) {
    clientTabs.addEventListener('click', function (ev) {
      var btn = ev.target.closest('button[data-client]');
      if (!btn) return;
      clientTabs.querySelectorAll('button').forEach(function (b) {
        b.setAttribute('aria-selected', b === btn ? 'true' : 'false');
      });
      var key = btn.getAttribute('data-client');
      track('tab_switch', { group: 'client', tab: key, method: 'tab' });
      clientCode.classList.add('is-swap');
      setTimeout(function () {
        clientCode.textContent = CLIENT_SNIPPETS[key] || '';
        clientCode.classList.remove('is-swap');
      }, 110);
    });
  }

  // Interactive Routing Simulator
  var ROUTES = {
    apple: {
      target: 'direct',
      domain: 'apps.apple.com',
      rule: 'geosite-apple-cn',
      dns: 'DNS: 国内 DoH',
      pill: 'DIRECT',
      html: '命中 <code>geosite-apple-cn</code> + 本地 DNS，规避 App Store 跨境风控。'
    },
    youtube: {
      target: 'proxy',
      domain: 'googlevideo.com',
      rule: 'geosite-!cn',
      dns: 'DNS: DoH #PROXY',
      pill: 'PROXY',
      html: '域名优先拦截，即便解析到国内 CDN 仍经 <code>PROXY</code> 绕开超时与污染。'
    },
    weixin: {
      target: 'direct',
      domain: '36.155.189.213',
      rule: 'geoip-cn (.mrs)',
      dns: '纯 IP 连接',
      pill: 'DIRECT',
      html: '轻量 <code>geoip-cn</code>（37KB）兜底纯 IP CDN，微信图/视频秒开。'
    },
    github: {
      target: 'proxy',
      domain: 'github.com',
      rule: 'geosite-!cn',
      dns: 'DNS: DoH #PROXY',
      pill: 'PROXY',
      html: '境外 DoH 经代理查询，走 HY2（UDP）或 VLESS Reality（TCP）高速出口。'
    },
    douyin: {
      target: 'direct',
      domain: 'jinritemai.com',
      rule: 'geosite-cn + 补充',
      dns: 'DNS: 国内 DoH',
      pill: 'DIRECT',
      html: '双端同步补充抖店等国内域名，确保商家端与直播不绕道海外。'
    }
  };

  var flowStage = document.getElementById('flowStage');
  var svgDomain = document.getElementById('svgDomain');
  var svgRule = document.getElementById('svgRule');
  var svgDns = document.getElementById('svgDns');
  var simPill = document.getElementById('simPill');
  var simText = document.getElementById('simText');
  var domainBar = document.querySelector('.domain-chips');

  if (domainBar && flowStage) {
    domainBar.addEventListener('click', function (ev) {
      var btn = ev.target.closest('button[data-route]');
      if (!btn) return;
      var routeKey = btn.getAttribute('data-route');
      var info = ROUTES[routeKey];
      if (!info) return;
      track('route_sim', { domain: info.domain, target: info.target });
      domainBar.querySelectorAll('button').forEach(function (b) {
        b.setAttribute('aria-selected', b === btn ? 'true' : 'false');
      });
      flowStage.setAttribute('data-target', info.target);
      if (svgDomain) svgDomain.textContent = info.domain;
      if (svgRule) svgRule.textContent = info.rule;
      if (svgDns) svgDns.textContent = info.dns;
      if (simPill) {
        simPill.textContent = info.pill;
        simPill.className = 'sim-pill ' + info.target;
      }
      if (simText) simText.innerHTML = info.html;
    });
  }

  // Sliding tab indicator helper + accessible keyboard nav
  function setupSlidingTabs(containerSelector, onSelect) {
    var container = document.querySelector(containerSelector);
    if (!container) return;
    var tabs = Array.prototype.slice.call(container.querySelectorAll('[role="tab"]'));
    var slider = container.querySelector('.tab-slider');
    if (!tabs.length) return;

    function moveSlider(tab) {
      if (!slider || !tab) return;
      var x = tab.offsetLeft - 4;
      var y = tab.offsetTop - 4;
      slider.style.width = tab.offsetWidth + 'px';
      slider.style.height = tab.offsetHeight + 'px';
      slider.style.transform = 'translate(' + x + 'px, ' + y + 'px)';
    }

    function activate(tab, moveFocus) {
      tabs.forEach(function (t) {
        var selected = t === tab;
        t.setAttribute('aria-selected', selected ? 'true' : 'false');
        t.tabIndex = selected ? 0 : -1;
      });
      moveSlider(tab);
      if (moveFocus) tab.focus();
      onSelect(tab);
    }

    tabs.forEach(function (tab, idx) {
      tab.addEventListener('click', function () { activate(tab, false); });
      tab.addEventListener('keydown', function (ev) {
        var next = -1;
        if (ev.key === 'ArrowRight') next = (idx + 1) % tabs.length;
        else if (ev.key === 'ArrowLeft') next = (idx - 1 + tabs.length) % tabs.length;
        else if (ev.key === 'Home') next = 0;
        else if (ev.key === 'End') next = tabs.length - 1;
        if (next >= 0) {
          ev.preventDefault();
          activate(tabs[next], true);
        }
      });
    });

    var initial = tabs.find(function (t) { return t.getAttribute('aria-selected') === 'true'; }) || tabs[0];
    requestAnimationFrame(function () { moveSlider(initial); });
    window.addEventListener('resize', function () {
      var cur = tabs.find(function (t) { return t.getAttribute('aria-selected') === 'true'; }) || tabs[0];
      moveSlider(cur);
    });
  }

  // Screenshot Showcase
  var showcaseImg = document.getElementById('showcaseImg');
  var showcaseCaption = document.getElementById('showcaseCaption');
  var showcaseMeta = document.getElementById('showcaseMeta');
  var showcasePanel = document.getElementById('showcasePanel');

  setupSlidingTabs('.tablist', function (tab) {
    if (!showcaseImg) return;
    var nextSrc = tab.getAttribute('data-shot') || '';
    track('tab_switch', { group: 'preview', tab: tab.id.replace(/^tab-/, ''), method: 'tab' });
    if (showcasePanel && tab.id) showcasePanel.setAttribute('aria-labelledby', tab.id);
    if (showcaseCaption) showcaseCaption.textContent = tab.getAttribute('data-caption') || '';
    if (showcaseMeta) showcaseMeta.textContent = tab.getAttribute('data-meta') || '';
    if (showcaseImg.getAttribute('src') === nextSrc) return;
    if (reducedMotion) {
      showcaseImg.src = nextSrc;
      return;
    }
    showcaseImg.classList.add('is-swapping');
    var preload = new Image();
    preload.onload = preload.onerror = function () {
      showcaseImg.src = nextSrc;
      showcaseImg.alt = tab.textContent.trim() + ' — HY2 AIO';
      showcaseImg.classList.remove('is-swapping');
    };
    preload.src = nextSrc;
  });

  // Lightbox
  var lightbox = document.getElementById('lightbox');
  var lightboxImg = document.getElementById('lightboxImg');
  var lightboxTitle = document.getElementById('lightboxTitle');
  var lightboxClose = document.getElementById('lightboxClose');
  function openLightbox() {
    if (!lightbox || !lightboxImg || !showcaseImg) return;
    track('lightbox_open', { shot: (showcaseImg.getAttribute('src') || '').split('/').pop() });
    lightboxImg.src = showcaseImg.currentSrc || showcaseImg.src;
    if (lightboxTitle && showcaseMeta) lightboxTitle.textContent = showcaseMeta.textContent;
    if (typeof lightbox.showModal === 'function') lightbox.showModal();
    else lightbox.setAttribute('open', '');
  }
  function closeLightbox() {
    if (!lightbox) return;
    if (typeof lightbox.close === 'function') lightbox.close();
    else lightbox.removeAttribute('open');
  }
  var zBtn = document.getElementById('zoomBtn');
  var mBtn = document.getElementById('showcaseMediaBtn');
  if (zBtn) zBtn.addEventListener('click', openLightbox);
  if (mBtn) mBtn.addEventListener('click', openLightbox);
  if (lightboxClose) lightboxClose.addEventListener('click', closeLightbox);
  if (lightbox) lightbox.addEventListener('click', function (ev) { if (ev.target === lightbox) closeLightbox(); });

  // Deploy Command Switcher
  var repoSlug = 'keiraee/hy2-allin-one';

  var CMD_MAP = {
    install: {
      label: '中文交互向导，默认端口 8443',
      code:
        'curl -fsSL https://raw.githubusercontent.com/' + repoSlug + '/' + latestTag + '/hy2.sh -o hy2.sh\n' +
        'sudo bash hy2.sh install\n\n' +
        'hy2 panel   # 查看面板账号\n' +
        'hy2 show    # 查看订阅信息'
    },
    upgrade: {
      label: '升级模块并重启生效（自动保留 10 份回滚快照）',
      code: 'sudo hy2 upgrade && sudo hy2 restart'
    },
    main: {
      label: '跟踪 main 开发分支（按 commit SHA 防缓存）',
      code:
        'curl -fsSL https://raw.githubusercontent.com/' + repoSlug + '/main/hy2.sh -o hy2.sh\n' +
        'sudo HY2_REPO_REF=main bash hy2.sh upgrade && sudo hy2 restart\n\n' +
        '# 切回正式版\n' +
        'sudo HY2_REPO_REF=latest hy2 upgrade && sudo hy2 restart'
    },
    auto: {
      label: '环境变量无人值守安装',
      code:
        'curl -fsSL https://raw.githubusercontent.com/' + repoSlug + '/' + latestTag + '/hy2.sh -o hy2.sh\n' +
        'sudo HY2_NONINTERACTIVE=1 HY2_USERS=5 HY2_TOTAL_TB=1 bash hy2.sh install'
    },
    cli: {
      label: '无参数运行 sudo hy2 进入交互菜单',
      code:
        'sudo hy2 status     # 服务与内核版本\n' +
        'sudo hy2 deps fix   # 补齐缺失依赖\n' +
        'sudo hy2 port show  # 查看/改端口\n' +
        'sudo hy2 hop on     # 端口跳跃\n' +
        'sudo hy2 cert       # 重签 HTTPS 证书\n' +
        'sudo hy2 rollback   # 快照回滚'
    }
  };

  var cmdPanel = document.getElementById('cmdPanel');
  var cmdLabel = document.getElementById('cmdLabel');
  var cmdBlock = document.getElementById('cmdBlock');
  setupSlidingTabs('.cmd-tabs', function (tab) {
    var key = tab.getAttribute('data-cmd-key');
    var entry = CMD_MAP[key];
    if (!entry) return;
    activeCmdKey = key;
    track('tab_switch', { group: 'cmd', tab: key, method: 'tab' });
    if (cmdPanel && tab.id) cmdPanel.setAttribute('aria-labelledby', tab.id);
    if (cmdLabel) cmdLabel.textContent = entry.label;
    if (cmdBlock) cmdBlock.textContent = entry.code;
  });

  // Searchable Changelog
  var timeline = document.getElementById('timeline');
  var searchInput = document.getElementById('changelogSearch');
  var searchKbd = document.getElementById('searchKbd');
  var searchClear = document.getElementById('searchClear');
  var countEl = document.getElementById('changelogCount');
  var emptyEl = document.getElementById('timelineEmpty');
  var moreBtn = document.getElementById('toggleAllReleases');
  var moreWrap = moreBtn ? moreBtn.parentElement : null;
  var filterBtns = Array.prototype.slice.call(document.querySelectorAll('.filter-pill'));
  var cards = timeline ? Array.prototype.slice.call(timeline.querySelectorAll('.rel-card')) : [];
  var totalCount = cards.length;
  var activeFilter = 'all';
  var isExpanded = false;

  function applyChangelogFilter() {
    if (!timeline) return;
    var q = searchInput ? searchInput.value.trim().toLowerCase() : '';
    var filtering = q.length > 0 || activeFilter !== 'all';
    timeline.classList.toggle('is-filtering', filtering);
    if (searchKbd) searchKbd.hidden = q.length > 0;
    if (searchClear) searchClear.hidden = q.length === 0;

    var matched = 0;
    cards.forEach(function (card) {
      var hasFeat = card.getAttribute('data-has-features') === '1';
      var hasFix = card.getAttribute('data-has-fixes') === '1';
      var matchCat =
        activeFilter === 'all' ||
        (activeFilter === 'features' && hasFeat) ||
        (activeFilter === 'fixes' && hasFix);
      var matchQ = !q || (card.getAttribute('data-search') || '').toLowerCase().indexOf(q) !== -1;
      var show = matchCat && matchQ;
      card.hidden = !show;
      if (show) matched += 1;
    });

    if (countEl) countEl.textContent = matched + ' / ' + totalCount;
    if (emptyEl) emptyEl.hidden = matched > 0;
    if (moreWrap) moreWrap.hidden = filtering || !cards.some(function (c) { return c.classList.contains('is-collapsed-item'); });
  }

  var sha256Details = document.getElementById('sha256Details');
  if (sha256Details) {
    sha256Details.addEventListener('toggle', function () {
      track('section_toggle', { id: 'sha256sums', open: sha256Details.open });
    });
  }

  var searchTrackTimer = null;
  if (searchInput) {
    searchInput.addEventListener('input', function () {
      applyChangelogFilter();
      if (searchTrackTimer) clearTimeout(searchTrackTimer);
      var q = searchInput.value.trim();
      if (!q) return;
      searchTrackTimer = setTimeout(function () {
        var visible = cards.filter(function (c) { return !c.hidden; }).length;
        track('changelog_search', { query: q.slice(0, 40), matched: visible });
      }, 700);
    });
  }
  if (searchClear) searchClear.addEventListener('click', function () {
    searchInput.value = '';
    applyChangelogFilter();
    searchInput.focus();
  });
  filterBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      activeFilter = btn.getAttribute('data-filter') || 'all';
      filterBtns.forEach(function (b) { b.classList.toggle('active', b === btn); });
      applyChangelogFilter();
      var visible = cards.filter(function (c) { return !c.hidden; }).length;
      track('changelog_filter', { filter: activeFilter, matched: visible });
    });
  });
  if (moreBtn && timeline) {
    moreBtn.addEventListener('click', function () {
      isExpanded = !isExpanded;
      timeline.classList.toggle('is-expanded', isExpanded);
      moreBtn.textContent = isExpanded ? '收起历史版本' : '展开全部 ' + totalCount + ' 个版本';
      track('changelog_toggle', { action: isExpanded ? 'expand_all' : 'collapse_all', count: totalCount });
    });
  }

  document.addEventListener('keydown', function (ev) {
    if (ev.key === '/' && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
      var tag = ev.target && ev.target.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (ev.target && ev.target.isContentEditable)) return;
      if (searchInput) {
        ev.preventDefault();
        searchInput.focus();
        searchInput.scrollIntoView({ block: 'center', behavior: reducedMotion ? 'auto' : 'smooth' });
      }
    } else if (ev.key === 'Escape' && document.activeElement === searchInput && searchInput && searchInput.value) {
      ev.preventDefault();
      searchInput.value = '';
      applyChangelogFilter();
    }
  });

  applyChangelogFilter();
})();
