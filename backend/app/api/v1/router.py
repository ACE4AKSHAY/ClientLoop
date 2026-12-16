from fastapi import APIRouter

from app.api.v1.endpoints import intake, memory

router = APIRouter()
router.include_router(intake.router)
router.include_router(memory.router)
