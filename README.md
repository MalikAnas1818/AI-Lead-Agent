# 🤖 AI Lead Research & Outreach Agent

An AI-powered lead research and outreach system that automates the process of researching businesses, identifying AI/automation opportunities, generating personalized outreach emails, and sending them automatically.

The system is designed to turn a list of business leads into personalized outreach campaigns with minimal manual work.

---

## 🚀 What It Does

The AI Lead Agent automates the complete lead-to-outreach workflow:

**Google Sheets → Website Research → AI Business Analysis → AI Opportunity Detection → Personalized Email → Automated Sending → Google Sheets Update**

### Core Workflow

1. 📊 Reads pending leads from Google Sheets
2. 🌐 Scrapes and analyzes business websites
3. 🔎 Collects useful business information
4. 🧠 Uses an AI research agent to analyze the business
5. 💡 Identifies relevant AI and automation opportunities
6. ✍️ Generates a personalized outreach email
7. 📧 Sends the email automatically
8. 📋 Updates the lead status and results in Google Sheets
9. ⏱️ Applies a daily outreach limit
10. ☁️ Runs automatically through GitHub Actions

---

## ✨ Features

### 📊 Google Sheets Integration

The agent uses Google Sheets as the lead management system.

It can:

- Read pending leads
- Track lead status
- Save research results
- Save AI opportunities
- Save generated email content
- Record email recipients
- Record sending and completion times
- Record errors

---

### 🌐 Website Scraping

The system automatically analyzes business websites and extracts useful information such as:

- Business description
- Services
- Contact information
- Email addresses
- Phone numbers
- WhatsApp information
- Address
- Social media links
- Technology information
- Important website pages

The scraper can explore multiple relevant pages instead of relying only on the homepage.

---

### 🧠 AI Business Research

A CrewAI research agent analyzes the collected business information.

It looks for:

- Business summary
- Main services
- Online presence strengths
- Missing features
- Possible weaknesses
- AI opportunities
- Automation opportunities
- Evidence supporting important findings

The research agent is instructed not to invent information.

---

### 💡 AI Opportunity Detection

Instead of sending the same generic message to every business, the system looks for opportunities that are relevant to the individual business.

Possible opportunities may include:

- AI customer support
- Website chatbots
- WhatsApp automation
- Lead qualification
- Appointment booking
- FAQ assistants
- RAG knowledge-base assistants
- AI agents
- Workflow automation
- Customer communication automation

---

### ✍️ Personalized Outreach

The outreach agent uses the business research to create a personalized email.

The email focuses on:

- The specific business
- Real observations
- A relevant opportunity
- The potential business benefit
- A short call to action

The system avoids generic mass-email style messaging.

---

### 📧 Automated Email Sending

After the email is generated, the system can send it automatically using SMTP.

Gmail App Password authentication can be used instead of exposing the normal Gmail password.

The system also supports:

- Sender name
- Company name
- Reply-to email
- Phone number
- Automatic placeholder replacement

---

### 📋 Automatic Lead Tracking

The Google Sheet is automatically updated throughout the workflow.

Example statuses:

```text
Pending
Researching
Email Generated
Email Sent
Completed
Failed
Closed
```

This makes it easy to monitor the state of every lead.

---

### 🎛️ AI Command Center

The project includes a Flask-based dashboard for monitoring the agent.

The dashboard can show:

- Agent status
- Current lead
- Workflow steps
- Activity logs
- Completed leads
- Failed leads
- Daily statistics
- Current processing activity

---

### ⏱️ Daily Outreach Limit

The agent includes a daily processing limit.

Current GitHub Actions configuration:

```text
Daily Lead Limit: 10
```

This prevents the system from processing unlimited leads in a single run.

---

## 🏗️ Architecture

```text
                 ┌──────────────────┐
                 │   Google Sheets  │
                 │      Leads       │
                 └────────┬─────────┘
                          │
                          ▼
                 ┌──────────────────┐
                 │   Agent Runner   │
                 └────────┬─────────┘
                          │
                          ▼
                 ┌──────────────────┐
                 │ Website Scraper │
                 └────────┬─────────┘
                          │
                          ▼
                 ┌──────────────────┐
                 │ Business Research│
                 │    AI Agent      │
                 └────────┬─────────┘
                          │
                          ▼
                 ┌──────────────────┐
                 │ AI Opportunity   │
                 │    Detection     │
                 └────────┬─────────┘
                          │
                          ▼
                 ┌──────────────────┐
                 │ Outreach Agent   │
                 │ Personalized    │
                 │ Email Generation │
                 └────────┬─────────┘
                          │
                          ▼
                 ┌──────────────────┐
                 │   SMTP Sender    │
                 └────────┬─────────┘
                          │
                          ▼
                 ┌──────────────────┐
                 │  Google Sheets   │
                 │ Status Update    │
                 └──────────────────┘
```

---

## 🛠️ Tech Stack

### Programming

- Python
- Flask

### AI & Agents

- CrewAI
- Groq
- LLMs
- AI Agents

### Web Research

- Requests
- BeautifulSoup
- lxml
- Web scraping

### Data & Integration

- Google Sheets
- Google Service Account
- SMTP
- Gmail

### Automation

- GitHub Actions

---

## 📁 Project Structure

