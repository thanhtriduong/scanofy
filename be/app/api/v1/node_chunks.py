from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.documents import get_document_preview
from app.db.session import get_db
from app.models.chunk import Chunk
from app.models.document import Document
from app.schemas.node_chunks import NodeChunkBuildRequest, NodeChunkRead, NodeChunkSetRead
from app.services.hierarchy import stored_nodes, tree_response
from app.services.node_chunks import chunk_read, persist_chunks, read_set

router = APIRouter(prefix="/documents", tags=["node chunks"])


def current_scope(document_id, node_id, db):
    preview = get_document_preview(document_id, db)
    tree = tree_response(preview, stored_nodes(db, document_id))
    if tree.status != "ready":
        raise HTTPException(status_code=409, detail="Tree is missing or stale. Build it from the current source first.")
    if not any(node.id == node_id for node in tree.nodes):
        raise HTTPException(status_code=404, detail="Tree node not found in this document.")
    return preview, tree


@router.get("/{document_id}/tree/nodes/{node_id}/chunks", response_model=NodeChunkSetRead)
def get_node_chunks(document_id: str, node_id: str, max_chars: int = Query(default=2400, ge=256, le=8000), db: Session = Depends(get_db)):
    preview, tree = current_scope(document_id, node_id, db)
    try:
        return read_set(db, preview, tree, node_id, max_chars)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{document_id}/tree/nodes/{node_id}/chunks/build", response_model=NodeChunkSetRead)
def build_node_chunks(document_id: str, node_id: str, request: NodeChunkBuildRequest, db: Session = Depends(get_db)):
    document = db.scalars(select(Document).where(Document.id == document_id).with_for_update()).first()
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    if document.status not in {"parsed", "completed"}:
        raise HTTPException(status_code=409, detail="Document must finish processing before preparing node chunks.")
    preview, tree = current_scope(document_id, node_id, db)
    if request.expected_source_fingerprint != tree.source_fingerprint:
        raise HTTPException(status_code=409, detail="Source changed. Reload before preparing chunks.")
    if request.expected_tree_fingerprint != tree.tree_fingerprint:
        raise HTTPException(status_code=409, detail="Tree changed. Reload before preparing chunks.")
    try:
        response = persist_chunks(db, preview, tree, node_id, request.max_chars)
        db.commit()
        return response
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception:
        db.rollback()
        raise


@router.get("/{document_id}/chunks/{chunk_id}", response_model=NodeChunkRead)
def get_chunk_snapshot(document_id: str, chunk_id: str, db: Session = Depends(get_db)):
    preview = get_document_preview(document_id, db)
    row = db.scalars(select(Chunk).where(Chunk.document_id == document_id, Chunk.id == chunk_id)).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Chunk not found in this document.")
    tree = tree_response(preview, stored_nodes(db, document_id))
    try:
        return chunk_read(row, tree)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail="Chunk lacks valid versioned source metadata.") from exc
