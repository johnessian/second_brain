"""
Integration tests for tag hierarchy operations.

Tests complex tag scenarios involving:
- Hierarchical tag structures
- Tag-conversation assignments
- Tag reorganization
- Tag constraints and safety
"""
import pytest

from backend.services.conversation_service import ConversationService
from backend.services.tag_service import TagService
from backend.models import Conversation, Tag


class TestTagHierarchyWorkflows:
    """Test tag hierarchy creation and management."""

    @pytest.fixture
    def services(self, test_db):
        """Create required services."""
        return {
            'conversation': ConversationService(test_db),
            'tag': TagService(test_db)
        }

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

    def test_create_multi_level_hierarchy(
        self,
        services,
        test_db,
        root_tag
    ):
        """Test creating a multi-level tag hierarchy."""
        # Level 1: Top categories
        work = services['tag'].create_tag("Work", root_tag.id)
        personal = services['tag'].create_tag("Personal", root_tag.id)
        assert work is not None
        assert personal is not None

        # Level 2: Work subcategories
        meetings = services['tag'].create_tag("Meetings", work.id)
        projects = services['tag'].create_tag("Projects", work.id)
        assert meetings is not None
        assert projects is not None
        assert meetings.parent_id == work.id
        assert projects.parent_id == work.id

        # Level 3: Project subcategories
        project_a = services['tag'].create_tag("ProjectA", projects.id)
        project_b = services['tag'].create_tag("ProjectB", projects.id)
        assert project_a is not None
        assert project_b is not None
        assert project_a.parent_id == projects.id

        # Verify hierarchy structure
        test_db.refresh(work)
        assert len(work.children) == 2  # Meetings, Projects

        test_db.refresh(projects)
        assert len(projects.children) == 2  # ProjectA, ProjectB

    def test_move_tag_in_hierarchy(
        self,
        services,
        test_db,
        root_tag
    ):
        """Test moving a tag to a different parent."""
        # Create initial structure
        work = services['tag'].create_tag("Work", root_tag.id)
        personal = services['tag'].create_tag("Personal", root_tag.id)
        meetings = services['tag'].create_tag("Meetings", work.id)

        # Verify initial state
        assert meetings.parent_id == work.id

        # Move Meetings from Work to Personal
        updated = services['tag'].update_tag(meetings.id, parent_id=personal.id)
        assert updated is not None
        assert updated.parent_id == personal.id

        # Verify in database
        test_db.refresh(work)
        test_db.refresh(personal)
        assert meetings not in work.children
        assert updated in personal.children

    def test_rename_tag_in_hierarchy(
        self,
        services,
        test_db,
        root_tag
    ):
        """Test renaming tags while maintaining hierarchy."""
        # Create structure
        work = services['tag'].create_tag("Work", root_tag.id)
        meetings = services['tag'].create_tag("Meetings", work.id)

        # Rename meetings
        updated = services['tag'].update_tag(meetings.id, name="Team-Meetings")
        assert updated is not None
        assert updated.name == "Team-Meetings"
        assert updated.parent_id == work.id  # Parent unchanged


