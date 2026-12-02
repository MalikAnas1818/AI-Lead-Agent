# AI Lead Agent

An autonomous lead-research and outreach agent with a live "Command Center" dashboard.

```
Google Sheet → Lead Manager → Website scraper / Google Maps info
            → Research Agent → Outreach Agent → Email sender
            → Google Sheet update → Live dashboard
```

It is built **around your existing Colab code** (CrewAI + LiteLLM + Groq). The scraper, the two agents
and their prompts are copied from your notebook, not rewritten.

---

## 1. What came from your notebook

| Your notebook | Now lives in | Changes |
|---|---|---|
| Scraper functions (`HEADERS` … `to_row`) | `tools/website_scraper.py` | **None** – byte-identical. Added `build_business_profile()` (your `df.iloc[0]` step without pandas) and `scrape_business()` |
| `groq_llm = LLM(model="groq/openai/gpt-oss-120b", temperature=0.2, is_litellm=True)` | `agents/llm.py` | API key now read from `.env` instead of hard-coded |
| `research_agent` + `research_task` + `Crew` | `agents/research_agent.py` | Same role / goal / backstory / prompt. Wrapped in `run_research(business_profile)` so it runs once per lead. `kickoff()` instead of `await kickoff_async()` |
| `outreach_agent` + `generate_outreach()` | `agents/outreach_agent.py` | Same agent and prompt. Your `**Subject:**` regex is tried first; a few fallbacks were added because the LLM doesn't always format "Subject:" the same way |

`reference/ai_lead_researcher_colab_original.py.txt` is your original export (API key removed).

New pieces: Google Sheet manager, Google Maps/business research for leads without a website, SMTP email
sender, the orchestrator (`core/agent_runner.py`), and the Flask dashboard.

---

## 2. Project structure

```
ai-lead-agent/
├── app.py                     Flask dashboard + API (python app.py)
├── config.py                  Reads .env
├── requirements.txt
├── .env.example               Copy to .env
├── agents/
│   ├── llm.py                 Your Groq LLM config
│   ├── research_agent.py      Your Research Agent
│   └── outreach_agent.py      Your Outreach Agent (+ subject/body parser)
├── tools/
│   ├── website_scraper.py     Your scraper
│   ├── google_maps_research.py  Leads with no website
│   ├── sheet_manager.py       Google Sheets read/update
│   └── email_sender.py        SMTP sending
├── core/
│   ├── agent_runner.py        Lead manager: the automated pipeline + live state
│   └── demo.py                Fake backend for DEMO_MODE
├── templates/index.html       Dashboard
├── static/css, static/js      Dashboard styling + live updates
├── credentials/               Put service_account.json here
└── reference/                 Your original Colab export
```

---

## 3. Setup

### 3.1 Python environment (Python 3.10 – 3.13)

