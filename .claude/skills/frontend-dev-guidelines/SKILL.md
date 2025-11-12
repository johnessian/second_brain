---
name: frontend-dev-guidelines
description: Frontend development guidelines for React applications using functional components and hooks. Covers component patterns, state management, data fetching with axios, file organization, performance optimization, and React best practices.
---

# Frontend Development Guidelines (React/JavaScript)

## Purpose

Modern React development guide emphasizing functional components, hooks, clean code organization, and performance optimization for single-page applications.

## When to Use This Skill

- Creating new components or pages
- Fetching data with axios
- Managing state with hooks
- Building forms and user interactions
- Performance optimization
- Organizing frontend code
- React best practices

---

## Quick Start

### New Component Checklist

- [ ] Use functional component pattern
- [ ] Use appropriate hooks (useState, useEffect, useCallback)
- [ ] Extract complex logic into custom hooks
- [ ] Handle loading and error states
- [ ] Use prop-types or document props in comments
- [ ] Keep components focused and single-purpose
- [ ] Memoize expensive computations with useMemo
- [ ] Use useCallback for event handlers passed as props
- [ ] Separate presentational and container components

### Component File Structure

```
components/
├── ConversationList/
│   ├── ConversationList.js
│   ├── ConversationList.css
│   └── index.js (exports ConversationList)
├── ConversationDetail/
│   ├── ConversationDetail.js
│   ├── ConversationDetail.css
│   └── index.js
└── shared/
    ├── Button.js
    ├── Loading.js
    └── ErrorMessage.js
```

---

## Core Patterns

### 1. Functional Components

**Basic Pattern:**
```javascript
import React from 'react';
import './ComponentName.css';

function ComponentName({ prop1, prop2, onAction }) {
  return (
    <div className="component-name">
      <h2>{prop1}</h2>
      <button onClick={onAction}>Action</button>
    </div>
  );
}

export default ComponentName;
```

**With State:**
```javascript
import React, { useState } from 'react';

function Counter() {
  const [count, setCount] = useState(0);

  return (
    <div>
      <p>Count: {count}</p>
      <button onClick={() => setCount(count + 1)}>Increment</button>
    </div>
  );
}

export default Counter;
```

---

### 2. Data Fetching with Axios

**Basic Pattern:**
```javascript
import React, { useState, useEffect } from 'react';
import axios from 'axios';

const API_BASE_URL = 'http://localhost:8000';

function ConversationList() {
  const [conversations, setConversations] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchConversations = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await axios.get(`${API_BASE_URL}/conversations/`);
        setConversations(response.data);
      } catch (err) {
        console.error("Failed to fetch conversations:", err);
        setError('Could not load conversations');
      } finally {
        setIsLoading(false);
      }
    };

    fetchConversations();
  }, []); // Empty dependency array = run once on mount

  if (isLoading) return <div>Loading...</div>;
  if (error) return <div>Error: {error}</div>;

  return (
    <div>
      {conversations.map(conv => (
        <div key={conv.id}>{conv.title}</div>
      ))}
    </div>
  );
}

export default ConversationList;
```

**With Manual Refetch:**
```javascript
function ConversationList() {
  const [conversations, setConversations] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  // Extract fetch logic into a function
  const fetchConversations = async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await axios.get(`${API_BASE_URL}/conversations/`);
      setConversations(response.data);
    } catch (err) {
      console.error("Failed to fetch:", err);
      setError('Could not load data');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchConversations();
  }, []);

  // Now you can call fetchConversations() manually to refetch
  const handleRefresh = () => {
    fetchConversations();
  };

  return (
    <div>
      <button onClick={handleRefresh}>Refresh</button>
      {/* ... render data ... */}
    </div>
  );
}
```

---

### 3. Custom Hooks

**Extract reusable logic:**

```javascript
// hooks/useFetch.js
import { useState, useEffect } from 'react';
import axios from 'axios';

export function useFetch(url) {
  const [data, setData] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchData = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await axios.get(url);
        setData(response.data);
      } catch (err) {
        console.error("Fetch error:", err);
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };

    fetchData();
  }, [url]);

  return { data, isLoading, error };
}

// Usage:
function ConversationList() {
  const { data: conversations, isLoading, error } = useFetch(
    'http://localhost:8000/conversations/'
  );

  if (isLoading) return <div>Loading...</div>;
  if (error) return <div>Error: {error}</div>;

  return (
    <div>
      {conversations.map(conv => (
        <div key={conv.id}>{conv.title}</div>
      ))}
    </div>
  );
}
```

