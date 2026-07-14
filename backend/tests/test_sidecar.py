import os
import unittest

from backend.sidecar import _is_process_alive


class SidecarLifecycleTests(unittest.TestCase):
    def test_parent_liveness_check_accepts_current_process(self) -> None:
        self.assertTrue(_is_process_alive(os.getpid()))

    def test_parent_liveness_check_rejects_invalid_pid(self) -> None:
        self.assertFalse(_is_process_alive(0))
