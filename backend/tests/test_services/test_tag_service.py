"""
Unit tests for TagService.

Tests all tag operations including:
- Tag CRUD operations
- Hierarchical tag management
- Special tag protection (Root, Uncategorized)
- Tag-conversation assignments
- Tag validation and constraints
"""
import pytest
from backend.services.tag_service import TagService
from backend.models import Tag, Conversation


class TestTagService:
    """Test suite for TagService."""

    @pytest.fixture
    def tag_service(self, test_db):
        """Create TagService instance with test database."""
        return TagService(test_db)

    @pytest.fixture
    def root_tag(self, test_db):
        """Create Root tag."""
        root = Tag(name="Root", parent_id=None, is_special=True)
        test_db.add(root)
        test_db.commit()
        test_db.refresh(root)
        return root

    @pytest.fixture
    def uncategorized_tag(self, test_db, root_tag):
        """Create Uncategorized tag."""
        uncategorized = Tag(name="Uncategorized", parent_id=root_tag.id, is_special=True)
        test_db.add(uncategorized)
        test_db.commit()
        test_db.refresh(uncategorized)
        return uncategorized

    @pytest.fixture
    def sample_tags(self, test_db, root_tag):
        """Create sample tags for testing."""
        tag1 = Tag(name="Work", parent_id=root_tag.id)
        tag2 = Tag(name="Personal", parent_id=root_tag.id)
        test_db.add(tag1)
        test_db.add(tag2)
        test_db.commit()
        test_db.refresh(tag1)
        test_db.refresh(tag2)
        return [tag1, tag2]

    @pytest.fixture
    def sample_conversation(self, test_db, uncategorized_tag):
        """Create a sample conversation with Uncategorized tag."""
        conversation = Conversation(
            title="Test Conversation",
            original_filename="test.mp3",
            file_path="/test/path.mp3"
        )
        conversation.tags = [uncategorized_tag]
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)
        return conversation

    def test_get_all_tags(self, tag_service, root_tag, uncategorized_tag, sample_tags):
        """Test getting all tags."""
        tags = tag_service.get_all()

        assert len(tags) >= 4  # Root + Uncategorized + 2 sample tags
        tag_names = [tag.name for tag in tags]
        assert "Root" in tag_names
        assert "Uncategorized" in tag_names
        assert "Work" in tag_names
        assert "Personal" in tag_names

    def test_get_by_id_success(self, tag_service, root_tag):
        """Test getting tag by ID."""
        tag = tag_service.get_by_id(root_tag.id)

        assert tag is not None
        assert tag.id == root_tag.id
        assert tag.name == "Root"

    def test_get_by_id_not_found(self, tag_service):
        """Test getting non-existent tag returns None."""
        tag = tag_service.get_by_id(99999)
        assert tag is None

    def test_create_tag_success(self, tag_service, root_tag):
        """Test creating a new tag."""
        tag = tag_service.create_tag("TestTag", root_tag.id)

        assert tag is not None
        assert tag.name == "TestTag"
        assert tag.parent_id == root_tag.id
        assert not tag.is_special

    def test_create_tag_with_dash_and_underscore(self, tag_service, root_tag):
        """Test creating tag with dashes and underscores."""
        tag = tag_service.create_tag("Test-Tag_123", root_tag.id)

        assert tag is not None
        assert tag.name == "Test-Tag_123"

    def test_create_tag_defaults_to_root(self, tag_service, test_db, root_tag):
        """Test creating tag without parent defaults to Root."""
        tag = tag_service.create_tag("NoParent")

        assert tag is not None
        assert tag.parent_id == root_tag.id

    def test_create_tag_invalid_name_spaces(self, tag_service, root_tag):
        """Test creating tag with spaces fails."""
        tag = tag_service.create_tag("Invalid Name", root_tag.id)
        assert tag is None

    def test_create_tag_invalid_name_special_chars(self, tag_service, root_tag):
        """Test creating tag with special characters fails."""
        tag = tag_service.create_tag("Invalid@Tag!", root_tag.id)
        assert tag is None

    def test_create_tag_cannot_create_root(self, tag_service, root_tag):
        """Test cannot create tag named Root."""
        tag = tag_service.create_tag("Root")
        assert tag is None

    def test_create_tag_cannot_create_uncategorized(self, tag_service, root_tag):
        """Test cannot create tag named Uncategorized."""
        tag = tag_service.create_tag("Uncategorized")
        assert tag is None

    def test_update_tag_name(self, tag_service, sample_tags):
        """Test updating tag name."""
        tag = sample_tags[0]

        updated = tag_service.update_tag(tag.id, name="UpdatedWork")

        assert updated is not None
        assert updated.id == tag.id
        assert updated.name == "UpdatedWork"

    def test_update_tag_parent(self, tag_service, sample_tags):
        """Test updating tag parent."""
        tag = sample_tags[0]
        new_parent = sample_tags[1]

        updated = tag_service.update_tag(tag.id, parent_id=new_parent.id)

        assert updated is not None
        assert updated.parent_id == new_parent.id

    def test_update_tag_not_found(self, tag_service):
        """Test updating non-existent tag returns None."""
        result = tag_service.update_tag(99999, name="NewName")
        assert result is None

    def test_update_special_tag_fails(self, tag_service, root_tag):
        """Test cannot update special tags."""
        result = tag_service.update_tag(root_tag.id, name="NotRoot")
        assert result is None

    def test_update_tag_invalid_name(self, tag_service, sample_tags):
        """Test updating tag with invalid name fails."""
        tag = sample_tags[0]
        result = tag_service.update_tag(tag.id, name="Invalid Name!")
        assert result is None

    def test_delete_tag_success(self, tag_service, test_db, sample_tags):
        """Test deleting a tag."""
        tag = sample_tags[0]

        result = tag_service.delete_tag(tag.id)

        assert result is True

        # Verify deleted
        deleted_tag = test_db.query(Tag).filter(Tag.id == tag.id).first()
        assert deleted_tag is None

    def test_delete_tag_not_found(self, tag_service):
        """Test deleting non-existent tag returns False."""
        result = tag_service.delete_tag(99999)
        assert result is False

    def test_delete_special_tag_fails(self, tag_service, root_tag):
        """Test cannot delete special tags."""
        result = tag_service.delete_tag(root_tag.id)
        assert result is False

    def test_delete_tag_with_children_fails(self, tag_service, test_db, root_tag):
        """Test cannot delete tag with children."""
        parent = Tag(name="Parent", parent_id=root_tag.id)
        test_db.add(parent)
        test_db.commit()
        test_db.refresh(parent)

        child = Tag(name="Child", parent_id=parent.id)
        test_db.add(child)
        test_db.commit()

        result = tag_service.delete_tag(parent.id)
        assert result is False

    def test_delete_tag_with_conversations_fails(self, tag_service, test_db, sample_tags, sample_conversation):
        """Test cannot delete tag assigned to conversations."""
        tag = sample_tags[0]
        sample_conversation.tags = [tag]
        test_db.commit()

        result = tag_service.delete_tag(tag.id)
        assert result is False

    def test_assign_tags_to_conversation_existing_tags(self, tag_service, test_db, sample_conversation, sample_tags):
        """Test assigning existing tags to conversation."""
        tag_names = ["Work", "Personal"]

        result = tag_service.assign_tags_to_conversation(sample_conversation.id, tag_names)

        assert result is not None
        assert len(result) == 2
        result_names = [tag.name for tag in result]
        assert "Work" in result_names
        assert "Personal" in result_names

        # Verify in database
        test_db.refresh(sample_conversation)
        assert len(sample_conversation.tags) == 2

    def test_assign_tags_creates_new_tags(self, tag_service, test_db, sample_conversation, root_tag):
        """Test assigning tags creates them if they don't exist."""
        tag_names = ["NewTag1", "NewTag2"]

        result = tag_service.assign_tags_to_conversation(sample_conversation.id, tag_names)

        assert result is not None
        assert len(result) == 2

        # Verify tags were created
        new_tag1 = test_db.query(Tag).filter(Tag.name == "NewTag1").first()
        new_tag2 = test_db.query(Tag).filter(Tag.name == "NewTag2").first()
        assert new_tag1 is not None
        assert new_tag2 is not None
        assert new_tag1.parent_id == root_tag.id
        assert new_tag2.parent_id == root_tag.id

    def test_assign_tags_removes_uncategorized(self, tag_service, test_db, sample_conversation, sample_tags, uncategorized_tag):
        """Test assigning tags removes Uncategorized."""
        # Conversation starts with Uncategorized
        assert uncategorized_tag in sample_conversation.tags

        result = tag_service.assign_tags_to_conversation(sample_conversation.id, ["Work"])

        assert result is not None
        test_db.refresh(sample_conversation)
        tag_names = [tag.name for tag in sample_conversation.tags]
        assert "Uncategorized" not in tag_names
        assert "Work" in tag_names

    def test_assign_tags_ignores_special_tags(self, tag_service, test_db, sample_conversation, sample_tags):
        """Test assigning special tags ignores them."""
        result = tag_service.assign_tags_to_conversation(
            sample_conversation.id,
            ["Root", "Uncategorized", "Work"]
        )

        assert result is not None
        test_db.refresh(sample_conversation)
        tag_names = [tag.name for tag in sample_conversation.tags]
        assert "Root" not in tag_names
        assert "Uncategorized" not in tag_names
        assert "Work" in tag_names

    def test_assign_empty_tags_adds_uncategorized(self, tag_service, test_db, sample_conversation, uncategorized_tag):
        """Test assigning empty tag list adds Uncategorized."""
        result = tag_service.assign_tags_to_conversation(sample_conversation.id, [])

        assert result is not None
        test_db.refresh(sample_conversation)
        assert len(sample_conversation.tags) == 1
        assert sample_conversation.tags[0].name == "Uncategorized"

    def test_assign_tags_conversation_not_found(self, tag_service):
        """Test assigning tags to non-existent conversation returns None."""
        result = tag_service.assign_tags_to_conversation(99999, ["Work"])
        assert result is None

    def test_remove_tag_from_conversation(self, tag_service, test_db, sample_conversation, sample_tags):
        """Test removing tag from conversation."""
        # Assign multiple tags first
        tag1 = sample_tags[0]
        tag2 = sample_tags[1]
        sample_conversation.tags = [tag1, tag2]
        test_db.commit()

        result = tag_service.remove_tag_from_conversation(sample_conversation.id, tag1.id)

        assert result is not None
        test_db.refresh(sample_conversation)
        assert len(sample_conversation.tags) == 1
        assert sample_conversation.tags[0].id == tag2.id

    def test_remove_last_tag_adds_uncategorized(self, tag_service, test_db, sample_conversation, sample_tags, uncategorized_tag):
        """Test removing last tag adds Uncategorized."""
        # Assign one tag
        tag = sample_tags[0]
        sample_conversation.tags = [tag]
        test_db.commit()

        result = tag_service.remove_tag_from_conversation(sample_conversation.id, tag.id)

        assert result is not None
        test_db.refresh(sample_conversation)
        assert len(sample_conversation.tags) == 1
        assert sample_conversation.tags[0].name == "Uncategorized"

    def test_remove_tag_conversation_not_found(self, tag_service, sample_tags):
        """Test removing tag from non-existent conversation returns None."""
        result = tag_service.remove_tag_from_conversation(99999, sample_tags[0].id)
        assert result is None

    def test_remove_tag_tag_not_found(self, tag_service, sample_conversation):
        """Test removing non-existent tag returns None."""
        result = tag_service.remove_tag_from_conversation(sample_conversation.id, 99999)
        assert result is None

    def test_remove_tag_not_assigned(self, tag_service, test_db, sample_conversation, sample_tags):
        """Test removing tag that's not assigned."""
        # Conversation has only Uncategorized, try to remove Work
        result = tag_service.remove_tag_from_conversation(
            sample_conversation.id,
            sample_tags[0].id
        )

        assert result is not None  # Should succeed but have no effect

    def test_get_conversations_by_tag(self, tag_service, test_db, sample_tags, uncategorized_tag):
        """Test getting conversations by tag."""
        tag = sample_tags[0]

        # Create conversations with this tag
        conv1 = Conversation(title="Conv1", original_filename="1.mp3", file_path="/1.mp3")
        conv2 = Conversation(title="Conv2", original_filename="2.mp3", file_path="/2.mp3")
        conv1.tags = [tag]
        conv2.tags = [tag]
        test_db.add(conv1)
        test_db.add(conv2)
        test_db.commit()

        result = tag_service.get_conversations_by_tag(tag.id)

        assert result is not None
        assert len(result) == 2
        titles = [conv.title for conv in result]
        assert "Conv1" in titles
        assert "Conv2" in titles

    def test_get_conversations_by_tag_not_found(self, tag_service):
        """Test getting conversations by non-existent tag returns None."""
        result = tag_service.get_conversations_by_tag(99999)
        assert result is None

    def test_get_conversations_by_tag_no_conversations(self, tag_service, sample_tags):
        """Test getting conversations by tag with no conversations."""
        tag = sample_tags[0]

        result = tag_service.get_conversations_by_tag(tag.id)

        assert result is not None
        assert len(result) == 0