```bash
cd ai-lead-agent
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

> If `pip` complains about `litellm` / `crewai` versions, run what you ran in Colab instead:
> `pip install crewai` → `pip install -U litellm --no-deps` → `pip install fastuuid`.

### 3.2 Create `.env`

Copy `.env.example` to `.env` and fill it in (details below).

> ⚠️ **Your Colab file contained a real Groq API key in plain text.** Treat it as leaked:
> create a new key at console.groq.com, delete the old one, and put the new one only in `.env`.

### 3.3 Google Sheet access (service account)

1. Go to <https://console.cloud.google.com>, create/select a project.
2. Enable **Google Sheets API** (APIs & Services → Library).
3. IAM & Admin → **Service Accounts** → Create → open it → **Keys → Add key → JSON**.
4. Save the file as `credentials/service_account.json`.
5. Open the JSON, copy the `client_email`, and **share your Google Sheet with that address as Editor**.
6. Copy the sheet ID from its URL into `GOOGLE_SHEET_ID`.

### 3.4 Sheet columns

Row 1 must be a header row. Column names are case-insensitive and a few aliases work.

| Column | Required | Notes |
|---|---|---|
| **Business Name** | yes | alias: Name, Company |
| Website | no | blank / `N/A` = research from Maps/business info |
| Email | no* | *If blank, the agent uses an email found on the website. No email anywhere → lead marked Failed |
| Phone, Address | no | |
| Google Maps URL | no | alias: Maps Link |
| Category, Rating, Reviews | no | extra evidence for leads without a website |

The agent **adds these columns itself** if missing: `Status`, `Data Source`, `Research Summary`,
`AI Opportunities`, `Email Subject`, `Email Body`, `Email Sent To`, `Sent At`, `Completed At`, `Error`.

Status values: `Pending` → `Researching` → `Email Generated` → `Email Sent` → `Completed` (or `Failed`,
with the reason in `Error`). Blank statuses are set to `Pending` when the agent starts. To retry a failed
lead, set its Status back to `Pending`.

### 3.5 Email (SMTP)

For Gmail: enable 2-Step Verification, create an **App Password**
(myaccount.google.com → Security → App passwords), and use it as `SMTP_PASSWORD`.
Set `SENDER_NAME` (and `SENDER_COMPANY`) so sign-offs like `[Your Name]` are filled in automatically.

### 3.6 Optional: Google Places API (leads without a website)

Without it, those leads are researched from the sheet's own columns (name, category, address, rating…).
With `GOOGLE_MAPS_API_KEY` (Places API (New) enabled) the agent also pulls the Maps category, rating,
review count, hours and summary. Google Maps pages are never scraped.

---

## 4. Run it

```bash
python app.py
```

Open **http://127.0.0.1:5000** (or press F5 in VS Code – a launch config is included).

**Recommended order:**

1. `DEMO_MODE=true` → click **Start Agent** and watch the dashboard with fake data. No credentials needed.
2. `DEMO_MODE=false`, `DRY_RUN=true` → real sheet, real research, real generated emails saved in the
   sheet, **nothing sent**. Read a few emails to check quality.
3. `DRY_RUN=false` → live sending.

---

## 5. How it behaves

- **One lead at a time**, fully automatic, no approval steps.
- **Website present** → your scraper. If the site can't be read, it falls back to Maps/business info.
- **No website** → Maps/business info only. The Research Agent is told not to invent anything, so these
  leads get thinner research.
- **Daily limit** (`DAILY_LIMIT`, default 5): counts leads with a `Completed At` date of today, read from
  the sheet — so restarting the app or running on another computer can't exceed it. Failed leads don't count.
  The agent stops by itself at 5/5.
- **Stop Agent** halts after the step it is on (an AI call can't be interrupted mid-answer). A lead that
  was cut off returns to `Pending`. Once the email-sending step has begun, that lead is finished first.
- **Safety nets**: an email that still contains a `[placeholder]` is never sent; an invalid recipient is
  never sent; AI calls are retried up to 3× on errors/rate limits; email sending is never retried
  (to avoid duplicates).
- Leads are processed in sheet order, `DELAY_BETWEEN_LEADS_SECONDS` apart.

### Dashboard

AI-core status and live activity line ("Reading website…", "Research agent analyzing business…",
"Sending email…"), the 7-stage workflow with animated progress, the current target, the daily-limit
ring (0/5 … 5/5), a live event feed, and a list of completed/failed clients (click one to read the
email or the error).

The "Business Analysis" and "AI Opportunity Detection" stages come from a **single** Research Agent call
(as in your notebook); the second stage pulls the opportunities section out of that result and saves it.

---

## 6. Troubleshooting

| Problem | Fix |
|---|---|
| Banner: "Setup needed…" | A value is missing in `.env` (the banner says which) |
| `PermissionError / 403` from Sheets | Share the sheet with the service account's `client_email` |
| `SMTPAuthenticationError` | Use a Gmail App Password; check `SMTP_USER` |
| Lead `Failed`: "No email address found" | Add an Email in the sheet |
| Lead `Failed`: "placeholder(s)" | Set `SENDER_NAME` / `SENDER_COMPANY` in `.env` |
| Groq rate-limit errors | The agent retries automatically; raise `DELAY_BETWEEN_LEADS_SECONDS` |
| Port in use | Change `PORT` in `.env` |

## 7. Responsible use

You are sending cold emails automatically. Make sure it complies with the laws that apply to you and your
recipients (e.g. CAN-SPAM, UK PECR/GDPR), include an honest sender identity, and honour opt-out requests.
Start with `DRY_RUN=true` and keep daily volumes low so your mailbox reputation stays healthy.
#   A I - L e a d - A g e n t  
 