import React, { useState, useEffect } from 'react';
import axios from 'axios';
import './App.css';
import UploadForm from './components/UploadForm';
import ConversationList from './components/ConversationList';
import ConversationDetail from './components/ConversationDetail';
import TagsPage from './components/TagsPage';

const API_BASE_URL = 'http://localhost:8000';

function App() {
  const [conversations, setConversations] = useState([]);
  const [isLoadingList, setIsLoadingList] = useState(true); 
  const [listError, setListError] = useState(null); 

  const [selectedConversationId, setSelectedConversationId] = useState(null);
  const [selectedConversationData, setSelectedConversationData] = useState(null);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);
  const [detailError, setDetailError] = useState(null);

  const [page, setPage] = useState('conversations');

  const fetchConversations = async () => {
    setIsLoadingList(true);
    setListError(null);
    try {
      const response = await axios.get(`${API_BASE_URL}/conversations/`);
      setConversations(response.data);
    } catch (err) {
      console.error("Failed to fetch conversations:", err);
      setListError('Could not load conversations. Please check the backend connection.');
    } finally {
      setIsLoadingList(false);
    }
  };

  useEffect(() => {
    fetchConversations();
  }, []);

  const fetchConversationDetail = async (id) => {
    if (!id) return;
    setIsLoadingDetail(true);
    setDetailError(null);
    setSelectedConversationData(null);
    try {
      const response = await axios.get(`${API_BASE_URL}/conversations/${id}`);
      setSelectedConversationData(response.data);
    } catch (err) {
      console.error(`Failed to fetch conversation ${id}:`, err);
      setDetailError(`Could not load details for conversation ${id}.`);
    } finally {
      setIsLoadingDetail(false);
    }
  };

  const handleSelectConversation = (id) => {
    setSelectedConversationId(id);
    fetchConversationDetail(id); 
  };

  const handleBackToList = () => {
    setSelectedConversationId(null);
    setSelectedConversationData(null);
    setDetailError(null);
  };

  const handleSuccessfulUpload = (newConversation) => {
    console.log('New conversation created:', newConversation);
    alert(`Upload successful! Conversation ID: ${newConversation.id}`);
    fetchConversations(); 
    handleBackToList();
  };

  const handleSpeakerRename = async (conversationId, originalName, friendlyName) => {
    try {
      const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/rename_speaker`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          original_name: originalName,
          friendly_name: friendlyName,
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to rename speaker');
      }

      const updatedConversation = await response.json();
      // Update the selected conversation with new data
      setSelectedConversationData(updatedConversation);
      // Update the conversation in the list
      setConversations(prevConversations =>
        prevConversations.map(conv =>
          conv.id === updatedConversation.id ? updatedConversation : conv
        )
      );
    } catch (error) {
      console.error('Error renaming speaker:', error);
      // Optionally show error message to user
    }
  };

  const handleSpeakerDelete = async (conversationId, speakerId) => {
    try {
      const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/speakers/${speakerId}`, {
        method: 'DELETE',
      });

      if (!response.ok) {
        throw new Error('Failed to delete speaker');
      }

      const updatedConversation = await response.json();
      setSelectedConversationData(updatedConversation);
      setConversations(prevConversations =>
        prevConversations.map(conv =>
          conv.id === updatedConversation.id ? updatedConversation : conv
        )
      );
    } catch (error) {
      console.error('Error deleting speaker:', error);
    }
  };

  const handleSpeakerMerge = async (conversationId, sourceSpeakerId, targetSpeakerId) => {
    try {
      const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/speakers/${sourceSpeakerId}/merge`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ target_speaker_id: targetSpeakerId }),
      });

      if (!response.ok) {
        throw new Error('Failed to merge speakers');
      }

      const updatedConversation = await response.json();
      setSelectedConversationData(updatedConversation);
      setConversations(prevConversations =>
        prevConversations.map(conv =>
          conv.id === updatedConversation.id ? updatedConversation : conv
        )
      );
    } catch (error) {
      console.error('Error merging speakers:', error);
    }
  };

  const handleGenerateSummary = async (conversationId) => {
    try {
      const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/summarize`, {
        method: 'POST',
      });

      if (!response.ok) {
        throw new Error('Failed to generate summary');
      }

      const updatedConversation = await response.json();
      setSelectedConversationData(updatedConversation);
      setConversations(prevConversations =>
        prevConversations.map(conv =>
          conv.id === updatedConversation.id ? updatedConversation : conv
        )
      );
    } catch (error) {
      console.error('Error generating summary:', error);
      // Optionally show error message to user
    }
  };

  const handleConversationUpdate = (updatedConversation) => {
    // Update the selected conversation with new data
    setSelectedConversationData(updatedConversation);
    // Update the conversation in the list
    setConversations(prevConversations =>
      prevConversations.map(conv =>
        conv.id === updatedConversation.id ? updatedConversation : conv
      )
    );
  };

  const handleDeleteConversation = async (conversationId) => {
    try {
      const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}`, {
        method: 'DELETE',
      });

      if (!response.ok) {
        throw new Error(`Failed to delete conversation: ${response.status}`);
      }

      // Remove the conversation from the state
      setConversations(prevConversations => 
        prevConversations.filter(conv => conv.id !== conversationId)
      );

      // If the deleted conversation was selected, go back to the list
      if (selectedConversationId === conversationId) {
        handleBackToList();
      }

      // Show success message
      alert('Conversation deleted successfully.');
    } catch (error) {
      console.error('Error deleting conversation:', error);
      alert(`Error deleting conversation: ${error.message}`);
    }
  };

  let mainContent;
  if (page === 'conversations') {
    if (selectedConversationId) {
      if (isLoadingDetail) {
        mainContent = <p>Loading conversation details...</p>;
      } else if (detailError) {
        mainContent = (
          <div>
            <button onClick={handleBackToList} style={{ marginBottom: '15px' }}>&larr; Back to List</button>
            <p style={{ color: 'red' }}>{detailError}</p>
          </div>
        );
      } else if (selectedConversationData) {
        mainContent = (
          <ConversationDetail
            conversation={selectedConversationData}
            onBack={handleBackToList}
            onSpeakerRename={handleSpeakerRename}
            onSpeakerDelete={handleSpeakerDelete}
            onSpeakerMerge={handleSpeakerMerge}
            onGenerateSummary={handleGenerateSummary}
            onConversationUpdate={handleConversationUpdate}
          />
        );
      } else {
        mainContent = <p>Could not load conversation details.</p>;
      }
    } else {
      if (isLoadingList) {
        mainContent = <p>Loading conversations...</p>;
      } else if (listError) {
        mainContent = <p style={{ color: 'red' }}>{listError}</p>;
      } else {
        mainContent = (
          <ConversationList
            conversations={conversations}
            onSelectConversation={handleSelectConversation}
            onDeleteConversation={handleDeleteConversation}
          />
        );
      }
    }
  } else if (page === 'tags') {
    mainContent = <TagsPage />;
  }

  return (
    <div>
      <nav style={{ display: 'flex', gap: '1rem', padding: '1rem', borderBottom: '1px solid #eee' }}>
        <button onClick={() => setPage('conversations')}>Conversations</button>
        <button onClick={() => setPage('tags')}>Tags</button>
      </nav>
      <div className="App">
        <header className="App-header">
          <h1>Transcriber Application</h1>
        </header>
        <main>
          <UploadForm onUploadSuccess={handleSuccessfulUpload} />
          <hr style={{ margin: '2rem 0' }} />

          {mainContent}

        </main>
      </div>
    </div>
  );
}

export default App;
