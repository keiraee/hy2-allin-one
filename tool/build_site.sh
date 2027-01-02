#!/usr/bin/env bash
set -euo pipefail

repo="${SITE_REPOSITORY:-keiraee/hy2-allin-one}"
site_url="${SITE_URL:-https://keiraee.github.io/hy2-allin-one}"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
out="${1:-$root/build/site}"

if ! command -v node >/dev/null 2>&1; then
  echo "error: tool/render_site.mjs needs Node.js on PATH" >&2
  exit 1
fi

rm -rf "$out"
mkdir -p "$out"
cp -R "$root/site/." "$out/"

tag=""
if stars="$(gh api "repos/$repo" --jq '.stargazers_count' 2>/dev/null)" &&
  release="$(gh api "repos/$repo/releases/latest" --jq ".tag_name, ({
  tag: .tag_name,
  publishedAt: .published_at,
  assets: [.assets[] | {name, size, digest, browser_download_url}],
  stars: $stars
} | tojson)" 2>/dev/null)"; then
  { read -r tag && read -r json; } <<<"$release"
  printf '%s\n' "$json" >"$out/release.json"
else
  echo "warning: no release metadata from $repo; falling back to CHANGELOG.md" >&2
fi

if [[ -n "$tag" ]] && ! git -C "$root" rev-parse -q --verify "refs/tags/$tag" >/dev/null 2>&1; then
  git -C "$root" fetch -q --depth=1 origin "refs/tags/$tag:refs/tags/$tag" 2>/dev/null || true
fi

# Pull CHANGELOG.md from the released tag so unreleased edits never appear ahead of releases.
if [[ -n "$tag" ]] && git -C "$root" show "$tag:CHANGELOG.md" >"$out/CHANGELOG.md" 2>/dev/null; then
  :
else
  cp "$root/CHANGELOG.md" "$out/CHANGELOG.md"
fi

# Pull SHA256SUMS from the released tag when present, falling back to working tree.
if [[ -n "$tag" ]] && git -C "$root" show "$tag:SHA256SUMS" >"$out/SHA256SUMS" 2>/dev/null; then
  :
elif [[ -f "$root/SHA256SUMS" ]]; then
  cp "$root/SHA256SUMS" "$out/SHA256SUMS"
fi

node "$root/tool/render_site.mjs" "$out" "$site_url"
echo "site assembled in $out"
