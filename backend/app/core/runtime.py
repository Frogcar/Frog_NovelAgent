from collections.abc import Callable

_shutdown_callback: Callable[[], None] | None = None


def set_shutdown_callback(callback: Callable[[], None] | None) -> None:
    global _shutdown_callback
    _shutdown_callback = callback


def request_shutdown() -> None:
    if _shutdown_callback is None:
        raise RuntimeError("Sidecar shutdown callback is not configured")
    _shutdown_callback()
