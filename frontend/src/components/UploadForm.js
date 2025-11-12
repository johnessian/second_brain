import React, { useState } from 'react';
import axios from 'axios';

// Define the base URL for the backend API
// In development, the backend runs on port 8000
const API_BASE_URL = 'http://localhost:8000';

// Language options
const LANGUAGE_OPTIONS = [
    { value: '', label: 'Auto-detect' },
    { value: 'en', label: 'English' },
    { value: 'ro', label: 'Romanian' },
    { value: 'cs', label: 'Czech' }
];

const formStyle = {
    display: 'flex',
    flexDirection: 'column',
    gap: '15px',
    maxWidth: '500px',
    margin: '0 auto'
};

const inputGroupStyle = {
    display: 'flex',
    alignItems: 'center',
    gap: '10px'
};

const selectStyle = {
    padding: '8px',
    borderRadius: '4px',
    border: '1px solid #ccc',
    minWidth: '120px'
};

const buttonStyle = {
    padding: '8px 16px',
    backgroundColor: '#007bff',
    color: 'white',
    border: 'none',
    borderRadius: '4px',
    cursor: 'pointer'
};

const disabledButtonStyle = {
    ...buttonStyle,
    backgroundColor: '#ccc',
    cursor: 'not-allowed'
};

const tabStyle = {
    display: 'flex',
    marginBottom: '20px',
    borderBottom: '1px solid #ccc'
};

const tabButtonStyle = {
    padding: '10px 20px',
    border: 'none',
    background: 'none',
    cursor: 'pointer',
    fontWeight: 'normal',
    borderBottom: '3px solid transparent'
};

const activeTabButtonStyle = {
    ...tabButtonStyle,
    fontWeight: 'bold',
    borderBottom: '3px solid #007bff',
    color: '#007bff'
};

const inputStyle = {
    padding: '8px',
    borderRadius: '4px',
    border: '1px solid #ccc',
    width: '100%'
};

const errorMessageStyle = {
    color: '#dc3545',
    marginTop: '10px',
    fontSize: '0.9em'
};

const successMessageStyle = {
    color: '#28a745',
    marginTop: '10px',
    fontSize: '0.9em'
};

