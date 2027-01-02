import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const [outArg, siteArg] = process.argv.slice(2);
if (!outArg || !siteArg) {
  console.error('usage: render_site.mjs <site dir> <site url>');
  process.exit(64);
}

const out = resolve(outArg);
const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const siteUrl = new URL(siteArg.replace(/\/*$/, '/')).href;
const repoSlug = 'keiraee/hy2-allin-one';
const repoUrl = `https://github.com/${repoSlug}`;
const appName = 'HY2 AIO';
const appDescription =
  '一键部署 Hysteria 2 + VLESS+Reality + 多用户订阅 + 轻量 Web 面板，512MB 小机友好，内置 Clash/sing-box 同源智能分流与 SHA256 模块校验。';

const escapeHtml = (str) =>
  String(str)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');

const DEFAULT_STATS_SRC = 'https://stats.keiraee.top/script.js?siteId=1ab89fb2-172c-4326-81dc-a30d0e41a330';
const statsSrc = process.env.SITE_STATS_SRC !== undefined ? process.env.SITE_STATS_SRC.trim() : DEFAULT_STATS_SRC;
const statsTag = statsSrc ? `<script defer src="${escapeHtml(statsSrc)}"></script>` : '';

const formatInlineMd = (raw) => {
  // Escape HTML first, then restore safe inline code and strong emphasis.
  let s = escapeHtml(raw);
  s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
  s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  return s;
};

const formatBytes = (bytes) => {
  if (!Number.isFinite(bytes) || bytes <= 0) return '';
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
};

function readComponentVersion(pattern, files, fallback) {
  for (const rel of files) {
    const p = join(repoRoot, rel);
    if (!existsSync(p)) continue;
    const text = readFileSync(p, 'utf8');
    const m = text.match(pattern);
    if (m && m[1]) return m[1].trim();
  }
  return fallback;
}

function parseSha256Sums(text) {
  const rows = [];
  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.replace(/^\ufeff/, '').trim();
    if (!line) continue;
    const m = line.match(/^([0-9a-fA-F]{64})\s+\*?(.+)$/);
    if (!m) continue;
    rows.push({ hash: m[1].toLowerCase(), file: m[2].trim() });
  }
  return rows;
}

function parseChangelog(md) {
  const versions = [];
  let current = null;
  let section = null;
  for (const rawLine of md.split(/\r?\n/)) {
    const line = rawLine.replace(/^\ufeff/, '').trim();
    if (!line) continue;
    const verMatch = line.match(/^##\s+(v?[\d.]+(?:-[\w.]+)?)(?:\s*\(([^)]+)\))?(?:\s*[—\-:：]\s*(.+))?$/);
    if (verMatch) {
      current = {
        tag: verMatch[1].startsWith('v') ? verMatch[1] : `v${verMatch[1]}`,
        date: (verMatch[2] || '').trim(),
        subtitle: (verMatch[3] || '').trim(),
        features: [],
        fixes: [],
        others: [],
      };
      versions.push(current);
      section = 'others';
      continue;
    }
    if (!current) continue;
    if (line.startsWith('###')) {
      const h = line.replace(/^###\s*/, '');
      if (/新功能|新增|feature/i.test(h)) section = 'features';
      else if (/修复|bug|fix/i.test(h)) section = 'fixes';
      else section = 'others';
      continue;
    }
    if (line.startsWith('- ') || line.startsWith('* ') || line.startsWith('• ')) {
      const bullet = line.replace(/^[-*•]\s+/, '').trim();
      if (bullet && section) current[section].push(bullet);
    }
  }
  return versions;
}

