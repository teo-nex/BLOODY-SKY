"""Build for the host and test the resulting archive in a clean, separate directory."""

import argparse
import hashlib
import os
import platform
import runpy
import shutil
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
import zipfile
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / ".tools"
VERSION = runpy.run_path(str(ROOT / "bloodsky/__init__.py"))["__version__"]
BLOOD = "0.0.28"
TARGETS = {
    ("Darwin", "arm64"): (
        "macos-arm64",
        "67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1",
    ),
    ("Linux", "x86_64"): (
        "linux-x86_64",
        "6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b",
    ),
    ("Windows", "amd64"): (
        "windows-x86_64",
        "096ab95093b94792736121437f43f5eed7a240d14030196c126db79dd1f6aa0b",
    ),
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unpack(path, dest):
    dest.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            archive.extractall(dest)
    else:
        with tarfile.open(path) as archive:
            archive.extractall(dest, filter="data")


def compiler_archive(path, target, suffix, digest):
    filename = f"blood-{BLOOD}-{target}{suffix}"
    if path is None:
        path = TOOLS / filename
        if not path.exists():
            url = f"https://github.com/anomalyco/blood/releases/download/v{BLOOD}/{filename}"
            with tempfile.TemporaryDirectory(dir=TOOLS) as temp:
                part = Path(temp) / filename
                subprocess.run(
                    [
                        "curl",
                        "-fsSL",
                        "--retry",
                        "2",
                        "--proto",
                        "=https",
                        "--proto-redir",
                        "=https",
                        url,
                        "-o",
                        part,
                    ],
                    check=True,
                )
                if sha(part) != digest:
                    raise ValueError("Blood download failed SHA256")
                part.replace(path)
    if path.name != filename or sha(path) != digest:
        raise ValueError("Unexpected Blood distribution or SHA256")
    return path


def notices(root):
    folder = root / "notices"
    folder.mkdir()
    choices = [
        Path(sysconfig.get_path("stdlib")) / "LICENSE.txt",
        Path(sys.base_prefix) / "LICENSE.txt",
    ]
    shutil.copyfile(next(p for p in choices if p.exists()), folder / "Python.txt")
    pkg = distribution("pyinstaller")
    license_file = next(f for f in pkg.files if f.name == "COPYING.txt" and ".dist-info" in str(f))
    shutil.copyfile(pkg.locate_file(license_file), folder / "PyInstaller.txt")
    if sys.platform == "linux":
        for package in (
            "libssl3t64",
            "libffi8",
            "libbz2-1.0",
            "liblzma5",
            "zlib1g",
            "libexpat1",
            "libmpdec3",
            "libuuid1",
        ):
            license_file = Path("/usr/share/doc") / package / "copyright"
            if license_file.is_file():
                shutil.copyfile(license_file, folder / (package + ".txt"))


def portable_owner(info):
    # Distribution archives should not disclose the build account or its uid.
    info.uid = info.gid = 0
    info.uname = info.gname = "root"
    return info


def package(work, target, suffix, compiler):
    name = f"BLOODY-SKY-{VERSION}-{target}"
    root = work / name
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--clean",
            "--noconfirm",
            "--onedir",
            "--noupx",
            "--name",
            "bloody-sky",
            "--add-data",
            str(ROOT / "bloodsky/guard.py") + ":bloodsky",
            "--distpath",
            work,
            "--workpath",
            work / "obj",
            "--specpath",
            work,
            "--paths",
            ROOT,
            ROOT / "bloody-sky",
        ],
        cwd=ROOT,
        env=dict(os.environ, PYINSTALLER_CONFIG_DIR=str(work / "config")),
        check=True,
    )
    (work / "bloody-sky").rename(root)
    unpack(compiler, root / ".tools")
    # Explicit list: never include local runs, caches or other user projects.
    for example, names in {
        "offline": "bloodsky.json cases.json clamp.py score.py shift.py",
        "cart": "bloodsky.json cases.json checkout.py discount.js shipping.js subtotal.py total.py check_oracle.cjs check_source.py oracle.cjs oracles.py",
    }.items():
        rel = Path("examples") / example
        (root / rel).mkdir(parents=True)
        for file in names.split():
            shutil.copyfile(ROOT / rel / file, root / rel / file)
    skill = Path("skill/bloody-sky/SKILL.md")
    (root / skill.parent).mkdir(parents=True)
    shutil.copyfile(ROOT / skill, root / skill)
    shutil.copyfile(ROOT / "scripts/START.md", root / "README.md")
    notices(root)
    if sys.platform == "darwin":
        subprocess.run(["codesign", "--verify", "--strict", root / "bloody-sky"], check=True)
    archive = work / (name + suffix)
    if suffix == ".zip":
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=5) as z:
            for file in sorted(root.rglob("*")):
                if file.is_file():
                    z.write(file, file.relative_to(work))
    else:
        with tarfile.open(archive, "w:gz", compresslevel=5) as tar:
            tar.add(root, arcname=name, filter=portable_owner)
    clean = work / "clean install"
    unpack(archive, clean)
    subprocess.run([sys.executable, ROOT / "scripts/smoke.py", clean / name], check=True)
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    archive.replace(out / archive.name)
    files = sorted(out.glob(f"BLOODY-SKY-{VERSION}-*"))
    lines = [f"{sha(f)}  {f.name}\n" for f in files if f.name.endswith((".tar.gz", ".zip"))]
    (out / "SHA256SUMS").write_bytes("".join(lines).encode("ascii"))
    print(*lines, sep="", end="")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler-archive", type=Path)
    parser.add_argument("--setup", action="store_true", help="only install Blood in this checkout")
    args = parser.parse_args()
    host = (platform.system(), platform.machine().lower())
    if host not in TARGETS:
        parser.error(f"unsupported host {host}")
    target, digest = TARGETS[host]
    suffix = ".zip" if os.name == "nt" else ".tar.gz"
    TOOLS.mkdir(exist_ok=True)
    compiler = compiler_archive(args.compiler_archive, target, suffix, digest)
    if args.setup:
        unpack(compiler, TOOLS)
        return
    with tempfile.TemporaryDirectory(dir=TOOLS, prefix="b-") as directory:
        package(Path(directory), target, suffix, compiler)


if __name__ == "__main__":
    main()
