# Workspace overlap screening

No originals changed or removed.

## Findings

- 60 research sources screened; 0 read errors.
- 749 source records → 745 distinct records with complete provenance.
- 1 copied source groups; 4 exact duplicate record groups.
- 55 same-entity field-difference groups need review (possible revisions).
- 37 company-name overlaps across files; related records are not automatically duplicates.
- 3 similar document pairs flagged, not merged.

## Record categories

- city_results: 5
- companies: 85
- contacts: 76
- evidence: 359
- opportunities: 17
- outreach_queue: 10
- reference: 129
- review_queue: 61
- run_metadata: 3

## Copied research files

- knowledge/2026-10-13_icp-company-summary.md ↔ knowledge/2026-10-13_icp-company-summary_2.md

## Review files

- field_differences.jsonl: differing values and their sources.
- company_overlaps.jsonl: repeated companies across lists/queues.
- similar_documents.jsonl: possible copied/revised notes.
- workspace_duplicates.jsonl: identical files, including build copies/previews.

## Coverage and limitations

- Primary-topic views are disjoint; secondary labels may overlap.
- Only exact payload duplicates within a category/topic are consolidated; every original occurrence remains in raw_records.jsonl and provenance.
- Different values and near-duplicate documents require review, not automatic merging.
- Company matches use exact case/whitespace-normalized names, not fuzzy identity resolution.
- Research labels do not verify installations, qualification, delivery or current progress.
- Markdown/configs are cataloged, not converted into factual claims. Non-research and binary files receive hash-only screening.
- Secrets, symlinks, generated views and dependency/cache directories are not content-screened; external accounts are outside this screen.
- Workspace inventory: 149 files. Coverage: {'not_read_sensitive': 2, 'hash_only': 87, 'content_screened': 60}.