class TestTagConversationAssignments:
    """Test tag-conversation assignment workflows."""

    @pytest.fixture
    def services(self, test_db):
        """Create required services."""
        return {
            'conversation': ConversationService(test_db),
            'tag': TagService(test_db)
        }

    @pytest.fixture
    def root_and_uncategorized(self, test_db):
        """Create Root and Uncategorized tags."""
        root = Tag(name="Root", parent_id=None, is_special=True)
        test_db.add(root)
        test_db.commit()
        test_db.refresh(root)

        uncategorized = Tag(name="Uncategorized", parent_id=root.id, is_special=True)
        test_db.add(uncategorized)
        test_db.commit()
        test_db.refresh(uncategorized)

        return root, uncategorized

    @pytest.fixture
    def tag_hierarchy(self, services, test_db, root_and_uncategorized):
        """Create a complete tag hierarchy."""
        root, uncategorized = root_and_uncategorized

        work = services['tag'].create_tag("Work", root.id)
        personal = services['tag'].create_tag("Personal", root.id)
        meetings = services['tag'].create_tag("Meetings", work.id)
        projects = services['tag'].create_tag("Projects", work.id)

        return {
            'root': root,
            'uncategorized': uncategorized,
            'work': work,
            'personal': personal,
            'meetings': meetings,
            'projects': projects
        }

    def test_assign_tags_from_different_hierarchy_levels(
        self,
        services,
        test_db,
        tag_hierarchy
    ):
        """Test assigning tags from different levels of hierarchy to conversation."""
        # Create conversation
        conversation = services['conversation'].create_conversation(
            title="Project Meeting",
            original_filename="meeting.mp3",
            file_path="/test.mp3"
        )

        # Assign tags from different levels: Work (L1), Meetings (L2), Projects (L2)
        assigned = services['tag'].assign_tags_to_conversation(
            conversation.id,
            ["Work", "Meetings", "Projects"]
        )

        assert assigned is not None
        assert len(assigned) == 3
        tag_names = {tag.name for tag in assigned}
        assert "Work" in tag_names
        assert "Meetings" in tag_names
        assert "Projects" in tag_names

    def test_reassign_tags_workflow(
        self,
        services,
        test_db,
        tag_hierarchy
    ):
        """Test reassigning tags to a conversation over time."""
        # Create conversation
        conversation = services['conversation'].create_conversation(
            title="Evolving Project",
            original_filename="project.mp3",
            file_path="/test.mp3"
        )

        # Initial assignment: Personal
        services['tag'].assign_tags_to_conversation(
            conversation.id,
            ["Personal"]
        )
        test_db.refresh(conversation)
        assert len(conversation.tags) == 1
        assert conversation.tags[0].name == "Personal"

        # Reassign to Work + Meetings (project became work-related)
        services['tag'].assign_tags_to_conversation(
            conversation.id,
            ["Work", "Meetings"]
        )
        test_db.refresh(conversation)
        assert len(conversation.tags) == 2
        tag_names = {tag.name for tag in conversation.tags}
        assert "Work" in tag_names
        assert "Meetings" in tag_names
        assert "Personal" not in tag_names  # Replaced

    def test_filter_conversations_by_hierarchical_tags(
        self,
        services,
        test_db,
        tag_hierarchy
    ):
        """Test finding conversations by tags at different hierarchy levels."""
        # Create conversations with different tag combinations
        conv1 = services['conversation'].create_conversation(
            "Team Meeting", "m1.mp3", "/m1.mp3"
        )
        services['tag'].assign_tags_to_conversation(conv1.id, ["Work", "Meetings"])

        conv2 = services['conversation'].create_conversation(
            "Project Planning", "m2.mp3", "/m2.mp3"
        )
        services['tag'].assign_tags_to_conversation(conv2.id, ["Work", "Projects"])

        conv3 = services['conversation'].create_conversation(
            "Personal Note", "m3.mp3", "/m3.mp3"
        )
        services['tag'].assign_tags_to_conversation(conv3.id, ["Personal"])

        # Find all conversations tagged with "Work"
        work_convs = services['tag'].get_conversations_by_tag(tag_hierarchy['work'].id)
        assert len(work_convs) == 2
        work_titles = {c.title for c in work_convs}
        assert "Team Meeting" in work_titles
        assert "Project Planning" in work_titles

        # Find all conversations tagged with "Meetings"
        meeting_convs = services['tag'].get_conversations_by_tag(tag_hierarchy['meetings'].id)
        assert len(meeting_convs) == 1
        assert meeting_convs[0].title == "Team Meeting"

        # Find all conversations tagged with "Personal"
        personal_convs = services['tag'].get_conversations_by_tag(tag_hierarchy['personal'].id)
        assert len(personal_convs) == 1
        assert personal_convs[0].title == "Personal Note"


class TestTagConstraintsAndSafety:
    """Test tag constraint enforcement and safety checks."""

    @pytest.fixture
    def services(self, test_db):
        """Create required services."""
        return {
            'conversation': ConversationService(test_db),
            'tag': TagService(test_db)
        }

    @pytest.fixture
    def root_and_uncategorized(self, test_db):
        """Create Root and Uncategorized tags."""
        root = Tag(name="Root", parent_id=None, is_special=True)
        test_db.add(root)
        test_db.commit()
        test_db.refresh(root)

        uncategorized = Tag(name="Uncategorized", parent_id=root.id, is_special=True)
        test_db.add(uncategorized)
        test_db.commit()
        test_db.refresh(uncategorized)

        return root, uncategorized

    def test_cannot_delete_tag_with_children(
        self,
        services,
        test_db,
        root_and_uncategorized
    ):
        """Test that tags with children cannot be deleted."""
        root, _ = root_and_uncategorized

        # Create parent and child tags
        parent = services['tag'].create_tag("Parent", root.id)
        child = services['tag'].create_tag("Child", parent.id)

        # Try to delete parent (should fail)
        deleted = services['tag'].delete_tag(parent.id)
        assert deleted is False

        # Verify parent still exists
        parent_check = services['tag'].get_by_id(parent.id)
        assert parent_check is not None

    def test_cannot_delete_tag_assigned_to_conversations(
        self,
        services,
        test_db,
        root_and_uncategorized
    ):
        """Test that tags assigned to conversations cannot be deleted."""
        root, _ = root_and_uncategorized

        # Create tag and conversation
        work = services['tag'].create_tag("Work", root.id)
        conversation = services['conversation'].create_conversation(
            "Test", "test.mp3", "/test.mp3"
        )
        services['tag'].assign_tags_to_conversation(conversation.id, ["Work"])

        # Try to delete tag (should fail)
        deleted = services['tag'].delete_tag(work.id)
        assert deleted is False

        # Verify tag still exists
        work_check = services['tag'].get_by_id(work.id)
        assert work_check is not None

    def test_minimum_one_tag_enforcement(
        self,
        services,
        test_db,
        root_and_uncategorized
    ):
        """Test that conversations always have at least one tag."""
        root, uncategorized = root_and_uncategorized

        # Create conversation and assign a tag
        conversation = services['conversation'].create_conversation(
            "Test", "test.mp3", "/test.mp3"
        )
        work = services['tag'].create_tag("Work", root.id)
        services['tag'].assign_tags_to_conversation(conversation.id, ["Work"])

        test_db.refresh(conversation)
        assert len(conversation.tags) == 1
        assert conversation.tags[0].name == "Work"

        # Remove the tag
        services['tag'].remove_tag_from_conversation(conversation.id, work.id)

        # Verify Uncategorized was automatically added
        test_db.refresh(conversation)
        assert len(conversation.tags) == 1
        assert conversation.tags[0].name == "Uncategorized"

    def test_delete_tag_after_removing_children_and_conversations(
        self,
        services,
        test_db,
        root_and_uncategorized
    ):
        """Test successful tag deletion after removing constraints."""
        root, _ = root_and_uncategorized

        # Create parent without child for simpler test
        parent = services['tag'].create_tag("Parent", root.id)

        # Create conversation with parent tag
        conversation = services['conversation'].create_conversation(
            "Test", "test.mp3", "/test.mp3"
        )
        services['tag'].assign_tags_to_conversation(conversation.id, ["Parent"])

        # Cannot delete parent (has conversations)
        assert services['tag'].delete_tag(parent.id) is False

        # Remove conversation assignment
        services['tag'].remove_tag_from_conversation(conversation.id, parent.id)

        # Now can delete parent (no children, no conversations)
        assert services['tag'].delete_tag(parent.id) is True

        # Verify parent deleted
        parent_check = services['tag'].get_by_id(parent.id)
        assert parent_check is None


