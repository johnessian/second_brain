import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import './App.css';
import ErrorBoundary from './components/ErrorBoundary';
import UploadForm from './components/UploadForm';
import ConversationList from './components/ConversationList';
import ConversationDetail from './components/ConversationDetail';
import TagsPage from './components/TagsPage';
import QueueStatusBar from './components/QueueStatusBar';
import { useWebSocket } from './hooks/useWebSocket';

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

  // WebSocket connection for queue updates
  const { queueItems, isConnected } = useWebSocket();

  // Track completed conversation IDs to avoid duplicate refreshes
  const completedConversationsRef = useRef(new Set());

  // Auto-refresh conversation list when queue items complete
  useEffect(() => {
    const completedItems = queueItems.filter(
      item => item.status === 'completed' && item.conversation_id
    );

    const newCompletedIds = completedItems
      .map(item => item.conversation_id)
      .filter(id => !completedConversationsRef.current.has(id));

    if (newCompletedIds.length > 0) {
      console.log('New conversations completed:', newCompletedIds);

      // Mark as notified
      newCompletedIds.forEach(id => completedConversationsRef.current.add(id));

      // Refresh conversation list
      fetchConversations();

      // Clean up old completed IDs (keep only last 50)
      if (completedConversationsRef.current.size > 50) {
        const idsArray = Array.from(completedConversationsRef.current);
        completedConversationsRef.current = new Set(idsArray.slice(-50));
      }
    }
  }, [queueItems]);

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
    fetchConversations();
    handleBackToList();
  };

  const handleSpeakerRename = async (conversationId, originalName, friendlyName) => {
    try {
      const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/speakers`, {
        method: 'PUT',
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
      // Only update selected conversation if it's still the active one
      if (selectedConversationId === updatedConversation.id) {
        setSelectedConversationData(updatedConversation);
      }
      // Always update the conversation in the list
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
      // Only update selected conversation if it's still the active one
      if (selectedConversationId === updatedConversation.id) {
        setSelectedConversationData(updatedConversation);
      }
      // Always update the conversation in the list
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
      // Only update selected conversation if it's still the active one
      if (selectedConversationId === updatedConversation.id) {
        setSelectedConversationData(updatedConversation);
      }
      // Always update the conversation in the list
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
      // Only update selected conversation if it's still the active one
      if (selectedConversationId === updatedConversation.id) {
        setSelectedConversationData(updatedConversation);
      }
      // Always update the conversation in the list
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
    // Only update selected conversation if it's still the active one
    if (selectedConversationId === updatedConversation.id) {
      setSelectedConversationData(updatedConversation);
    }
    // Always update the conversation in the list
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
    } catch (error) {
      console.error('Error deleting conversation:', error);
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
    <ErrorBoundary>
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
            <ErrorBoundary>
              <UploadForm onUploadSuccess={handleSuccessfulUpload} />
            </ErrorBoundary>
            <hr style={{ margin: '2rem 0' }} />

            <ErrorBoundary>
              {mainContent}
            </ErrorBoundary>

          </main>
        </div>

        {/* Queue Status Bar - Fixed at bottom */}
        <QueueStatusBar
          items={queueItems}
          isConnected={isConnected}
          onRefreshConversations={fetchConversations}
        />
      </div>
    </ErrorBoundary>
  );
}

export default App;
