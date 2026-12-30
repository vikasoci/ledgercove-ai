# LedgerCove

A local personal finance dashboard and document research assistant. Review cash flow, flag purchases for tax preparation and follow cited answers back to the source page.

![LedgerCove demo using synthetic records](docs/dashboard.png)

[Project documentation](docs/LedgerCove-Project-Documentation.pdf) · [RAG architecture](docs/RAG-Pipeline.png) · [Original benchmark](docs/baseline.md) · [Tuned benchmark](docs/benchmark.md)

## Run locally

Use Python 3.12, Node 22.12+ and npm. From the root on macOS or Linux, run the following commands. The first setup downloads the Python and frontend dependencies and two ONNX models.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/models.py
(cd web && npm ci && npm run build)
./start.command
```

Open [LedgerCove](http://127.0.0.1:8765). On a configured Mac, double-click start.command to restart after stopping the server. Stop it with Control-C. Rebuild the frontend after editing it. The first document search builds an index and can take several seconds.

## AI Steward

[Recording guide](docs/Demo-guide.md) · [Example review PDF](docs/Example-Review.pdf) · [Editable documentation](docs/LedgerCove-Project-Documentation.docx)

Select the 2025 Demo household → AI Steward → Annual review. For local model calls, start Ollama and run `ollama pull qwen3:1.7b`. Choose Rules for a walkthrough without an LLM. The optional priority instruction guides tool ordering within the profile. Private workspaces are excluded from this workflow.

![Agent workflow](docs/Steward-Architecture.png)

The LangGraph supervisor coordinates five read tools and four specialist roles. A separate posting register in data/interest-postings.csv totals $1,400 against $1,450 on the two forms. Investigate the $50 Union Bank difference, reload at the checkpoint, reopen the pending run and approve only the bank follow-up. An MCP write checks the saved decision before applying updates. Inspect Agent Lab and download PDF or CSV results.

Run the stdio MCP server from the project root with `.venv/bin/python -m steward.tools`. The app launches it automatically. For optional LangSmith summaries set LANGSMITH_API_KEY and STEWARD_TRACE=1 in .env and check LANGSMITH_ENDPOINT for your region. For optional hosted inference configure NEBIUS_API_KEY and NEBIUS_MODEL. Use synthetic input only. Both external integrations remain unverified.

To reproduce the live review check, run `LEDGER_DB=.local/fresh-review.db .venv/bin/python -m uvicorn main:app --port 8787` with a fresh database and an indexed demo Pinecone account. Run `cd web && npx playwright install chromium && node steward-check.mjs` in another terminal with Ollama available. This updates the example report and screenshots.

## Try the demo

1. In Demo household, select 2025. The 1,512 generated rows reconcile to $24,600 net cash flow. Search Green Market in Transactions, edit a category or flag a row for review.
2. Ask “How much interest did I earn?” and open both statement citations. The example totals $1,450. Ask about an HSA to see an unsupported question.
3. Open RAG Lab. Compare all four configurations for “Interest earned on deposits”. Expand a passage to see its original rank and component scores. Keyword, dense and hybrid modes are independent controls.
4. Import [sample.csv](data/sample.csv) to try the separate local workspace. Use signed USD amounts and YYYY-MM-DD or MM/DD/YYYY dates. Include unique IDs for legitimate identical purchases. Review transfers and refunds manually because positive entries count as income and negative entries count as spending.
5. Upload a PDF or image under Documents after choosing the year. The app stores extracted text and page numbers. Verify OCR against the original. Document uploads and transaction imports are independent.

## Architecture and boundaries

- React, TypeScript and Recharts render the dashboard. FastAPI serves both the API and built app. SQLite tracks transactions in cents, reviewed items and extracted text.
- LangGraph classifies questions. SQL handles ledger totals with basic single-month and exact-name filters. The synthetic form calculator uses matching annual fields across all demo statements. It does not calculate private document totals. Check the named scope before relying on any total.
- LangChain documents feed a local 384-dimensional BGE index and BM25. The two splitters use 448-token windows with 64-token overlap or semantic boundaries with short forms and table headers preserved. Reciprocal rank fusion combines up to 15 matches per method. An optional MiniLM cross-encoder reranks ten results.
- The default response quotes retrieved evidence or uses a deterministic calculation. Optional generation checks citation indices. It does not guarantee factual correctness. The question history is visible during the session but each question runs independently.
- The demo includes ten synthetic records and the first two pages of four 2025 IRS instructions. Run `python scripts/guides.py` to refresh the pinned excerpts and restart the service. For example, see the original [Schedule B instructions](https://www.irs.gov/pub/irs-prior/i1040sb--2025.pdf). Excerpts are incomplete. This is a preparation and research prototype, with no filing, tax determination or advisory service.

## Optional providers

Copy .env.example to .env locally. Keep credentials on the backend. Use only fresh keys. Restart after changes.

**Pinecone** — Create an empty dense cosine index named ledgercove-rag with 384 dimensions or set PINECONE_INDEX to a compatible index. Set PINECONE_API_KEY. In the 2025 demo RAG Lab, check the live counts. For a new index, choose Sync demo vectors, allow time for indexing, then refresh. With a key configured the demo defaults to Pinecone unless you chose Local vectors. The search preference persists in your browser. Auto-sync on refresh is optional and only checks for missing demo vectors when the panel opens or refreshes. Connection failures display a warning alongside local results. The two versioned namespaces contain synthetic and public vectors, record IDs, years and page numbers. Query embeddings go to the provider when enabled. Keep sensitive information out of demo prompts. Old namespaces persist until removed in Pinecone. Check plan costs before syncing. Private requests reject Pinecone.

**Generation** — Set OLLAMA_MODEL to a locally installed model served on 127.0.0.1:11434. Alternatively, set OPENROUTER_API_KEY and OPENROUTER_MODEL for demo-only generation. Ollama takes precedence. OpenRouter receives the question and retrieved demo excerpts. With neither configured, local retrieval works without a key.

**Privacy** — Single user, loopback only, no login or database encryption. Do not expose this app to a network or use it for sensitive production files. The private workspace stores extracted text and imported rows in .local/ledger.db. Deleting a document removes its active row and clears retrieval caches, without secure erasure. Use synthetic records for screenshots and demonstrations. Keep .local, .env, model downloads and uploads out of Git.

## Verification and future work

```sh
source .venv/bin/activate
python -m pytest -q
python benchmark.py
# With the local server running and demo data selected
(cd web && npx playwright install chromium && node check.mjs)
```

The browser smoke test rewrites screenshots in docs. The optional recording script web/record.mjs saves .local/demo.webm when run from web. Sixteen automated tests include a simulated Pinecone client. A separate live browser run verified Ask Cove, side-by-side comparison and all four Pinecone configurations against 38 fixed and 54 semantic vectors. To repeat with a configured index, run node pinecone-check.mjs from web. This makes real API calls and updates the screenshot. AI Steward was tested with Ollama. OpenRouter remains unverified.

![Pinecone live comparison](docs/Pinecone.png)

The 25 development questions are in benchmark.py. Semantic retrieval with reranking reached 96% recall at five before query expansion and 100% after tuning on the same set. Future evaluation should measure citation support, abstention, latency and cost on held-out questions. A later regression harness can compare model and prompt versions and enforce release thresholds.

## GitHub

Publish only the reviewed repository files. Never commit real records, .env files or the local database. The app runs locally and needs a Python process. GitHub Pages alone cannot run the backend.
