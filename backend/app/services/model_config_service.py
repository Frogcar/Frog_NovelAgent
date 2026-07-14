import json

from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.providers import ProviderConfig, ProviderError, ProviderErrorCode, ProviderType, create_provider
from backend.app.providers.types import ModelCapabilities
from backend.app.repositories.model_config_repository import ModelConfigRepository
from backend.app.schemas.model_config import (
    ModelConfigCreate,
    ModelConfigRead,
    ModelConfigUpdate,
    ModelConnectionTestRead,
    ModelInfoRead,
    ProviderCapabilitiesRead,
)
from backend.app.security.secrets import SecretStore, get_secret_store, model_config_secret_ref
from backend.app.services.common import mask_secret, new_local_id, utc_now


def list_model_configs(secret_store: SecretStore | None = None) -> list[ModelConfigRead]:
    store = secret_store or get_secret_store()
    with get_connection() as connection:
        rows = ModelConfigRepository(connection).list_active()
    return [_model_config_from_row(row, store) for row in rows]


def get_model_config(local_id: str, secret_store: SecretStore | None = None) -> ModelConfigRead:
    store = secret_store or get_secret_store()
    return _model_config_from_row(_get_model_config_row(local_id), store)


def create_model_config(payload: ModelConfigCreate, secret_store: SecretStore | None = None) -> ModelConfigRead:
    store = secret_store or get_secret_store()
    now = utc_now()
    local_id = new_local_id()
    api_key = (payload.apiKey or "").strip()
    secret_ref = model_config_secret_ref(local_id) if api_key else None
    if secret_ref:
        _store_and_verify_secret(store, secret_ref, api_key)

    try:
        with get_connection() as connection:
            repository = ModelConfigRepository(connection)
            if payload.isDefault:
                repository.clear_default()
            repository.insert(
                (
                    local_id,
                    payload.name.strip(),
                    payload.providerType.value,
                    payload.baseUrl.strip(),
                    secret_ref,
                    payload.model.strip(),
                    payload.temperature,
                    int(payload.isDefault),
                    now,
                    now,
                )
            )
    except Exception:
        if secret_ref:
            store.delete(secret_ref)
        raise
    return get_model_config(local_id, store)


def update_model_config(
    local_id: str,
    payload: ModelConfigUpdate,
    secret_store: SecretStore | None = None,
) -> ModelConfigRead:
    store = secret_store or get_secret_store()
    existing = _get_model_config_row(local_id)
    data = payload.model_dump(exclude_unset=True)
    if not data:
        return _model_config_from_row(existing, store)

    raw_secret = data.pop("apiKey", None)
    new_secret = raw_secret.strip() if isinstance(raw_secret, str) else None
    secret_ref = str(existing.get("secretRef") or model_config_secret_ref(local_id))
    old_secret = store.get(secret_ref)
    if new_secret:
        _store_and_verify_secret(store, secret_ref, new_secret)
        data["secretRef"] = secret_ref

    connection_fields = {"providerType", "baseUrl", "model"}
    if new_secret or connection_fields.intersection(data):
        data.update(
            {
                "lastTestStatus": "untested",
                "lastTestedAt": None,
                "lastTestErrorCode": None,
                "capabilities": "{}",
            }
        )

    for field in ("name", "baseUrl", "model"):
        if isinstance(data.get(field), str):
            data[field] = str(data[field]).strip()
    if isinstance(data.get("providerType"), ProviderType):
        data["providerType"] = data["providerType"].value
    if "isDefault" in data:
        data["isDefault"] = int(bool(data["isDefault"]))

    try:
        with get_connection() as connection:
            repository = ModelConfigRepository(connection)
            if data.get("isDefault") == 1:
                repository.clear_default()
            repository.update(local_id, data, utc_now())
    except Exception:
        if new_secret:
            if old_secret is None:
                store.delete(secret_ref)
            else:
                store.set(secret_ref, old_secret)
        raise
    return get_model_config(local_id, store)


