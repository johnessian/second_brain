"""
Migration script to add hierarchical tags and conversation_tag association table,
initialize Root and Uncategorized tags, and assign Uncategorized to all conversations.
"""
import sqlite3
import os

DB_PATH = "/home/ionut/16-transcripter/transcriber-main.db"

CREATE_TAGS_TABLE = '''
CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(64) NOT NULL,
    parent_id INTEGER REFERENCES tags(id) ON DELETE CASCADE,
    is_special BOOLEAN NOT NULL DEFAULT 0,
    UNIQUE(parent_id, name)
);
'''

CREATE_CONVERSATION_TAG_TABLE = '''
CREATE TABLE IF NOT EXISTS conversation_tag (
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (conversation_id, tag_id)
);
'''

# Ensure Root and Uncategorized tags
def ensure_special_tags(conn):
    cur = conn.cursor()
    # Check if Root exists
    cur.execute("SELECT id FROM tags WHERE name = 'Root' AND parent_id IS NULL AND is_special = 1")
    row = cur.fetchone()
    if row:
        root_id = row[0]
    else:
        cur.execute("INSERT INTO tags (name, parent_id, is_special) VALUES ('Root', NULL, 1)")
        root_id = cur.lastrowid
    # Check if Uncategorized exists
    cur.execute("SELECT id FROM tags WHERE name = 'Uncategorized' AND parent_id = ? AND is_special = 1", (root_id,))
    row = cur.fetchone()
    if row:
        uncategorized_id = row[0]
    else:
        cur.execute("INSERT INTO tags (name, parent_id, is_special) VALUES ('Uncategorized', ?, 1)", (root_id,))
        uncategorized_id = cur.lastrowid
    conn.commit()
    return root_id, uncategorized_id

# Assign Uncategorized to all conversations that have no tags
def assign_uncategorized_to_all(conn, uncategorized_id):
    cur = conn.cursor()
    # Find conversations with no tags
    cur.execute('''
        SELECT c.id FROM conversations c
        LEFT JOIN conversation_tag ct ON c.id = ct.conversation_id
        WHERE ct.conversation_id IS NULL
    ''')
    rows = cur.fetchall()
    for (conversation_id,) in rows:
        cur.execute("INSERT OR IGNORE INTO conversation_tag (conversation_id, tag_id) VALUES (?, ?)", (conversation_id, uncategorized_id))
    conn.commit()

def migrate():
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(CREATE_TAGS_TABLE)
        conn.executescript(CREATE_CONVERSATION_TAG_TABLE)
        root_id, uncategorized_id = ensure_special_tags(conn)
        assign_uncategorized_to_all(conn, uncategorized_id)
        print("Migration completed successfully.")
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
