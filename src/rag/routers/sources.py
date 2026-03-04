from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from rag.auth import get_current_user
from rag.models import SourceListItem

router = APIRouter(tags=["sources"])


@router.get("/sources", response_model=list[SourceListItem])
def list_sources(
    vertical: str | None = Query(None),
    current_user: str = Depends(get_current_user),
):
    from rag.server import retriever

    sources = retriever.vectorstore.list_sources(vertical=vertical)
    return [SourceListItem(**s) for s in sources]


@router.delete("/sources/{source_path:path}", status_code=204)
def delete_source(
    source_path: str,
    current_user: str = Depends(get_current_user),
):
    from rag.server import retriever

    retriever.vectorstore.delete_by_source(source_path)
    return Response(status_code=204)
