# Job workflow implementation plan

1. Intake. Import a base résumé into the encrypted vault, extract a structured draft, collect search preferences, and confirm the reviewed profile before discovery. Test both local entry points with synthetic data.
2. Discovery. Add approved source adapters, normalize and deduplicate postings, and apply age, company, and deal-breaker filters.
3. ATS analysis. Separate required and preferred terms, link matches to résumé evidence, and flag gaps and ambiguous terms.
4. Scoring and selection. Add the weighted breakdown, confidence, and deal-breaker cap. Record the user's shortlist and skip decisions at Checkpoint A.
5. Résumé tailoring. Show evidence-backed diffs, save versioned copies, and rescore after Checkpoint B.
6. Cover letter. Draft from approved material, cite company facts, and save the version approved at Checkpoint C.
7. Form assistance. Verify the destination, show a field-by-field preview, and leave sensitive fields for the user. Bind Checkpoint D to the reviewed package.
8. Submission. Capture evidence after the user submits. Verify package integrity and prevent duplicate completion records.
9. Contact discovery. Use approved sources, cite and rank candidates, and record the user's selection at Checkpoint E.
10. Outreach. Draft variants and follow-ups. Bind Checkpoint F to the exact text and recipient before recording a send.
11. Tracking. Record transitions throughout the workflow with idempotent writes and links to exact material versions. Verify the full history at this step.
12. Reminders and outcomes. Add digests and follow-up dates, record user-confirmed outcomes, and review the security checklist before enabling live integrations.

Before enabling any external integration, verify its applicable privacy, authentication, audit, and consent controls in AGENT.md.
