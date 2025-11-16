#!/usr/bin/env python3
"""
Database Verification Utility

Finds the correct database location from config and reports its state.
Use this BEFORE making any assumptions about the database!

Usage:
    python scripts/verify_database.py
"""

import os
import sys
from pathlib import Path

# Add backend to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from dotenv import load_dotenv
import sqlite3


def parse_sqlite_url(database_url: str) -> str:
    """Extract file path from SQLite URL."""
    if not database_url.startswith("sqlite:///"):
        raise ValueError(f"Not a SQLite URL: {database_url}")

    # Remove sqlite:/// prefix
    path = database_url.replace("sqlite:///", "")

    # Handle windows paths (sqlite:////C:/...)
    if path.startswith("/") and len(path) > 2 and path[2] == ":":
        path = path[1:]  # Remove leading slash for Windows

    return path


def get_database_path() -> str:
    """Get database path from .env configuration."""
    # Load .env from backend directory
    env_path = backend_dir / ".env"

    if not env_path.exists():
        raise FileNotFoundError(f".env file not found at: {env_path}")

    load_dotenv(env_path)

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL not found in .env file")

    # Parse SQLite URL
    db_path = parse_sqlite_url(database_url)

    return db_path


def verify_database(db_path: str):
    """Verify database exists and report its state."""
    print(f"=" * 80)
    print(f"DATABASE VERIFICATION")
    print(f"=" * 80)

    # Check file existence
    if not os.path.exists(db_path):
        print(f"\n❌ ERROR: Database file does not exist!")
        print(f"   Expected path: {db_path}")
        return False

    print(f"\n✅ Database file exists")
    print(f"   Path: {db_path}")

    # Check file size
    size_bytes = os.path.getsize(db_path)
    size_mb = size_bytes / (1024 * 1024)
    print(f"   Size: {size_mb:.2f} MB ({size_bytes:,} bytes)")

    # Check modification time
    mtime = os.path.getmtime(db_path)
    from datetime import datetime
    mod_time = datetime.fromtimestamp(mtime)
    print(f"   Last modified: {mod_time.strftime('%Y-%m-%d %H:%M:%S')}")

    print(f"\n{'-' * 80}")
    print(f"TABLE COUNTS")
    print(f"{'-' * 80}")

    # Connect and get table counts
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    tables_to_check = [
        ("conversations", "Total conversations"),
        ("speakers", "Total speakers"),
        ("transcript_segments", "Total transcript segments"),
        ("conversation_embeddings", "Conversation embeddings (HybridRAG)"),
        ("segment_embeddings", "Segment embeddings (HybridRAG)"),
        ("tags", "Total tags"),
    ]

    counts = {}
    for table, description in tables_to_check:
        try:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = cursor.fetchone()[0]
            counts[table] = count
            status = "✅" if count > 0 else "⚠️ "
            print(f"{status} {description:45s}: {count:>10,}")
        except sqlite3.OperationalError:
            counts[table] = None
            print(f"❌ {description:45s}: Table not found")

    conn.close()

    # Analysis
    print(f"\n{'-' * 80}")
    print(f"ANALYSIS")
    print(f"{'-' * 80}")

    conversations = counts.get("conversations", 0)
    segments = counts.get("transcript_segments", 0)
    conv_embeddings = counts.get("conversation_embeddings", 0)
    seg_embeddings = counts.get("segment_embeddings", 0)

    if conversations == 0:
        print("\n📝 Database appears to be EMPTY (no conversations)")
        print("   - No migration needed")
        print("   - Start using HybridRAG mode immediately")
    elif conv_embeddings == 0 and seg_embeddings == 0:
        print("\n🚨 MIGRATION REQUIRED!")
        print(f"   - {conversations:,} conversations need embeddings")
        print(f"   - {segments:,} segments need embeddings")
        print(f"\n   Estimated migration time:")
        est_time_sec = (conversations * 0.05) + (segments * 0.05)
        est_time_min = est_time_sec / 60
        print(f"   - ~{est_time_min:.1f} minutes of CPU embedding generation")
        print(f"\n   To migrate:")
        print(f"   1. Enable HybridRAG: export HYBRIDRAG_ENABLED=true")
        print(f"   2. Run: curl -X POST http://localhost:8000/conversations/batch-embed")
    elif conv_embeddings < conversations or seg_embeddings < segments:
        print("\n⚠️  PARTIAL MIGRATION DETECTED")
        print(f"   - {conversations - conv_embeddings} conversations still need embeddings")
        print(f"   - {segments - seg_embeddings} segments still need embeddings")
        print(f"\n   To complete migration:")
        print(f"   - Run: curl -X POST http://localhost:8000/conversations/batch-embed")
    else:
        print("\n✅ FULLY MIGRATED")
        print(f"   - All {conversations:,} conversations have embeddings")
        print(f"   - All {segments:,} segments have embeddings")
        print(f"   - HybridRAG semantic search ready to use!")

    print(f"\n{'-' * 80}")
    return True


def main():
    """Main entry point."""
    try:
        db_path = get_database_path()
        verify_database(db_path)
    except Exception as e:
        print(f"\n❌ ERROR: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
