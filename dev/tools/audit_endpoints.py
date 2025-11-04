#!/usr/bin/env python3
"""
Endpoint Audit Tool - FastAPI Endpoint Inventory and Comparison

This tool extracts all FastAPI endpoints from Python files and can compare
old vs new implementations to ensure no endpoints are accidentally missed
during refactoring.

Usage:
    # List endpoints in a file
    python audit_endpoints.py list backend/main.py

    # List endpoints in a directory (recursively)
    python audit_endpoints.py list backend/routers/

    # Compare old vs new (find missing endpoints)
    python audit_endpoints.py compare backend/main_old.py backend/routers/

    # Generate report
    python audit_endpoints.py compare backend/main_old.py backend/routers/ --report

Author: Generated for transcripter project refactoring safety
Date: 2025-11-04
"""

import re
import sys
from pathlib import Path
from typing import List, Tuple, Set
from collections import defaultdict


def extract_endpoints_from_file(file_path: Path) -> List[Tuple[str, str, str]]:
    """
    Extract all FastAPI endpoints from a Python file.

    Args:
        file_path: Path to Python file to analyze

    Returns:
        List of tuples: (method, path, file_name)
        Example: [('GET', '/conversations/', 'main.py'), ...]
    """
    if not file_path.exists():
        print(f"Warning: File not found: {file_path}", file=sys.stderr)
        return []

    try:
        content = file_path.read_text()
    except Exception as e:
        print(f"Error reading {file_path}: {e}", file=sys.stderr)
        return []

    endpoints = []

    # Match patterns like:
    # @app.get("/path")
    # @router.post("/path")
    # @conversation_tags_router.get("/path", response_model=...)
    # Matches any word followed by .get/post/put/patch/delete
    pattern = r'@\w+\.(get|post|put|patch|delete)\s*\(\s*["\']([^"\']+)["\']'

    for match in re.finditer(pattern, content, re.MULTILINE):
        method = match.group(1).upper()
        path = match.group(2)
        endpoints.append((method, path, file_path.name))

    return endpoints


def extract_endpoints_from_directory(dir_path: Path) -> List[Tuple[str, str, str]]:
    """
    Extract all FastAPI endpoints from all Python files in a directory.

    Args:
        dir_path: Path to directory to analyze (searches recursively)

    Returns:
        List of tuples: (method, path, file_name)
    """
    if not dir_path.exists():
        print(f"Error: Directory not found: {dir_path}", file=sys.stderr)
        return []

    if not dir_path.is_dir():
        return extract_endpoints_from_file(dir_path)

    endpoints = []

    for py_file in sorted(dir_path.rglob("*.py")):
        # Skip __pycache__ and test files
        if '__pycache__' in str(py_file) or 'test' in py_file.name:
            continue

        file_endpoints = extract_endpoints_from_file(py_file)
        endpoints.extend(file_endpoints)

    return endpoints


def format_endpoint(method: str, path: str) -> str:
    """Format endpoint as 'METHOD /path'"""
    return f"{method:6} {path}"


def list_endpoints(path: str) -> None:
    """List all endpoints found in path (file or directory)"""
    target = Path(path)

    if not target.exists():
        print(f"Error: Path not found: {path}", file=sys.stderr)
        sys.exit(1)

    print(f"Scanning: {path}")
    print("-" * 80)

    endpoints = extract_endpoints_from_directory(target)

    if not endpoints:
        print("No endpoints found.")
        return

    # Group by file
    by_file = defaultdict(list)
    for method, path, filename in endpoints:
        by_file[filename].append((method, path))

    # Print grouped by file
    total = 0
    for filename in sorted(by_file.keys()):
        print(f"\n{filename}:")
        for method, path in sorted(by_file[filename]):
            print(f"  {format_endpoint(method, path)}")
            total += 1

    print(f"\n{'-' * 80}")
    print(f"Total endpoints: {total}")


def compare_endpoints(old_path: str, new_path: str, report: bool = False) -> None:
    """Compare endpoints between old and new implementations"""
    old_target = Path(old_path)
    new_target = Path(new_path)

    if not old_target.exists():
        print(f"Error: Old path not found: {old_path}", file=sys.stderr)
        sys.exit(1)

    if not new_target.exists():
        print(f"Error: New path not found: {new_path}", file=sys.stderr)
        sys.exit(1)

    print(f"Comparing endpoints:")
    print(f"  OLD: {old_path}")
    print(f"  NEW: {new_path}")
    print("=" * 80)

    # Extract endpoints
    old_endpoints = extract_endpoints_from_directory(old_target)
    new_endpoints = extract_endpoints_from_directory(new_target)

    # Convert to sets (ignoring filename)
    old_set = set((method, path) for method, path, _ in old_endpoints)
    new_set = set((method, path) for method, path, _ in new_endpoints)

    # Find differences
    missing = sorted(old_set - new_set)
    added = sorted(new_set - old_set)
    kept = sorted(old_set & new_set)

    # Print results
    if report:
        print(f"\n📊 ENDPOINT MIGRATION REPORT")
        print("=" * 80)

    if kept:
        print(f"\n✅ MIGRATED ({len(kept)} endpoints):")
        for method, path in kept:
            print(f"  {format_endpoint(method, path)}")

    if missing:
        print(f"\n❌ MISSING IN NEW CODE ({len(missing)} endpoints):")
        for method, path in missing:
            print(f"  {format_endpoint(method, path)}")

    if added:
        print(f"\n➕ ADDED IN NEW CODE ({len(added)} endpoints):")
        for method, path in added:
            print(f"  {format_endpoint(method, path)}")

    # Summary
    print("\n" + "=" * 80)
    print(f"SUMMARY:")
    print(f"  Old endpoints:  {len(old_set)}")
    print(f"  New endpoints:  {len(new_set)}")
    print(f"  Migrated:       {len(kept)}")
    print(f"  Missing:        {len(missing)}")
    print(f"  Added:          {len(added)}")

    if missing:
        print(f"\n⚠️  WARNING: {len(missing)} endpoint(s) missing in new code!")
        sys.exit(1)
    elif added and not report:
        print(f"\n✅ All old endpoints migrated (plus {len(added)} new ones)")
    else:
        print(f"\n✅ All endpoints accounted for!")


def print_usage():
    """Print usage information"""
    print(__doc__)


def main():
    """Main entry point"""
    if len(sys.argv) < 3:
        print_usage()
        sys.exit(1)

    command = sys.argv[1]

    if command == "list":
        if len(sys.argv) < 3:
            print("Error: list command requires a path argument", file=sys.stderr)
            print_usage()
            sys.exit(1)
        list_endpoints(sys.argv[2])

    elif command == "compare":
        if len(sys.argv) < 4:
            print("Error: compare command requires two path arguments", file=sys.stderr)
            print_usage()
            sys.exit(1)

        report = "--report" in sys.argv
        compare_endpoints(sys.argv[2], sys.argv[3], report)

    else:
        print(f"Error: Unknown command: {command}", file=sys.stderr)
        print_usage()
        sys.exit(1)


if __name__ == "__main__":
    main()
