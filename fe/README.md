# Scanofy frontend

Next.js interface for uploading documents and tracking the Scanofy processing
pipeline.

## Requirements

- Node.js 20.9 or newer (`.nvmrc` currently records Node.js 24.21.0)
- The backend running at the URL configured in `.env.local`

## Run locally

```powershell
npm install
Copy-Item .env.local.example .env.local
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

## Verify

```powershell
npm run lint
npm run build
```

Browser checks cover PDF/image geometry, filters/spans, viewport overlays,
upload, persistent block edits and document trees. The runner starts its own
FastAPI/SQLite backend for edit/tree tests; install `be/.venv` first. No model service is needed:

```powershell
npx playwright install chromium
npm run test:viewer
```

See [viewer verification](../docs/VIEWER_VERIFICATION.md) for fixtures and scope.

## Document tree

Open a processed document and select **Dựng cây nội dung** in the reader's right
panel (below the original on mobile). Expand branches or select a node to scroll
to its source. Saved trees load on reopen; source changes offer **Cập nhật cây**.
Select the pencil beside a node to rename it or choose a new parent; depth follows
the parent and the entire branch moves together. Source text is unchanged.
Tree creation does not rerun OCR. Requires backend migration `202612090002`.
See [Hierarchy Builder](../docs/HIERARCHY_BUILDER.md) for snapshot rules and limits.

After selecting a node, use **Chuẩn bị nội dung AI** in **Nội dung cho AI** to
prepare versioned text parts. Expand a part and select a source button to visit
its original block. Reopening uses saved content; tree changes require an explicit
update. Image-only nodes remain empty. This prepares inputs without generating
summaries or questions. See [node chunking](../docs/NODE_CHUNKING.md).

With a summary API configured at the backend, the prepared node also offers
**Tóm tắt mục này**. Generated points show exact source quotes and block/page
navigation. Saved summaries reload without another generation request; tree edits
retain labelled history. [Summary setup and limits](../docs/NODE_SUMMARIES.md)
include the outstanding live-model smoke check.
