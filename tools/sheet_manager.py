"""
Google Sheets access (gspread + service account).

Reads leads, keeps the Status column up to date and stores the results.
Column names are matched case-insensitively and a few aliases are accepted
(e.g. "Name" / "Business Name", "Maps URL" / "Google Maps URL").
Missing result columns are added to the header row automatically.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

import config
STATUS_PENDING = "Pending"
STATUS_RESEARCHING = "Researching"
STATUS_EMAIL_GENERATED = "Email Generated"
STATUS_EMAIL_SENT = "Email Sent"
STATUS_COMPLETED = "Completed"
STATUS_FAILED = "Failed"
STATUS_CLOSED = "Closed"
ALL_STATUSES = [STATUS_PENDING, STATUS_RESEARCHING, STATUS_EMAIL_GENERATED,
                STATUS_EMAIL_SENT, STATUS_COMPLETED, STATUS_FAILED, STATUS_CLOSED]

# canonical field -> accepted header names (lower-case)
INPUT_ALIASES = {
    "business_name": ["business name", "name", "company", "company name", "business"],
    "website": ["website", "website url", "url", "site", "web"],
    "email": ["email", "e-mail", "email address"],
    "phone": ["phone", "phone number", "telephone", "mobile", "tel"],
    "address": ["address", "location", "full address"],
    "google_maps_url": ["google maps url", "google maps", "google maps link", "maps url", "maps link", "map url"],
    "category": ["category", "business type", "type", "industry"],
    "rating": ["rating", "stars", "google rating"],
    "reviews": ["reviews", "review count", "reviews count", "total reviews"],
}
# result columns written by the agent (created if missing)
RESULT_COLUMNS = [
    "Status", "Data Source", "Research Summary", "AI Opportunities",
    "Email Subject", "Email Body", "Email Sent To", "Sent At", "Completed At", "Error",
]
EMPTY_VALUES = {"", "n/a", "na", "none", "null", "-", "--", "no website", "no email", "not available"}
CELL_LIMIT = 45000  # Google Sheets cell limit is 50,000 characters


def _a1(row, col):
    """(2, 3) -> 'C2'  (pure helper; ws.cell() would cost an API call)."""
    letters = ""
    while col:
        col, rem = divmod(col - 1, 26)
        letters = chr(65 + rem) + letters
    return f"{letters}{row}"


def clean_value(v):
    v = "" if v is None else str(v).strip()
    return "" if v.lower() in EMPTY_VALUES else v


def _norm(h):
    return " ".join(str(h).strip().lower().split())


def now_str():
    return datetime.now(ZoneInfo(config.TIMEZONE)).strftime("%Y-%m-%d %H:%M:%S")


def today_str():
    return datetime.now(ZoneInfo(config.TIMEZONE)).strftime("%Y-%m-%d")


class SheetManager:
    def __init__(self):
        import gspread
        from google.oauth2.service_account import Credentials

        creds = Credentials.from_service_account_file(
            config.GOOGLE_CREDENTIALS_FILE,
            scopes=["https://www.googleapis.com/auth/spreadsheets"],
        )
        self._gspread = gspread
        client = gspread.authorize(creds)
        book = client.open_by_key(config.GOOGLE_SHEET_ID)
        self.ws = book.worksheet(config.GOOGLE_WORKSHEET_NAME) if config.GOOGLE_WORKSHEET_NAME else book.sheet1
        self.cols = {}          # canonical/result name -> 1-based column index
        self._ensure_columns()

    # ------------------------------------------------------------------ header
    def _ensure_columns(self):
        header = self.ws.row_values(1)
        if not header:
            raise RuntimeError("The sheet has no header row (row 1 must contain column names).")
        norm = [_norm(h) for h in header]

        for field, aliases in INPUT_ALIASES.items():
            for a in aliases:
                if a in norm:
                    self.cols[field] = norm.index(a) + 1
                    break
        if "business_name" not in self.cols:
            raise RuntimeError("Sheet needs a \"Business Name\" column.")

        new_headers = []
        for col in RESULT_COLUMNS:
            key = _norm(col)
            if key in norm:
                self.cols[col] = norm.index(key) + 1
            else:
                new_headers.append(col)
        if new_headers:
            start = len(header) + 1
            if start + len(new_headers) - 1 > self.ws.col_count:
                self.ws.add_cols(start + len(new_headers) - 1 - self.ws.col_count)
            self.ws.update(
                range_name=_a1(1, start),
                values=[new_headers],
                value_input_option="RAW",
            )
            for i, col in enumerate(new_headers):
                self.cols[col] = start + i
        self.cols["status"] = self.cols["Status"]

    # ------------------------------------------------------------------ reading
    def _read_rows(self):
        values = self.ws.get_all_values()
        rows = []

        for i, raw in enumerate(values[1:], start=2):

            def get(col_idx):
                return raw[col_idx - 1] if col_idx and col_idx - 1 < len(raw) else ""

            lead = {"row": i}

            # Input fields
            for field in INPUT_ALIASES:
                lead[field] = clean_value(get(self.cols.get(field)))

            # Current status
            lead["status"] = (get(self.cols["Status"]) or "").strip()

            # Saved progress / results
            lead["data_source"] = clean_value(get(self.cols.get("Data Source")))
            lead["research_summary"] = clean_value(get(self.cols.get("Research Summary")))
            lead["ai_opportunities"] = clean_value(get(self.cols.get("AI Opportunities")))
            lead["email_subject"] = clean_value(get(self.cols.get("Email Subject")))
            lead["email_body"] = clean_value(get(self.cols.get("Email Body")))
            lead["email_sent_to"] = clean_value(get(self.cols.get("Email Sent To")))
            lead["sent_at"] = (get(self.cols.get("Sent At")) or "").strip()
            lead["completed_at"] = (get(self.cols.get("Completed At")) or "").strip()
            lead["error"] = clean_value(get(self.cols.get("Error")))

            rows.append(lead)

        return rows
    
    def prepare_queue(self):
        """Write Pending into blank Status cells of real lead rows. Returns status counts."""
        rows = self._read_rows()
        updates = [r for r in rows if r["business_name"] and not r["status"]]
        if updates:
            col = self.cols["Status"]
            self.ws.batch_update(
                [{"range": _a1(r["row"], col), "values": [[STATUS_PENDING]]} for r in updates],
                value_input_option="RAW",
            )
            for r in updates:
                r["status"] = STATUS_PENDING
        return self._counts(rows)

    def next_pending(self):
        for r in self._read_rows():
            if r["business_name"] and r["status"].lower() in ("", "pending" , "failed"):
                return r
        return None

    def counts(self):
        return self._counts(self._read_rows())

    @staticmethod
    def _counts(rows):
        out = {s: 0 for s in ALL_STATUSES}
        for r in rows:
            if not r["business_name"]:
                continue
            st = r["status"] or STATUS_PENDING
            for s in ALL_STATUSES:
                if st.lower() == s.lower():
                    out[s] += 1
        return out

    def count_completed_today(self):
        today = today_str()
        return sum(1 for r in self._read_rows() if r["completed_at"].startswith(today))

    # ------------------------------------------------------------------ writing
    def update(self, row, **fields):
        """update(row, Status="Researching", Error="") - keys are result-column names."""
        data = []
        for name, value in fields.items():
            col = self.cols.get(name)
            if not col:
                continue
            value = "" if value is None else str(value)
            data.append({"range": _a1(row, col), "values": [[value[:CELL_LIMIT]]]})
        if data:
            self.ws.batch_update(data, value_input_option="RAW")

    def set_status(self, row, status, error=""):
        self.update(row, Status=status, Error=error)
