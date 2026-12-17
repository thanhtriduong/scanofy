import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.documents import get_document_preview
from app.api.v1.node_chunks import current_scope
from app.api.v1.node_summary import locked_scope
from app.api.v1.node_summary import get_summary_history
from app.core.config import get_settings
from app.db.session import get_db
from app.models.generated_feature import GeneratedFeature
from app.schemas.node_learning import LearningBuildRequest, LearningRead, NodeLearning
from app.services.cpu_slots import try_task_lock
from app.services.hierarchy import node_source_blocks, stored_nodes, tree_response, effective_text
from app.services.node_chunks import digest
from app.services.node_learning import KINDS, TASK_VERBS, feature_id, feature_read, generate, read_features, save_feature
from app.services.node_summary import require_text, sources_for
from app.services.text_generation import configured, GenerationError

router = APIRouter(prefix="/documents", tags=["node learning"])


@router.get("/{document_id}/tree/nodes/{node_id}/learning", response_model=NodeLearning)
def get_learning(document_id: str, node_id: str, db: Session = Depends(get_db)):
    _, tree = current_scope(document_id, node_id, db)
    try:
        return read_features(db, tree, node_id, get_settings())
    except ValueError:
        raise HTTPException(409, "Kết quả học tập đã lưu thiếu nguồn hợp lệ.") from None


@router.get("/{document_id}/review-cards", response_model=list[LearningRead])
def get_review_cards(document_id: str, db: Session = Depends(get_db)):
    """Every current quiz and flashcard set of the document, for spaced review. No AI call."""
    preview = get_document_preview(document_id, db)
    tree = tree_response(preview, stored_nodes(db, document_id))
    if tree.status != "ready":
        return []
    rows = db.scalars(select(GeneratedFeature).where(GeneratedFeature.document_id == document_id,
        GeneratedFeature.feature_type.in_(("multiple_choice", "flashcards")))
        .order_by(GeneratedFeature.created_at.desc(), GeneratedFeature.id)).all()
    settings, cards = get_settings(), []
    for row in rows:
        try:
            item = feature_read(db, row, tree, settings)
        except (ValueError, TypeError):
            continue  # a snapshot whose sources are gone is not reviewable
        if item.is_current:
            cards.append(item)
    return cards


