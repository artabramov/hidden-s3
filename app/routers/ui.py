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


@router.get("/favicon.svg", include_in_schema=False)
async def management_ui_favicon():
    return FileResponse(
        UI_DIR / "favicon.svg",
        media_type="image/svg+xml",
    )


@router.get("/script.js", include_in_schema=False)
async def management_ui_script():
    return FileResponse(
        UI_DIR / "script.js",
        media_type="text/javascript",
    )