function UploadForm({ onUploadSuccess }) {
    const [activeTab, setActiveTab] = useState('file'); // 'file', 'url', or 'youtube'
    const [selectedFile, setSelectedFile] = useState(null);
    const [audioUrl, setAudioUrl] = useState('');
    const [youtubeUrl, setYoutubeUrl] = useState('');
    const [selectedLanguage, setSelectedLanguage] = useState('');
    const [uploadStatus, setUploadStatus] = useState('');
    const [errorMessage, setErrorMessage] = useState('');

    const handleFileChange = (event) => {
        setSelectedFile(event.target.files[0]);
        setUploadStatus('');
        setErrorMessage('');
    };

    const handleUrlChange = (event) => {
        setAudioUrl(event.target.value);
        setUploadStatus('');
        setErrorMessage('');
    };

    const handleYoutubeUrlChange = (event) => {
        setYoutubeUrl(event.target.value);
        setUploadStatus('');
        setErrorMessage('');
    };

    const handleLanguageChange = (event) => {
        setSelectedLanguage(event.target.value);
    };

    const handleTabChange = (tab) => {
        setActiveTab(tab);
        setUploadStatus('');
        setErrorMessage('');
    };

    const handleFileUpload = async (event) => {
        event.preventDefault();

        if (!selectedFile) {
            setErrorMessage('Please select a file first.');
            return;
        }

        const formData = new FormData();
        formData.append('file', selectedFile);
        if (selectedLanguage) {
            formData.append('language', selectedLanguage);
        }

        setUploadStatus('uploading');
        setErrorMessage('');

        try {
            const response = await axios.post(`${API_BASE_URL}/conversations/upload_audio`, formData, {
                headers: {
                    'Content-Type': 'multipart/form-data',
                }
            });

            // Response contains: { queue_id, position, message }
            const { message } = response.data;

            setUploadStatus('success');
            setErrorMessage(''); // Clear any previous errors
            console.log('File added to queue:', response.data);

            // Show success message with position
            setErrorMessage(`✓ ${message}. Processing will begin shortly. Check the queue status bar at the bottom.`);

            // Clear form for next upload
            setSelectedFile(null);
            setSelectedLanguage('');

            // Clear success message after 5 seconds
            setTimeout(() => {
                setUploadStatus('');
                setErrorMessage('');
            }, 5000);
        } catch (error) {
            setUploadStatus('error');
            const errorMsg = error.response?.data?.detail || error.message || 'Upload failed';
            setErrorMessage(errorMsg);
            console.error('Upload error:', error);
        }
    };

    const handleUrlUpload = async (event) => {
        event.preventDefault();

        if (!audioUrl.trim()) {
            setErrorMessage('Please enter a valid URL.');
            return;
        }

        setUploadStatus('uploading');
        setErrorMessage('');

        try {
            const response = await axios.post(`${API_BASE_URL}/conversations/upload_audio_url`, {
                url: audioUrl,
                language: selectedLanguage || undefined
            });

            // Response contains: { queue_id, position, message }
            const { message } = response.data;

            setUploadStatus('success');
            setErrorMessage(''); // Clear any previous errors
            console.log('URL added to queue:', response.data);

            // Show success message with position
            setErrorMessage(`✓ ${message}. Processing will begin shortly. Check the queue status bar at the bottom.`);

            // Clear form for next upload
            setAudioUrl('');
            setSelectedLanguage('');

            // Clear success message after 5 seconds
            setTimeout(() => {
                setUploadStatus('');
                setErrorMessage('');
            }, 5000);
        } catch (error) {
            setUploadStatus('error');
            const errorMsg = error.response?.data?.detail || error.message || 'URL processing failed';
            setErrorMessage(errorMsg);
            console.error('URL upload error:', error);
        }
    };

    const handleYoutubeUpload = async (event) => {
        event.preventDefault();

        if (!youtubeUrl.trim()) {
            setErrorMessage('Please enter a valid YouTube URL.');
            return;
        }

        // Simple YouTube URL validation
        const youtubeRegex = /^(https?:\/\/)?(www\.)?(youtube\.com|youtu\.?be)\/.+$/;
        if (!youtubeRegex.test(youtubeUrl)) {
            setErrorMessage('Please enter a valid YouTube URL.');
            return;
        }

        setUploadStatus('uploading');
        setErrorMessage('');

        try {
            const response = await axios.post(`${API_BASE_URL}/conversations/upload_youtube`, {
                url: youtubeUrl,
                language: selectedLanguage || undefined
            });

            // Response contains: { queue_id, position, message }
            const { message } = response.data;

            setUploadStatus('success');
            setErrorMessage(''); // Clear any previous errors
            console.log('YouTube added to queue:', response.data);

            // Show success message with position
            setErrorMessage(`✓ ${message}. Processing will begin shortly. Check the queue status bar at the bottom.`);

            // Clear form for next upload
            setYoutubeUrl('');
            setSelectedLanguage('');

            // Clear success message after 5 seconds
            setTimeout(() => {
                setUploadStatus('');
                setErrorMessage('');
            }, 5000);
        } catch (error) {
            setUploadStatus('error');
            const errorMsg = error.response?.data?.detail || error.message || 'YouTube processing failed';
            setErrorMessage(errorMsg);
            console.error('YouTube upload error:', error);
        }
    };

    return (
        <div>
            <h2>Upload Audio</h2>
            
            {/* Tabs */}
            <div style={tabStyle}>
                <button 
                    style={activeTab === 'file' ? activeTabButtonStyle : tabButtonStyle}
                    onClick={() => handleTabChange('file')}
                >
                    Upload File
                </button>
                <button 
                    style={activeTab === 'url' ? activeTabButtonStyle : tabButtonStyle}
                    onClick={() => handleTabChange('url')}
                >
                    From URL
                </button>
                <button 
                    style={activeTab === 'youtube' ? activeTabButtonStyle : tabButtonStyle}
                    onClick={() => handleTabChange('youtube')}
                >
                    YouTube
                </button>
            </div>
            
            {/* File Upload Form */}
            {activeTab === 'file' && (
                <form onSubmit={handleFileUpload} style={formStyle}>
                    <div style={inputGroupStyle}>
                        <input 
                            type="file" 
                            onChange={handleFileChange} 
                            accept="audio/*,video/*" 
                        />
                        <select 
                            value={selectedLanguage} 
                            onChange={handleLanguageChange}
                            style={selectStyle}
                        >
                            {LANGUAGE_OPTIONS.map(option => (
                                <option key={option.value} value={option.value}>
                                    {option.label}
                                </option>
                            ))}
                        </select>
                    </div>

                    <button
                        type="submit"
                        style={uploadStatus === 'uploading' ? disabledButtonStyle : buttonStyle}
                        disabled={!selectedFile || uploadStatus === 'uploading'}
                    >
                        {uploadStatus === 'uploading' ? 'Adding to queue...' : 'Upload'}
                    </button>
                </form>
            )}

            {/* URL Upload Form */}
            {activeTab === 'url' && (
                <form onSubmit={handleUrlUpload} style={formStyle}>
                    <input
                        type="url"
                        placeholder="Enter audio URL (MP3, WAV, etc.)"
                        value={audioUrl}
                        onChange={handleUrlChange}
                        style={inputStyle}
                        required
                    />
                    <div style={inputGroupStyle}>
                        <select
                            value={selectedLanguage}
                            onChange={handleLanguageChange}
                            style={selectStyle}
                        >
                            {LANGUAGE_OPTIONS.map(option => (
                                <option key={option.value} value={option.value}>
                                    {option.label}
                                </option>
                            ))}
                        </select>
                    </div>

                    <button
                        type="submit"
                        style={uploadStatus === 'uploading' ? disabledButtonStyle : buttonStyle}
                        disabled={!audioUrl.trim() || uploadStatus === 'uploading'}
                    >
                        {uploadStatus === 'uploading' ? 'Adding to queue...' : 'Process URL'}
                    </button>
                </form>
            )}

            {/* YouTube Upload Form */}
            {activeTab === 'youtube' && (
                <form onSubmit={handleYoutubeUpload} style={formStyle}>
                    <input
                        type="url"
                        placeholder="Enter YouTube video URL"
                        value={youtubeUrl}
                        onChange={handleYoutubeUrlChange}
                        style={inputStyle}
                        required
                    />
                    <div style={inputGroupStyle}>
                        <select
                            value={selectedLanguage}
                            onChange={handleLanguageChange}
                            style={selectStyle}
                        >
                            {LANGUAGE_OPTIONS.map(option => (
                                <option key={option.value} value={option.value}>
                                    {option.label}
                                </option>
                            ))}
                        </select>
                    </div>

                    <button
                        type="submit"
                        style={uploadStatus === 'uploading' ? disabledButtonStyle : buttonStyle}
                        disabled={!youtubeUrl.trim() || uploadStatus === 'uploading'}
                    >
                        {uploadStatus === 'uploading' ? 'Adding to queue...' : 'Process YouTube Video'}
                    </button>
                </form>
            )}
            
            {/* Status Messages */}
            {uploadStatus === 'success' && errorMessage && (
                <div style={successMessageStyle}>{errorMessage}</div>
            )}
            {uploadStatus === 'error' && (
                <div style={errorMessageStyle}>Error: {errorMessage}</div>
            )}
        </div>
    );
}

export default UploadForm;
