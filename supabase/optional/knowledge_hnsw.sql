-- Optional for larger corpora only. Compare exact recall and latency first.
-- Run outside a transaction using a role allowed to build indexes.
set search_path=pg_catalog,extensions,public;
create index concurrently if not exists knowledge_embeddings_cosine
 on public.knowledge_embeddings using hnsw (embedding vector_cosine_ops);
reset search_path;
