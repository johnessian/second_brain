import { useState, useEffect, useCallback, useRef } from 'react';

const WS_URL = 'ws://localhost:8000/queue/ws';
const PING_INTERVAL = 30000; // 30 seconds
const RECONNECT_INTERVAL = 3000; // 3 seconds
const MAX_RECONNECT_ATTEMPTS = 10;

/**
 * Custom hook for managing WebSocket connection to queue updates.
 *
 * Features:
 * - Automatic connection and reconnection
 * - Receives initial queue state on connection
 * - Receives real-time queue updates
 * - Sends ping every 30s to keep connection alive
 * - Exponential backoff for reconnection
 * - Automatic cleanup on unmount
 *
 * @returns {Object} - { queueItems, isConnected, reconnect }
 */
export function useWebSocket() {
  const [queueItems, setQueueItems] = useState([]);
  const [isConnected, setIsConnected] = useState(false);

  const wsRef = useRef(null);
  const pingIntervalRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);
  const isMountedRef = useRef(true);

  /**
   * Update a single queue item or remove it.
   */
  const updateQueueItem = useCallback((data) => {
    setQueueItems(prev => {
      // If status is 'removed', remove the item
      if (data.status === 'removed') {
        return prev.filter(item => item.id !== data.id);
      }

      // Otherwise, update existing item or add new one
      const existingIndex = prev.findIndex(item => item.id === data.id);

      if (existingIndex !== -1) {
        // Update existing item with defensive merge
        // Preserve critical fields if they're undefined in the update
        const updated = [...prev];
        const existing = updated[existingIndex];
        updated[existingIndex] = {
          ...existing,
          ...data,
          // Preserve these fields if not present in update
          original_filename: data.original_filename ?? existing.original_filename,
          upload_method: data.upload_method ?? existing.upload_method,
          created_at: data.created_at ?? existing.created_at
        };
        return updated;
      } else {
        // Add new item
        return [...prev, data];
      }
    });
  }, []);

  /**
   * Connect to WebSocket server.
   */
  const connect = useCallback(() => {
    // Don't connect if already connected or component unmounted
    if (wsRef.current?.readyState === WebSocket.OPEN || !isMountedRef.current) {
      return;
    }

    console.log('Connecting to WebSocket...');

    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log('WebSocket connected');
      setIsConnected(true);
      reconnectAttemptsRef.current = 0; // Reset reconnect attempts on successful connection

      // Start ping interval to keep connection alive
      pingIntervalRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send('ping');
        }
      }, PING_INTERVAL);
    };

    ws.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data);

        if (message.type === 'initial_state') {
          // Received initial queue state
          console.log('Received initial queue state:', message.data);
          setQueueItems(message.data || []);
        } else if (message.type === 'queue_update') {
          // Received queue update
          console.log('Received queue update:', message.data);
          updateQueueItem(message.data);
        } else if (message.type === 'pong') {
          // Pong response to ping (keep-alive)
          // No action needed
        } else {
          console.log('Unknown message type:', message.type);
        }
      } catch (err) {
        console.error('Error parsing WebSocket message:', err);
      }
    };

    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };

    ws.onclose = () => {
      console.log('WebSocket disconnected');
      setIsConnected(false);

      // Clear ping interval
      if (pingIntervalRef.current) {
        clearInterval(pingIntervalRef.current);
        pingIntervalRef.current = null;
      }

      // Attempt to reconnect if component is still mounted
      if (isMountedRef.current && reconnectAttemptsRef.current < MAX_RECONNECT_ATTEMPTS) {
        reconnectAttemptsRef.current += 1;
        const delay = RECONNECT_INTERVAL * Math.min(reconnectAttemptsRef.current, 5); // Exponential backoff (max 5x)

        console.log(`Reconnecting in ${delay}ms (attempt ${reconnectAttemptsRef.current}/${MAX_RECONNECT_ATTEMPTS})...`);

        reconnectTimeoutRef.current = setTimeout(() => {
          connect();
        }, delay);
      } else if (reconnectAttemptsRef.current >= MAX_RECONNECT_ATTEMPTS) {
        console.error('Max reconnection attempts reached');
      }
    };
  }, [updateQueueItem]);

  /**
   * Manual reconnect function.
   */
  const reconnect = useCallback(() => {
    // Close existing connection if any
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }

    // Clear any pending reconnection
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }

    // Reset reconnect attempts
    reconnectAttemptsRef.current = 0;

    // Connect
    connect();
  }, [connect]);

  // Initial connection on mount
  useEffect(() => {
    isMountedRef.current = true;
    connect();

    // Cleanup on unmount
    return () => {
      isMountedRef.current = false;

      // Close WebSocket connection
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }

      // Clear ping interval
      if (pingIntervalRef.current) {
        clearInterval(pingIntervalRef.current);
        pingIntervalRef.current = null;
      }

      // Clear reconnect timeout
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
        reconnectTimeoutRef.current = null;
      }
    };
  }, [connect]);

  return {
    queueItems,
    isConnected,
    reconnect
  };
}
