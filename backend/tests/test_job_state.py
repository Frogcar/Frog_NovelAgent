import unittest

from backend.app.schemas.conversation import GenerationJobStatus
from backend.app.workflows.job_state import validate_transition


class GenerationJobStateTests(unittest.TestCase):
    def test_allows_defined_path_and_terminal_failures(self) -> None:
        path = (
            GenerationJobStatus.QUEUED,
            GenerationJobStatus.PREPARING_CONTEXT,
            GenerationJobStatus.REQUESTING_MODEL,
            GenerationJobStatus.STREAMING,
            GenerationJobStatus.VALIDATING,
            GenerationJobStatus.SAVING,
            GenerationJobStatus.COMPLETED,
        )
        for current, target in zip(path[:-1], path[1:], strict=True):
            validate_transition(current, target)
        validate_transition(GenerationJobStatus.STREAMING, GenerationJobStatus.FAILED)
        validate_transition(GenerationJobStatus.REQUESTING_MODEL, GenerationJobStatus.CANCELLED)

    def test_rejects_skipped_or_terminal_transitions(self) -> None:
        with self.assertRaises(ValueError):
            validate_transition(GenerationJobStatus.QUEUED, GenerationJobStatus.STREAMING)
        with self.assertRaises(ValueError):
            validate_transition(GenerationJobStatus.COMPLETED, GenerationJobStatus.FAILED)


if __name__ == "__main__":
    unittest.main()
