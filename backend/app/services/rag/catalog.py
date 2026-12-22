"""首次启动时为新数据库提供可浏览的法规。已有目录只由显式建索引命令更新。"""

from datetime import date

from sqlalchemy import select

from app.core.config import BACKEND_DIR
from app.models.base import SessionLocal
from app.models.knowledge import KnowledgeDoc
from app.services.rag.indexer import Chunk, parse_corpus_file


def catalog_entry(chunk: Chunk) -> KnowledgeDoc:
    try:
        effective = date.fromisoformat(chunk.effective_date) if chunk.effective_date else None
    except ValueError:
        effective = None
    return KnowledgeDoc(
        id=chunk.id, source=chunk.source, title=chunk.title, article_no=chunk.article_no,
        version=chunk.version or None, effective_date=effective, content=chunk.content,
        checksum=chunk.checksum, article_index=chunk.article_index, doc_order=chunk.doc_order,
    )


async def ensure_catalog() -> int:
    async with SessionLocal() as session:
        if await session.scalar(select(KnowledgeDoc.id).limit(1)) is not None:
            return 0
        paths = sorted((BACKEND_DIR / "app/data/corpus").glob("*.md"))
        entries = [catalog_entry(c) for order, path in enumerate(paths)
                   for c in parse_corpus_file(path, doc_order=order)]
        session.add_all(entries)
        await session.commit()
        return len(entries)
