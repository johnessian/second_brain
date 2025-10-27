import React, { useState } from 'react';

// Basic styling for the list
const listStyle = {
    listStyleType: 'none',
    padding: 0,
    maxWidth: '600px',
    margin: '20px auto',
};

const listItemStyle = {
    border: '1px solid #ddd',
    marginBottom: '10px',
    padding: '15px',
    borderRadius: '5px',
    backgroundColor: '#f9f9f9',
    textAlign: 'left',
    position: 'relative', // For positioning delete button
};

const titleStyle = {
    margin: 0,
    fontSize: '1.2em',
    marginBottom: '5px',
};

const dateStyle = {
    fontSize: '0.9em',
    color: '#555',
};

const summaryStyle = {
    fontSize: '0.95em',
    color: '#333',
    marginTop: '10px',
    fontStyle: 'italic',
    maxHeight: '60px', // Limit height
    overflow: 'hidden', // Hide overflow
    textOverflow: 'ellipsis', // Add ellipsis for long text
    display: '-webkit-box',
    WebkitLineClamp: 3, // Limit to 3 lines (requires vendor prefix)
    WebkitBoxOrient: 'vertical',
};

const clickableItemStyle = {
    cursor: 'pointer',
    transition: 'background-color 0.2s ease',
};

const hoverStyle = {
    backgroundColor: '#e9e9e9',
};

const deleteButtonStyle = {
    position: 'absolute',
    top: '10px',
    right: '10px',
    background: 'none',
    border: 'none',
    fontSize: '16px',
    cursor: 'pointer',
    color: '#dc3545',
    padding: '5px 10px',
    borderRadius: '4px',
    transition: 'background-color 0.2s ease',
};

const deleteButtonHoverStyle = {
    backgroundColor: 'rgba(220, 53, 69, 0.1)',
};

const confirmModalStyle = {
    position: 'fixed',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: 'rgba(0, 0, 0, 0.5)',
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    zIndex: 1000,
};

const modalContentStyle = {
    backgroundColor: 'white',
    padding: '20px',
    borderRadius: '5px',
    maxWidth: '400px',
    width: '100%',
    textAlign: 'center',
};

const modalButtonsStyle = {
    display: 'flex',
    justifyContent: 'center',
    gap: '10px',
    marginTop: '20px',
};

const cancelButtonStyle = {
    padding: '8px 15px',
    backgroundColor: '#6c757d',
    color: 'white',
    border: 'none',
    borderRadius: '4px',
    cursor: 'pointer',
};

const confirmButtonStyle = {
    padding: '8px 15px',
    backgroundColor: '#dc3545',
    color: 'white',
    border: 'none',
    borderRadius: '4px',
    cursor: 'pointer',
};

function ConversationList({ conversations, onSelectConversation, onDeleteConversation }) {
    const [hoveredId, setHoveredId] = useState(null);
    const [deleteHoveredId, setDeleteHoveredId] = useState(null);
    const [confirmDeleteId, setConfirmDeleteId] = useState(null);

    if (!conversations || conversations.length === 0) {
        return <p>No conversations found. Upload an audio file to start!</p>;
    }

    const handleDeleteClick = (e, convId) => {
        e.stopPropagation(); // Prevent triggering the conversation selection
        setConfirmDeleteId(convId);
    };

    const handleConfirmDelete = () => {
        if (confirmDeleteId && onDeleteConversation) {
            onDeleteConversation(confirmDeleteId);
        }
        setConfirmDeleteId(null);
    };

    const handleCancelDelete = () => {
        setConfirmDeleteId(null);
    };

    return (
        <div>
            <h2>Conversations</h2>
            <ul style={listStyle}>
                {conversations.map((conv) => (
                    <li
                        key={conv.id}
                        style={{
                            ...listItemStyle,
                            ...(hoveredId === conv.id ? hoverStyle : {}),
                            ...clickableItemStyle
                        }}
                        onClick={() => onSelectConversation(conv.id)}
                        onMouseEnter={() => setHoveredId(conv.id)}
                        onMouseLeave={() => setHoveredId(null)}
                    >
                        <h3 style={titleStyle}>{conv.title || `Conversation ${conv.id}`}</h3>
                        <p style={dateStyle}>Uploaded: {new Date(conv.created_at).toLocaleString()}</p>
                        {conv.summary && (
                            <p style={summaryStyle} title={conv.summary}>Summary: {conv.summary}</p>
                        )}
                        <button
                            style={{
                                ...deleteButtonStyle,
                                ...(deleteHoveredId === conv.id ? deleteButtonHoverStyle : {})
                            }}
                            onClick={(e) => handleDeleteClick(e, conv.id)}
                            onMouseEnter={() => setDeleteHoveredId(conv.id)}
                            onMouseLeave={() => setDeleteHoveredId(null)}
                            aria-label={`Delete conversation ${conv.id}`}
                            title="Delete conversation"
                        >
                            ✕
                        </button>
                    </li>
                ))}
            </ul>

            {/* Confirmation Modal */}
            {confirmDeleteId && (
                <div style={confirmModalStyle}>
                    <div style={modalContentStyle}>
                        <h3>Confirm Deletion</h3>
                        <p>Are you sure you want to delete this conversation? This action cannot be undone.</p>
                        <div style={modalButtonsStyle}>
                            <button style={cancelButtonStyle} onClick={handleCancelDelete}>
                                Cancel
                            </button>
                            <button style={confirmButtonStyle} onClick={handleConfirmDelete}>
                                Delete
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}

export default ConversationList;
