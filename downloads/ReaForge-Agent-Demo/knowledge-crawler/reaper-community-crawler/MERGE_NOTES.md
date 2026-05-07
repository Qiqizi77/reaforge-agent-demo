# ReaForge Knowledge Ops Merge Notes

This folder was imported from `D:\7_DesignerSoftware\20260505\20260505`.

It adds a REAPER community knowledge pipeline to the demo:

- `crawler.py`: Playwright-based REAPER community crawler.
- `database.py`: SQLite knowledge store with review, visual-analysis, and metadata search helpers.
- `app_review.py`: Streamlit review console for human-in-the-loop curation.
- `README_Crawler.md`: Original operation and architecture guide.

In the website demo, this appears as the "REAPER Knowledge Ops" section. It shows how community posts can be collected, AI-cleaned, reviewed, and published into the Agent's RAG layer before the Agent answers or executes REAPER tasks.

The source package is included in the downloadable demo so reviewers can inspect the core implementation, even when the live crawler is not run during the presentation.
