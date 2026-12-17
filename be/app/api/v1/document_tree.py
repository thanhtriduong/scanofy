from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.documents import get_document_preview
from app.db.session import get_db
from app.models.document import Document
from app.schemas.hierarchy import DocumentTreeRead, TreeBuildRequest, TreeNodeDetail, TreeNodeUpdate
from app.services.hierarchy import builder_outdated, node_source_blocks, persist_tree, stored_nodes, tree_response, update_node

router = APIRouter(prefix="/documents", tags=["hierarchy"])


@router.get("/{document_id}/tree", response_model=DocumentTreeRead)
def get_tree(document_id: str, db: Session = Depends(get_db)):
    preview = get_document_preview(document_id, db)
    nodes = stored_nodes(db, document_id)
    if builder_outdated(preview, nodes):
        preview, nodes = upgrade_tree(document_id, db)
    return tree_response(preview, nodes)


def upgrade_tree(document_id: str, db: Session):
    """Rebuild a tree that a newer builder version made stale, so AI tools keep working after an upgrade."""
    document = db.scalars(select(Document).where(Document.id == document_id).with_for_update()).first()
    preview = get_document_preview(document_id, db)
    nodes = stored_nodes(db, document_id)
    if document is None or document.status not in {"parsed", "completed"} or not builder_outdated(preview, nodes):
        db.rollback()
        return preview, stored_nodes(db, document_id)
    try:
        nodes = persist_tree(db, preview)
        db.commit()
        return preview, nodes
    except ValueError:
        # Unversioned work still points at the old nodes: leave the tree stale for an explicit rebuild.
        db.rollback()
        return preview, stored_nodes(db, document_id)
    except Exception:
        db.rollback()
        raise


@router.post("/{document_id}/tree/build", response_model=DocumentTreeRead)
def build_tree(document_id: str, request: TreeBuildRequest, db: Session = Depends(get_db)):
    document = db.scalars(select(Document).where(Document.id == document_id).with_for_update()).first()
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    if document.status not in {"parsed", "completed"}:
        raise HTTPException(status_code=409, detail="Document must finish processing before building a tree.")
    preview = get_document_preview(document_id, db)
    current = tree_response(preview, [])
    if request.expected_source_fingerprint is not None and request.expected_source_fingerprint != current.source_fingerprint:
        raise HTTPException(status_code=409, detail="Source changed. Reload before building the tree.")
    if not preview.blocks:
        raise HTTPException(status_code=409, detail="No source blocks available for a tree.")
    try:
        nodes = persist_tree(db, preview, request.discard_manual_edits)
        result = tree_response(preview, nodes)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception:
        db.rollback()
        raise
    return result


@router.get("/{document_id}/tree/nodes/{node_id}", response_model=TreeNodeDetail)
def get_tree_node(document_id: str, node_id: str, db: Session = Depends(get_db)):
    preview = get_document_preview(document_id, db)
    tree = tree_response(preview, stored_nodes(db, document_id))
    if tree.status != "ready":
        raise HTTPException(status_code=409, detail="Tree is missing or stale. Build it from the current source first.")
    indexed = {node.id:node for node in tree.nodes}
    if node_id not in indexed:
        raise HTTPException(status_code=404, detail="Tree node not found in this document.")
    blocks = node_source_blocks(preview, tree.nodes, node_id)
    return TreeNodeDetail(node=indexed[node_id], source_fingerprint=tree.source_fingerprint,
        source_output_id=tree.source_output_id, tree_fingerprint=tree.tree_fingerprint,
        source_block_ids=[b.id for b in blocks], source_blocks=blocks)


@router.patch("/{document_id}/tree/nodes/{node_id}", response_model=DocumentTreeRead)
def patch_tree_node(document_id: str, node_id: str, request: TreeNodeUpdate, db: Session = Depends(get_db)):
    document = db.scalars(select(Document).where(Document.id == document_id).with_for_update()).first()
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    if document.status not in {"parsed", "completed"}:
        raise HTTPException(status_code=409, detail="Document must finish processing before editing a tree.")
    preview = get_document_preview(document_id, db)
    nodes = stored_nodes(db, document_id)
    tree = tree_response(preview, nodes)
    if tree.status != "ready" or request.expected_source_fingerprint != tree.source_fingerprint:
        raise HTTPException(status_code=409, detail="Source changed. Reload before editing the tree.")
    if request.expected_tree_fingerprint != tree.tree_fingerprint:
        raise HTTPException(status_code=409, detail="Tree changed. Reload before editing.")
    if node_id not in {node.id for node in nodes}:
        raise HTTPException(status_code=404, detail="Tree node not found in this document.")
    try:
        updated = update_node(db, preview, nodes, node_id, request.title, request.parent_id)
        response = tree_response(preview, updated)
        db.commit()
        return response
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409 if "dependent" in str(exc) else 422, detail=str(exc)) from exc
    except Exception:
        db.rollback()
        raise
