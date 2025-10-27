import React, { useState, useRef, useEffect } from 'react';
import SpeakerManagement from './SpeakerManagement';
import DateTimeModal from './DateTimeModal';
import axios from 'axios';
import ReactMarkdown from 'react-markdown';

// API Base URL
const API_BASE_URL = 'http://localhost:8000';

// Basic styling for the detail view
const detailStyle = {
    padding: '20px',
    border: '1px solid #ccc',
    borderRadius: '5px',
    backgroundColor: '#fff',
    marginTop: '20px',
    textAlign: 'left',
};

const segmentStyle = {
    marginBottom: '15px',
    padding: '10px',
    borderBottom: '1px dashed #eee',
    position: 'relative', // For positioning navigation buttons
};

const highlightedSegmentStyle = {
    ...segmentStyle,
    backgroundColor: '#f8f9fa',
    border: '1px solid #007bff',
    borderRadius: '5px',
};

const speakerStyle = {
    fontWeight: 'bold',
    marginRight: '10px',
    color: '#007bff', // Example color
};

const timeStyle = {
    fontSize: '0.85em',
    color: '#777',
    marginRight: '10px',
};

const textStyle = {
    display: 'inline', // Keep text on the same line as speaker/time
};

const backButtonStyle = {
    marginBottom: '15px',
    padding: '8px 15px',
    cursor: 'pointer',
};

const buttonStyle = {
    padding: '8px 15px',
    marginRight: '10px',
    cursor: 'pointer',
    borderRadius: '4px',
    border: 'none',
    backgroundColor: '#007bff',
    color: 'white',
};

const summaryButtonStyle = {
    ...buttonStyle,
    backgroundColor: '#28a745',
};

const regenerateButtonStyle = {
    ...buttonStyle,
    backgroundColor: '#ffc107',
    color: '#212529',
    fontSize: '0.8em',
    padding: '5px 10px',
    marginLeft: '10px',
};

const titleButtonStyle = {
    ...buttonStyle,
    backgroundColor: '#6c757d',
    fontSize: '0.8em',
    padding: '5px 10px',
    marginLeft: '10px',
};

const loadingStyle = {
    color: '#666',
    fontStyle: 'italic',
    margin: '10px 0',
};

const titleContainerStyle = {
    display: 'flex',
    alignItems: 'center',
    gap: '10px',
};

const markdownContainerStyle = {
    backgroundColor: '#f8f9fa',
    padding: '15px',
    borderRadius: '5px',
    border: '1px solid #e9ecef',
    marginTop: '10px',
};

const navigationButtonStyle = {
    position: 'absolute',
    right: '10px',
    top: '50%',
    transform: 'translateY(-50%)',
    backgroundColor: 'rgba(0, 123, 255, 0.1)',
    color: '#007bff',
    border: 'none',
    borderRadius: '50%',
    width: '30px',
    height: '30px',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    cursor: 'pointer',
    fontSize: '16px',
    opacity: 0, // Hidden by default
    transition: 'opacity 0.2s ease',
};

const reassignButtonStyle = {
    ...navigationButtonStyle,
    right: '50px', // Position to the left of the navigation button
    backgroundColor: 'rgba(40, 167, 69, 0.1)',
    color: '#28a745',
};

const deleteButtonStyle = {
    ...navigationButtonStyle,
    right: '90px', // Position to the left of the reassign button
    backgroundColor: 'rgba(220, 53, 69, 0.1)',
    color: '#dc3545',
};

const dropdownStyle = {
    position: 'absolute',
    top: '100%',
    right: '0',
    backgroundColor: 'white',
    border: '1px solid #ddd',
    borderRadius: '4px',
    boxShadow: '0 2px 5px rgba(0,0,0,0.2)',
    zIndex: 10,
    minWidth: '150px',
    maxHeight: '200px',
    overflowY: 'auto',
};

const dropdownItemStyle = {
    padding: '8px 12px',
    cursor: 'pointer',
    borderBottom: '1px solid #eee',
    transition: 'background-color 0.2s',
};

