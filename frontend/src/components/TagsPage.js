import React, { useEffect, useState } from 'react';
import Tree from 'rc-tree';
import 'rc-tree/assets/index.css';
import axios from 'axios';

const API_BASE_URL = 'http://localhost:8000';

function toTreeData(tags, rootId) {
  const nodes = {};
  tags.forEach(tag => {
    nodes[tag.id] = {
      key: tag.id,
      title: (
        <span style={{
          fontStyle: tag.is_special ? 'italic' : 'normal',
          color: tag.is_special ? '#888' : '#222',
        }}>
          {tag.name}
        </span>
      ),
      children: [],
      raw: tag
    };
  });
  Object.values(nodes).forEach(node => {
    const parentId = tags.find(t => t.id === node.key)?.parent_id;
    if (parentId && nodes[parentId]) {
      nodes[parentId].children.push(node);
    }
  });
  return Object.values(nodes).filter(node => Number(node.raw.parent_id) === Number(rootId));
}

function TagsPage() {
  const [tags, setTags] = useState([]);
  const [rootId, setRootId] = useState(null);
  const [treeData, setTreeData] = useState([]);
  const [selectedKey, setSelectedKey] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [newTagParentId, setNewTagParentId] = useState(null);
  const [newTagName, setNewTagName] = useState('');
  const [renamingTag, setRenamingTag] = useState(null);
  const [renameValue, setRenameValue] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    axios.get(`${API_BASE_URL}/tags`).then(res => {
      setTags(res.data);
      const root = res.data.find(t => t.name === 'Root');
      setRootId(root ? root.id : null);
      setTreeData(toTreeData(res.data, root ? root.id : null));
    });
  }, []);

  useEffect(() => {
    if (selectedKey) {
      axios.get(`${API_BASE_URL}/tags/${selectedKey}/conversations`).then(res => setConversations(res.data));
    } else {
      setConversations([]);
    }
  }, [selectedKey]);

  const handleCreateTag = (parentId) => {
    setNewTagParentId(parentId);
    setNewTagName('');
  };

  const handleCreateTagSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await axios.post(`${API_BASE_URL}/tags/`, { name: newTagName, parent_id: newTagParentId });
      const res = await axios.get(`${API_BASE_URL}/tags`);
      setTags(res.data);
      setTreeData(toTreeData(res.data, rootId));
      setNewTagParentId(null);
      setNewTagName('');
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to create tag');
    } finally {
      setLoading(false);
    }
  };

  const handleRenameTag = (tag) => {
    setRenamingTag(tag);
    setRenameValue(tag.name);
  };

  const handleRenameTagSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await axios.patch(`${API_BASE_URL}/tags/${renamingTag.id}`, { name: renameValue });
      const res = await axios.get(`${API_BASE_URL}/tags`);
      setTags(res.data);
      setTreeData(toTreeData(res.data, rootId));
      setRenamingTag(null);
      setRenameValue('');
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to rename tag');
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteTag = async (tagId) => {
    if (!window.confirm('Delete this tag?')) return;
    setLoading(true);
    setError(null);
    try {
      await axios.delete(`${API_BASE_URL}/tags/${tagId}`);
      const res = await axios.get(`${API_BASE_URL}/tags`);
      setTags(res.data);
      setTreeData(toTreeData(res.data, rootId));
      setSelectedKey(null); // Always clear selection after deletion
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to delete tag');
    } finally {
      setLoading(false);
    }
  };

  const handleAssignConversation = async (convId) => {
    if (!selectedKey) return;
    setLoading(true);
    setError(null);
    try {
      await axios.post(`${API_BASE_URL}/conversations/${convId}/tags`, { tag_names: [tags.find(t => t.id === selectedKey)?.name] });
      const res = await axios.get(`${API_BASE_URL}/tags/${selectedKey}/conversations`);
      setConversations(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to assign tag');
    } finally {
      setLoading(false);
    }
  };

  const handleRemoveConversation = async (convId) => {
    if (!selectedKey) return;
    setLoading(true);
    setError(null);
    try {
      const conv = conversations.find(c => c.id === convId);
      const tagObj = conv.tags.find(t => t.id === selectedKey);
      if (!tagObj) return;
      await axios.delete(`${API_BASE_URL}/conversations/${convId}/tags/${tagObj.id}`);
      const res = await axios.get(`${API_BASE_URL}/tags/${selectedKey}/conversations`);
      setConversations(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to remove tag');
    } finally {
      setLoading(false);
    }
  };

  const selectedTag = tags.find(t => t.id === selectedKey);
  const isSpecial = selectedTag?.is_special;
  const isRoot = selectedTag?.name === 'Root';

  return (
    <div style={{ display: 'flex', height: '90vh' }}>
      {/* Left: Tag Tree */}
      <div style={{ width: 350, borderRight: '1px solid #eee', padding: 16, overflowY: 'auto' }}>
        <h2>Tags</h2>
        <Tree
          treeData={treeData}
          defaultExpandAll
          selectedKeys={selectedKey ? [selectedKey] : []}
          onSelect={keys => setSelectedKey(keys[0])}
        />
        {/* Floating Buttons for Tag Actions */}
        <div style={{ marginTop: 16, display: 'flex', gap: 8 }}>
          {/* Add top-level tag button */}
          <button
            onClick={() => { setNewTagParentId(rootId); setNewTagName(''); }}
            title="Add top-level tag"
            style={{ fontWeight: 'bold', fontSize: 18 }}
          >+
          </button>
          {/* Add child button (not for special tags) */}
          {selectedTag && !isSpecial && (
            <button
              onClick={() => { setNewTagParentId(selectedTag.id); setNewTagName(''); }}
              title={`Add child tag to "${selectedTag.name}"`}
            >+
            </button>
          )}
          {/* Rename button (not for special tags) */}
          {selectedTag && !isSpecial && (
            <button
              onClick={() => { setRenamingTag(selectedTag); setRenameValue(selectedTag.name); }}
              title={`Rename "${selectedTag.name}"`}
            >✏️
            </button>
          )}
          {/* Delete button (not for special tags) */}
          {selectedTag && !isSpecial && (
            <button
              onClick={() => handleDeleteTag(selectedTag.id)}
              title={`Delete "${selectedTag.name}"`}
              style={{ color: 'red' }}
            >🗑️
            </button>
          )}
        </div>
        {/* Create Tag Form */}
        {newTagParentId && (
          <form onSubmit={handleCreateTagSubmit} style={{ marginTop: 8 }}>
            <input
              value={newTagName}
              onChange={e => setNewTagName(e.target.value)}
              placeholder="New tag name"
              required
              autoFocus
            />
            <button type="submit" disabled={loading}>Create</button>
            <button type="button" onClick={() => setNewTagParentId(null)}>Cancel</button>
          </form>
        )}
        {/* Rename Tag Form */}
        {renamingTag && (
          <form onSubmit={handleRenameTagSubmit} style={{ marginTop: 8 }}>
            <input
              value={renameValue}
              onChange={e => setRenameValue(e.target.value)}
              required
              autoFocus
            />
            <button type="submit" disabled={loading}>Rename</button>
            <button type="button" onClick={() => setRenamingTag(null)}>Cancel</button>
          </form>
        )}
      </div>
      {/* Right: Conversations with this tag */}
      <div style={{ flex: 1, padding: 16, overflowY: 'auto' }}>
        <h2>{selectedTag ? `Conversations tagged: ${selectedTag.name}` : 'Select a tag'}</h2>
        {conversations.length === 0 && <div>No conversations to display.</div>}
        <ul>
          {conversations.map(conv => (
            <li key={conv.id} style={{ marginBottom: 10, padding: 8, border: '1px solid #eee', borderRadius: 4 }}>
              <div><b>{conv.title || conv.original_filename || `Conversation ${conv.id}`}</b></div>
              <div style={{ fontSize: '0.9em', color: '#666' }}>{conv.summary?.slice(0, 120)}</div>
              <div style={{ marginTop: 4 }}>
                {conv.tags.map(tag => (
                  <span key={tag.id} style={{ background: '#e3e3e3', borderRadius: 8, padding: '2px 8px', marginRight: 4, fontSize: 12 }}>{tag.name}</span>
                ))}
              </div>
              {selectedKey && conv.tags.some(t => t.id === selectedKey) ? (
                <button onClick={() => handleRemoveConversation(conv.id)} disabled={loading}>Remove Tag</button>
              ) : (
                <button onClick={() => handleAssignConversation(conv.id)} disabled={loading}>Assign Tag</button>
              )}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

export default TagsPage;
