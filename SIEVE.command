#!/bin/bash
# Keep Finder and existing R36 automation on the original macOS session path.
set -eu
base="$(CDPATH= cd -P "$(dirname "$0")" && pwd)"
exec /bin/bash "$base/sieve" --macos "$@"
