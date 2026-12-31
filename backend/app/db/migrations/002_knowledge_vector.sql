-- 002_knowledge_vector.sql
-- Official agricultural advisory documents and 768-dim pgvector chunks for RAG.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS knowledge_documents (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    file_name       text NOT NULL UNIQUE,
    title           text NOT NULL,
    source_url      text NOT NULL,
    publisher       text NOT NULL,
    district        text,
    crop            text,
    stage           text,
    language        text NOT NULL DEFAULT 'en' CHECK (language IN ('hi', 'en', 'bilingual')),
    issue_date      date,
    valid_until     date,
    downloaded_on   date NOT NULL,
    approved        boolean NOT NULL DEFAULT false,
    content_hash    text,
    ingested_at     timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id              bigserial PRIMARY KEY,
    document_id     uuid NOT NULL REFERENCES knowledge_documents(id) ON DELETE CASCADE,
    chunk_index     integer NOT NULL CHECK (chunk_index >= 0),
    content         text NOT NULL,
    word_count      integer NOT NULL CHECK (word_count > 0),
    embedding       vector(768) NOT NULL,
    metadata        jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (document_id, chunk_index)
);

-- HNSW cosine index works cleanly even on empty/small tables (unlike IVFFlat training requirements)
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_embedding_hnsw
    ON knowledge_chunks USING hnsw (embedding vector_cosine_ops);