@router.post("/{document_id}/tree/nodes/{node_id}/learning/build", response_model=LearningRead)
def build_learning(document_id: str, node_id: str, request: LearningBuildRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    key = digest(document_id + ":" + node_id + ":" + request.expected_chunk_set_id + ":" + request.kind)
    root = settings._resolve_workspace_path(settings.worker_lock_dir) / "learning"
    with try_task_lock(root, key) as acquired:
        if not acquired:
            raise HTTPException(409, "Tác vụ này đang chạy. Hãy tải lại để xem kết quả trước khi thử lại.")
        try:
            tree, chunks = locked_scope(db, document_id, node_id, request)
            sources = sources_for(chunks, settings.summary_max_input_chars)
            old = db.get(GeneratedFeature, feature_id(chunks, settings, request))
            if old is not None:
                return feature_read(db, old, tree)
            if request.kind != "translation":  # Translating a short passage is still useful.
                require_text(sources, settings.summary_min_source_chars, TASK_VERBS[request.kind])
            if not configured(settings):
                raise HTTPException(503, "Chưa cấu hình dịch vụ AI ở backend.")
            db.rollback()
            draft, provider = generate(settings, sources, request)
            db.expire_all()
            tree, chunks = locked_scope(db, document_id, node_id, request)
            sources_for(chunks, settings.summary_max_input_chars)
            old = db.get(GeneratedFeature, feature_id(chunks, settings, request))
            if old is not None:
                return feature_read(db, old, tree)
            row = save_feature(db, tree, chunks, settings, request, draft, provider)
            result = feature_read(db, row, tree)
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


def history(document_id, feature_id, db):
    preview = get_document_preview(document_id, db)
    row = db.scalars(select(GeneratedFeature).where(GeneratedFeature.document_id == document_id,
        GeneratedFeature.id == feature_id, GeneratedFeature.feature_type.in_(KINDS))).first()
    if row is None:
        raise HTTPException(404, "Không tìm thấy kết quả trong tài liệu này.")
    try:
        return feature_read(db, row, tree_response(preview, stored_nodes(db, document_id)))
    except ValueError:
        raise HTTPException(409, "Kết quả đã lưu thiếu nguồn hợp lệ.") from None


@router.get("/{document_id}/learning/{feature_id}", response_model=LearningRead)
def get_history(document_id: str, feature_id: str, db: Session = Depends(get_db)):
    return history(document_id, feature_id, db)


def download(data, markdown, format):
    body = json.dumps(data, ensure_ascii=False, indent=2) if format == "json" else markdown
    return Response(content=body, media_type="application/json" if format == "json" else "text/markdown",
        headers={"Content-Disposition": f'attachment; filename="scanofy-export.{"json" if format == "json" else "md"}"',
                 "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/{document_id}/learning/{feature_id}/export")
def export_feature(document_id: str, feature_id: str, format: Literal["markdown", "json"] = "markdown", db: Session = Depends(get_db)):
    data = history(document_id, feature_id, db)
    lines = [f"# {data.node_title}", f"Tác vụ: {data.kind}",
        "Nguồn/cây hiện tại" if data.is_current else "LƯU Ý: Phiên bản nguồn/cây cũ", "",
        f"Source: {data.source_fingerprint}", f"Tree: {data.tree_fingerprint}", ""]
    for index, (item, point) in enumerate(zip(data.items, data.points), 1):
        lines += [f"## {index}. {item.prompt}", ""]
        lines += [f"{chr(65+i)}. {option}" for i, option in enumerate(item.options)]
        if item.correct_option is not None:
            lines += [f"Đáp án: {chr(65+item.correct_option)}"]
        lines += ["", item.answer, ""]
        for cite in point.citations:
            lines += ["> " + cite.quote.replace("\n", "\n> "), f"Trang {cite.page_number} · Block {cite.block_id}", ""]
    return download(data.model_dump(), "\n".join(lines), format)


@router.get("/{document_id}/summaries/{summary_id}/export")
def export_summary(document_id: str, summary_id: str, format: Literal["markdown", "json"] = "markdown", db: Session = Depends(get_db)):
    data = get_summary_history(document_id, summary_id, db)
    lines = [f"# {data.node_title}", "Tóm tắt AI", "Nguồn/cây hiện tại" if data.is_current else "LƯU Ý: Phiên bản nguồn/cây cũ", "",
        f"Source: {data.source_fingerprint}", f"Tree: {data.tree_fingerprint}", ""]
    for point in data.points:
        lines += ["- " + point.text, ""]
        for cite in point.citations:
            lines += ["> " + cite.quote.replace("\n", "\n> "), f"Trang {cite.page_number} · Block {cite.block_id}", ""]
    return download(data.model_dump(mode="json"), "\n".join(lines), format)


@router.get("/{document_id}/tree/nodes/{node_id}/export")
def export_node(document_id: str, node_id: str,
    expected_source_fingerprint: str = Query(pattern=r"^[0-9a-f]{64}$"),
    expected_tree_fingerprint: str = Query(pattern=r"^[0-9a-f]{64}$"),
    format: Literal["markdown", "json"] = "markdown", db: Session = Depends(get_db)):
    preview, tree = current_scope(document_id, node_id, db)
    if tree.source_fingerprint != expected_source_fingerprint or tree.tree_fingerprint != expected_tree_fingerprint:
        raise HTTPException(409, "Nguồn hoặc cây đã thay đổi; hãy tải lại trước khi xuất.")
    node = next(node for node in tree.nodes if node.id == node_id)
    blocks = node_source_blocks(preview, tree.nodes, node_id)
    data = dict(document_id=document_id, node_id=node_id, title=node.title,
        source_fingerprint=tree.source_fingerprint, tree_fingerprint=tree.tree_fingerprint,
        blocks=[dict(block_id=b.id, page_number=b.page_number, text=effective_text(b), bbox=b.bbox,
                     coordinate_system=b.coordinate_system) for b in blocks])
    lines = [f"# {node.title}", f"Source: {tree.source_fingerprint}", f"Tree: {tree.tree_fingerprint}", ""]
    for block in data["blocks"]:
        lines += [f"## Trang {block['page_number']} · Block {block['block_id']}", "", block["text"] or "", ""]
    return download(data, "\n".join(lines), format)
