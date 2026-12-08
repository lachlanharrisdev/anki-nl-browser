#!/usr/bin/env python3
#
## @file build.py
#  @brief Build script for creating .ankiaddon package.
#
#  This script:
#  1. cleans `__pycache__/` directories
#  2. creates a `.ankiaddon` zip file with proper structure
#  3. names the file based on version in `manifest.json`
#
#  @author Lachlan Harris
#  @date 2026-12-08

import json
import shutil
import zipfile
from pathlib import Path

INCLUDE_FILES = [
    "__init__.py",
    "manifest.json",
    "src",
    "README.md",
    "LICENSE.txt",
]


def add_path_to_zip(zf: zipfile.ZipFile, root_dir: Path, item_name: str) -> None:
    target = root_dir / item_name
    if not target.exists():
        print(f"  Warning: {item_name} not found, skipping")
        return

    if target.is_file():
        zf.write(target, target.relative_to(root_dir).as_posix())
    elif target.is_dir():
        for file_path in sorted(target.rglob("*")):
            if file_path.is_file() and "__pycache__" not in file_path.parts:
                zf.write(file_path, file_path.relative_to(root_dir).as_posix())


def clean_pycache(root_dir: Path) -> None:
    """!
    @brief Remove all __pycache__ directories.
    """
    print("Cleaning __pycache__ directories...")
    for pycache_dir in root_dir.rglob("__pycache__"):
        print(f"  Removing {pycache_dir}")
        shutil.rmtree(pycache_dir)


def get_version(manifest_path: Path) -> str:
    """!
    @brief Extract version from manifest.json.
    """
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    return manifest.get("version", "unknown")


def get_package_name(manifest_path: Path) -> str:
    """!
    @brief Extract addon package name from manifest.json.
    """
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    return manifest.get("package", "unknown")


def create_ankiaddon(root_dir: Path, output_dir: Path, version: str, package_name: str) -> Path:
    """!
    @brief Create .ankiaddon file.

    NOTE: The zip should NOT include the top-level folder.
    Files should be at the root of the zip.
    """
    output_dir.mkdir(exist_ok=True)
    output_file = output_dir / f"{package_name}-{version}.ankiaddon"

    print(f"\nCreating {output_file.name}...")

    with zipfile.ZipFile(output_file, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_name in INCLUDE_FILES:
            add_path_to_zip(zf, root_dir, file_name)

    return output_file


def main():
    """!
    @brief Main build process.
    """

    script_dir = Path(__file__).parent
    print(f"Building add-on from: {script_dir}\n")

    clean_pycache(script_dir)

    manifest_path = script_dir / "manifest.json"
    version = get_version(manifest_path)
    package_name = get_package_name(manifest_path)
    print(f"Version: {version}\n")

    out_dir = script_dir / "dist"
    out_file = create_ankiaddon(script_dir, out_dir, version, package_name)

    size_bytes = out_file.stat().st_size
    size_kb = size_bytes / 1024

    print("\nBuild complete")
    print(f"  Output: {out_file}")
    print(f"  Size: {size_kb:.1f} KB")


if __name__ == "__main__":
    main()