async def test_model_config(
    local_id: str,
    secret_store: SecretStore | None = None,
) -> ModelConnectionTestRead:
    store = secret_store or get_secret_store()
    row = _get_model_config_row(local_id)
    provider_type = str(row.get("providerType") or "custom")
    secret_ref = str(row.get("secretRef") or "")
    provider_config = ProviderConfig(
        provider_type=provider_type,
        base_url=str(row.get("baseUrl") or ""),
        api_key=store.get(secret_ref) or "" if secret_ref else "",
        model=str(row.get("model") or ""),
    )
    tested_at = utc_now()
    provider = None
    try:
        provider = create_provider(provider_config)
        outcome = await provider.test_connection()
    except ProviderError as error:
        capabilities = provider.capabilities if provider else ModelCapabilities(False, False, False)
        _record_connection_test(row, tested_at, capabilities, error.code.value)
        return ModelConnectionTestRead(
            success=False,
            testedAt=tested_at,
            providerType=provider_type,
            model=str(row.get("model") or ""),
            capabilities=_capabilities_read(capabilities),
            errorCode=error.code.value,
            message=error.message,
            retryable=error.retryable,
        )
    except Exception:
        capabilities = provider.capabilities if provider else ModelCapabilities(False, False, False)
        code = ProviderErrorCode.UNKNOWN_PROVIDER_ERROR
        _record_connection_test(row, tested_at, capabilities, code.value)
        return ModelConnectionTestRead(
            success=False,
            testedAt=tested_at,
            providerType=provider_type,
            model=str(row.get("model") or ""),
            capabilities=_capabilities_read(capabilities),
            errorCode=code.value,
            message="模型连接测试出现未知错误，请检查配置后重试。",
        )

    _record_connection_test(row, tested_at, outcome.capabilities, None)
    return ModelConnectionTestRead(
        success=True,
        testedAt=tested_at,
        providerType=provider_type,
        model=str(row.get("model") or ""),
        modelInfo=ModelInfoRead(
            modelId=outcome.model_info.model_id,
            displayName=outcome.model_info.display_name,
            ownedBy=outcome.model_info.owned_by,
        ),
        capabilities=_capabilities_read(outcome.capabilities),
        message="连接成功，模型可以使用。",
    )


def archive_model_config(local_id: str) -> None:
    _get_model_config_row(local_id)
    with get_connection() as connection:
        ModelConfigRepository(connection).archive(local_id, utc_now())


def _record_connection_test(
    row: dict[str, object],
    tested_at: str,
    capabilities: ModelCapabilities,
    error_code: str | None,
) -> None:
    with get_connection() as connection:
        ModelConfigRepository(connection).record_connection_test(
            str(row["localId"]),
            status="failed" if error_code else "success",
            tested_at=tested_at,
            error_code=error_code,
            capabilities=json.dumps(capabilities.to_dict(), ensure_ascii=False),
        )


def _get_model_config_row(local_id: str) -> dict[str, object]:
    with get_connection() as connection:
        row = ModelConfigRepository(connection).get_active(local_id)
    if row is None:
        raise HTTPException(status_code=404, detail="模型配置不存在或已删除")
    return row


def _model_config_from_row(row: dict[str, object], store: SecretStore) -> ModelConfigRead:
    secret_ref = str(row.get("secretRef") or "")
    secret = store.get(secret_ref) or "" if secret_ref else ""
    return ModelConfigRead(
        **{
            **row,
            "apiKeyConfigured": bool(secret),
            "apiKeyMasked": mask_secret(secret),
            "capabilities": _capabilities_from_json(row.get("capabilities")),
            "isOfficial": bool(row.get("isOfficial")),
            "isDefault": bool(row.get("isDefault")),
        }
    )


def _capabilities_from_json(value: object) -> ProviderCapabilitiesRead:
    try:
        data = json.loads(str(value or "{}"))
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    return ProviderCapabilitiesRead(
        streaming=bool(data.get("streaming")),
        structuredOutput=bool(data.get("structured_output")),
        usageReporting=bool(data.get("usage_reporting")),
        contextWindowTokens=_optional_int(data.get("context_window_tokens")),
        maxOutputTokens=_optional_int(data.get("max_output_tokens")),
        source=str(data.get("source") or "conservative"),
    )


def _capabilities_read(value: ModelCapabilities) -> ProviderCapabilitiesRead:
    return ProviderCapabilitiesRead(
        streaming=value.streaming,
        structuredOutput=value.structured_output,
        usageReporting=value.usage_reporting,
        contextWindowTokens=value.context_window_tokens,
        maxOutputTokens=value.max_output_tokens,
        source=value.source,
    )


def _optional_int(value: object) -> int | None:
    return value if isinstance(value, int) else None


def _store_and_verify_secret(store: SecretStore, reference: str, value: str) -> None:
    store.set(reference, value)
    if store.get(reference) != value:
        raise RuntimeError("系统凭据写入验证失败")
