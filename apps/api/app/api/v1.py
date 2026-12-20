from fastapi import APIRouter

router = APIRouter(prefix="/api/v1")


@router.get("/")
async def v1_root() -> dict:
    return {"status": "ok", "version": "v1"}