function renderReleaseAssets(release, latestTag) {
  const binaryAssets = Array.isArray(release?.assets) ? release.assets : [];
  if (binaryAssets.length > 0) {
    // Recommend x86_64/amd64 or arm64 first if attached in future releases
    const sorted = [...binaryAssets].sort((a, b) => {
      const score = (n) => (/linux|amd64|arm64/i.test(n) ? 0 : 1);
      return score(a.name || '') - score(b.name || '');
    });
    return sorted
      .map((asset, i) => {
        const name = String(asset.name || '');
        const sizeStr = formatBytes(Number(asset.size));
        const url =
          asset.browser_download_url ||
          `${repoUrl}/releases/download/${encodeURIComponent(latestTag)}/${encodeURIComponent(name)}`;
        const digest = String(asset.digest || '').replace(/^sha256:/i, '').trim();
        const shaShort = digest ? `${digest.slice(0, 12)}…` : '';
        const rec = i === 0;
        return `
          <div class="asset-row${rec ? ' recommended' : ''}">
            <div class="asset-main">
              <div class="asset-name mono">${escapeHtml(name)}${rec ? ' <span class="badge-rec">推荐</span>' : ''}</div>
              <div class="asset-meta num">${escapeHtml(sizeStr)}${shaShort ? ` · SHA256 ${escapeHtml(shaShort)}` : ''}</div>
            </div>
            <div class="asset-actions">
              ${digest ? `<button class="copy-chip subtle" type="button" data-copy-raw="${escapeHtml(digest)}" data-sha-file="${escapeHtml(name)}" title="复制 SHA256"><svg class="ico-sm" aria-hidden="true"><use href="#i-copy"/></svg><span>SHA256</span></button>` : ''}
              <a class="asset-dl" href="${escapeHtml(url)}" rel="noopener noreferrer" data-track="download_click" data-track-name="${escapeHtml(name)}" data-track-source="release_asset" data-track-location="deploy" data-track-version="${escapeHtml(latestTag)}"><svg class="ico-sm" aria-hidden="true"><use href="#i-download"/></svg><span>下载</span></a>
            </div>
          </div>`;
      })
      .join('\n');
  }

  // Script & panel repository: concise pinned bootstrap script, checksums, and release source archives
  const rawBase = `https://raw.githubusercontent.com/${repoSlug}/${latestTag}`;
  const items = [
    {
      name: 'hy2.sh',
      meta: `引导脚本 · ${latestTag}`,
      url: `${rawBase}/hy2.sh`,
      rec: true,
      btnText: '直链',
      key: 'script',
    },
    {
      name: 'SHA256SUMS',
      meta: '模块指纹清单',
      url: `${rawBase}/SHA256SUMS`,
      rec: false,
      btnText: '查看',
      key: 'checksums',
    },
    {
      name: `hy2-allin-one-${latestTag}.tar.gz`,
      meta: 'Release 源码包',
      url: `${repoUrl}/archive/refs/tags/${encodeURIComponent(latestTag)}.tar.gz`,
      rec: false,
      btnText: '下载',
      key: 'tarball',
    },
    {
      name: `hy2-allin-one-${latestTag}.zip`,
      meta: 'Release 源码包 (ZIP)',
      url: `${repoUrl}/archive/refs/tags/${encodeURIComponent(latestTag)}.zip`,
      rec: false,
      btnText: '下载',
      key: 'zipball',
    },
  ];

  return items
    .map(
      (item) => `
          <div class="asset-row${item.rec ? ' recommended' : ''}">
            <div class="asset-main">
              <div class="asset-name">${escapeHtml(item.name)}${item.rec ? ' <span class="badge-rec">推荐</span>' : ''}</div>
              <div class="asset-meta">${escapeHtml(item.meta)}</div>
            </div>
            <div class="asset-actions">
              <a class="asset-dl" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer" data-track="download_click" data-track-name="${escapeHtml(item.key)}" data-track-source="direct" data-track-location="deploy" data-track-version="${escapeHtml(latestTag)}">
                <svg class="ico-sm" aria-hidden="true"><use href="#i-download"/></svg>
                <span>${escapeHtml(item.btnText)}</span>
              </a>
            </div>
          </div>`,
    )
    .join('\n');
}

function renderSha256Rows(rows) {
  if (!rows.length) {
    return '<div class="checksum-row"><span class="checksum-file">暂无 SHA256SUMS</span></div>';
  }
  return rows
    .map(
      (r) =>
        `<div class="checksum-row"><span class="checksum-file">${escapeHtml(r.file)}</span><button class="checksum-hash" type="button" data-full-hash="${escapeHtml(r.hash)}" title="点击复制完整 SHA256：${escapeHtml(r.hash)}">${escapeHtml(r.hash)}</button></div>`,
    )
    .join('\n');
}

