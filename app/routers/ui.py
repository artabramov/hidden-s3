from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter()

UI_DIR = Path(__file__).resolve().parents[1] / "ui"


@router.get("/", include_in_schema=False)
async def management_ui():
    return FileResponse(
        UI_DIR / "index.html",
        media_type="text/html",
    )
