#!/usr/bin/env python3
##
# @file build.py
# @brief Build script for creating .ankiaddon package.
#
# This script:
# 1. cleans `__pycache__/` directories
# 2. creates a `.ankiaddon` zip file with proper structure
# 3. names the file based on version in `manifest.json`
#
# @author Lachlan Harris
# @date 2026-12-07

import json
import shutil
import zipfile
from pathlib import Path

INCLUDE_FILES = [
    "__init__.py",
    "manifest.json",
    "README.md",
    "LICENSE.txt",
]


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
            file_path = root_dir / file_name
            if file_path.exists():
                print(f"  Adding {file_name}")
                zf.write(file_path, file_name)
            else:
                print(f"  Warning: {file_name} not found, skipping")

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
