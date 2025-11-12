"""
WebSocket connection manager for real-time queue updates.

Manages active WebSocket connections and broadcasts queue status updates
to all connected clients.
"""
import logging
from typing import Dict
from fastapi import WebSocket
from fastapi.websockets import WebSocketDisconnect

logger = logging.getLogger(__name__)


class QueueWebSocketManager:
    """
    Manages WebSocket connections for queue status updates.

    Handles:
    - Client connection/disconnection
    - Broadcasting updates to all connected clients
    - Sending initial queue state on connect
    """

    def __init__(self):
        """Initialize the WebSocket manager with an empty connections dict."""
        self.active_connections: Dict[str, WebSocket] = {}
        logger.info("WebSocket manager initialized")

    async def connect(self, websocket: WebSocket, client_id: str):
        """
        Accept a new WebSocket connection.

        Args:
            websocket: The WebSocket connection to accept
            client_id: Unique identifier for this client
        """
        await websocket.accept()
        self.active_connections[client_id] = websocket
        logger.info(f"Client {client_id} connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, client_id: str):
        """
        Remove a WebSocket connection.

        Args:
            client_id: Unique identifier of the client to disconnect
        """
        if client_id in self.active_connections:
            del self.active_connections[client_id]
            logger.info(f"Client {client_id} disconnected. Total connections: {len(self.active_connections)}")

    async def send_personal_message(self, message: dict, client_id: str):
        """
        Send a message to a specific client.

        Args:
            message: Dictionary to send as JSON
            client_id: Target client identifier
        """
        if client_id in self.active_connections:
            try:
                await self.active_connections[client_id].send_json(message)
            except WebSocketDisconnect:
                logger.warning(f"Failed to send to {client_id}, disconnecting")
                self.disconnect(client_id)
            except Exception as e:
                logger.error(f"Error sending message to {client_id}: {e}")
                self.disconnect(client_id)

    async def broadcast(self, message: dict):
        """
        Broadcast a message to all connected clients.

        Args:
            message: Dictionary to send as JSON to all clients
        """
        disconnected_clients = []

        for client_id, connection in self.active_connections.items():
            try:
                await connection.send_json(message)
            except WebSocketDisconnect:
                logger.warning(f"Client {client_id} disconnected during broadcast")
                disconnected_clients.append(client_id)
            except Exception as e:
                logger.error(f"Error broadcasting to {client_id}: {e}")
                disconnected_clients.append(client_id)

        # Clean up disconnected clients
        for client_id in disconnected_clients:
            self.disconnect(client_id)

    async def broadcast_queue_update(self, queue_item_dict: dict):
        """
        Broadcast a queue item status update to all clients.

        Args:
            queue_item_dict: Dictionary containing queue item status
                           (id, status, progress_percent, etc.)
        """
        message = {
            "type": "queue_update",
            "data": queue_item_dict
        }
        await self.broadcast(message)
        logger.debug(f"Broadcasted queue update for item {queue_item_dict.get('id')}")

    async def send_initial_state(self, websocket: WebSocket, queue_items: list):
        """
        Send the current queue state to a newly connected client.

        Args:
            websocket: The newly connected WebSocket
            queue_items: List of current queue items
        """
        message = {
            "type": "initial_state",
            "data": queue_items
        }
        try:
            await websocket.send_json(message)
            logger.info(f"Sent initial state with {len(queue_items)} items")
        except Exception as e:
            logger.error(f"Failed to send initial state: {e}")

    def get_connection_count(self) -> int:
        """
        Get the number of active connections.

        Returns:
            int: Number of active WebSocket connections
        """
        return len(self.active_connections)


# Global instance (will be initialized in main.py)
websocket_manager = QueueWebSocketManager()