**With Manual Refetch:**
```javascript
// hooks/useFetch.js
import { useState, useCallback } from 'react';
import axios from 'axios';

export function useFetch(url) {
  const [data, setData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  const fetchData = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await axios.get(url);
      setData(response.data);
    } catch (err) {
      console.error("Fetch error:", err);
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  }, [url]);

  return { data, isLoading, error, refetch: fetchData };
}

// Usage with initial fetch:
function ConversationList() {
  const { data, isLoading, error, refetch } = useFetch(
    'http://localhost:8000/conversations/'
  );

  useEffect(() => {
    refetch(); // Initial fetch
  }, [refetch]);

  return (
    <div>
      <button onClick={refetch}>Refresh</button>
      {/* ... */}
    </div>
  );
}
```

---

### 4. WebSocket Integration (Real-Time Updates)

**Custom Hook for WebSocket:**
```javascript
// hooks/useWebSocket.js
import { useEffect, useRef } from 'react';

export function useWebSocket(url, onMessage) {
  const wsRef = useRef(null);

  useEffect(() => {
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log('WebSocket connected');
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        onMessage(data);
      } catch (err) {
        console.error('Failed to parse WebSocket message:', err);
      }
    };

    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };

    ws.onclose = () => {
      console.log('WebSocket disconnected');
    };

    // Cleanup on unmount
    return () => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.close();
      }
    };
  }, [url, onMessage]);

  return wsRef.current;
}

// Usage:
function QueueStatusBar() {
  const [queueItems, setQueueItems] = useState([]);

  const handleQueueUpdate = useCallback((data) => {
    if (data.status === 'removed') {
      // Remove item from list
      setQueueItems(prev => prev.filter(item => item.id !== data.id));
    } else {
      // Update or add item
      setQueueItems(prev => {
        const index = prev.findIndex(item => item.id === data.id);
        if (index >= 0) {
          // Update existing
          const newItems = [...prev];
          newItems[index] = data;
          return newItems;
        } else {
          // Add new
          return [...prev, data];
        }
      });
    }
  }, []);

  useWebSocket('ws://localhost:8000/ws/queue', handleQueueUpdate);

  return (
    <div>
      {queueItems.map(item => (
        <div key={item.id}>
          {item.current_stage}: {item.progress_percent}%
        </div>
      ))}
    </div>
  );
}
```

---

### 5. Form Handling

**Controlled Components:**
```javascript
function UploadForm({ onSuccess }) {
  const [file, setFile] = useState(null);
  const [language, setLanguage] = useState('auto');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!file) {
      setError('Please select a file');
      return;
    }

    setIsSubmitting(true);
    setError(null);

    const formData = new FormData();
    formData.append('file', file);
    formData.append('language', language);

    try {
      const response = await axios.post(
        'http://localhost:8000/conversations/upload_audio',
        formData,
        {
          headers: { 'Content-Type': 'multipart/form-data' }
        }
      );

      onSuccess(response.data);
      // Reset form
      setFile(null);
      setLanguage('auto');
    } catch (err) {
      console.error("Upload failed:", err);
      setError('Upload failed. Please try again.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit}>
      <input
        type="file"
        accept="audio/*,video/*"
        onChange={(e) => setFile(e.target.files[0])}
        disabled={isSubmitting}
      />

      <select
        value={language}
        onChange={(e) => setLanguage(e.target.value)}
        disabled={isSubmitting}
      >
        <option value="auto">Auto-detect</option>
        <option value="en">English</option>
        <option value="ro">Romanian</option>
      </select>

      <button type="submit" disabled={isSubmitting}>
        {isSubmitting ? 'Uploading...' : 'Upload'}
      </button>

      {error && <div className="error">{error}</div>}
    </form>
  );
}
```

---

### 6. State Management Patterns

**Lifting State Up:**
```javascript
function App() {
  const [conversations, setConversations] = useState([]);
  const [selectedId, setSelectedId] = useState(null);

  const handleSelect = (id) => {
    setSelectedId(id);
  };

  const handleUpdate = (updatedConversation) => {
    setConversations(prev =>
      prev.map(c => c.id === updatedConversation.id ? updatedConversation : c)
    );
  };

  return (
    <div>
      <ConversationList
        conversations={conversations}
        onSelect={handleSelect}
      />
      {selectedId && (
        <ConversationDetail
          conversationId={selectedId}
          onUpdate={handleUpdate}
        />
      )}
    </div>
  );
}
```

