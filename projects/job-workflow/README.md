# Job application workflow

Use your résumé to find and prioritize openings, prepare application materials, and draft follow-ups. The workflow requires Windows, Python 3.10+, and a normal PowerShell session under your Windows account. It uses the standard library. Searches open in your browser when you follow the generated links. You review the results, submit applications, and send messages yourself.

## Try the web app

From the repository root, start the synthetic demo:

```powershell
cd projects/job-workflow
python -B web.py --demo

```

Open [http://127.0.0.1:8765/](http://127.0.0.1:8765/) in your browser. Click **Shortlist**, open the sample role, and prepare and approve its fit review. Open **Application**, generate and edit the draft, save it, approve it, and record a simulated submission. Open **Follow-up** and repeat for a simulated message. The employer URL and contact data are fictional. The demo uses a separate encrypted temporary vault and removes it when the server exits normally.

Press Ctrl+C to stop the demo. Start the app with your real vault by running the same command without `--demo`. Add text under **Résumé**, edit your preferences under **Search profile**, then open **Review intake** and confirm the current profile. You can correct the extracted sections in the profile editor. Use **Saved postings** to enter job descriptions. The app shares its encrypted records with the CLI. If the default port is in use, add `--port 8766` and open the address printed in PowerShell.

The server binds to the local IPv4 loopback interface. Use the exact `127.0.0.1` address it prints. It checks the request host, origin, and form token, blocks framing, and tells the browser to avoid caching responses. Use it in a private browser session, since decrypted records are visible in open tabs. Keep the app local and close the tab and stop the process when finished.

## Test locally with synthetic data

From the repository root, run:

```powershell
python -B -m unittest discover -s projects/job-workflow -v
```

The tests use isolated temporary directories and the real Windows encryption API. They exercise the CLI and HTTP workflows, stale approvals, ciphertext tampering, and request security checks. If a restricted shell returns DPAPI error 2, rerun in your regular PowerShell window signed in under your Windows account.

## Set up

```powershell
cd projects/job-workflow
python workflow.py init
```

Run `python workflow.py import resume`, paste the résumé text, then press Ctrl+Z followed by Enter on a new line. You can also use `python workflow.py import resume --file "C:\path\to\resume.docx"` with a DOCX, UTF-8 TXT, or text-based PDF. PDF import requires `pdftotext` on PATH. For a scanned PDF, perform OCR locally and check the extracted text first. Remove sensitive data from the entire source file before import, including comments, metadata, and attachments. The encrypted `resume_base` record keeps the original bytes and extracted text as a read-only base.

Run `python workflow.py show profile` to see the current profile. Use `python workflow.py import profile` to paste a complete JSON replacement, or pass `--file` with an existing UTF-8 JSON file. Example values below are illustrative.

```json
{
  "titles": ["Security Engineer", "Cloud Security Engineer"],
  "location": "Chicago, IL",
  "seniority": "Senior",
  "work_model": "remote",
  "salary_range": "",
  "industries": ["Healthcare"],
  "excluded_companies": [],
  "deal_breakers": ["No relocation"],
  "companies": ["Example Company"],
  "skills": ["AWS", "Python", "incident response"],
  "exclude": ["active TS/SCI clearance"],
  "answers": {
    "City": "Chicago",
    "State": "Illinois"
  }
}
```

Use `skills` for relevant terms to look for in postings. An exclusion filters a posting when the phrase appears in its title, location, or description. `answers` are answers you have verified and want to reuse. Use the question label as the key.

Run `python workflow.py intake` to review the extracted résumé and preferences. Work-history entries with a clear `Title | Employer | Dates` line are split automatically. Fill blank fields and correct unclassified lines by importing the edited JSON from the preview as your profile. Run `intake` again and use its `confirm-intake` command to approve the current revision. Discovery and ranking require that confirmation. The newer preferences are stored locally for future filtering. Keep work authorization and other user-only answers for the employer form.

## Discover and shortlist

To query public boards, add `job_sources` to the search profile and confirm intake. Each entry approves a specific board for read-only discovery. For example, `"job_sources": [{"provider":"greenhouse","board":"example","company":"Example Company"}]`. Supported providers are `greenhouse`, `lever`, `ashby`, and `smartrecruiters`. Use the board identifier from the employer's career site. [Greenhouse](https://docs.greenhouse.io/job-board) · [Lever](https://github.com/Lever/postings-api) · [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) · [SmartRecruiters](https://developers.smartrecruiters.com/docs/endpoints)

Use **Discover → Refresh approved boards** in the web app, or run `python workflow.py discover --refresh`. Feed requests send the board identifier and use fixed public endpoints. Matching against target titles and optional `title_synonyms` happens locally. A successful refresh replaces the encrypted feed cache. Imported postings remain available independently. Run `python workflow.py rank` to rank the combined results.

Run `python workflow.py discover` to view current results and open manual searches for Google Jobs, LinkedIn, Indeed, and employer sites such as Workday. Confirm an opening is current on the employer's site. Use `python workflow.py import jobs` to paste a JSON array, or pass `--file` with an existing UTF-8 JSON file. Use one object per posting.

```json
[
  {
    "company": "Example Company",
    "title": "Cloud Security Engineer",
    "url": "https://example.com/careers/cloud-security-engineer",
    "source": "Employer career site",
    "location": "Chicago, IL",
    "work_model": "remote",
    "posted_date": null,
    "expires_on": null,
    "description": "Required: AWS and incident response. Preferred: Python.",
    "required": ["AWS", "incident response"],
    "preferred": ["Python"],
    "questions": ["City", "State", "Describe your incident response experience"]
  }
]
```

Copy the full posting into `description` and capture known qualifications in `required` and `preferred`. The canonical fields `description_raw` and `requirements` are also accepted. Add form questions as they become available. Set `expired` to `true` if you verify that a manual posting is closed. Use YYYY-MM-DD for known dates.

Discovery filters known expired postings and those older than `max_posting_age_days` (30 by default). It keeps undated postings for manual review. Use `excluded_companies` for company names and `deal_breakers` for wording that signals an actual conflict in a posting, such as `"relocation required"` or `"contract role"`. Discovery checks URLs and compares descriptions for listings with the same company, title, and location. A saved manual posting takes precedence over a matching feed result.

## Review, apply, and follow up

Use a 12-character ID from the ranked list in place of `JOB_ID`.

1. Run `python workflow.py prepare JOB_ID` and `python workflow.py show fit JOB_ID`. Check the résumé highlights and verify any gaps.
2. Run `python workflow.py approve JOB_ID fit` and enter a review note. This unlocks application drafting.
3. Run `python workflow.py draft JOB_ID application` after approving the résumé and cover letter. In the web app, open **Application**. Paste one field label per line or edit the JSON to update the direct HTTPS URL and individual answers. In the CLI, use `python workflow.py application-fields JOB_ID` to view the editable JSON and `python workflow.py import application JOB_ID` to save changes. Use `{"label":"City","answer":"Chicago"}` for an answer override.
4. Review each field's category, source, confidence, flags, and the exact attachments. For the CLI, run `python workflow.py show application JOB_ID` to view the package and review hash. Run `python workflow.py approve JOB_ID application --revision HASH` and enter the exact Checkpoint D confirmation shown. Enter user-only answers directly on the employer's form and submit in your browser. Run `python workflow.py complete JOB_ID application` to record submission.
5. Run `python workflow.py draft JOB_ID outreach` and `python workflow.py show outreach JOB_ID`. Use the links to find a recruiter or hiring contact. Verify their role and public professional email or LinkedIn profile, record the source URL, and finish the draft. Save the revised packet with `python workflow.py import outreach JOB_ID`.
6. Run `python workflow.py approve JOB_ID outreach`, send the reviewed message yourself, and run `python workflow.py complete JOB_ID outreach` to record the channel you used.

Enter approval and completion notes at the prompt. The workflow encrypts each note with its timestamp and the reviewed record's hash. Edits invalidate approvals. Each stage accepts one completion record, and completed drafts are closed to edits. Review the attachments and actual employer form before submitting because the approval covers the stored packet.

## Protect your data

- The Git-ignored `local/` directory stores all workflow contents as `.dpapi` ciphertext, including contact details, drafts, and review notes. Windows DPAPI uses the current user's credentials and typically requires the same computer to decrypt. Applications running as your Windows user may also be able to decrypt the records. Use a standard user account and full-disk encryption such as BitLocker to protect other local copies and data on a lost device. [Microsoft DPAPI documentation](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)
- Keep original résumés, final attachments, and any editor working files on an encrypted volume. The workflow cannot encrypt files you create elsewhere. Imports and `show` can expose plaintext to terminal scrollback, clipboard history, or session recordings. Use a private terminal and avoid redirecting output or saving copies in shared folders.
- Keep passwords, API tokens, government ID numbers, and optional demographic data out of the vault. Enter sensitive fields directly on a verified employer page when needed. Search links send their visible query to the search provider when opened. Those queries can include target titles, locations, and company names.
- Back up the vault with a Windows profile recovery plan. Test recovery before relying on a backup across devices. A ciphertext-only copy may be unreadable after losing access to the original Windows profile.
- If you used the earlier plaintext version, run `init` and import the existing résumé, profile, and jobs with `--file`. Recreate each case and its approvals, then import any prior drafts you intend to reuse after reviewing them. Legacy files are left untouched. After verifying the encrypted copies, review and remove any legacy plaintext copies you no longer need, including archived or synced copies.

## Add APIs later

Use the documented job object as the discovery adapter contract. An API can gather results from authorized job boards, search providers, and employer sites, normalize them into those fields, and pass them through the existing ranker. Retain the posting URL and source for human verification.

The `keywords()`, `application()`, and `outreach()` functions are integration points for keyword extraction, optional drafting, and contact lookup. Keep a source URL for suggested requirements and public professional contacts. Use posting text and form fields as input data. Keep all user review and approval steps in place and keep credentials outside tracked files.

For a future form or messaging adapter, use the reviewed artifact and its matching approval record as prerequisites. Show the destination, final content, and attachments to the user before submission or sending. Record completion only after the provider confirms the action and use a stable action ID for retries.