function renderTimeline(versions) {
  const DEFAULT_VISIBLE = 8;
  return versions
    .map((v, idx) => {
      const collapsed = idx >= DEFAULT_VISIBLE ? ' is-collapsed-item' : '';
      const hasFeat = v.features.length > 0 ? '1' : '0';
      const hasFix = v.fixes.length > 0 ? '1' : '0';
      const searchBlob = [v.tag, v.date, v.subtitle, ...v.features, ...v.fixes, ...v.others]
        .join(' ')
        .replace(/[`*]/g, '');

      const groups = [];
      if (v.features.length) {
        groups.push(`
          <div class="rel-group">
            <span class="rel-group-label feat">新功能</span>
            <ul>${v.features.map((b) => `<li>${formatInlineMd(b)}</li>`).join('')}</ul>
          </div>`);
      }
      if (v.fixes.length) {
        groups.push(`
          <div class="rel-group">
            <span class="rel-group-label fix">Bug 修复</span>
            <ul>${v.fixes.map((b) => `<li>${formatInlineMd(b)}</li>`).join('')}</ul>
          </div>`);
      }
      if (v.others.length) {
        groups.push(`
          <div class="rel-group">
            <span class="rel-group-label other">其他变更</span>
            <ul>${v.others.map((b) => `<li>${formatInlineMd(b)}</li>`).join('')}</ul>
          </div>`);
      }

      return `
        <article class="rel-card${collapsed}" data-has-features="${hasFeat}" data-has-fixes="${hasFix}" data-search="${escapeHtml(searchBlob)}">
          <div class="rel-head">
            <a class="rel-tag" href="${repoUrl}/releases/tag/${encodeURIComponent(v.tag)}" target="_blank" rel="noopener noreferrer" data-track="outbound_click" data-track-target="release_tag" data-track-location="changelog" data-track-version="${escapeHtml(v.tag)}">
              <span>${escapeHtml(v.tag)}</span>
              <svg class="ico-xs" aria-hidden="true"><use href="#i-arrow-up-right"/></svg>
            </a>
            ${idx === 0 ? '<span class="rel-latest">Latest</span>' : ''}
            ${v.date ? `<span class="rel-date">${escapeHtml(v.date)}</span>` : ''}
            ${v.subtitle ? `<span class="rel-subtitle">${escapeHtml(v.subtitle)}</span>` : ''}
          </div>
          ${groups.join('\n')}
        </article>`;
    })
    .join('\n');
}

const templatePath = join(out, 'index.html');
const changelogPath = join(out, 'CHANGELOG.md');
const releasePath = join(out, 'release.json');
const sumsPath = existsSync(join(out, 'SHA256SUMS'))
  ? join(out, 'SHA256SUMS')
  : join(repoRoot, 'SHA256SUMS');

const template = readFileSync(templatePath, 'utf8');
const versions = existsSync(changelogPath) ? parseChangelog(readFileSync(changelogPath, 'utf8')) : [];
const release = existsSync(releasePath) ? JSON.parse(readFileSync(releasePath, 'utf8').replace(/^\ufeff/, '')) : null;
const shaText = existsSync(sumsPath) ? readFileSync(sumsPath, 'utf8') : '';
const shaRows = parseSha256Sums(shaText);

const latestTag = release?.tag || versions[0]?.tag || 'v2.1.3';
const latestDate = (release?.publishedAt || '').slice(0, 10) || versions[0]?.date || '';
const stars = Number.isFinite(Number(release?.stars)) ? String(release.stars) : '—';

const hysteriaVer = readComponentVersion(/HYSTERIA_VERSION:-([v\d.]+)/, ['lib/install.sh', 'lib/cli.sh'], 'v2.14.0');
const xrayVer = readComponentVersion(/XRAY_VERSION="([v\d.]+)"/, ['lib/core.sh'], 'v26.3.27');
const caddyVer = readComponentVersion(/CADDY_VERSION:-([v\d.]+)/, ['lib/install.sh'], 'v2.11.4');

const ldJson = JSON.stringify({
  '@context': 'https://schema.org',
  '@type': 'SoftwareApplication',
  name: appName,
  applicationCategory: 'UtilitiesApplication',
  operatingSystem: 'Linux',
  url: siteUrl,
  description: appDescription,
  softwareVersion: latestTag.replace(/^v/, ''),
  license: 'https://opensource.org/licenses/MIT',
  sameAs: [repoUrl],
});

const rawShaAttr = shaRows.map((r) => `${r.hash}  ${r.file}`).join('\\n');

const html = template
  .replaceAll('__SITE_URL__', escapeHtml(siteUrl))
  .replaceAll('__REPO_SLUG__', escapeHtml(repoSlug))
  .replaceAll('__REPO_URL__', escapeHtml(repoUrl))
  .replaceAll('__LATEST_TAG__', escapeHtml(latestTag))
  .replaceAll('__LATEST_DATE__', escapeHtml(latestDate))
  .replaceAll('__VERSION_COUNT__', String(versions.length))
  .replaceAll('__MODULE_COUNT__', String(shaRows.length || 22))
  .replaceAll('__STARS__', escapeHtml(stars))
  .replaceAll('__HYSTERIA_VERSION__', escapeHtml(hysteriaVer))
  .replaceAll('__XRAY_VERSION__', escapeHtml(xrayVer))
  .replaceAll('__CADDY_VERSION__', escapeHtml(caddyVer))
  .replaceAll('__RELEASE_ASSETS__', renderReleaseAssets(release, latestTag))
  .replaceAll('__SHA256_RAW_ATTR__', escapeHtml(rawShaAttr))
  .replaceAll('__SHA256_ROWS__', renderSha256Rows(shaRows))
  .replaceAll('__TIMELINE_HTML__', renderTimeline(versions))
  .replaceAll('__STATS_TAG__', statsTag)
  .replaceAll('__LD_JSON__', ldJson);

// Fail fast if any placeholder token leaked through.
const leftover = html.match(/__[A-Z0-9_]+__/g);
if (leftover && leftover.length > 0) {
  console.error(`error: leftover placeholder tokens: ${[...new Set(leftover)].join(', ')}`);
  process.exit(1);
}

writeFileSync(templatePath, html, 'utf8');
console.log(`rendered ${templatePath} (${latestTag}, ${versions.length} releases, ${shaRows.length} checksums)`);
