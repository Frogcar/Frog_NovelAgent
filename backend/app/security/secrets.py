from functools import lru_cache
from typing import Protocol

import keyring

KEYRING_SERVICE = "novel-agent"


class SecretStore(Protocol):
    def get(self, reference: str) -> str | None: ...

    def set(self, reference: str, value: str) -> None: ...

    def delete(self, reference: str) -> None: ...


class KeyringSecretStore:
    def get(self, reference: str) -> str | None:
        return keyring.get_password(KEYRING_SERVICE, reference)

    def set(self, reference: str, value: str) -> None:
        keyring.set_password(KEYRING_SERVICE, reference, value)

    def delete(self, reference: str) -> None:
        try:
            keyring.delete_password(KEYRING_SERVICE, reference)
        except keyring.errors.PasswordDeleteError:
            return


class InMemorySecretStore:
    def __init__(self, fail_on_set: bool = False) -> None:
        self.values: dict[str, str] = {}
        self.fail_on_set = fail_on_set

    def get(self, reference: str) -> str | None:
        return self.values.get(reference)

    def set(self, reference: str, value: str) -> None:
        if self.fail_on_set:
            raise RuntimeError("Simulated secret store failure")
        self.values[reference] = value

    def delete(self, reference: str) -> None:
        self.values.pop(reference, None)


def model_config_secret_ref(local_id: str) -> str:
    return f"model-config:{local_id}"


@lru_cache
def get_secret_store() -> SecretStore:
    return KeyringSecretStore()