```text
AI-Lead-Agent/
│
├── agents/
│   ├── llm.py
│   ├── research_agent.py
│   └── outreach_agent.py
│
├── core/
│   ├── __init__.py
│   ├── agent_runner.py
│   └── demo.py
│
├── tools/
│   ├── __init__.py
│   ├── website_scraper.py
│   ├── google_maps_research.py
│   ├── sheet_manager.py
│   └── email_sender.py
│
├── templates/
│   └── index.html
│
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
│
├── reference/
│   └── ai_lead_researcher_colab_original.py.txt
│
├── .github/
│   └── workflows/
│       └── daily_agent.yml
│
├── app.py
├── config.py
├── run_agent.py
├── requirements.txt
├── .gitignore
└── README.md
```

---

## ⚙️ Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/MalikAnas1818/AI-Lead-Agent.git
cd AI-Lead-Agent
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Create `.env`

Create a `.env` file in the project root.

Example:

```env
GROQ_API_KEY=your_groq_api_key

LLM_MODEL=groq/openai/gpt-oss-120b
LLM_TEMPERATURE=0.2

GOOGLE_SHEET_ID=your_google_sheet_id
GOOGLE_WORKSHEET_NAME=

GOOGLE_CREDENTIALS_FILE=credentials/service_account.json

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_gmail_app_password

FROM_EMAIL=your_email@gmail.com
FROM_NAME=Solviq AI
REPLY_TO=your_email@gmail.com

SENDER_NAME=Muhammad Anis
SENDER_COMPANY=Solviq AI
SENDER_PHONE=your_phone_number

DAILY_LIMIT=10
DELAY_BETWEEN_LEADS_SECONDS=20

TIMEZONE=Asia/Karachi

DRY_RUN=false
DEMO_MODE=false
```

---

## 🔐 Google Service Account

The project uses a Google Service Account to access the Google Sheet.

Place the credentials file here:

```text
credentials/service_account.json
```

Make sure the Google Sheet is shared with the service account email.

**Never commit the credentials file to GitHub.**

---

## 📧 Gmail Setup

For Gmail SMTP, use a Gmail **App Password** instead of your normal Gmail password.

Configure:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_app_password
```

---

## ▶️ Run Locally

To start the Flask dashboard:

```bash
python app.py
```

Then open:

```text
http://127.0.0.1:5000
```

For the automated background agent:

```bash
python run_agent.py
```

---

## 🧪 Demo Mode

The project also supports demo mode for testing without sending real emails or making real API calls.

Set:

```env
DEMO_MODE=true
```

Then run:

```bash
python app.py
```

---

## ☁️ GitHub Actions Automation

The project can run automatically using GitHub Actions.

The workflow is configured to run every day at approximately:

```text
10:00 AM Pakistan Time
```

The workflow:

1. Starts a fresh Python environment
2. Installs dependencies
3. Creates the Google credentials file from GitHub Secrets
4. Loads API credentials securely
5. Runs the AI Lead Agent
6. Processes up to 10 leads
7. Updates the Google Sheet
8. Sends personalized emails

No local computer or VS Code session is required.

---

## 🔑 GitHub Secrets

The following secrets are used by GitHub Actions:

```text
GROQ_API_KEY
GOOGLE_SHEET_ID
GOOGLE_CREDENTIALS_JSON

SMTP_HOST
SMTP_PORT
SMTP_USER
SMTP_PASSWORD

FROM_EMAIL
FROM_NAME
REPLY_TO

SENDER_NAME
SENDER_COMPANY
SENDER_PHONE
```

Sensitive credentials are stored in GitHub Secrets and are not committed to the repository.

---

## 📊 Example Workflow

A typical lead moves through the following process:

```text
Pending
   ↓
Researching
   ↓
Website Scraped
   ↓
Business Analyzed
   ↓
AI Opportunity Identified
   ↓
Email Generated
   ↓
Email Sent
   ↓
Completed
```

If something fails:

```text
Researching
   ↓
Failed
```

The error is recorded in the Google Sheet.

---

## 🎯 Project Goal

The goal of this project is to build a practical AI agent that can perform a real business workflow with minimal manual intervention.

Instead of manually:

- Opening websites
- Researching businesses
- Finding opportunities
- Writing outreach emails
- Sending emails
- Updating spreadsheets

the AI agent performs the workflow automatically.

This project focuses on building **practical AI automation systems**, not just AI demonstrations.

---

## 🔮 Future Improvements

Planned improvements include:

- Better business research
- More advanced website analysis
- Improved personalization
- Google Maps research
- Lead scoring
- Email response detection
- Follow-up automation
- CRM integration
- More AI agents
- Better analytics
- Advanced campaign management
- Multi-channel outreach

---
## 🎥 Demo Video

Watch the AI Lead Research & Outreach Agent in action:

[▶️ Watch the Demo Video](./AI%20Lead%20Agent.mp4)

The demo shows the complete workflow, including lead research, website scraping, AI business analysis, personalized outreach generation, automated email sending, and Google Sheets updates.

## 👨‍💻 Author

**Muhammad Anis**

AI Engineer | Generative AI | AI Agents | Automation

Building practical AI systems that solve real business problems.

---

## ⭐ Project Status

🚧 **Actively evolving**

The system is functional and can currently automate lead research, AI analysis, personalized outreach, email sending, Google Sheets updates, and scheduled execution through GitHub Actions.
