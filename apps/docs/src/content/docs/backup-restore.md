---
title: Backup & Restore
description: Backup and restore Postgres data and stored files.
---

## Backup

```bash
docker compose exec -T postgres pg_dump -U rag rag_workspace > backup.sql
cp -r storage storage-backup
```

## Restore

```bash
cat backup.sql | docker compose exec -T postgres psql -U rag rag_workspace
cp -r storage-backup storage
```

Restore both the database and storage directory to keep document metadata and files consistent.
