from pydantic import BaseModel, Field, model_validator

from backend.app.providers.types import ProviderType


class ModelConfigCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    providerType: ProviderType = ProviderType.OPENAI_COMPATIBLE
    baseUrl: str = Field(min_length=1, max_length=2048)
    apiKey: str | None = Field(default=None, max_length=4096)
    model: str = Field(min_length=1, max_length=240)
    temperature: float = Field(default=0.7, ge=0, le=2)
    isDefault: bool = False

    @model_validator(mode="after")
    def validate_credentials(self) -> "ModelConfigCreate":
        if self.providerType == ProviderType.OPENAI_COMPATIBLE and not (self.apiKey or "").strip():
            raise ValueError("OpenAI-compatible 配置必须填写 API Key")
        return self


class ModelConfigUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    providerType: ProviderType | None = None
    baseUrl: str | None = Field(default=None, min_length=1, max_length=2048)
    apiKey: str | None = Field(default=None, max_length=4096)
    model: str | None = Field(default=None, min_length=1, max_length=240)
    temperature: float | None = Field(default=None, ge=0, le=2)
    isDefault: bool | None = None


class ProviderCapabilitiesRead(BaseModel):
    streaming: bool = False
    structuredOutput: bool = False
    usageReporting: bool = False
    contextWindowTokens: int | None = None
    maxOutputTokens: int | None = None
    source: str = "conservative"


class ModelInfoRead(BaseModel):
    modelId: str
    displayName: str
    ownedBy: str | None = None


class ModelConnectionTestRead(BaseModel):
    success: bool
    testedAt: str
    providerType: str
    model: str
    modelInfo: ModelInfoRead | None = None
    capabilities: ProviderCapabilitiesRead
    errorCode: str | None = None
    message: str
    retryable: bool = False


class ModelConfigRead(BaseModel):
    localId: str
    cloudId: str | None
    userId: str | None
    name: str
    providerType: str
    baseUrl: str
    apiKeyConfigured: bool
    apiKeyMasked: str
    model: str
    temperature: float
    capabilities: ProviderCapabilitiesRead
    lastTestStatus: str
    lastTestedAt: str | None
    lastTestErrorCode: str | None
    isOfficial: bool
    isDefault: bool
    syncStatus: str
    version: int
    createdAt: str
    updatedAt: str
    deletedAt: str | None