**Context for Global State:**
```javascript
// contexts/AppContext.js
import React, { createContext, useState, useContext } from 'react';

const AppContext = createContext();

export function AppProvider({ children }) {
  const [user, setUser] = useState(null);
  const [theme, setTheme] = useState('light');

  return (
    <AppContext.Provider value={{ user, setUser, theme, setTheme }}>
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useApp must be used within AppProvider');
  }
  return context;
}

// Usage in App.js:
import { AppProvider } from './contexts/AppContext';

function App() {
  return (
    <AppProvider>
      <YourComponents />
    </AppProvider>
  );
}

// Usage in any component:
import { useApp } from './contexts/AppContext';

function SomeComponent() {
  const { user, theme } = useApp();
  return <div>User: {user?.name}, Theme: {theme}</div>;
}
```

---

### 7. Performance Optimization

**useMemo for Expensive Computations:**
```javascript
import React, { useMemo } from 'react';

function ConversationStats({ segments }) {
  // Only recalculate when segments change
  const stats = useMemo(() => {
    const totalDuration = segments.reduce(
      (sum, seg) => sum + (seg.end - seg.start),
      0
    );

    const speakerCounts = segments.reduce((acc, seg) => {
      acc[seg.speaker] = (acc[seg.speaker] || 0) + 1;
      return acc;
    }, {});

    return { totalDuration, speakerCounts };
  }, [segments]);

  return (
    <div>
      <p>Duration: {stats.totalDuration}s</p>
      {/* ... */}
    </div>
  );
}
```

**useCallback for Event Handlers:**
```javascript
import React, { useState, useCallback } from 'react';

function ParentComponent() {
  const [count, setCount] = useState(0);

  // Memoized callback - won't cause child re-renders
  const handleClick = useCallback(() => {
    setCount(c => c + 1);
  }, []); // No dependencies = never changes

  return (
    <div>
      <ChildComponent onClick={handleClick} />
      <p>Count: {count}</p>
    </div>
  );
}

// React.memo prevents re-render if props haven't changed
const ChildComponent = React.memo(function ChildComponent({ onClick }) {
  console.log('Child rendered');
  return <button onClick={onClick}>Click Me</button>;
});
```

**React.memo for Component Memoization:**
```javascript
// Only re-renders if props change
const ConversationItem = React.memo(function ConversationItem({ conversation, onSelect }) {
  return (
    <div onClick={() => onSelect(conversation.id)}>
      <h3>{conversation.title}</h3>
      <p>{conversation.created_at}</p>
    </div>
  );
});

function ConversationList({ conversations, onSelect }) {
  return (
    <div>
      {conversations.map(conv => (
        <ConversationItem
          key={conv.id}
          conversation={conv}
          onSelect={onSelect}
        />
      ))}
    </div>
  );
}
```

---

### 8. Error Boundaries

```javascript
// components/ErrorBoundary.js
import React from 'react';

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error('Error caught by boundary:', error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="error-boundary">
          <h2>Something went wrong</h2>
          <details>
            <summary>Error details</summary>
            <pre>{this.state.error?.toString()}</pre>
          </details>
          <button onClick={() => window.location.reload()}>
            Reload Page
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;

// Usage in App.js:
import ErrorBoundary from './components/ErrorBoundary';

function App() {
  return (
    <ErrorBoundary>
      <YourApp />
    </ErrorBoundary>
  );
}
```

---

## File Organization

### Current Structure
```
frontend/src/
├── App.js
├── App.css
├── components/
│   ├── ConversationList.js
│   ├── ConversationDetail.js
│   ├── UploadForm.js
│   ├── SpeakerManagement.js
│   ├── TagsPage.js
│   ├── QueueStatusBar.js     # Real-time queue status (NEW)
│   ├── QueueStatusBar.css
│   └── DateTimeModal.js      # Date/time picker modal (NEW)
├── hooks/
│   └── useWebSocket.js       # WebSocket connection hook (NEW)
├── index.js
└── index.css
```

### Recommended Structure (As App Grows)
```
frontend/src/
├── App.js
├── App.css
├── components/
│   ├── shared/           # Reusable components
│   │   ├── Button/
│   │   ├── Loading/
│   │   ├── ErrorMessage/
│   │   └── Modal/
│   ├── conversations/     # Feature-specific
│   │   ├── ConversationList/
│   │   ├── ConversationDetail/
│   │   └── ConversationItem/
│   ├── upload/
│   │   └── UploadForm/
│   └── tags/
│       └── TagsPage/
├── hooks/                 # Custom hooks
│   ├── useFetch.js
│   ├── useDebounce.js
│   └── useLocalStorage.js
├── contexts/              # Context providers
│   └── AppContext.js
├── utils/                 # Utility functions
│   ├── api.js
│   ├── formatters.js
│   └── validators.js
├── constants/
│   └── config.js
├── index.js
└── index.css
```

