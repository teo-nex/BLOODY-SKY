#!/bin/bash
# Run in a clean checkout with the pinned Python build environment activated.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -sm)" == "Darwin arm64" ]]
export COPYFILE_DISABLE=1 PYTHONDONTWRITEBYTECODE=1
package=BLOODY-SKY-0.1.0-macos-arm64
out="$PWD/dist"
mkdir -p "$out" .tools
work="$(mktemp -d "$PWD/.tools/build.XXXXXXXX")"
trap 'rm -rf "$work"' EXIT
export PYINSTALLER_CONFIG_DIR="$work/config"
compiler=.tools/blood-0.0.28-macos-arm64.tar.gz
if [[ ! -f "$compiler" ]]; then ./setup-blood.sh; fi
echo "67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1  $compiler" | shasum -a 256 -c -
python -m PyInstaller --clean --noconfirm --onedir --name bloody-sky --target-arch arm64 \
  --add-data "$PWD/bloodsky/guard.py:bloodsky" --distpath "$work" --workpath "$work/obj" \
  --specpath "$work" --paths "$PWD" "$PWD/bloody-sky"
root="$work/$package"
mv "$work/bloody-sky" "$root"
mkdir "$root/.tools" "$root/notices"
tar -xzf "$compiler" -C "$root/.tools"
git archive HEAD examples skill | tar -xf - -C "$root"
cp scripts/START.md "$root/README.md"
python - "$root/notices" <<'PY'
from pathlib import Path
from importlib.metadata import distribution
import sys, sysconfig, shutil
target=Path(sys.argv[1])
shutil.copyfile(Path(sysconfig.get_path("stdlib"))/"LICENSE.txt", target/"Python.txt")
pkg=distribution("pyinstaller")
license=next(f for f in pkg.files if f.name=="COPYING.txt" and ".dist-info" in str(f))
shutil.copyfile(pkg.locate_file(license), target/"PyInstaller.txt")
PY
codesign --verify --strict "$root/bloody-sky"
tar -C "$work" --no-mac-metadata -czf "$work/$package.tar.gz" "$package"
mkdir "$work/clean install"
tar -xzf "$work/$package.tar.gz" -C "$work/clean install"
python scripts/smoke.py "$work/clean install/$package"
cp "$work/$package.tar.gz" "$out/"
(cd "$out" && shasum -a 256 "$package.tar.gz" > SHA256SUMS && shasum -a 256 -c SHA256SUMS)
