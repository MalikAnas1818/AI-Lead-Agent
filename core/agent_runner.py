"""
Lead Manager / orchestrator
===========================
Runs the whole automated flow in a background thread:

  Google Sheet -> Lead Manager -> Website scraper (or Maps research) -> Research Agent
  -> Outreach Agent -> Email Sender -> Google Sheet update -> live dashboard state

No manual approval between steps. Stops automatically after DAILY_LIMIT successful clients,
or when Stop is pressed (the agent finishes the step it is on, then halts).
"""
import copy
import re
import threading
import time
from types import SimpleNamespace
from urllib.parse import urlparse

import config
from tools import email_sender
from tools import sheet_manager as sm

STEPS = [
    ("lead", "Lead"),
    ("research", "Website / Maps Research"),
    ("analysis", "Business Analysis"),
    ("opportunity", "AI Opportunity Detection"),
    ("outreach", "Personalized Outreach"),
    ("email", "Email Sending"),
    ("completed", "Completed"),
]

JUNK_EMAIL_PARTS = ("sentry", "wixpress", "noreply", "no-reply", "donotreply",
                    "example.", "u003e", "@2x", "your@", "name@", "email@")
MAX_LOGS = 400
MAX_COMPLETED = 50


class StopRequested(Exception):
    pass


class LeadError(Exception):
    """A problem with one lead (not with the whole agent)."""


# --------------------------------------------------------------------------- helpers
def pick_recipient(sheet_email, scraped_emails, website):
    """Sheet email first; otherwise the best email found on the website."""
    for tok in re.split(r"[,;\s]+", sheet_email or ""):
        if email_sender.is_valid_email(tok):
            return tok.strip()
    site = website or ""
    host = urlparse(site if "//" in site else "//" + site).netloc.lower().replace("www.", "")
    cands = [e for e in (scraped_emails or [])
             if email_sender.is_valid_email(e) and not any(j in e.lower() for j in JUNK_EMAIL_PARTS)]
    same = [e for e in cands if host and e.lower().endswith(host)]
    return (same or cands or [None])[0]


def merge_sheet_into_profile(profile, lead):
    """Fill EMPTY profile fields with what the sheet already knows (never overwrite scraped data)."""
    def fill(key, value):
        if value and not profile.get(key):
            profile[key] = value

    fill("business_type", lead.get("category"))
    fill("email", lead.get("email"))
    fill("phone", lead.get("phone"))
    fill("address", lead.get("address"))
    for key, value in (("google_maps_url", lead.get("google_maps_url")),
                       ("google_rating", lead.get("rating")),
                       ("google_review_count", lead.get("reviews"))):
        if value and key not in profile:
            profile[key] = value
    return profile


_OPP_START = re.compile(r"ai\s*/?\s*(?:&\s*)?(?:automation\s+)?opportunit", re.I)
_EVIDENCE = re.compile(r"^[\s#*>\d.\-]*evidence\b", re.I)


def extract_opportunities(research_text):
    """Pull the 'AI/Automation Opportunities' section out of the research output."""
    lines = (research_text or "").splitlines()
    start = next((i for i, l in enumerate(lines) if len(l) < 120 and _OPP_START.search(l)), None)
    if start is None:
        return ""
    end = next((j for j in range(start + 1, len(lines)) if _EVIDENCE.match(lines[j])), len(lines))
    return "\n".join(lines[start:end]).strip()


# --------------------------------------------------------------------------- dependencies
def real_deps():
    """Imported lazily so the dashboard starts even before crewai is installed."""
    from agents.outreach_agent import generate_outreach, parse_email
    from agents.research_agent import run_research
    from tools.email_sender import send_email
    from tools.google_maps_research import research_from_maps
    from tools.sheet_manager import SheetManager
    from tools.website_scraper import scrape_business

    def outreach(profile, research):
        subject, body = parse_email(generate_outreach(profile, research))
        if not body:
            raise LeadError("Outreach agent returned an empty email")
        if not subject:
            subject = f"Quick idea for {profile.get('business_name') or 'your business'}"
        return subject, body

    return SimpleNamespace(sheet=SheetManager, scrape=scrape_business, maps=research_from_maps,
                           research=run_research, outreach=outreach, send=send_email)


