#!/bin/sh
# Install only in this checkout, on a fresh machine.
set -eu
cd "$(dirname "$0")"
test "$(uname -sm)" = "Darwin arm64" || { echo "macOS arm64 required"; exit 1; }
if [ -e .tools/blood ]; then
  .tools/blood --version | grep -F 'blood 0.0.28 '
  exit 0
fi
mkdir -p .tools
cd .tools
file=blood-0.0.28-macos-arm64.tar.gz
curl -fsSL --proto '=https' --proto-redir '=https' --retry 2 -o "$file" "https://github.com/anomalyco/blood/releases/download/v0.0.28/$file"
echo "67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1  $file" | shasum -a 256 -c -
tar -xzf "$file"
./blood --version
