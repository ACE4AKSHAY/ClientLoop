from fastapi import APIRouter

from app.api.v1.endpoints import intake

router = APIRouter()
router.include_router(intake.router)