---

## Best Practices

### DO ✅

- **Use functional components** with hooks
- **Extract custom hooks** for reusable logic
- **Handle loading and error states** for all async operations
- **Use useCallback** for event handlers passed as props
- **Use useMemo** for expensive computations
- **Keep components small** and focused
- **Use meaningful variable names**
- **Add key prop** when rendering lists
- **Clean up effects** with return functions
- **Use React.memo** for expensive pure components
- **Check the latest documentation** when needed, for all frameworks and components, using MCP, if available

### DON'T ❌

- **Don't mutate state directly** - always use setState
- **Don't forget dependency arrays** in useEffect/useCallback
- **Don't put everything in one component**
- **Don't ignore console warnings**
- **Don't fetch data in render**
- **Don't use index as key** in dynamic lists
- **Don't create functions in render** (use useCallback)
- **Don't over-optimize** prematurely

---

## Common Patterns from This Codebase

### Conversation Management
```javascript
// Fetch list
const fetchConversations = async () => {
  const response = await axios.get(`${API_BASE_URL}/conversations/`);
  setConversations(response.data);
};

// Fetch detail
const fetchConversationDetail = async (id) => {
  const response = await axios.get(`${API_BASE_URL}/conversations/${id}`);
  setConversationData(response.data);
};

// Delete
const handleDelete = async (id) => {
  await axios.delete(`${API_BASE_URL}/conversations/${id}`);
  fetchConversations(); // Refresh list
};
```

### Speaker Management
```javascript
const handleSpeakerRename = async (conversationId, originalName, friendlyName) => {
  await fetch(`${API_BASE_URL}/conversations/${conversationId}/rename_speaker`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ original_name: originalName, friendly_name: friendlyName })
  });

  // Refresh conversation detail
  fetchConversationDetail(conversationId);
};
```

### File Upload
```javascript
const handleUpload = async (file) => {
  const formData = new FormData();
  formData.append('file', file);

  const response = await axios.post(
    `${API_BASE_URL}/conversations/upload_audio`,
    formData,
    {
      headers: { 'Content-Type': 'multipart/form-data' }
    }
  );

  return response.data;
};
```

---

## Styling Guidelines

### Component-Level CSS
```css
/* ConversationList.css */
.conversation-list {
  padding: 20px;
}

.conversation-list__item {
  border: 1px solid #ddd;
  padding: 15px;
  margin-bottom: 10px;
  cursor: pointer;
}

.conversation-list__item:hover {
  background-color: #f5f5f5;
}

.conversation-list__title {
  font-weight: bold;
  margin-bottom: 5px;
}
```

### BEM Naming Convention
```
.block__element--modifier
```

Example:
```css
.conversation-detail { }
.conversation-detail__header { }
.conversation-detail__header--highlighted { }
.conversation-detail__content { }
.conversation-detail__footer { }
```

---

## Testing

### Basic Component Test
```javascript
// ConversationList.test.js
import { render, screen } from '@testing-library/react';
import ConversationList from './ConversationList';

test('renders conversation list', () => {
  const conversations = [
    { id: 1, title: 'Test Conversation' }
  ];

  render(
    <ConversationList
      conversations={conversations}
      onSelect={() => {}}
    />
  );

  const titleElement = screen.getByText(/Test Conversation/i);
  expect(titleElement).toBeInTheDocument();
});
```

### Testing Async Operations
```javascript
import { render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';

jest.mock('axios');

test('fetches and displays conversations', async () => {
  const mockConversations = [
    { id: 1, title: 'Test' }
  ];

  axios.get.mockResolvedValue({ data: mockConversations });

  render(<ConversationList />);

  await waitFor(() => {
    expect(screen.getByText('Test')).toBeInTheDocument();
  });
});
```

---

## Quick Reference

### Common Hooks

| Hook | Use Case |
|------|----------|
| `useState` | Local component state |
| `useEffect` | Side effects, data fetching |
| `useCallback` | Memoize functions |
| `useMemo` | Memoize computed values |
| `useContext` | Access context values |
| `useRef` | DOM references, mutable values |
| `useReducer` | Complex state logic |

### Effect Cleanup

```javascript
useEffect(() => {
  const controller = new AbortController();

  const fetchData = async () => {
    try {
      const response = await fetch(url, {
        signal: controller.signal
      });
      setData(await response.json());
    } catch (err) {
      if (err.name !== 'AbortError') {
        setError(err);
      }
    }
  };

  fetchData();

  // Cleanup function
  return () => {
    controller.abort();
  };
}, [url]);
```

---

## Related Skills

- **skill-developer** - Meta-skill for creating skills

---
