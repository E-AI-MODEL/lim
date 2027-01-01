#!/usr/bin/env bash
# Synthetic examples, no external data, no existing repository modification.
set -euo pipefail
out="${1:-$(mktemp -d)}"
mkdir -p "$out"; out="$(cd "$out" && pwd)"
command -v eai-lim >/dev/null
git --version >/dev/null
release="$out/release-demo"
eai-lim project init --template github-release --directory "$release"
(
  cd "$release"
  git init -q
  git config user.name "LIM Example"
  git config user.email "fixture@example.invalid"
  printf '%s\n' '{"engines":{"node":">=20"},"dependencies":{},"private":true}' >package.json
  git add package.json; git commit -qm first; git tag v1.0.0
  printf '%s\n' '{"engines":{"node":">=24"},"dependencies":{},"private":true}' >package.json
  git add package.json; git commit -qm second; git tag v1.1.0
  eai-lim project release --current v1.1.0 --previous v1.0.0
)
config="$out/configuration-demo"
eai-lim project init --template configuration --directory "$config"
(
  cd "$config"
  eai-lim project capture
  printf '%s\n' '{"features":{"enabled":false},"logging":{"level":"info"},"retentionDays":30}' >settings.json
  eai-lim project capture
  eai-lim project report
)
audit="$out/audit-demo"
eai-lim project init --template audit --directory "$audit"
(
  cd "$audit"
  eai-lim project capture
  printf '%s\n' '{"auditLogging":false,"retentionDays":30,"externalSharing":false}' >controls.json
  eai-lim project capture
  eai-lim project report
)
for p in "$release" "$config" "$audit"; do
  test -s "$p/.lim/report/report.json" && test -s "$p/.lim/report/report.md"
  printf '%s\n' "$p/.lim/report/report.md"
done
