import tempfile
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from rag.auth import get_current_user
from rag.models import IngestResponse
from rag.pipeline import SUPPORTED_EXTENSIONS, run_ingestion

router = APIRouter(tags=["ingest"])


@router.post("/ingest", response_model=IngestResponse)
def ingest_single(
    file: UploadFile = File(...),
    vertical: str | None = Form(None),
    current_user: str = Depends(get_current_user),
):
    suffix = Path(file.filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(400, f"Unsupported file type: {suffix}")

    with tempfile.TemporaryDirectory() as tmpdir:
        dest = Path(tmpdir) / file.filename
        dest.write_bytes(file.file.read())
        result = run_ingestion(Path(tmpdir), vertical=vertical)

    warning = None
    if result.chunks_created == 0:
        warning = "No text could be extracted from this file. The file may be image-based or corrupted."

    return IngestResponse(
        filename=file.filename,
        chunks_created=result.chunks_created,
        elapsed_seconds=result.elapsed_seconds,
        warning=warning,
    )


@router.post("/ingest/bulk", response_model=list[IngestResponse])
def ingest_bulk(
    file: UploadFile = File(...),
    vertical: str | None = Form(None),
    current_user: str = Depends(get_current_user),
):
    if not file.filename.endswith(".zip"):
        raise HTTPException(400, "Expected a .zip file")

    with tempfile.TemporaryDirectory() as tmpdir:
        zip_path = Path(tmpdir) / file.filename
        zip_path.write_bytes(file.file.read())
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(tmpdir)
        zip_path.unlink()
        result = run_ingestion(Path(tmpdir), vertical=vertical)

    return [
        IngestResponse(
            filename=file.filename,
            chunks_created=result.chunks_created,
            elapsed_seconds=result.elapsed_seconds,
        )
    ]
