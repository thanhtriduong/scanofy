from fastapi import APIRouter

from app.api.v1.documents import router as documents_router
from app.api.v1.document_tree import router as tree_router

api_router = APIRouter()
api_router.include_router(documents_router)
api_router.include_router(tree_router)
