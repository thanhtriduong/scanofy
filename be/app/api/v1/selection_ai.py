from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.documents import get_document_preview
from app.core.config import get_settings
from app.db.session import get_db
from app.models.generated_feature import GeneratedFeature
from app.schemas.selection_ai import SelectionBuildRequest, SelectionList, SelectionRead
from app.services.cpu_slots import try_task_lock
from app.services.hierarchy import source_fingerprint
from app.services.node_chunks import digest
from app.services.selection_ai import (build_chunks, check_size, feature_id, generate, read_all, save,
                                       selected_blocks, selection_read, sources_of)
from app.services.text_generation import GenerationError, configured

router = APIRouter(prefix="/documents", tags=["selection ai"])


@router.get("/{document_id}/selection-ai", response_model=SelectionList)
def list_selection_results(document_id: str, db: Session = Depends(get_db)):
    preview = get_document_preview(document_id, db)
    current = source_fingerprint(preview)
    settings = get_settings()
    return SelectionList(document_id=document_id, source_fingerprint=current, configured=configured(settings),
                         min_text_chars=settings.summary_min_selection_chars, results=read_all(db, document_id, current))


@router.post("/{document_id}/selection-ai/build", response_model=SelectionRead)
def build_selection_result(document_id: str, request: SelectionBuildRequest, db: Session = Depends(get_db)):
    """Reopens a saved result for free; otherwise one paid call on exactly the selected blocks."""
    settings = get_settings()
    preview = get_document_preview(document_id, db)
    current = source_fingerprint(preview)
    if request.expected_source_fingerprint != current:
        raise HTTPException(409, "Nội dung tài liệu đã thay đổi. Hãy tải lại trang rồi chọn lại đoạn.")
    try:
        blocks = selected_blocks(preview, request.block_ids)
    except KeyError:
        raise HTTPException(404, "Không tìm thấy đoạn đã chọn trong tài liệu này.") from None
    ids = [block.id for block in blocks]
    fid = feature_id(document_id, current, ids, settings, request)
    root = settings._resolve_workspace_path(settings.worker_lock_dir) / "selection"
    with try_task_lock(root, digest(fid)) as acquired:
        if not acquired:
            raise HTTPException(409, "Tác vụ này đang chạy. Hãy đợi kết quả trước khi thử lại.")
        try:
            old = db.get(GeneratedFeature, fid)
            if old is not None:
                return selection_read(old, current, cached=True)
            chunks = build_chunks(fid, blocks)
            sources = sources_of(chunks)
            check_size(sources, request, settings)
            if not configured(settings):
                raise HTTPException(503, "Chưa cấu hình dịch vụ AI ở backend.")
            db.rollback()  # release the connection while waiting for the paid call
            title, draft, provider = generate(settings, sources, request)
            row = save(db, fid=fid, preview=preview, blocks=blocks, chunks=chunks, settings=settings, request=request,
                       title=title, draft=draft, provider=provider, source_fingerprint=current)
            result = selection_read(row, current)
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
