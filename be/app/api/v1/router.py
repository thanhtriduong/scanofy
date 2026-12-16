from fastapi import APIRouter

from app.api.v1.documents import router as documents_router
from app.api.v1.document_tree import router as tree_router
from app.api.v1.node_chunks import router as chunks_router
from app.api.v1.node_summary import router as summary_router
from app.api.v1.node_learning import router as learning_router
from app.api.v1.selection_ai import router as selection_router
from app.api.v1.node_answer import router as answer_router

api_router = APIRouter()
api_router.include_router(documents_router)
api_router.include_router(tree_router)
api_router.include_router(chunks_router)
api_router.include_router(summary_router)
api_router.include_router(learning_router)
api_router.include_router(selection_router)
api_router.include_router(answer_router)
