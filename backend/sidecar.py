import ctypes
import os
import threading
import time

import uvicorn

from backend.app.core.config import get_settings
from backend.app.core.runtime import set_shutdown_callback
from backend.app.main import app


def main() -> None:
    settings = get_settings()
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host=settings.host,
            port=settings.port,
            log_level="info",
            access_log=False,
        )
    )
    set_shutdown_callback(lambda: setattr(server, "should_exit", True))
    _start_parent_watchdog(server)
    server.run()


def _start_parent_watchdog(server: uvicorn.Server) -> None:
    raw_parent_pid = os.getenv("NOVEL_AGENT_PARENT_PID", "")
    try:
        parent_pid = int(raw_parent_pid)
    except ValueError:
        return
    if parent_pid <= 0:
        return

    def watch() -> None:
        while not server.should_exit:
            if not _is_process_alive(parent_pid):
                server.should_exit = True
                return
            time.sleep(0.5)

    threading.Thread(target=watch, name="desktop-parent-watchdog", daemon=True).start()


def _is_process_alive(process_id: int) -> bool:
    if process_id <= 0:
        return False
    if os.name != "nt":
        try:
            os.kill(process_id, 0)
        except OSError:
            return False
        return True

    process_query_limited_information = 0x1000
    still_active = 259
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(process_query_limited_information, False, process_id)
    if not handle:
        return False
    try:
        exit_code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
            return False
        return exit_code.value == still_active
    finally:
        kernel32.CloseHandle(handle)


if __name__ == "__main__":
    main()
