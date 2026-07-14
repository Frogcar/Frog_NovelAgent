from pydantic import BaseModel, Field


class SkillImportRequest(BaseModel):
    fileName: str = Field(min_length=1, max_length=240)
    content: str = Field(min_length=1, max_length=65_536)
    category: str = Field(default="写作风格", max_length=80)
    description: str = Field(default="", max_length=500)


class SkillUpdateRequest(BaseModel):
    enabled: bool | None = None
    category: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=500)


class SkillRead(BaseModel):
    localId: str
    name: str
    category: str
    description: str
    content: str
    enabled: bool
    fileName: str
    contentHash: str
    sizeBytes: int
    estimatedTokens: int
    sourceType: str
    securityWarnings: list[str]
    importedAt: str | None
    createdAt: str
    updatedAt: str


class SkillUsageRead(BaseModel):
    localId: str
    name: str
    category: str
    contentHash: str
    estimatedTokens: int


class ProjectSkillSelection(BaseModel):
    skillIds: list[str] = Field(default_factory=list, max_length=5)
