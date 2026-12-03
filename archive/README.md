# Archive

Files here are kept for history only. They are **not** the current source of
truth and are not run by the tests. Everything here is also in Git history.

| Folder | What is inside | Why it was archived |
| :-- | :-- | :-- |
| `ai_chat_handoffs/` | Handoff notes and continuation prompts written for AI chat sessions | Useful for traceability, but they describe past checkpoints and confused readers at the repository root |
| `demo_website_release_notes/` | 16 overlapping "final demonstrator" status, release and checklist notes | The three documents that still matter (spec, scope, release notes) are in `docs/demo_website/` |
| `superseded_docs/` | Documents already marked as replaced by newer ones | Replaced; see `OLD_ARCHIVE_README.md` for what replaced them |
| `old_placeholders/` | Old README stubs for folders ("modules will be added later") | Replaced by the new top-level README and folder guides |
| `code/oracle_dataset_loader/` | Generic D1 ingestion and an ORACLE dataset loader, with tests and status note | ORACLE was never used for any reported result. Imports point at the old `src/` layout; restore and fix imports if ORACLE is used later |
| `code/synthetic_pickle_memory_poc.py` | Synthetic memory test that showed standard pickle loading is not memory-bounded | Negative result, superseded by `src/track_b_wisig/manysig_reader.py`; documented in `docs/track_b_wisig/02_SYNTHETIC_STREAMING_POC.md` |
