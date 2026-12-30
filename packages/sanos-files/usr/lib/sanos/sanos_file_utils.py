#!/usr/bin/env python3
"""SanOS Advanced File Utilities (Stage 6).

Provides safe ZIP, TAR, and 7z archive creation/extraction with strict
path-traversal (Zip Slip / Tar Slip) protection, checksums (SHA-256 / SHA-512 / MD5),
and Rust-accelerated delegates for storage analysis, large files, duplicates,
batch rename, comparison, and guarded secure deletion.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path


def _is_safe_member_path(dest_dir: Path, member_name: str) -> bool:
    dest_resolved = dest_dir.resolve()
    target = (dest_dir / member_name).resolve()
    try:
        target.relative_to(dest_resolved)
        return True
    except ValueError:
        return False


def compute_checksums(path: Path) -> dict[str, str]:
    sha256 = hashlib.sha256()
    sha512 = hashlib.sha512()
    md5 = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            sha256.update(chunk)
            sha512.update(chunk)
            md5.update(chunk)
    return {
        "sha256": sha256.hexdigest(),
        "sha512": sha512.hexdigest(),
        "md5": md5.hexdigest(),
    }


def list_archive(archive: Path) -> list[str]:
    low = archive.name.lower()
    if low.endswith(".zip"):
        with zipfile.ZipFile(archive, "r") as zf:
            return zf.namelist()
    if low.endswith((".tar", ".tar.gz", ".tgz", ".tar.xz", ".tar.bz2")):
        with tarfile.open(archive, "r:*") as tf:
            return [m.name for m in tf.getmembers()]
    if low.endswith(".7z"):
        if not shutil.which("7z"):
            raise RuntimeError("7z utility is not installed. Install optional `7zip` or `p7zip-full` via App Store.")
        r = subprocess.run(["7z", "l", "-ba", str(archive)], capture_output=True, text=True, check=True)
        return [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
    raise ValueError(f"Unsupported archive format: {archive.name}")


def extract_archive_safe(archive: Path, dest_dir: Path) -> list[str]:
    """Extract ZIP, TAR*, or 7z safely, blocking path traversal attacks."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    low = archive.name.lower()
    extracted: list[str] = []

    if low.endswith(".zip"):
        with zipfile.ZipFile(archive, "r") as zf:
            for member in zf.namelist():
                if not _is_safe_member_path(dest_dir, member):
                    raise ValueError(f"Blocked unsafe archive path (Zip Slip): {member}")
            zf.extractall(dest_dir)
            extracted = zf.namelist()
        return extracted

    if low.endswith((".tar", ".tar.gz", ".tgz", ".tar.xz", ".tar.bz2")):
        with tarfile.open(archive, "r:*") as tf:
            members = tf.getmembers()
            for m in members:
                if not _is_safe_member_path(dest_dir, m.name):
                    raise ValueError(f"Blocked unsafe archive path (Tar Slip): {m.name}")
                if m.issym() or m.islnk():
                    if m.linkname.startswith("/") or ".." in m.linkname.split("/"):
                        raise ValueError(f"Blocked unsafe symlink inside tar: {m.name} -> {m.linkname}")
            tf.extractall(dest_dir, members=members)
            extracted = [m.name for m in members]
        return extracted

    if low.endswith(".7z"):
        if not shutil.which("7z"):
            raise RuntimeError("7z utility is not installed. Install optional `7zip` or `p7zip-full` via App Store.")
        # Check member paths before extraction
        for line in list_archive(archive):
            parts = line.split(None, 5)
            if len(parts) >= 6 and not _is_safe_member_path(dest_dir, parts[5]):
                raise ValueError(f"Blocked unsafe 7z archive path: {parts[5]}")
        subprocess.run(["7z", "x", "-y", f"-o{dest_dir}", str(archive)], check=True, capture_output=True, text=True)
        return [str(dest_dir)]

    raise ValueError(f"Unsupported archive format: {archive.name}")


def create_archive(sources: list[Path], out_archive: Path, fmt: str = "zip") -> Path:
    fmt = fmt.lower().lstrip(".")
    out_archive.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "zip":
        with zipfile.ZipFile(out_archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for src in sources:
                if src.is_dir():
                    for p in src.rglob("*"):
                        if p.is_file():
                            zf.write(p, arcname=p.relative_to(src.parent))
                elif src.is_file():
                    zf.write(src, arcname=src.name)
        return out_archive
    if fmt in ("tar", "tar.gz", "tgz"):
        mode = "w:gz" if fmt in ("tar.gz", "tgz") else "w"
        with tarfile.open(out_archive, mode) as tf:
            for src in sources:
                tf.add(src, arcname=src.name)
        return out_archive
    if fmt == "7z":
        if not shutil.which("7z"):
            raise RuntimeError("7z utility is not installed. Install optional `7zip` or `p7zip-full` via App Store.")
        subprocess.run(["7z", "a", str(out_archive)] + [str(s) for s in sources], check=True, capture_output=True, text=True)
        return out_archive
    raise ValueError(f"Unsupported archive creation format: {fmt}")


def run_rs_tool(args: list[str], timeout: int = 30, bin_path: str | None = None) -> tuple[int, str]:
    exe = bin_path or shutil.which("sanos-files-rs") or "/usr/bin/sanos-files-rs"
    try:
        r = subprocess.run([exe] + args, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except Exception as exc:
        return 1, str(exc)
