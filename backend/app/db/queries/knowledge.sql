-- name: upsert_document
INSERT INTO knowledge_documents (
    file_name, title, source_url, publisher, district, crop, stage,
    language, issue_date, valid_until, downloaded_on, approved, content_hash, ingested_at
) VALUES (
    %(file_name)s, %(title)s, %(source_url)s, %(publisher)s, %(district)s, %(crop)s, %(stage)s,
    %(language)s, %(issue_date)s, %(valid_until)s, %(downloaded_on)s, %(approved)s, %(content_hash)s, now()
)
ON CONFLICT (file_name) DO UPDATE SET
    title = EXCLUDED.title,
    source_url = EXCLUDED.source_url,
    publisher = EXCLUDED.publisher,
    district = EXCLUDED.district,
    crop = EXCLUDED.crop,
    stage = EXCLUDED.stage,
    language = EXCLUDED.language,
    issue_date = EXCLUDED.issue_date,
    valid_until = EXCLUDED.valid_until,
    downloaded_on = EXCLUDED.downloaded_on,
    approved = EXCLUDED.approved,
    content_hash = EXCLUDED.content_hash,
    ingested_at = now()
RETURNING id;

-- name: delete_chunks_for_document
DELETE FROM knowledge_chunks WHERE document_id = %(document_id)s;

-- name: insert_chunk
INSERT INTO knowledge_chunks (document_id, chunk_index, content, word_count, embedding, metadata)
VALUES (%(document_id)s, %(chunk_index)s, %(content)s, %(word_count)s, %(embedding)s, %(metadata)s::jsonb);

-- name: search_similar_chunks
SELECT c.id, c.content, c.chunk_index, c.metadata,
       d.title, d.source_url, d.publisher, d.district, d.crop, d.stage,
       d.language, d.issue_date, d.valid_until,
       1 - (c.embedding <=> %(query_embedding)s::vector) AS similarity
FROM knowledge_chunks c
JOIN knowledge_documents d ON d.id = c.document_id
WHERE d.approved = true
  AND (%(crop)s::text IS NULL OR d.crop IS NULL OR lower(d.crop) = lower(%(crop)s))
  AND (d.district IS NULL OR lower(d.district) = lower(%(district)s) OR lower(d.district) IN ('uttar pradesh', 'up', 'national', 'india'))
ORDER BY
  CASE
    WHEN d.district IS NOT NULL AND lower(d.district) = lower(%(district)s) THEN 0
    WHEN d.district IS NOT NULL AND lower(d.district) IN ('uttar pradesh', 'up') THEN 1
    ELSE 2
  END,
  c.embedding <=> %(query_embedding)s::vector ASC
LIMIT %(top_k)s;

-- name: list_approved_documents
SELECT id, file_name, title, source_url, publisher, district, crop, stage,
       language, issue_date, valid_until, downloaded_on, ingested_at
FROM knowledge_documents
WHERE approved = true
  AND (%(crop)s::text IS NULL OR lower(crop) = lower(%(crop)s))
ORDER BY issue_date DESC NULLS LAST, ingested_at DESC
LIMIT %(limit)s;
