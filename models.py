from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum

class ActionType(str, Enum):
    READ = "read"                # Open an email to get full_content
    CLASSIFY = "classify"        # Tag as urgent/spam/normal
    DRAFT_REPLY = "draft_reply"  # Write a draft
    FORWARD = "forward"          # Forward to an address
    ARCHIVE = "archive"          # Remove from inbox
    NOOP = "noop"                # Explicitly do nothing / end turn

class Action(BaseModel):
    """The action the agent wants to perform on the environment."""
    type: ActionType
    email_id: Optional[str] = Field(None, description="The ID of the email to act upon.")
    text: Optional[str] = Field(None, description="Use for category label, reply draft, or forward address.")

class Category(str, Enum):
    URGENT = "urgent"
    SPAM = "spam"
    NORMAL = "normal"

class EmailPreview(BaseModel):
    """What the agent sees in the 'inbox list' view."""
    id: str
    sender: str
    subject: str
    preview: str  # First 100 chars
    thread_id: Optional[str] = None
    labels: List[str] = []
    is_read: bool = False

class Observation(BaseModel):
    """The current state of the agent's email client."""
    inbox_previews: List[EmailPreview]
    selected_email: Optional[EmailPreview] = None
    full_content: Optional[str] = None
    drafts: Dict[str, str] = Field(default_factory=dict)
    task_id: str
    stats: Dict[str, int] = Field(default_factory=lambda: {"processed": 0, "errors": 0, "archived": 0})
    feedback: Optional[str] = Field(None, description="Environment feedback from the last action (e.g., 'Draft saved').")

class Reward(BaseModel):
    """The reward signal sent back to the agent after an action."""
    score: float
    is_done: bool
    info: str