const dropdownItemHoverStyle = {
    backgroundColor: '#f5f5f5',
};

const transcriptContainerStyle = {
    maxHeight: '600px',
    overflowY: 'auto',
    padding: '10px',
    border: '1px solid #e9ecef',
    borderRadius: '5px',
    marginTop: '10px',
};

function ConversationDetail({ conversation, onBack, onSpeakerRename, onSpeakerDelete, onSpeakerMerge, onGenerateSummary, onConversationUpdate }) {
    const [isSummarizing, setIsSummarizing] = useState(false);
    const [isRegeneratingTitle, setIsRegeneratingTitle] = useState(false);
    const [isRegeneratingSummary, setIsRegeneratingSummary] = useState(false);
    const [highlightedSegmentId, setHighlightedSegmentId] = useState(null);
    const [hoveredSegmentId, setHoveredSegmentId] = useState(null);
    const [showReassignDropdown, setShowReassignDropdown] = useState(null);
    const [hoveredDropdownItem, setHoveredDropdownItem] = useState(null);
    const [isProcessing, setIsProcessing] = useState(false);
    const [showDateTimeModal, setShowDateTimeModal] = useState(false);
    const [isSavingToGDrive, setIsSavingToGDrive] = useState(false);
    const [gdriveSaveMessage, setGdriveSaveMessage] = useState('');

    const segmentRefs = useRef({});
    const transcriptContainerRef = useRef(null);
    const dropdownRef = useRef(null);

    useEffect(() => {
        // Scroll to highlighted segment when it changes
        if (highlightedSegmentId && segmentRefs.current[highlightedSegmentId] && transcriptContainerRef.current) {
            const element = segmentRefs.current[highlightedSegmentId];
            const container = transcriptContainerRef.current;
            
            // Calculate position to scroll to
            const elementTop = element.offsetTop;
            const containerScrollTop = container.scrollTop;
            const containerHeight = container.clientHeight;
            
            // Scroll if element is not visible
            if (elementTop < containerScrollTop || elementTop > containerScrollTop + containerHeight) {
                container.scrollTop = elementTop - containerHeight / 4; // Position element at 1/4 from the top
            }
        }
    }, [highlightedSegmentId]);

    // Close dropdown when clicking outside
    useEffect(() => {
        const handleClickOutside = (event) => {
            if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
                setShowReassignDropdown(null);
            }
        };

        document.addEventListener('mousedown', handleClickOutside);
        return () => {
            document.removeEventListener('mousedown', handleClickOutside);
        };
    }, []);

    if (!conversation) {
        return <p>Loading conversation details...</p>;
    }

    // Helper to find speaker's friendly name, fallback to original
    const getSpeakerName = (speakerId) => {
        const speaker = conversation.speakers.find(sp => sp.id === speakerId);
        return speaker ? (speaker.friendly_name || speaker.original_name) : 'Unknown Speaker';
    };

    // Format time from seconds string (e.g., "5.234") to MM:SS.ms
    const formatTime = (timeStr) => {
        const time = parseFloat(timeStr);
        if (isNaN(time)) return timeStr; // Return original if not a number
        const minutes = Math.floor(time / 60);
        const seconds = Math.floor(time % 60);
        const milliseconds = Math.round((time - Math.floor(time)) * 1000);
        return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}.${String(milliseconds).padStart(3, '0')}`;
    };

    const handleSummarize = async () => {
        setIsSummarizing(true);
        try {
            await onGenerateSummary(conversation.id);
        } finally {
            setIsSummarizing(false);
        }
    };

    const handleRegenerateTitle = async () => {
        if (!conversation || !conversation.id) return;
        
        setIsRegeneratingTitle(true);
        try {
            const response = await axios.post(`${API_BASE_URL}/conversations/${conversation.id}/regenerate_title`);
            if (response.data && onConversationUpdate) {
                onConversationUpdate(response.data);
            }
        } catch (error) {
            console.error('Error regenerating title:', error);
            alert('Failed to regenerate title. Please try again.');
        } finally {
            setIsRegeneratingTitle(false);
        }
    };

    const handleRegenerateSummary = async () => {
        if (!conversation || !conversation.id) return;
        
        setIsRegeneratingSummary(true);
        try {
            const response = await axios.post(`${API_BASE_URL}/conversations/${conversation.id}/regenerate_summary`);
            if (response.data && onConversationUpdate) {
                onConversationUpdate(response.data);
            }
        } catch (error) {
            console.error('Error regenerating summary:', error);
            alert('Failed to regenerate summary. Please try again.');
        } finally {
            setIsRegeneratingSummary(false);
        }
    };

    // Helper function to format time for SRT (convert seconds to HH:MM:SS,mmm)
    const formatSRTTime = (seconds) => {
        const totalSeconds = parseFloat(seconds);
        const hours = Math.floor(totalSeconds / 3600);
        const minutes = Math.floor((totalSeconds % 3600) / 60);
        const secs = Math.floor(totalSeconds % 60);
        const millis = Math.round((totalSeconds % 1) * 1000);

        return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')},${String(millis).padStart(3, '0')}`;
    };

    // Helper function to convert transcript to SRT format
    const convertToSRT = () => {
        if (!conversation.transcript_segments) return '';

        const sortedSegments = [...conversation.transcript_segments]
            .sort((a, b) => parseFloat(a.start_time) - parseFloat(b.start_time));

        return sortedSegments
            .map((segment, index) => {
                const startTime = formatSRTTime(segment.start_time);
                const endTime = formatSRTTime(segment.end_time);
                const speakerName = getSpeakerName(segment.speaker_id);

                return `${index + 1}\n${startTime} --> ${endTime}\n${speakerName}: ${segment.text}\n`;
            })
            .join('\n');
    };

    // Function to copy transcript to clipboard in SRT format
    const copyTranscript = () => {
        if (!conversation.transcript_segments) return;

        const srtContent = convertToSRT();

        navigator.clipboard.writeText(srtContent)
            .then(() => alert('Transcript copied to clipboard in SRT format!'))
            .catch(err => {
                console.error('Failed to copy transcript:', err);
                alert('Failed to copy transcript.');
            });
    };

    // Function to download transcript as SRT file
    const downloadTranscript = () => {
        if (!conversation.transcript_segments) return;

        const srtContent = convertToSRT();

        // Sanitize filename (remove special characters)
        const sanitizedTitle = conversation.title
            .replace(/[^a-z0-9]/gi, '_')
            .replace(/_+/g, '_')
            .substring(0, 100); // Limit length

        const filename = `${sanitizedTitle}.srt.txt`;

        // Create blob and download
        const blob = new Blob([srtContent], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(url);
    };

    // Function to parse date and time from filename
    const parseDateTimeFromFilename = (filename) => {
        if (!filename) return { date: '', time: '' };

        // Pattern 1: YYYY-MM-DD HH_MM_SS at start (e.g., "2025-04-08 12_59_18 Title.mp3")
        const pattern1 = /^(\d{4}-\d{2}-\d{2})\s+(\d{2})_(\d{2})_\d{2}/;
        const match1 = filename.match(pattern1);
        if (match1) {
            return {
                date: match1[1],  // YYYY-MM-DD
                time: `${match1[2]}:${match1[3]}`  // HH:MM
            };
        }

        // Pattern 2: YYYY-MM-DD HH_MM_SS at end (e.g., "Title - 2025-04-17 18_05_00.mp3")
        const pattern2 = /(\d{4}-\d{2}-\d{2})\s+(\d{2})_(\d{2})_\d{2}/;
        const match2 = filename.match(pattern2);
        if (match2) {
            return {
                date: match2[1],  // YYYY-MM-DD
                time: `${match2[2]}:${match2[3]}`  // HH:MM
            };
        }

        // No date/time found
        return { date: '', time: '' };
    };

    // Handler for opening the Google Drive save modal
    const handleSaveToGDriveClick = () => {
        const { date, time } = parseDateTimeFromFilename(conversation.original_filename);
        setShowDateTimeModal(true);
        setGdriveSaveMessage('');  // Clear any previous messages
        // The DateTimeModal will use these values as initial state
    };

    // Handler for submitting the Google Drive save
    const handleSaveToGDriveSubmit = async ({ date, time }) => {
        if (!conversation || !conversation.id) return;

        setIsSavingToGDrive(true);
        setGdriveSaveMessage('');

        try {
            const response = await axios.post(
                `${API_BASE_URL}/conversations/${conversation.id}/save-to-gdrive`,
                { date, time }
            );

            if (response.data.success) {
                setGdriveSaveMessage(response.data.message || 'Successfully saved to Google Drive!');
                setTimeout(() => {
                    setShowDateTimeModal(false);
                    setGdriveSaveMessage('');
                }, 2000);  // Close modal after 2 seconds
            } else {
                setGdriveSaveMessage(response.data.message || 'Failed to save to Google Drive');
            }
        } catch (error) {
            console.error('Error saving to Google Drive:', error);
            const errorMessage = error.response?.data?.detail || error.message || 'Failed to save to Google Drive';
            setGdriveSaveMessage(errorMessage);
        } finally {
            setIsSavingToGDrive(false);
        }
    };

    // Handler for closing the modal
    const handleDateTimeModalClose = () => {
        setShowDateTimeModal(false);
        setGdriveSaveMessage('');
    };

    // Function to handle speaker name click
    const handleSpeakerClick = (speakerId) => {
        if (!conversation.transcript_segments) return;
        
        // Find the first segment for this speaker
        const sortedSegments = [...conversation.transcript_segments]
            .sort((a, b) => parseFloat(a.start_time) - parseFloat(b.start_time));
        
        const firstSegment = sortedSegments.find(segment => segment.speaker_id === speakerId);
        
        if (firstSegment) {
            setHighlightedSegmentId(firstSegment.id);
        }
    };

    // Function to find the next segment for a speaker
    const findNextSegmentForSpeaker = (currentSegmentId, speakerId) => {
        if (!conversation.transcript_segments) return null;
        
        // Sort segments by time
        const sortedSegments = [...conversation.transcript_segments]
            .sort((a, b) => parseFloat(a.start_time) - parseFloat(b.start_time));
        
        // Find the index of the current segment
        const currentIndex = sortedSegments.findIndex(segment => segment.id === currentSegmentId);
        
        if (currentIndex === -1) return null;
        
        // Find the next segment for this speaker
        for (let i = currentIndex + 1; i < sortedSegments.length; i++) {
            if (sortedSegments[i].speaker_id === speakerId) {
                return sortedSegments[i].id;
            }
        }
        
        // If we reach here, wrap around to the first segment for this speaker
        for (let i = 0; i <= currentIndex; i++) {
            if (sortedSegments[i].speaker_id === speakerId) {
                return sortedSegments[i].id;
            }
        }
        
        return null;
    };

    // Handle navigation button click
    const handleNavigateToNextSegment = (segmentId, speakerId) => {
        const nextSegmentId = findNextSegmentForSpeaker(segmentId, speakerId);
        if (nextSegmentId) {
            setHighlightedSegmentId(nextSegmentId);
        }
    };

    // Handle reassign button click
    const handleReassignClick = (segmentId) => {
        setShowReassignDropdown(segmentId);
    };

    // Handle speaker selection for reassignment
    const handleReassignToSpeaker = async (segmentId, speakerId) => {
        if (isProcessing) return;
        
        setIsProcessing(true);
        try {
            const response = await axios.post(
                `${API_BASE_URL}/conversations/${conversation.id}/segments/${segmentId}/reassign`,
                { speaker_id: speakerId }
            );
            
            if (response.data && onConversationUpdate) {
                onConversationUpdate(response.data);
            }
            
            setShowReassignDropdown(null);
        } catch (error) {
            console.error('Error reassigning segment:', error);
            alert('Failed to reassign segment. Please try again.');
        } finally {
            setIsProcessing(false);
        }
    };

    // Handle delete button click - now deletes immediately without confirmation
    const handleDeleteClick = async (segmentId) => {
        if (isProcessing) return;
        
        setIsProcessing(true);
        try {
            const response = await axios.delete(
                `${API_BASE_URL}/conversations/${conversation.id}/segments/${segmentId}`
            );
            
            if (response.data && onConversationUpdate) {
                onConversationUpdate(response.data);
            }
        } catch (error) {
            console.error('Error deleting segment:', error);
            alert('Failed to delete segment. Please try again.');
        } finally {
            setIsProcessing(false);
        }
    };

    return (
        <div style={detailStyle}>
            <button onClick={onBack} style={buttonStyle}>&larr; Back to List</button>
            
            <div style={titleContainerStyle}>
                <h2>{conversation.title || `Conversation ${conversation.id}`}</h2>
                <button 
                    onClick={handleRegenerateTitle}
                    style={titleButtonStyle}
                    disabled={isRegeneratingTitle}
                >
                    {isRegeneratingTitle ? 'Regenerating...' : 'Regenerate Title'}
                </button>
            </div>
            
            <p><strong>Filename:</strong> {conversation.original_filename || 'N/A'}</p>
            <p><strong>Uploaded:</strong> {new Date(conversation.created_at).toLocaleString()}</p>
            
            {/* Summary section with generate/regenerate button */}
            <div style={{ marginBottom: '20px' }}>
                <h3 style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    Summary
                    {!conversation.summary && (
                        <button
                            onClick={handleSummarize}
                            style={summaryButtonStyle}
                            disabled={isSummarizing}
                        >
                            {isSummarizing ? 'Generating...' : 'Generate Summary'}
                        </button>
                    )}
                    {conversation.summary && (
                        <button
                            onClick={handleRegenerateSummary}
                            style={regenerateButtonStyle}
                            disabled={isRegeneratingSummary}
                        >
                            {isRegeneratingSummary ? 'Regenerating...' : 'Regenerate Summary'}
                        </button>
                    )}
                </h3>
                {(isSummarizing || isRegeneratingSummary) && (
                    <p style={loadingStyle}>
                        {isSummarizing ? 'Generating' : 'Regenerating'} summary, please wait...
                    </p>
                )}
                {conversation.summary ? (
                    <div style={markdownContainerStyle}>
                        <ReactMarkdown>{conversation.summary}</ReactMarkdown>
                    </div>
                ) : !isSummarizing && (
                    <p style={{ color: '#666' }}>No summary available.</p>
                )}
            </div>
            
            {/* Speaker Management */}
            <SpeakerManagement 
                conversation={conversation}
                onSpeakerRename={onSpeakerRename}
                onSpeakerDelete={onSpeakerDelete}
                onSpeakerMerge={onSpeakerMerge}
                onSpeakerClick={handleSpeakerClick}
            />
            <hr />
            
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <h3>Transcript</h3>
                <div>
                    <button
                        onClick={copyTranscript}
                        style={{ ...buttonStyle, backgroundColor: '#6c757d' }}
                    >
                        Copy Transcript
                    </button>
                    <button
                        onClick={downloadTranscript}
                        style={{ ...buttonStyle, backgroundColor: '#6c757d' }}
                    >
                        Download Transcript
                    </button>
                    <button
                        onClick={handleSaveToGDriveClick}
                        style={{ ...buttonStyle, backgroundColor: '#28a745' }}
                    >
                        Save to GDrive
                    </button>
                </div>
            </div>
            
            {conversation.transcript_segments && conversation.transcript_segments.length > 0 ? (
                <div ref={transcriptContainerRef} style={transcriptContainerStyle}>
                    {conversation.transcript_segments
                        // Sort segments by start time
                        .sort((a, b) => parseFloat(a.start_time) - parseFloat(b.start_time))
                        .map((segment) => {
                            const isHighlighted = segment.id === highlightedSegmentId;
                            const isHovered = segment.id === hoveredSegmentId;
                            const isShowingReassignDropdown = segment.id === showReassignDropdown;
                            
                            return (
                                <div 
                                    key={segment.id} 
                                    style={isHighlighted ? highlightedSegmentStyle : segmentStyle}
                                    ref={el => segmentRefs.current[segment.id] = el}
                                    id={`segment-${segment.id}`}
                                    onMouseEnter={() => setHoveredSegmentId(segment.id)}
                                    onMouseLeave={() => setHoveredSegmentId(null)}
                                >
                                    <span style={speakerStyle}>{getSpeakerName(segment.speaker_id)}:</span>
                                    <span style={timeStyle}>[{formatTime(segment.start_time)} - {formatTime(segment.end_time)}]</span>
                                    <p style={textStyle}>{segment.text}</p>
                                    
                                    {/* Delete button */}
                                    <button
                                        style={{
                                            ...deleteButtonStyle,
                                            opacity: isHovered || isHighlighted ? 1 : 0
                                        }}
                                        onClick={() => handleDeleteClick(segment.id)}
                                        title="Delete this line"
                                        disabled={isProcessing}
                                    >
                                        🗑️
                                    </button>
                                    
                                    {/* Reassign button */}
                                    <button
                                        style={{
                                            ...reassignButtonStyle,
                                            opacity: isHovered || isHighlighted || isShowingReassignDropdown ? 1 : 0
                                        }}
                                        onClick={() => handleReassignClick(segment.id)}
                                        title="Reassign to different speaker"
                                        disabled={isProcessing}
                                    >
                                        👤
                                    </button>
                                    
                                    {/* Navigation button */}
                                    <button
                                        style={{
                                            ...navigationButtonStyle,
                                            opacity: isHovered || isHighlighted ? 1 : 0
                                        }}
                                        onClick={() => handleNavigateToNextSegment(segment.id, segment.speaker_id)}
                                        title={`Find next line from ${getSpeakerName(segment.speaker_id)}`}
                                    >
                                        →
                                    </button>
                                    
                                    {/* Reassign dropdown */}
                                    {isShowingReassignDropdown && (
                                        <div 
                                            style={dropdownStyle}
                                            ref={dropdownRef}
                                        >
                                            {conversation.speakers.map(speaker => (
                                                <div
                                                    key={speaker.id}
                                                    style={{
                                                        ...dropdownItemStyle,
                                                        ...(hoveredDropdownItem === speaker.id ? dropdownItemHoverStyle : {}),
                                                        ...(speaker.id === segment.speaker_id ? { fontWeight: 'bold', backgroundColor: '#e9ecef' } : {})
                                                    }}
                                                    onClick={() => handleReassignToSpeaker(segment.id, speaker.id)}
                                                    onMouseEnter={() => setHoveredDropdownItem(speaker.id)}
                                                    onMouseLeave={() => setHoveredDropdownItem(null)}
                                                >
                                                    {getSpeakerName(speaker.id)}
                                                    {speaker.id === segment.speaker_id && ' (current)'}
                                                </div>
                                            ))}
                                        </div>
                                    )}
                                </div>
                            );
                        })
                    }
                </div>
            ) : (
                <p>No transcript segments available for this conversation.</p>
            )}

            {/* Date/Time Modal for Google Drive Save */}
            <DateTimeModal
                isOpen={showDateTimeModal}
                onClose={handleDateTimeModalClose}
                onSubmit={handleSaveToGDriveSubmit}
                initialDate={parseDateTimeFromFilename(conversation?.original_filename || '').date}
                initialTime={parseDateTimeFromFilename(conversation?.original_filename || '').time}
                isLoading={isSavingToGDrive}
            />

            {/* Show success/error message */}
            {gdriveSaveMessage && (
                <div style={{
                    position: 'fixed',
                    bottom: '20px',
                    right: '20px',
                    padding: '15px 20px',
                    backgroundColor: gdriveSaveMessage.includes('Success') || gdriveSaveMessage.includes('success') ? '#28a745' : '#dc3545',
                    color: 'white',
                    borderRadius: '5px',
                    boxShadow: '0 2px 10px rgba(0,0,0,0.2)',
                    zIndex: 1001
                }}>
                    {gdriveSaveMessage}
                </div>
            )}
        </div>
    );
}

export default ConversationDetail;