class TestComplexTagScenarios:
    """Test complex real-world tag scenarios."""

    @pytest.fixture
    def services(self, test_db):
        """Create required services."""
        return {
            'conversation': ConversationService(test_db),
            'tag': TagService(test_db)
        }

    @pytest.fixture
    def complete_setup(self, services, test_db):
        """Create complete tag hierarchy and conversations."""
        # Create Root and Uncategorized
        root = Tag(name="Root", parent_id=None, is_special=True)
        test_db.add(root)
        test_db.commit()
        test_db.refresh(root)

        uncategorized = Tag(name="Uncategorized", parent_id=root.id, is_special=True)
        test_db.add(uncategorized)
        test_db.commit()
        test_db.refresh(uncategorized)

        # Create hierarchy
        work = services['tag'].create_tag("Work", root.id)
        meetings = services['tag'].create_tag("Meetings", work.id)
        projects = services['tag'].create_tag("Projects", work.id)
        client_a = services['tag'].create_tag("ClientA", projects.id)
        client_b = services['tag'].create_tag("ClientB", projects.id)

        # Create conversations
        conv1 = services['conversation'].create_conversation("Meeting 1", "m1.mp3", "/m1.mp3")
        conv2 = services['conversation'].create_conversation("Meeting 2", "m2.mp3", "/m2.mp3")
        conv3 = services['conversation'].create_conversation("Project A", "p1.mp3", "/p1.mp3")
        conv4 = services['conversation'].create_conversation("Project B", "p2.mp3", "/p2.mp3")

        return {
            'root': root,
            'uncategorized': uncategorized,
            'tags': {
                'work': work,
                'meetings': meetings,
                'projects': projects,
                'client_a': client_a,
                'client_b': client_b
            },
            'conversations': [conv1, conv2, conv3, conv4]
        }

    def test_reorganize_project_structure(
        self,
        services,
        test_db,
        complete_setup
    ):
        """Test reorganizing conversations when project structure changes."""
        setup = complete_setup
        conv1, conv2, conv3, conv4 = setup['conversations']
        client_a = setup['tags']['client_a']
        client_b = setup['tags']['client_b']
        meetings = setup['tags']['meetings']

        # Initial assignment: meetings
        services['tag'].assign_tags_to_conversation(conv1.id, ["Meetings"])
        services['tag'].assign_tags_to_conversation(conv2.id, ["Meetings"])

        # Later realize these were project-specific meetings
        services['tag'].assign_tags_to_conversation(conv1.id, ["Meetings", "ClientA"])
        services['tag'].assign_tags_to_conversation(conv2.id, ["Meetings", "ClientB"])

        # Assign projects
        services['tag'].assign_tags_to_conversation(conv3.id, ["ClientA", "Projects"])
        services['tag'].assign_tags_to_conversation(conv4.id, ["ClientB", "Projects"])

        # Verify assignments
        client_a_convs = services['tag'].get_conversations_by_tag(client_a.id)
        assert len(client_a_convs) == 2  # conv1, conv3

        client_b_convs = services['tag'].get_conversations_by_tag(client_b.id)
        assert len(client_b_convs) == 2  # conv2, conv4

        meeting_convs = services['tag'].get_conversations_by_tag(meetings.id)
        assert len(meeting_convs) == 2  # conv1, conv2