# --------------------------------------------------------------------------- runner
class AgentRunner:
    def __init__(self, deps_factory=None):
        self._lock = threading.RLock()
        self._thread = None
        self._stop = threading.Event()
        self._log_id = 0
        self._deps_factory = deps_factory
        self._state = {
            "status": "idle",
            "message": "Agent is idle. Press Start Agent to begin.",
            "dry_run": config.DRY_RUN,
            "demo": config.DEMO_MODE,
            "daily": {"sent": 0, "limit": config.DAILY_LIMIT, "failed": 0},
            "current": None,
            "steps": self._blank_steps(),
            "activity": "Standing by",
            "logs": [],
            "completed": [],
            "queue": {},
            "started_at": None,
        }

    # ------------------------------------------------------------ public API
    def snapshot(self, after=0):
        with self._lock:
            snap = copy.deepcopy(self._state)
        snap["logs"] = [l for l in snap["logs"] if l["id"] > after]
        snap["server_time"] = time.time()
        return snap

    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        with self._lock:
            if self.is_running():
                return False, "Agent is already running."
            issues = config.config_issues()
            if issues:
                return False, "Setup incomplete: " + "; ".join(issues)
            self._stop.clear()
            self._state.update(status="running", message="Agent started.", started_at=time.time(),
                               current=None, steps=self._blank_steps(), activity="Booting agent...")
            self._state["daily"]["failed"] = 0
            self._thread = threading.Thread(target=self._run, name="agent-runner", daemon=True)
            self._thread.start()
        self._log("info", "Agent started" + (" (DRY RUN - emails will not be sent)" if config.DRY_RUN else ""))
        return True, "Agent started."

    def stop(self):
        with self._lock:
            if not self.is_running():
                return False, "Agent is not running."
            self._stop.set()
            self._state.update(status="stopping", message="Stopping after the current step...")
            self._state["activity"] = "Stop requested - finishing the current step..."
        self._log("warn", "Stop requested - the agent will halt after the current step")
        return True, "Stopping..."

    # ------------------------------------------------------------ state helpers
    @staticmethod
    def _blank_steps():
        return [{"key": k, "label": l, "state": "pending"} for k, l in STEPS]

    def _set(self, **kw):
        with self._lock:
            self._state.update(kw)

    def _log(self, level, msg):
        with self._lock:
            self._log_id += 1
            cur = self._state["current"]
            self._state["logs"].append({"id": self._log_id, "ts": time.time(), "level": level,
                                        "msg": msg, "lead": cur["business_name"] if cur else None})
            del self._state["logs"][:-MAX_LOGS]

    def _say(self, text):
        """Current activity line shown big on the dashboard (also written to the feed)."""
        self._set(activity=text)
        self._log("agent", text)

    def _step(self, key, state):
        with self._lock:
            for s in self._state["steps"]:
                if s["key"] == key:
                    s["state"] = state

    def _step_reset(self):
        with self._lock:
            self._state["steps"] = self._blank_steps()

    def _active_step(self):
        with self._lock:
            return next((s["key"] for s in self._state["steps"] if s["state"] == "active"), None)

    def _check_stop(self):
        if self._stop.is_set():
            raise StopRequested()

    def _retry(self, fn, what, tries=3, delays=(15, 45)):
        for attempt in range(tries):
            self._check_stop()
            try:
                return fn()
            except Exception as e:  # noqa: BLE001 - retry on any LLM/network error
                if attempt == tries - 1:
                    raise
                wait = delays[min(attempt, len(delays) - 1)]
                self._log("warn", f"{what} failed ({type(e).__name__}: {str(e)[:140]}). Retrying in {wait}s...")
                if self._stop.wait(wait):
                    raise StopRequested()

    # ------------------------------------------------------------ main loop
    def _run(self):
        try:
            deps = (self._deps_factory or real_deps)()
            self._say("Connecting to Google Sheet...")
            sheet = deps.sheet()
            counts = sheet.prepare_queue()
            sent = sheet.count_completed_today()
            with self._lock:
                self._state["queue"] = counts
                self._state["daily"].update(sent=sent, limit=config.DAILY_LIMIT)
            self._log("ok", f"Sheet connected. {counts.get(sm.STATUS_PENDING, 0)} pending lead(s). "
                            f"{sent}/{config.DAILY_LIMIT} already completed today.")

            while True:
                if self._stop.is_set():
                    break
                if self._state["daily"]["sent"] >= config.DAILY_LIMIT:
                    self._finish("limit_reached",
                                 f"Daily limit reached ({config.DAILY_LIMIT}/{config.DAILY_LIMIT}). "
                                 "Agent stopped automatically.", "ok")
                    return
                self._say("Looking for the next lead...")
                lead = sheet.next_pending()
                if not lead:
                    self._finish("finished", "No pending leads left in the sheet.", "info")
                    return

                outcome = self._process_lead(lead, deps, sheet)
                with self._lock:
                    if outcome == "success":
                        self._state["daily"]["sent"] += 1
                    elif outcome == "failed":
                        self._state["daily"]["failed"] += 1
                try:
                    self._set(queue=sheet.counts())
                except Exception:  # noqa: BLE001
                    pass

                if outcome == "stopped" or self._stop.is_set():
                    break
                if self._state["daily"]["sent"] >= config.DAILY_LIMIT:
                    continue  # top of the loop reports the limit
                self._set(current=None, activity="Cooling down before the next lead...")
                self._step_reset()
                if self._stop.wait(config.DELAY_BETWEEN_LEADS_SECONDS):
                    break

            self._finish("stopped", "Agent stopped.", "warn")
        except Exception as e:  # noqa: BLE001
            self._finish("error", f"Agent error: {type(e).__name__}: {e}", "err")

    def _finish(self, status, message, level):
        self._set(status=status, message=message, activity=message, current=None)
        self._log(level, message)

    # ------------------------------------------------------------ one lead
    def _process_lead(self, lead, deps, sheet):
        name, row, website = lead["business_name"], lead["row"], lead["website"]

        saved_research = lead.get("research_summary", "").strip()
        saved_opportunities = lead.get("ai_opportunities", "").strip()
        saved_subject = lead.get("email_subject", "").strip()
        saved_body = lead.get("email_body", "").strip()
        saved_recipient = lead.get("email_sent_to", "").strip()

        mode = "website" if website else "maps"

        record = {
            "business_name": name,
            "email": "",
            "subject": "",
            "body": "",
            "status": "failed",
            "error": "",
            "source": "",
            "time": time.time(),
            "row": row,
        }

        with self._lock:
            self._state["steps"] = self._blank_steps()
            self._state["current"] = {
                "business_name": name,
                "website": website,
                "email": lead["email"],
                "mode": mode,
                "row": row,
                "started_at": time.time(),
                "source": "",
            }

        try:
            # ------------------------------------------------------------
            # 1. Lead
            # ------------------------------------------------------------
            self._step("lead", "active")
            self._say(f"Picked up lead: {name}")

            sheet.set_status(row, sm.STATUS_RESEARCHING)

            self._step("lead", "done")
            self._check_stop()

            # ------------------------------------------------------------
            # RESUME CHECK
            # ------------------------------------------------------------
            # If email was already generated before, do NOT scrape/research again.
            if saved_body and saved_subject:
                self._log("ok", "Saved email found. Resuming from email sending.")

                recipient = saved_recipient or lead.get("email", "").strip()
                source = lead.get("data_source", "") or "Previously saved research"

                if not recipient and website:
                    self._say("Recovering recipient email from website...")

                    try:
                        recovery_profile, recovery_raw = deps.scrape(website)

                        recipient = pick_recipient(
                            lead.get("email", ""),
                            recovery_raw.get("emails", []),
                            website,
                        )

                    except Exception as e:
                        self._log(
                            "warn",
                            f"Could not recover email from website: {type(e).__name__}: {e}",
                        )
                        recipient = None

                    if recipient:
                        sheet.update(
                            row,
                            **{
                                "Email Sent To": recipient,
                                "Error": "",
                            },
                        )
                        self._log("ok", f"Recipient email recovered: {recipient}")

                if not recipient:
                    raise LeadError(
                        "Saved email exists but recipient email could not be recovered from the website."
                    )

                subject = saved_subject
                body = saved_body

                with self._lock:
                    self._state["current"]["email"] = recipient
                    self._state["current"]["source"] = source

                record.update(
                    email=recipient,
                    subject=subject,
                    body=body,
                    source=source,
                )

                self._step("research", "done")
                self._step("analysis", "done")
                self._step("opportunity", "done")
                self._step("outreach", "done")

            else:
                # --------------------------------------------------------
                # 2. Website / Maps research
                # --------------------------------------------------------
                self._step("research", "active")

                profile, raw, source = None, {}, ""

                if website:
                    self._say("Reading website...")

                    try:
                        profile, raw = deps.scrape(website)
                    except Exception as e:
                        profile, raw = None, {
                            "error": f"{type(e).__name__}: {e}"
                        }

                    if profile:
                        self._say("Extracting business information...")

                        pages = len(raw.get("pages_scraped", []))
                        source = (
                            f"Website scrape ({pages} page"
                            f"{'s' if pages != 1 else ''})"
                        )

                        merge_sheet_into_profile(profile, lead)

                    else:
                        self._log(
                            "warn",
                            f"Website not readable "
                            f"({raw.get('error', 'unknown error')}). "
                            "Falling back to Google Maps / business info."
                        )

                if profile is None:
                    self._say(
                        "Researching business from Google Maps information..."
                    )

                    profile, note = deps.maps(lead)
                    source = f"Maps/business info ({note})"

                with self._lock:
                    self._state["current"]["source"] = source

                recipient = pick_recipient(
                    lead["email"],
                    raw.get("emails"),
                    website,
                )

                if not recipient:
                    sheet.set_status(
                        row,
                        sm.STATUS_CLOSED,
                        error="No email address found on the sheet or website."
                    )
                    self._log(
                        "warn",
                        f"{name}: No email address found. Lead closed and skipped."
                    )
                    self._say(f"Lead closed: {name}")
                    record["status"] = "closed"
                    record["error"] = "No email address found on the sheet or website."
                    record["time"] = time.time()
                    self._add_completed(record)
                    self._step("research", "failed")
                    return "closed"

                with self._lock:
                    self._state["current"]["email"] = recipient

                record.update(
                    email=recipient,
                    source=source,
                )
                sheet.update(row, **{"Email Sent To": recipient})

                self._log(
                    "info",
                    f"Data source: {source}. Recipient: {recipient}"
                )

                self._step("research", "done")
                self._check_stop()

                # --------------------------------------------------------
                # 3. Business analysis
                # --------------------------------------------------------
                if saved_research:
                    self._say("Saved research found. Skipping research agent.")

                    research_text = saved_research

                    self._step("analysis", "done")

                else:
                    self._step("analysis", "active")

                    self._say(
                        "Research agent analyzing business..."
                    )

                    research_text = self._retry(
                        lambda: deps.research(profile),
                        "Research agent"
                    )

                    self._step("analysis", "done")
                    self._check_stop()

                # --------------------------------------------------------
                # 4. AI opportunities
                # --------------------------------------------------------
                if saved_research and saved_opportunities:
                    self._step("opportunity", "done")

                    opportunities = saved_opportunities

                else:
                    self._step("opportunity", "active")

                    self._say("Finding AI opportunities...")

                    opportunities = extract_opportunities(
                        research_text
                    )

                    sheet.update(
                        row,
                        **{
                            "Data Source": source,
                            "Research Summary": research_text,
                            "AI Opportunities": opportunities,
                        },
                    )

                    self._log(
                        "ok",
                        "Research saved to the sheet"
                    )

                    self._step("opportunity", "done")
                    self._check_stop()

                # --------------------------------------------------------
                # 5. Personalized outreach
                # --------------------------------------------------------
                if saved_subject and saved_body:
                    subject = saved_subject
                    body = saved_body

                    self._step("outreach", "done")

                    self._log(
                        "ok",
                        "Saved outreach email found. Skipping outreach agent."
                    )

                else:
                    self._step("outreach", "active")

                    self._say(
                        "Generating personalized outreach..."
                    )

                    subject, body = self._retry(
                        lambda: deps.outreach(
                            profile,
                            research_text
                        ),
                        "Outreach agent"
                    )

                    subject = email_sender.fill_placeholders(subject)
                    body = email_sender.fill_placeholders(body)

                    left = email_sender.find_placeholders(
                        subject + "\n" + body
                    )

                    if left:
                        raise LeadError(
                            f"Email still contains placeholder(s) "
                            f"{left[:3]} - set SENDER_NAME / "
                            "SENDER_COMPANY in .env. Email was NOT sent."
                        )

                    sheet.update(
                        row,
                        **{
                            "Status": sm.STATUS_EMAIL_GENERATED,
                            "Email Subject": subject,
                            "Email Body": body,
                        },
                    )

                    self._log(
                        "ok",
                        f'Email generated: "{subject}"'
                    )

                    self._step("outreach", "done")
                    self._check_stop()

                record.update(
                    subject=subject,
                    body=body,
                )

            # ------------------------------------------------------------
            # 6. Send email
            # ------------------------------------------------------------
            self._step("email", "active")

            self._say("Sending email...")

            recipient = record["email"] or saved_recipient or lead["email"]

            if not recipient:
                raise LeadError("No recipient email available.")

            info = deps.send(
                recipient,
                subject,
                body
            )

            self._step("email", "done")

            # ------------------------------------------------------------
            # 7. Completed
            # ------------------------------------------------------------
            self._step("completed", "active")

            try:
                if info.get("dry_run"):
                    sheet.update(
                        row,
                        **{
                            "Status": sm.STATUS_EMAIL_GENERATED,
                            "Error": "DRY RUN - not sent",
                        },
                    )

                    record["status"] = "dry_run"

                    self._log(
                        "warn",
                        f"DRY RUN: email to {recipient} was NOT sent"
                    )

                else:
                    ts = sm.now_str()

                    sheet.update(
                        row,
                        **{
                            "Status": sm.STATUS_EMAIL_SENT,
                            "Email Sent To": recipient,
                            "Sent At": ts,
                            "Error": "",
                        },
                    )

                    sheet.update(
                        row,
                        **{
                            "Status": sm.STATUS_COMPLETED,
                            "Completed At": ts,
                        },
                    )

                    record["status"] = "sent"

                    self._log(
                        "ok",
                        f"Email sent to {recipient}"
                    )

            except Exception as e:
                record["status"] = "sent"

                self._log(
                    "warn",
                    f"Email was sent but the sheet update failed: {e}"
                )

            self._step("completed", "done")

            self._say("Lead completed.")

            record["time"] = time.time()

            self._add_completed(record)

            return "success"

        except StopRequested:
            try:
                sheet.set_status(
                    row,
                    sm.STATUS_PENDING
                )
            except Exception:
                pass

            self._log(
                "warn",
                f"Stopped before finishing {name}. "
                "Lead returned to Pending."
            )

            self._step_reset()

            return "stopped"

        except Exception as e:
            msg = (
                str(e)
                if isinstance(e, LeadError)
                else f"{type(e).__name__}: {e}"
            )

            active = self._active_step()

            if active:
                self._step(
                    active,
                    "failed"
                )

            self._log(
                "err",
                f"{name}: {msg}"
            )

            try:
                sheet.set_status(
                    row,
                    sm.STATUS_FAILED,
                    error=msg[:500]
                )
            except Exception:
                pass

            record.update(
                status="failed",
                error=msg,
                time=time.time()
            )

            self._add_completed(record)

            self._say(
                f"Lead failed: {name}"
            )

            return "failed"

    def _add_completed(self, record):
        with self._lock:
            self._state["completed"].insert(0, record)
            del self._state["completed"][MAX_COMPLETED:]
