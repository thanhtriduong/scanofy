from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.node_chunks import current_scope
from app.api.v1.documents import get_document_preview
from app.core.config import get_settings
from app.db.session import get_db
from app.models.document import Document
from app.models.generated_feature import GeneratedFeature
from app.schemas.node_summary import NodeSummaries, SummaryBuildRequest, SummaryRead
from app.services.hierarchy import stored_nodes, tree_response
from app.services.node_chunks import digest, read_set
from app.services.cpu_slots import try_task_lock
from app.services.node_summary import read_summaries, require_text, resolve_points, save_summary, sources_for, summary_id, summary_read
from app.services.text_generation import configured, generate_summary, GenerationError

router = APIRouter(prefix="/documents", tags=["node summaries"])


def locked_scope(db, document_id, node_id, request):
    doc = db.scalars(select(Document).where(Document.id == document_id).with_for_update()).first()
    if doc is None:
        raise HTTPException(404, "Document not found.")
    if doc.status not in {"parsed", "completed"}:
        raise HTTPException(409, "Tài liệu đang xử lý; hãy chờ hoàn tất.")
    preview, tree = current_scope(document_id, node_id, db)
    if (tree.source_fingerprint != request.expected_source_fingerprint
        or tree.tree_fingerprint != request.expected_tree_fingerprint):
        raise HTTPException(409, "Nguồn hoặc cây đã thay đổi. Hãy tải lại cây.")
    chunks = read_set(db, preview, tree, node_id, request.max_chars)
    if chunks.set_id != request.expected_chunk_set_id:
        raise HTTPException(409, "Nội dung đã thay đổi. Hãy chuẩn bị lại nội dung AI.")
    return tree, chunks


@router.get("/{document_id}/tree/nodes/{node_id}/summaries", response_model=NodeSummaries)
def get_summaries(document_id: str, node_id: str, db: Session = Depends(get_db)):
    preview, tree = current_scope(document_id, node_id, db)
    try:
        chunks = read_set(db, preview, tree, node_id, 2400)
        return read_summaries(db, tree, node_id, get_settings(), chunks.status == "empty")
    except ValueError:
        raise HTTPException(409, "Kết quả đã lưu thiếu nguồn hợp lệ. Chưa thể sử dụng.") from None


@router.post("/{document_id}/tree/nodes/{node_id}/summaries/build", response_model=SummaryRead)
def build_summary(document_id: str, node_id: str, request: SummaryBuildRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    key = digest(document_id+":"+node_id+":"+request.expected_chunk_set_id)
    root = settings._resolve_workspace_path(settings.worker_lock_dir) / "summaries"
    with try_task_lock(root, key) as acquired:
        if not acquired:
            raise HTTPException(409, "Mục này đang được tóm tắt. Hãy chờ rồi tải lại cây để xem kết quả.")
        return generate_and_save(document_id, node_id, request, db)


def generate_and_save(document_id, node_id, request, db):
    settings = get_settings()
    try:
        tree, chunks = locked_scope(db, document_id, node_id, request)
        sources = sources_for(chunks, settings.summary_max_input_chars)
        old = db.get(GeneratedFeature, summary_id(chunks, settings))
        if old is not None:
            return summary_read(db, old, tree)
        require_text(sources, settings.summary_min_source_chars, "tóm tắt")
        if not configured(settings):
            raise HTTPException(503, "Chưa cấu hình API tóm tắt ở backend.")
        # Release locks/connection while waiting for a paid remote call.
        db.rollback()
        draft, provider = generate_summary(settings, sources)
        db.expire_all()
        tree, chunks = locked_scope(db, document_id, node_id, request)
        sources_for(chunks, settings.summary_max_input_chars)
        old = db.get(GeneratedFeature, summary_id(chunks, settings))
        if old is not None:
            return summary_read(db, old, tree)
        resolve_points(draft, chunks)
        row = save_summary(db, tree, chunks, settings, draft, provider)
        result = summary_read(db, row, tree)
        db.commit()
        return result
    except HTTPException:
        db.rollback()
        raise
    except GenerationError as exc:
        db.rollback()
        raise HTTPException(502, str(exc)) from None
    except ValueError as exc:
        db.rollback()
        raise HTTPException(409, str(exc)) from None
    except Exception:
        db.rollback()
        raise


@router.get("/{document_id}/summaries/{summary_id}", response_model=SummaryRead)
def get_summary_history(document_id: str, summary_id: str, db: Session = Depends(get_db)):
    preview = get_document_preview(document_id, db)
    row = db.scalars(select(GeneratedFeature).where(GeneratedFeature.document_id == document_id,
        GeneratedFeature.id == summary_id, GeneratedFeature.feature_type == "summary")).first()
    if row is None:
        raise HTTPException(404, "Summary not found in this document.")
    try:
        return summary_read(db, row, tree_response(preview, stored_nodes(db, document_id)))
    except ValueError:
        raise HTTPException(409, "Kết quả đã lưu thiếu nguồn hợp lệ. Chưa thể sử dụng.") from None
