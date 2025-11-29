"""
Tag routes for hierarchical tag management.

Handles tag CRUD operations, tag assignments to conversations,
and querying conversations by tag.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
import logging

from backend import schemas
from backend.dependencies import get_db
from backend.services.tag_service import TagService
from backend.services.conversation_service import ConversationService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tags", tags=["tags"])
conversation_tags_router = APIRouter(prefix="/conversations", tags=["tags"])


# --- Tag CRUD ---
@router.get("/", response_model=List[schemas.Tag])
def get_tags(db: Session = Depends(get_db)):
    """
    Get all tags with hierarchical structure information.

    Returns a flat list of all tags with `parent_id` for client-side tree construction.
    Special tags (Root, Uncategorized) are marked with `is_special: true`.

    **Response Example:**
    ```json
    [
        {"id": 1, "name": "Root", "parent_id": null, "is_special": true},
        {"id": 2, "name": "Uncategorized", "parent_id": 1, "is_special": true},
        {"id": 3, "name": "meetings", "parent_id": 1, "is_special": false}
    ]
    ```

    **curl Example:**
    ```bash
    curl http://localhost:8000/tags/
    ```

    Status Codes:
        200: Success
    """
    tag_service = TagService(db)
    return tag_service.get_all()


@router.post("/", response_model=schemas.Tag)
def create_tag(tag: schemas.TagCreate, db: Session = Depends(get_db)):
    """
    Create a new tag.

    Tag names must be alphanumeric with dashes and underscores only.
    Duplicate names within the same parent are not allowed.

    **Request Body:**
    ```json
    {
        "name": "project-alpha",
        "parent_id": 1
    }
    ```

    Note: `parent_id` defaults to the Root tag if not specified.

    **curl Example:**
    ```bash
    curl -X POST http://localhost:8000/tags/ \\
         -H "Content-Type: application/json" \\
         -d '{"name": "project-alpha"}'
    ```

    Status Codes:
        200: Tag created
        400: Invalid name format or tag already exists
    """
    tag_service = TagService(db)
    new_tag = tag_service.create_tag(tag.name, tag.parent_id)

    if not new_tag:
        raise HTTPException(status_code=400, detail="Invalid tag name or tag already exists")

    return new_tag


@router.patch("/{tag_id}", response_model=schemas.Tag)
def update_tag(tag_id: int, tag: schemas.TagUpdate, db: Session = Depends(get_db)):
    """Update a tag's name or parent."""
    tag_service = TagService(db)
    updated_tag = tag_service.update_tag(tag_id, tag.name, tag.parent_id)

    if not updated_tag:
        raise HTTPException(status_code=404, detail="Tag not found or cannot be modified")

    return updated_tag


@router.delete("/{tag_id}")
def delete_tag(tag_id: int, db: Session = Depends(get_db)):
    """
    Delete a tag.

    A tag can only be deleted if it:
    - Has no child tags
    - Has no assigned conversations
    - Is not a special tag (Root, Uncategorized)

    **Path Parameters:**
    - `tag_id`: The ID of the tag to delete

    **curl Example:**
    ```bash
    curl -X DELETE http://localhost:8000/tags/5
    ```

    Status Codes:
        200: Tag deleted
        400: Cannot delete (has children, conversations, or is special)
    """
    tag_service = TagService(db)

    if not tag_service.delete_tag(tag_id):
        raise HTTPException(status_code=400, detail="Cannot delete tag (has children, conversations, or is special)")

    return {"detail": "Tag deleted."}


@router.get("/{tag_id}/conversations", response_model=List[schemas.ConversationWithTags])
def get_conversations_by_tag(tag_id: int, db: Session = Depends(get_db)):
    """Get all conversations with a specific tag."""
    tag_service = TagService(db)
    conversations = tag_service.get_conversations_by_tag(tag_id)

    if conversations is None:
        raise HTTPException(status_code=404, detail="Tag not found.")

    # Only return tags for each conversation except Uncategorized
    result = []
    for conv in conversations:
        tags = [t for t in conv.tags if t.name != "Uncategorized"]
        result.append(schemas.ConversationWithTags(
            id=conv.id,
            title=conv.title,
            summary=conv.summary,
            original_filename=conv.original_filename,
            file_path=conv.file_path,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            tags=tags
        ))
    return result


# --- Tag Assignment Endpoints ---
@conversation_tags_router.get("/{conversation_id}/tags", response_model=List[schemas.Tag])
def get_conversation_tags(conversation_id: int, db: Session = Depends(get_db)):
    """
    Get tags assigned to a conversation.

    Returns all user-assigned tags (excludes Uncategorized system tag).

    **Path Parameters:**
    - `conversation_id`: The ID of the conversation

    **Response Example:**
    ```json
    [
        {"id": 3, "name": "meetings", "parent_id": 1, "is_special": false},
        {"id": 5, "name": "project-x", "parent_id": 1, "is_special": false}
    ]
    ```

    **curl Example:**
    ```bash
    curl http://localhost:8000/conversations/1/tags
    ```

    Status Codes:
        200: Success
        404: Conversation not found
    """
    conversation_service = ConversationService(db)
    conversation = conversation_service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    return [t for t in conversation.tags if t.name != "Uncategorized"]


@conversation_tags_router.post("/{conversation_id}/tags", response_model=schemas.TagAssignmentResponse)
def assign_tags_to_conversation(conversation_id: int, req: schemas.TagAssignmentRequest, db: Session = Depends(get_db)):
    """
    Assign tags to a conversation by name.

    Creates tags if they don't exist. Removes the Uncategorized tag when
    any other tag is assigned.

    **Path Parameters:**
    - `conversation_id`: The ID of the conversation

    **Request Body:**
    ```json
    {
        "tag_names": ["meetings", "project-alpha", "important"]
    }
    ```

    **curl Example:**
    ```bash
    curl -X POST http://localhost:8000/conversations/1/tags \\
         -H "Content-Type: application/json" \\
         -d '{"tag_names": ["meetings", "project-alpha"]}'
    ```

    Status Codes:
        200: Tags assigned
        404: Conversation not found
    """
    tag_service = TagService(db)
    tags = tag_service.assign_tags_to_conversation(conversation_id, req.tag_names)

    if tags is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    return schemas.TagAssignmentResponse(conversation_id=conversation_id, tags=tags)


@conversation_tags_router.delete("/{conversation_id}/tags/{tag_id}", response_model=schemas.TagAssignmentResponse)
def remove_tag_from_conversation(conversation_id: int, tag_id: int, db: Session = Depends(get_db)):
    """Remove a tag from a conversation."""
    tag_service = TagService(db)
    tags = tag_service.remove_tag_from_conversation(conversation_id, tag_id)

    if tags is None:
        raise HTTPException(status_code=404, detail="Conversation or tag not found.")

    return schemas.TagAssignmentResponse(conversation_id=conversation_id, tags=tags)
