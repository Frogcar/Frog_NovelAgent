from backend.app.schemas.conversation import GenerationJobStatus

ALLOWED_TRANSITIONS = {
    GenerationJobStatus.QUEUED: {GenerationJobStatus.PREPARING_CONTEXT},
    GenerationJobStatus.PREPARING_CONTEXT: {GenerationJobStatus.REQUESTING_MODEL},
    GenerationJobStatus.REQUESTING_MODEL: {GenerationJobStatus.STREAMING},
    GenerationJobStatus.STREAMING: {GenerationJobStatus.VALIDATING},
    GenerationJobStatus.VALIDATING: {GenerationJobStatus.SAVING},
    GenerationJobStatus.SAVING: {GenerationJobStatus.COMPLETED},
}

TERMINAL_STATUSES = {
    GenerationJobStatus.COMPLETED,
    GenerationJobStatus.FAILED,
    GenerationJobStatus.CANCELLED,
    GenerationJobStatus.INTERRUPTED,
}


def validate_transition(current: GenerationJobStatus, target: GenerationJobStatus) -> None:
    if target in {GenerationJobStatus.FAILED, GenerationJobStatus.CANCELLED, GenerationJobStatus.INTERRUPTED}:
        if current not in TERMINAL_STATUSES:
            return
    if target not in ALLOWED_TRANSITIONS.get(current, set()):
        raise ValueError(f"Invalid generation job transition: {current.value} -> {target.value}")
