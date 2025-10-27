import React, { useState } from 'react';

const speakerListStyle = {
    marginTop: '20px',
    padding: '15px',
    border: '1px solid #ddd',
    borderRadius: '5px',
    backgroundColor: '#f8f9fa',
};

const speakerItemStyle = {
    display: 'flex',
    alignItems: 'center',
    padding: '10px',
    marginBottom: '8px',
    border: '1px solid #e0e0e0',
    borderRadius: '4px',
    backgroundColor: 'white',
};

const inputStyle = {
    padding: '6px 10px',
    marginLeft: '10px',
    border: '1px solid #ccc',
    borderRadius: '4px',
    flex: '1',
};

const buttonStyle = {
    padding: '6px 12px',
    marginLeft: '10px',
    backgroundColor: '#007bff',
    color: 'white',
    border: 'none',
    borderRadius: '4px',
    cursor: 'pointer',
};

const cancelButtonStyle = {
    ...buttonStyle,
    backgroundColor: '#6c757d',
};

const deleteButtonStyle = {
    ...buttonStyle,
    backgroundColor: '#dc3545',
};

const mergeMenuStyle = {
    padding: '10px',
    marginTop: '5px',
    backgroundColor: '#e9ecef',
    borderRadius: '4px',
};

const speakerNameStyle = {
    cursor: 'pointer',
    color: '#007bff',
    textDecoration: 'underline',
    display: 'inline-block',
};

const speakerCountStyle = {
    marginLeft: '8px',
    fontSize: '0.8em',
    color: '#6c757d',
    backgroundColor: '#e9ecef',
    padding: '2px 6px',
    borderRadius: '10px',
};

function SpeakerManagement({ conversation, onSpeakerRename, onSpeakerDelete, onSpeakerMerge, onSpeakerClick }) {
    const [editingSpeaker, setEditingSpeaker] = useState(null);
    const [newName, setNewName] = useState('');
    const [mergingSpeaker, setMergingSpeaker] = useState(null);
    const [targetSpeakerId, setTargetSpeakerId] = useState('');

    const handleEdit = (speaker) => {
        setEditingSpeaker(speaker);
        setNewName(speaker.friendly_name || speaker.original_name);
    };

    const handleSave = async () => {
        if (!editingSpeaker || !newName.trim()) return;

        try {
            await onSpeakerRename(conversation.id, editingSpeaker.original_name, newName.trim());
            setEditingSpeaker(null);
            setNewName('');
        } catch (error) {
            console.error('Failed to rename speaker:', error);
        }
    };

    const handleDelete = async (speaker) => {
        if (window.confirm(`Are you sure you want to delete speaker "${speaker.friendly_name || speaker.original_name}" and all their segments?`)) {
            try {
                await onSpeakerDelete(conversation.id, speaker.id);
            } catch (error) {
                console.error('Failed to delete speaker:', error);
            }
        }
    };

    const handleMergeStart = (speaker) => {
        setMergingSpeaker(speaker);
        setTargetSpeakerId('');
    };

    const handleMergeConfirm = async () => {
        if (!mergingSpeaker || !targetSpeakerId) return;

        const targetSpeaker = conversation.speakers.find(s => s.id === parseInt(targetSpeakerId));
        if (!targetSpeaker) return;

        if (window.confirm(`Are you sure you want to merge speaker "${mergingSpeaker.friendly_name || mergingSpeaker.original_name}" into "${targetSpeaker.friendly_name || targetSpeaker.original_name}"?`)) {
            try {
                await onSpeakerMerge(conversation.id, mergingSpeaker.id, parseInt(targetSpeakerId));
                setMergingSpeaker(null);
                setTargetSpeakerId('');
            } catch (error) {
                console.error('Failed to merge speakers:', error);
            }
        }
    };

    const handleCancel = () => {
        setEditingSpeaker(null);
        setNewName('');
    };

    const handleMergeCancel = () => {
        setMergingSpeaker(null);
        setTargetSpeakerId('');
    };

    // Count segments for each speaker
    const getSpeakerSegmentCount = (speakerId) => {
        if (!conversation.transcript_segments) return 0;
        return conversation.transcript_segments.filter(segment => segment.speaker_id === speakerId).length;
    };

    const handleSpeakerNameClick = (speakerId, e) => {
        e.stopPropagation(); // Prevent triggering other click handlers
        if (onSpeakerClick) {
            onSpeakerClick(speakerId);
        }
    };

    if (!conversation?.speakers?.length) {
        return <p>No speakers identified in this conversation.</p>;
    }

    return (
        <div style={speakerListStyle}>
            <h3>Speakers</h3>
            {conversation.speakers.map((speaker) => (
                <div key={speaker.id}>
                    <div style={speakerItemStyle}>
                        {editingSpeaker?.id === speaker.id ? (
                            <>
                                <span>Original: {speaker.original_name}</span>
                                <input
                                    type="text"
                                    value={newName}
                                    onChange={(e) => setNewName(e.target.value)}
                                    placeholder="Enter friendly name"
                                    style={inputStyle}
                                    onKeyPress={(e) => e.key === 'Enter' && handleSave()}
                                />
                                <button onClick={handleSave} style={buttonStyle}>
                                    Save
                                </button>
                                <button onClick={handleCancel} style={cancelButtonStyle}>
                                    Cancel
                                </button>
                            </>
                        ) : (
                            <>
                                <span>
                                    <span 
                                        style={speakerNameStyle} 
                                        onClick={(e) => handleSpeakerNameClick(speaker.id, e)}
                                        title="Click to find first occurrence in transcript"
                                    >
                                        {speaker.friendly_name || speaker.original_name}
                                    </span>
                                    <span style={speakerCountStyle}>
                                        {getSpeakerSegmentCount(speaker.id)} lines
                                    </span>
                                    {speaker.friendly_name && (
                                        <small style={{ marginLeft: '8px', color: '#666' }}>
                                            (Original: {speaker.original_name})
                                        </small>
                                    )}
                                </span>
                                <div style={{ marginLeft: 'auto', display: 'flex', gap: '8px' }}>
                                    <button
                                        onClick={() => handleEdit(speaker)}
                                        style={buttonStyle}
                                    >
                                        Rename
                                    </button>
                                    <button
                                        onClick={() => handleMergeStart(speaker)}
                                        style={buttonStyle}
                                    >
                                        Merge
                                    </button>
                                    <button
                                        onClick={() => handleDelete(speaker)}
                                        style={deleteButtonStyle}
                                    >
                                        Delete
                                    </button>
                                </div>
                            </>
                        )}
                    </div>
                    {mergingSpeaker?.id === speaker.id && (
                        <div style={mergeMenuStyle}>
                            <select
                                value={targetSpeakerId}
                                onChange={(e) => setTargetSpeakerId(e.target.value)}
                                style={inputStyle}
                            >
                                <option value="">Select target speaker...</option>
                                {conversation.speakers
                                    .filter(s => s.id !== speaker.id)
                                    .map(s => (
                                        <option key={s.id} value={s.id}>
                                            {s.friendly_name || s.original_name}
                                        </option>
                                    ))}
                            </select>
                            <button
                                onClick={handleMergeConfirm}
                                style={buttonStyle}
                                disabled={!targetSpeakerId}
                            >
                                Confirm Merge
                            </button>
                            <button
                                onClick={handleMergeCancel}
                                style={cancelButtonStyle}
                            >
                                Cancel
                            </button>
                        </div>
                    )}
                </div>
            ))}
        </div>
    );
}

export default SpeakerManagement;
