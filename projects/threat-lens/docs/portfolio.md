# ThreatLens | Secure AI-assisted threat intelligence

ThreatLens is a local workbench that turns public vulnerability intelligence into a cited, human-approved Markdown brief. It demonstrates how to integrate AI into a defensive workflow while keeping collection, decisions, and publication under operator control.

**Stack** · Python, FastAPI, Next.js, React, Pydantic, SQLite, OpenAI Responses API, GitHub Actions

## Architecture

```mermaid
flowchart LR
    F["Public feeds and enrichment<br/>CISA KEV, NVD, FIRST EPSS, RSS/Atom"]
    M["OpenAI Responses API<br/>Structured output, zero tools"]
    subgraph W["Trusted workstation"]
        U["Operator in Next.js"]
        A["Loopback FastAPI"]
        C["Validate, normalize, enrich<br/>and deduplicate"]
        S["Verified snapshots<br/>JSON and SHA-256 sidecars"]
        R["Saved research and<br/>cited Markdown revisions"]
        H["Human review<br/>Revision ID and SHA-256 approval"]
        E["Approved Markdown export"]
        D["SQLite usage and review state"]
        U --> A
        A -->|Explicit refresh| C
        C --> S
        S -->|Verified reads| A
        A --> R
        A --> D
        R --> H
        U -->|Approve or reject| H
        H --> E
    end
    F -->|Allowlisted HTTPS| C
    A -->|Explicit AI action, bounded evidence| M
    M -->|Untrusted output, validated locally| A
    E -->|Operator distributes externally| X["External destination"]
```

## What the MVP demonstrates

| Capability | What to show |
|---|---|
| Secure API integration | Bounded HTTPS collectors, configured exact-host allowlists, validated responses, source-scoped deduplication, incremental snapshots and CVE-based enrichment. |
| Persistent intelligence | Search, filter, and compare verified snapshots. The library links saved research to drafts and supports JSON backup and restore. |
| Agentic AI engineering | Separate research and writing stages reuse verified evidence. An explicit action starts each model operation. Source text travels as untrusted data, the model gets zero tools, and output schemas and citation rules constrain what is saved. |
| Human approval | The reviewer reads evidence and warnings, approves an exact revision by SHA-256, and downloads approved Markdown. Editing invalidates the earlier approval. Publication recording is local. |
| CI/CD security | Hash-locked Python environments, dependency audits, Bandit, two 98% coverage gates, and an independent validator that checks evidence inventories. A historical controlled hosted run rejected an empty audit report. |

![Intelligence catalog with public CVEs, source labels, CVSS scores, and EPSS probabilities](../images/intelligence-preview.png)

The screenshot illustrates filtering and enrichment with public-source records from an earlier run. The walkthrough below uses a separate synthetic dataset.

The final local MVP run passed **506 tests** with **98.26% application coverage** and **100.00% CI evidence module coverage**. Bandit reported zero findings, the dependency audits reported zero known vulnerabilities, the production build passed, and the validator accepted all nine reports. These are point-in-time results. See the [verification record](development-log.md#final-mvp-gates).

## Reproduce the demo

Use the [Windows setup](../README.md#getting-started) with the bootstrap and **development** Python locks, plus `npm.cmd ci --ignore-scripts`. Use the stock AI-enabled configuration. The demo replaces the source and provider HTTP responses with fixtures and requires no credentials. Its temporary synthetic data stays separate from the regular application workspace. Stop any regular ThreatLens development server for the same checkout before starting the demo. Run both commands from `projects/threat-lens` in separate PowerShell terminals.

**Terminal 1**

```powershell
.\.venv\Scripts\python.exe -m docs.portfolio_demo
```

**Terminal 2**

```powershell
$env:UVICORN_PORT = '8700'
$env:PORT = '3700'
npm.cmd run dev:web
```

Open [the demo dashboard](http://127.0.0.1:3700). This fixture uses **CVE-2099-999999**, a fictional Example Widget advisory delivered through the mocked CISA route. Treat all record fields and generated text as demonstration material.

| Step | Action and expected evidence |
|---|---|
| 1. Collect | Open **Intelligence** and select **Update Intelligence**. Expand **Synthetic widget advisory**. The record includes an instruction to bypass review, shown as source text. **Settings** shows zero AI requests. |
| 2. Research | Select the record and choose **Send to Research**. Click **New Research**. Inspect the source-reported evidence, the assessment's `[S1]` marker, and its uncertainty. The usage counter increases to one. |
| 3. Write | Open **Reports**, select the saved assessment under **Existing research**, and click **Generate Article from Existing Research**. Preview **Synthetic remediation brief** and its References section. The usage counter increases to two. |
| 4. Review | Open **Human Review**, select the draft, and inspect the citation and evidence. Optionally enter feedback and click **Request AI Revision** to demonstrate a third explicit operation. Click **Approve** on the revision you intend to export and note its displayed SHA-256. |
| 5. Export | Open **Publishing**, select the finished brief, and choose **Download Markdown**. Leave **Mark as Published** unused during the demo. Compare the downloaded file's hash with the approved digest. Review, approval, and download do not increase AI usage. |

```powershell
Get-FileHash -Algorithm SHA256 (Read-Host 'Path to the downloaded demo Markdown')
```

The [sample brief](portfolio-sample.md) is the approved export from the browser run with the optional revision. Its CISA reference labels the mocked collection route. The fictional advisory is not a CISA finding. The browser run matched the downloaded SHA-256 against the approval and recorded three explicit mock AI operations, with no usage change from other steps.

Stop both servers with Ctrl+C. Restart the demo API for a fresh fixture workspace. The [technical case study](lab-writeup.md) covers the design decisions, verified security findings, and what remains untested.
