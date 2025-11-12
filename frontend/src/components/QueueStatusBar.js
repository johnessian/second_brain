import React, { useState, useCallback } from 'react';
import './QueueStatusBar.css';

const API_BASE_URL = 'http://localhost:8000';

/**
 * QueueStatusBar Component
 *
 * Bottom status bar showing queue processing status.
 * - Collapsed: Shows summary (e.g., "Processing 2 of 5")
 * - Expanded: Shows all queue items with progress and actions
 *
 * Props:
 * - items: Array of queue items
 * - isConnected: WebSocket connection status
 * - onRefreshConversations: Callback to refresh conversation list
 */
function QueueStatusBar({ items = [], isConnected, onRefreshConversations }) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isPaused, setIsPaused] = useState(false);

  // Calculate queue statistics
  const stats = React.useMemo(() => {
    const pending = items.filter(item => item.status === 'pending').length;
    const processing = items.filter(item =>
      ['downloading', 'transcribing', 'aligning', 'diarizing', 'title_generating'].includes(item.status)
    ).length;
    const failed = items.filter(item => item.status === 'failed').length;
    const total = items.length;

    return { pending, processing, failed, total };
  }, [items]);

  /**
   * Toggle expand/collapse
   */
  const toggleExpand = useCallback(() => {
    setIsExpanded(prev => !prev);
  }, []);

  /**
   * Pause queue processing
   */
  const handlePause = useCallback(async () => {
    try {
      await fetch(`${API_BASE_URL}/queue/pause`, { method: 'POST' });
      setIsPaused(true);
    } catch (err) {
      console.error('Failed to pause queue:', err);
    }
  }, []);

  /**
   * Resume queue processing
   */
  const handleResume = useCallback(async () => {
    try {
      await fetch(`${API_BASE_URL}/queue/resume`, { method: 'POST' });
      setIsPaused(false);
    } catch (err) {
      console.error('Failed to resume queue:', err);
    }
  }, []);

  /**
   * Cancel a queue item
   */
  const handleCancel = useCallback(async (itemId) => {
    try {
      await fetch(`${API_BASE_URL}/queue/${itemId}/cancel`, { method: 'POST' });
    } catch (err) {
      console.error(`Failed to cancel item ${itemId}:`, err);
    }
  }, []);

  /**
   * Remove a queue item
   */
  const handleRemove = useCallback(async (itemId) => {
    try {
      await fetch(`${API_BASE_URL}/queue/${itemId}`, { method: 'DELETE' });
    } catch (err) {
      console.error(`Failed to remove item ${itemId}:`, err);
    }
  }, []);

  /**
   * Retry a failed queue item
   */
  const handleRetry = useCallback(async (itemId) => {
    try {
      await fetch(`${API_BASE_URL}/queue/${itemId}/retry`, { method: 'POST' });
    } catch (err) {
      console.error(`Failed to retry item ${itemId}:`, err);
    }
  }, []);

  // Don't show status bar if no items and not connected
  if (stats.total === 0 && !isConnected) {
    return null;
  }

  return (
    <div className={`queue-status-bar ${isExpanded ? 'expanded' : 'collapsed'}`}>
      {/* Header */}
      <div className="queue-status-bar__header" onClick={toggleExpand}>
        <div className="queue-status-bar__summary">
          {/* Connection indicator */}
          <span className={`queue-status-bar__connection ${isConnected ? 'connected' : 'disconnected'}`}>
            {isConnected ? '●' : '○'}
          </span>

          {/* Queue summary */}
          {stats.total === 0 ? (
            <span>Queue empty</span>
          ) : (
            <span>
              Queue: {stats.processing > 0 && `Processing ${stats.processing} | `}
              {stats.pending > 0 && `${stats.pending} pending`}
              {stats.failed > 0 && ` | ${stats.failed} failed`}
              {stats.total > 0 && ` (${stats.total} total)`}
            </span>
          )}
        </div>

        <div className="queue-status-bar__actions">
          {/* Pause/Resume button */}
          {stats.total > 0 && (
            <button
              className="queue-status-bar__button"
              onClick={(e) => {
                e.stopPropagation();
                isPaused ? handleResume() : handlePause();
              }}
              title={isPaused ? 'Resume queue' : 'Pause queue'}
            >
              {isPaused ? '▶' : '⏸'}
            </button>
          )}

          {/* Expand/Collapse button */}
          <button
            className="queue-status-bar__button"
            onClick={toggleExpand}
            title={isExpanded ? 'Collapse' : 'Expand'}
          >
            {isExpanded ? '▼' : '▲'}
          </button>
        </div>
      </div>

      {/* Expanded content */}
      {isExpanded && (
        <div className="queue-status-bar__content">
          {stats.total === 0 ? (
            <div className="queue-status-bar__empty">
              No items in queue
            </div>
          ) : (
            <div className="queue-status-bar__items">
              {items.map(item => (
                <QueueItem
                  key={item.id}
                  item={item}
                  onCancel={handleCancel}
                  onRemove={handleRemove}
                  onRetry={handleRetry}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * Individual queue item component
 */
const QueueItem = React.memo(function QueueItem({ item, onCancel, onRemove, onRetry }) {
  // Determine status icon and color
  const getStatusIcon = (status) => {
    switch (status) {
      case 'pending':
        return '○'; // Hollow circle
      case 'downloading':
      case 'transcribing':
      case 'aligning':
      case 'diarizing':
      case 'title_generating':
        return '●'; // Filled circle (processing)
      case 'completed':
        return '✓'; // Checkmark
      case 'failed':
        return '✗'; // X mark
      case 'cancelled':
        return '⊘'; // Circle with slash
      default:
        return '?';
    }
  };

  const getStatusClass = (status) => {
    if (['pending'].includes(status)) return 'pending';
    if (['downloading', 'transcribing', 'aligning', 'diarizing', 'title_generating'].includes(status)) return 'processing';
    if (status === 'completed') return 'completed';
    if (status === 'failed') return 'failed';
    if (status === 'cancelled') return 'cancelled';
    return '';
  };

  // Can cancel if processing
  const canCancel = ['downloading', 'transcribing', 'aligning', 'diarizing', 'title_generating'].includes(item.status);

  // Can remove if pending, failed, or cancelled
  const canRemove = ['pending', 'failed', 'cancelled'].includes(item.status);

  // Can retry if failed
  const canRetry = item.status === 'failed';

  return (
    <div className={`queue-item queue-item--${getStatusClass(item.status)}`}>
      {/* Status icon */}
      <span className="queue-item__icon" title={item.status}>
        {getStatusIcon(item.status)}
      </span>

      {/* Filename and stage */}
      <div className="queue-item__info">
        <div className="queue-item__filename" title={item.original_filename}>
          {item.original_filename}
        </div>
        {item.current_stage && (
          <div className="queue-item__stage">{item.current_stage}</div>
        )}
        {item.error_message && (
          <div className="queue-item__error" title={item.error_message}>
            Error: {item.error_message.substring(0, 100)}
            {item.error_message.length > 100 && '...'}
          </div>
        )}
      </div>

      {/* Progress bar */}
      {item.progress_percent > 0 && item.progress_percent < 100 && (
        <div className="queue-item__progress">
          <div
            className="queue-item__progress-bar"
            style={{ width: `${item.progress_percent}%` }}
          />
          <span className="queue-item__progress-text">
            {item.progress_percent}%
          </span>
        </div>
      )}

      {/* Actions */}
      <div className="queue-item__actions">
        {canCancel && (
          <button
            className="queue-item__button queue-item__button--cancel"
            onClick={() => onCancel(item.id)}
            title="Cancel"
          >
            Cancel
          </button>
        )}
        {canRetry && (
          <button
            className="queue-item__button queue-item__button--retry"
            onClick={() => onRetry(item.id)}
            title="Retry"
          >
            Retry
          </button>
        )}
        {canRemove && (
          <button
            className="queue-item__button queue-item__button--remove"
            onClick={() => onRemove(item.id)}
            title="Remove"
          >
            ×
          </button>
        )}
      </div>
    </div>
  );
});

export default QueueStatusBar;
