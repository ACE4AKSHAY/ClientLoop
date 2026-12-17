from fastapi import APIRouter

from app.api.v1.endpoints import github, intake, memory, outcomes, runs, settings
from app.security.auth import work_scope

router = APIRouter()
router.include_router(intake.router)
router.include_router(memory.router)
router.include_router(runs.router)
router.include_router(github.router)
router.include_router(outcomes.router)
router.include_router(settings.router)


@router.get("/workspace")
def workspace_data(state=work_scope):
    """Load the shared lists with one identity check and one scoped connection."""
    db, actor = state
    return {
        "me": actor,
        "settings": settings.settings(state),
        "clients": intake.clients(state),
        "projects": intake.projects(state),
        "developers": intake.developers(state),
        "feedback": intake.feedback(state),
        "tickets": github.ticket_summaries(db),
        "promises": outcomes.promises(state),
        "agent-runs": runs.runs(state),
    }
