#!/bin/bash
# Keep relative task/result paths relative to the caller. Never install packages.
set -eu
umask 077
base="$(CDPATH= cd -P "$(dirname "$0")" && pwd)"
platform="$(uname -s)"
case "${1:-}" in
  --macos) platform=Darwin; shift ;;
  --linux) platform=Linux; shift ;;
esac
case "$platform" in
  Darwin)
    export PATH="${PATH:-/usr/bin:/bin}:/opt/homebrew/bin:/usr/local/bin"
    parent="$HOME/Library/Application Support/SIEVE"
    label=macOS ;;
  Linux)
    case "${XDG_STATE_HOME:-}" in
      /*) parent="$XDG_STATE_HOME/sieve" ;;
      *) parent="$HOME/.local/state/sieve" ;;
    esac
    label=Linux ;;
  *) printf '%s\n' '请在 Linux 或 macOS 上运行 SIEVE。' >&2; exit 2 ;;
esac
if [ "${1:-}" = "--verify-evidence" ]; then
  [ "$#" = 1 ] || exit 2
  command -v python3 >/dev/null || { echo '证据复核需要 Python 3。' >&2; exit 1; }
  exec python3 -I -B "$base/evaluation/verify_runtime.py"
fi
if ! command -v node >/dev/null || ! node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 20 ? 0 : 1)' 2>/dev/null; then
  printf '%s\n' 'SIEVE 需要 Node.js 20 或更高版本。请运行 node -v 检查。' '若尚未安装，可从 https://nodejs.org/ 获取对应版本。' >&2
  if [ -t 0 ] && [ "$#" = 0 ]; then read -r -p '按回车退出。' _ || true; fi
  exit 1
fi
case "${1:-}" in
  --check) [ "$#" = 1 ] || exit 2; exec node "$base/agent/smoke.mjs" ;;
  --help|-h|help) exec node "$base/agent/terminal.mjs" "$label" "$parent" --help ;;
  status|pending|doctor|review|start|finish|abort|feedback-packet)
    cmd="$1"; shift
    exec node "$base/agent/session.mjs" "$cmd" "$parent/session" "$@" ;;
  '') exec node "$base/agent/terminal.mjs" "$label" "$parent" ;;
  *) printf '%s\n' '无效命令。运行 ./sieve --help 查看用法。' >&2; exit 2 ;;
esac
