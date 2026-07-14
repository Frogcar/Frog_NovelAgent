from enum import StrEnum

from pydantic import BaseModel, Field


class ConversationCategory(StrEnum):
    BRAINSTORM = "brainstorm"
    CHARACTER = "character"
    WORLDBUILDING = "worldbuilding"
    PLOT = "plot"
    GENERAL = "general"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class MessageStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class GenerationJobStatus(StrEnum):
    QUEUED = "queued"
    PREPARING_CONTEXT = "preparing_context"
    REQUESTING_MODEL = "requesting_model"
    STREAMING = "streaming"
    VALIDATING = "validating"
    SAVING = "saving"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"


class ConversationCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    category: ConversationCategory = ConversationCategory.BRAINSTORM


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: ConversationCategory | None = None


class ConversationRead(BaseModel):
    localId: str
    projectId: str
    stageId: str | None
    category: ConversationCategory
    title: str
    messageCount: int
    lastMessageAt: str | None
    createdAt: str
    updatedAt: str
    deletedAt: str | None


class MessageUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)


class MessageRead(BaseModel):
    localId: str
    projectId: str
    conversationId: str
    role: MessageRole
    content: str
    status: MessageStatus
    generationRunId: str | None
    tokenUsage: dict[str, int] | None
    modelConfigId: str | None
    createdAt: str
    updatedAt: str
    deletedAt: str | None


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)


class GenerationJobRead(BaseModel):
    localId: str
    projectId: str
    conversationId: str | None
    sourceMessageId: str | None
    taskType: str
    status: GenerationJobStatus
    cancelRequested: bool
    latestRunId: str | None
    providerType: str | None
    model: str | None
    inputTokens: int | None
    outputTokens: int | None
    errorCode: str | None
    errorSummary: str | None
    startedAt: str | None
    finishedAt: str | None
    createdAt: str
    updatedAt: str


class CancelJobRead(BaseModel):
    jobId: str
    cancelRequested: bool
