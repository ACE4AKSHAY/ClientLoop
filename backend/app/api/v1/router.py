from fastapi import APIRouter

from app.api.v1.endpoints import github, intake, memory, runs

router = APIRouter()
router.include_router(intake.router)
router.include_router(memory.router)
router.include_router(runs.router)
router.include_router(github.router)
