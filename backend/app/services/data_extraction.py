import re
import logging
from typing import List, Dict, Any, Optional, Tuple
from app.schemas.document import (
    ExtractedTextBox,
    FieldResult,
    DynamicField,
    BillData,
    PassbookData,
)

logger = logging.getLogger(__name__)

# Comprehensive disallowed / table header keywords that must NEVER be extracted as values
DISALLOWED_WORDS = {
    "amount", "amounti", "amount1", "amounts", "total", "subtotal", "fees", "fee",
    "particulars", "particular", "description", "details", "item", "items", "sno", "slno", "srno",
    "balance", "paid", "dues", "rupees", "rs", "rs.", "inr", "tax", "gst", "cgst", "sgst", "igst",
    "rate", "qty", "quantity", "unit", "price", "words", "only", "net", "gross",
    "signature", "sign", "date", "dated", "time", "receipt", "bill", "invoice", "challan",
    "voucher", "cash", "cheque", "dd", "online", "student", "name", "customer", "course",
    "branch", "dept", "department", "sem", "semester", "year", "class", "standard", "sec",
    "section", "college", "school", "university", "institution", "remarks", "address",
    "phone", "mobile", "email", "verified", "authorized", "stamp", "seal", "copy",
    "original", "duplicate", "office", "parent", "father", "mother", "roll no", "reg no",
    "student id", "student name", "enrollment", "admission", "pay", "payment"
}

MONTH_REGEX_STR = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

DATE_RE_NUMERIC = re.compile(r"\b(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{2,4})\b")
DATE_RE_ISO = re.compile(r"\b(\d{4})[-/. ](\d{1,2})[-/. ](\d{1,2})\b")
DATE_RE_TEXTUAL_1 = re.compile(
    rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[-/\s]+({MONTH_REGEX_STR})[-/,\s]+(\d{{2,4}})\b",
    re.IGNORECASE,
)
DATE_RE_TEXTUAL_2 = re.compile(
    rf"\b({MONTH_REGEX_STR})[-/\s]+(\d{{1,2}})(?:st|nd|rd|th)?[-/,\s]+(\d{{2,4}})\b",
    re.IGNORECASE,
)


def is_table_header_or_disallowed(text: str) -> bool:
    """Checks if text matches common table column headers or form labels."""
    if not text:
        return True
    cleaned = re.sub(r"^[^\w]+|[^\w]+$", "", text.strip()).lower()
    if not cleaned:
        return True
    if cleaned in DISALLOWED_WORDS:
        return True
    for dw in DISALLOWED_WORDS:
        # Exact match or prefix match like "amount:" -> "amount"
        if cleaned == dw:
            return True
        # Check if text is just a combination of disallowed words e.g. "particulars amount"
        words = cleaned.split()
        if len(words) > 0 and all(w in DISALLOWED_WORDS for w in words):
            return True
    return False


def is_valid_roll_number(val: str) -> bool:
    """Validates that a candidate roll number or student ID is a genuine ID."""
    if not val:
        return False
    clean = re.sub(r"^[^\w]+|[^\w]+$", "", val.strip())
    if len(clean) < 2 or len(clean) > 25:
        return False
    clean_lower = clean.lower()

    if is_table_header_or_disallowed(clean_lower):
        return False

    # A genuine roll number or student ID almost always contains at least one digit
    # (e.g. 2024CS089, 1042, CS/24/01, REG-9910, 18BCE1042, 2101004)
    # Reject purely alphabetic words (like AMOUNT, PARTICULARS, FEES)
    if not re.search(r"\d", clean):
        return False

    # Disallow decimal amounts like 5000.00
    if re.match(r"^\d+\.\d{2}$", clean):
        return False

    # Disallow dates like 20/11/2026
    if parse_date_candidate(clean):
        return False

    return True


def is_valid_person_name(val: str) -> bool:
    """Validates that a candidate person name is plausible."""
    if not val:
        return False
    clean = re.sub(r"^[^\w]+|[^\w]+$", "", val.strip())
    if len(clean) < 2 or len(clean) > 40:
        return False
    clean_lower = clean.lower()

    if is_table_header_or_disallowed(clean_lower):
        return False

    # Names should be predominantly alphabetic
    letters = len(re.findall(r"[a-zA-Z]", clean))
    digits = len(re.findall(r"\d", clean))
    if letters < 2 or digits > 1:
        return False

    # Disallow words like "Amount", "Student", "Name", "Date"
    words = clean_lower.split()
    if any(w in DISALLOWED_WORDS for w in words):
        return False

    return True


def is_valid_identifier_code(val: str) -> bool:
    """Validates receipt, bill, or invoice numbers."""
    if not val:
        return False
    clean = re.sub(r"^[^\w]+|[^\w]+$", "", val.strip())
    if len(clean) < 2 or len(clean) > 30:
        return False
    clean_lower = clean.lower()

    if is_table_header_or_disallowed(clean_lower):
        return False

    # Must contain at least one digit or code syntax with hyphens/slashes
    if not re.search(r"\d", clean):
        return False

    # Disallow decimal amounts
    if re.match(r"^\d+\.\d{2}$", clean):
        return False

    # Disallow dates
    if parse_date_candidate(clean):
        return False

    return True


def parse_date_candidate(text: str) -> Optional[str]:
    """Robustly extracts and normalizes a calendar date from text.

    Handles spaced OCR separators ('23 / 11 / 2026', '23 - 11 - 2026', '23 . 11 . 2026'),
    textual months ('23rd Nov 2026', '23-Nov-2026', 'November 23, 2026'),
    2-digit years ('23/11/26'), and ISO formats ('2026-11-23').
    """
    if not text:
        return None

    # Step 1: Normalize spaces around delimiters (/ - . ,)
    # E.g., '23 / 11 / 2026' -> '23/11/2026', '23 - 11 - 2026' -> '23-11-2026'
    norm = re.sub(r"\s*([/\-.,])\s*", r"\1", text.strip())

    # Textual format 1: 23rd Nov 2026 or 23-Nov-2026
    m = DATE_RE_TEXTUAL_1.search(norm)
    if m:
        day, mon, yr = int(m.group(1)), m.group(2), int(m.group(3))
        if yr < 100:
            yr = 2000 + yr if yr <= 50 else 1900 + yr
        if 1 <= day <= 31 and 1990 <= yr <= 2050:
            return f"{day:02d} {mon.title()[:3]} {yr}"

    # Textual format 2: Nov 23, 2026 or November 23 2026
    m = DATE_RE_TEXTUAL_2.search(norm)
    if m:
        mon, day, yr = m.group(1), int(m.group(2)), int(m.group(3))
        if yr < 100:
            yr = 2000 + yr if yr <= 50 else 1900 + yr
        if 1 <= day <= 31 and 1990 <= yr <= 2050:
            return f"{day:02d} {mon.title()[:3]} {yr}"

    # ISO format: YYYY-MM-DD
    m = DATE_RE_ISO.search(norm)
    if m:
        yr, mo, da = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1990 <= yr <= 2050 and 1 <= mo <= 12 and 1 <= da <= 31:
            return f"{da:02d}/{mo:02d}/{yr:04d}"

    # Numeric format: DD/MM/YYYY, MM/DD/YYYY, DD-MM-YYYY, DD.MM.YYYY
    for m in DATE_RE_NUMERIC.finditer(norm):
        p1, p2, p3 = int(m.group(1)), int(m.group(2)), int(m.group(3))
        yr = p3
        if yr < 100:
            yr = 2000 + yr if yr <= 50 else 1900 + yr
        if 1990 <= yr <= 2050:
            if 1 <= p1 <= 31 and 1 <= p2 <= 12:
                return f"{p1:02d}/{p2:02d}/{yr:04d}"
            elif 1 <= p2 <= 31 and 1 <= p1 <= 12:
                return f"{p2:02d}/{p1:02d}/{yr:04d}"

    return None


class BoxHelper:
    """Helper for spatial queries on OCR bounding boxes."""

    @staticmethod
    def get_bounds(box: List[List[float]]) -> Tuple[float, float, float, float, float, float]:
        """Returns (min_x, min_y, max_x, max_y, width, height)."""
        xs = [pt[0] for pt in box]
        ys = [pt[1] for pt in box]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        return min_x, min_y, max_x, max_y, max_x - min_x, max_y - min_y

    @classmethod
    def find_adjacent_right(
        cls, target_idx: int, boxes: List[ExtractedTextBox], max_dx: float = 450.0
    ) -> Optional[ExtractedTextBox]:
        """Finds closest text box directly to the right on the same horizontal line."""
        target = boxes[target_idx]
        t_min_x, t_min_y, t_max_x, t_max_y, _, t_h = cls.get_bounds(target.box)
        t_cy = (t_min_y + t_max_y) / 2.0

        candidates = []
        for i, b in enumerate(boxes):
            if i == target_idx:
                continue
            b_min_x, b_min_y, b_max_x, b_max_y, _, b_h = cls.get_bounds(b.box)
            b_cy = (b_min_y + b_max_y) / 2.0

            if b_min_x >= t_max_x - 5:
                dx = b_min_x - t_max_x
                dy = abs(b_cy - t_cy)
                if dy <= max(t_h, b_h) * 0.9 and dx <= max_dx:
                    candidates.append((dx, b))

        if candidates:
            candidates.sort(key=lambda x: x[0])
            return candidates[0][1]
        return None

    @classmethod
    def find_adjacent_below(
        cls, target_idx: int, boxes: List[ExtractedTextBox], max_dy: float = 90.0
    ) -> Optional[ExtractedTextBox]:
        """Finds closest text box directly beneath target_idx."""
        target = boxes[target_idx]
        t_min_x, t_min_y, t_max_x, t_max_y, _, t_h = cls.get_bounds(target.box)
        t_cx = (t_min_x + t_max_x) / 2.0

        candidates = []
        for i, b in enumerate(boxes):
            if i == target_idx:
                continue
            b_min_x, b_min_y, b_max_x, b_max_y, _, b_h = cls.get_bounds(b.box)
            b_cx = (b_min_x + b_max_x) / 2.0

            if b_min_y >= t_min_y + t_h * 0.65:
                dy = b_min_y - t_max_y
                dx = abs(b_cx - t_cx)
                if dy <= max_dy and dx <= max(t_max_x - t_min_x, 250.0):
                    candidates.append((dy, b))

        if candidates:
            candidates.sort(key=lambda x: x[0])
            return candidates[0][1]
        return None


class BillExtractor:
    """Intelligent dynamic extractor for bills, fee receipts, and commercial invoices.

    Extracts details including Student Name, Fees Amount, College Name, Roll No,
    Course, Receipt No, Dates, and generic key-value pairs without forced static empty cards.
    """

    AMOUNT_PATTERN = re.compile(
        r"(?:(?:Rs\.?|INR|₹|\$|€|£)\s*)?([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})|[0-9]+(?:\.[0-9]{2})|[0-9]{3,7}(?:\.00)?)"
    )
    CURRENCY_PATTERN = re.compile(r"\b(INR|USD|EUR|GBP|Rs\.?|₹|\$|€|£)\b", re.IGNORECASE)

    @classmethod
    def extract(cls, boxes: List[ExtractedTextBox], raw_text: str) -> BillData:
        data = BillData()
        details: Dict[str, FieldResult] = {}
        dynamic_list: List[DynamicField] = []
        added_labels = set()

        alias_map = {
            "receipt_no": "receipt_number",
            "bill_no": "bill_number",
            "invoice_no": "bill_number",
            "date": "payment_date",
            "dated": "payment_date",
            "roll_no": "roll_number",
            "reg_no": "roll_number",
            "course": "course_branch",
            "branch": "course_branch",
            "student": "student_name",
            "student_name": "customer_name",
            "customer": "customer_name",
            "college_name": "vendor_name",
            "vendor": "vendor_name",
            "fees_amount": "total_amount",
        }

        def add_dynamic(key: str, label: str, value: Optional[str], conf: float, cat: str = "general"):
            if not value:
                return
            cleaned = value.strip(" :-\t\r\n")
            if not cleaned or cleaned.lower() in ("null", "none", "not detected"):
                return
            # Don't add if value itself is a table header
            if is_table_header_or_disallowed(cleaned) and key not in ("currency", "payment_mode"):
                return

            normalized_key = re.sub(r"[^a-zA-Z0-9_]", "", key.lower().replace(" ", "_"))
            canonical_key = alias_map.get(normalized_key, normalized_key)
            if normalized_key in added_labels or canonical_key in added_labels:
                return
            added_labels.add(normalized_key)
            added_labels.add(canonical_key)
            dynamic_list.append(DynamicField(
                key=normalized_key,
                label=label,
                value=cleaned,
                confidence=round(conf, 3),
                needs_review=conf < 0.72,
                category=cat
            ))
            details[normalized_key] = FieldResult(
                value=cleaned,
                confidence=round(conf, 3),
                needs_review=conf < 0.72,
                source_label=label
            )

        # 1. Institution / College / Vendor Name
        inst_name, inst_conf, is_college = cls._extract_institution_or_vendor(boxes)
        if inst_name:
            label = "College / Institute Name" if is_college else "Vendor / Organization Name"
            add_dynamic("college_name" if is_college else "vendor_name", label, inst_name, inst_conf, "institution")
            data.vendor_name = inst_name

        # 2. Student / Customer Name
        person_name, p_conf, is_student = cls._extract_student_or_customer(boxes)
        if person_name:
            label = "Student Name" if is_student else "Customer / Student Name"
            add_dynamic("student_name" if is_student else "customer_name", label, person_name, p_conf, "identity")
            data.customer_name = person_name

        # 3. Roll No / Student ID / Registration No
        roll_no, r_conf = cls._extract_roll_or_reg_number(boxes, raw_text)
        if roll_no:
            add_dynamic("roll_number", "Roll No / Student ID", roll_no, r_conf, "identity")

        # 4. Course / Branch / Department / Academic Year
        course, c_conf = cls._extract_course_or_branch(boxes)
        if course:
            add_dynamic("course_branch", "Course / Branch", course, c_conf, "academic")

        # 5. Fees Amount / Total Amount
        fee_amt, fee_conf, fee_label, tax_amt, tax_conf = cls._extract_amounts(boxes)
        if fee_amt:
            add_dynamic("fees_amount", fee_label, fee_amt, fee_conf, "financial")
            data.total_amount = fee_amt

        if tax_amt:
            add_dynamic("tax_amount", "Tax / GST Amount", tax_amt, tax_conf, "financial")
            data.tax_amount = tax_amt

        # 6. Receipt / Bill Number
        receipt_num, b_conf, is_receipt = cls._extract_receipt_or_bill_number(boxes, raw_text)
        if receipt_num:
            label = "Receipt Number" if is_receipt else "Bill / Invoice Number"
            add_dynamic("receipt_number" if is_receipt else "bill_number", label, receipt_num, b_conf, "meta")
            data.bill_number = receipt_num

        # 7. Payment Date / Date (Robust extraction)
        date_val, d_conf = cls._extract_date(boxes, raw_text)
        if date_val:
            add_dynamic("payment_date", "Payment / Bill Date", date_val, d_conf, "meta")
            data.date = date_val

        # 8. Payment Mode
        pmode, pm_conf = cls._extract_payment_mode(boxes, raw_text)
        if pmode:
            add_dynamic("payment_mode", "Payment Mode", pmode, pm_conf, "financial")

        # 9. Generic Key-Value Pair discovery from document text
        kv_pairs = cls._extract_generic_key_values(boxes)
        for k_label, v_text, k_conf in kv_pairs:
            add_dynamic(k_label, k_label, v_text, k_conf, "general")

        # 10. Currency
        curr_found = cls._extract_currency(boxes)
        if curr_found:
            add_dynamic("currency", "Currency", curr_found, 0.9, "financial")
            data.currency = curr_found

        data.dynamic_fields = dynamic_list
        data.fields_detail = details

        if len(dynamic_list) >= 3:
            data.processing_status = "completed"
        elif len(dynamic_list) >= 1:
            data.processing_status = "partial"
        else:
            data.processing_status = "warning"

        return data

    @classmethod
    def _extract_institution_or_vendor(cls, boxes: List[ExtractedTextBox]) -> Tuple[Optional[str], float, bool]:
        if not boxes:
            return None, 0.0, False

        college_keywords = ["college", "institute", "university", "academy", "school", "vidyalaya", "vidyapeeth", "polytechnic"]
        ignore_words = [
            "tax invoice", "invoice", "receipt", "fee receipt", "challan", "original",
            "duplicate", "cash receipt", "date", "bill", "student copy", "office copy"
        ]

        # First check top 35% of page for explicit College/Institute matches
        for b in boxes[:8]:
            text_lower = b.text.lower()
            if any(ck in text_lower for ck in college_keywords) and len(b.text.strip()) >= 3:
                return b.text.strip(), b.confidence, True

        # Otherwise pick the first prominent header text
        for b in boxes[:4]:
            t = b.text.strip()
            if len(t) >= 3 and not any(ign == t.lower() for ign in ignore_words):
                if not re.match(r"^[\d\W]+$", t) and not is_table_header_or_disallowed(t):
                    is_col = any(ck in t.lower() for ck in college_keywords)
                    return t, b.confidence, is_col

        return None, 0.0, False

    @classmethod
    def _extract_student_or_customer(cls, boxes: List[ExtractedTextBox]) -> Tuple[Optional[str], float, bool]:
        student_kws = ["student name", "name of student", "student's name", "candidate name", "candidate", "pupil name", "student:"]
        general_kws = ["customer name", "bill to", "billed to", "buyer name", "client name", "customer:", "name:"]

        # 1. Check for Student Name specifically
        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            for kw in student_kws:
                if kw in text_lower:
                    after = b.text[text_lower.find(kw) + len(kw):].strip(" :-#\t")
                    if is_valid_person_name(after):
                        return after, b.confidence, True
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r and is_valid_person_name(adj_r.text):
                        return adj_r.text.strip(" :-#\t"), min(b.confidence, adj_r.confidence), True
                    adj_b = BoxHelper.find_adjacent_below(i, boxes)
                    if adj_b and is_valid_person_name(adj_b.text):
                        return adj_b.text.strip(" :-#\t"), min(b.confidence, adj_b.confidence), True

        # 2. Check for general Name / Customer
        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            for kw in general_kws:
                if kw in text_lower:
                    after = b.text[text_lower.find(kw) + len(kw):].strip(" :-#\t")
                    if is_valid_person_name(after):
                        return after, b.confidence, False
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r and is_valid_person_name(adj_r.text):
                        return adj_r.text.strip(" :-#\t"), min(b.confidence, adj_r.confidence), False
                    adj_b = BoxHelper.find_adjacent_below(i, boxes)
                    if adj_b and is_valid_person_name(adj_b.text):
                        return adj_b.text.strip(" :-#\t"), min(b.confidence, adj_b.confidence), False

        return None, 0.0, False

    @classmethod
    def _extract_roll_or_reg_number(cls, boxes: List[ExtractedTextBox], raw_text: str) -> Tuple[Optional[str], float]:
        """Extracts Roll No, Student ID, or Registration No with strict rejection of table headers."""
        keywords = [
            "roll no", "roll number", "roll #", "reg no", "register no",
            "registration no", "student id", "student no", "enrollment no",
            "adm no", "admission no", "usn", "prn", "hall ticket", "ht no", "ht.no", "id no"
        ]
        pattern = re.compile(r"([A-Z0-9\-_/]{2,20})", re.IGNORECASE)

        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            for kw in keywords:
                if kw in text_lower:
                    # 1. Inline after keyword in the same box
                    after = text_lower.split(kw)[-1].strip(" :#-")
                    m = pattern.search(after)
                    if m and is_valid_roll_number(m.group(1)):
                        return m.group(1).upper(), b.confidence

                    # 2. Adjacent right box
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r:
                        # If adjacent right is just ':' or symbol, try the box to its right
                        val_to_check = adj_r.text.strip(" :#-")
                        m = pattern.search(val_to_check)
                        if m and is_valid_roll_number(m.group(1)):
                            return m.group(1).upper(), min(b.confidence, adj_r.confidence)

                    # 3. Adjacent below box (common in tables where header is 'Roll No' and value is below)
                    adj_b = BoxHelper.find_adjacent_below(i, boxes)
                    if adj_b:
                        val_to_check = adj_b.text.strip(" :#-")
                        m = pattern.search(val_to_check)
                        if m and is_valid_roll_number(m.group(1)):
                            return m.group(1).upper(), min(b.confidence, adj_b.confidence)

        # 4. Fallback search on raw text lines with regex
        raw_pattern = re.compile(
            r"(?:roll\s*(?:no|num|number|#)?|reg(?:istration)?\s*(?:no|#)?|student\s*id|adm(?:ission)?\s*no)\s*[:#-]?\s*([A-Z0-9\-_/]{2,20})",
            re.IGNORECASE,
        )
        for m in raw_pattern.finditer(raw_text):
            candidate = m.group(1).strip()
            if is_valid_roll_number(candidate):
                return candidate.upper(), 0.88

        return None, 0.0

    @classmethod
    def _extract_course_or_branch(cls, boxes: List[ExtractedTextBox]) -> Tuple[Optional[str], float]:
        keywords = ["course", "branch", "department", "degree", "class", "stream", "standard", "sem", "semester"]
        known_degrees = ["b.tech", "b.e", "m.tech", "b.sc", "m.sc", "b.com", "m.com", "bba", "mba", "bca", "mca", "mbbs", "diploma", "cse", "ece", "mech", "civil", "it"]

        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            for kw in keywords:
                if kw in text_lower:
                    after = b.text[text_lower.find(kw) + len(kw):].strip(" :-")
                    if len(after) >= 2 and not is_table_header_or_disallowed(after):
                        return after, b.confidence
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r and len(adj_r.text.strip(" :-")) >= 2 and not is_table_header_or_disallowed(adj_r.text):
                        return adj_r.text.strip(" :-"), min(b.confidence, adj_r.confidence)
                    adj_b = BoxHelper.find_adjacent_below(i, boxes)
                    if adj_b and len(adj_b.text.strip(" :-")) >= 2 and not is_table_header_or_disallowed(adj_b.text):
                        return adj_b.text.strip(" :-"), min(b.confidence, adj_b.confidence)

            # Match standalone degree name
            for deg in known_degrees:
                if re.search(r"\b" + re.escape(deg) + r"\b", text_lower):
                    if not is_table_header_or_disallowed(b.text):
                        return b.text.strip(), b.confidence

        return None, 0.0

    @classmethod
    def _extract_amounts(
        cls, boxes: List[ExtractedTextBox]
    ) -> Tuple[Optional[str], float, str, Optional[str], float]:
        total_fee_kws = [
            "grand total", "final total", "net total", "total payable",
            "fees amount", "total fee", "total fees", "total paid", "amount paid",
            "fees paid", "total amount", "net amount", "total:"
        ]
        sub_fee_kws = ["tuition fee", "college fee", "fee amount", "fee:", "amount:"]
        tax_kws = ["tax amount", "total tax", "cgst", "sgst", "igst", "vat", "gst", "tax:"]

        fee_val, fee_conf, fee_label = None, 0.0, "Total / Fees Amount"
        tax_val, tax_conf = None, 0.0

        # Pass 1: Look for explicit Total / Final Fees amount (skip subtotals)
        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            if "subtotal" in text_lower:
                continue
            for kw in total_fee_kws:
                if kw in text_lower:
                    after = text_lower.split(kw)[-1]
                    m = cls.AMOUNT_PATTERN.search(after)
                    if m:
                        fee_val, fee_conf = m.group(1).replace(",", ""), b.confidence
                        fee_label = "Fees Amount" if "fee" in kw else "Total Amount"
                        break
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r:
                        m = cls.AMOUNT_PATTERN.search(adj_r.text)
                        if m:
                            fee_val, fee_conf = m.group(1).replace(",", ""), min(b.confidence, adj_r.confidence)
                            fee_label = "Fees Amount" if "fee" in kw else "Total Amount"
                            break
                    adj_b = BoxHelper.find_adjacent_below(i, boxes)
                    if adj_b:
                        m = cls.AMOUNT_PATTERN.search(adj_b.text)
                        if m:
                            fee_val, fee_conf = m.group(1).replace(",", ""), min(b.confidence, adj_b.confidence)
                            fee_label = "Fees Amount" if "fee" in kw else "Total Amount"
                            break
            if fee_val:
                break

        # Pass 2: Look for sub fee or generic fee keyword if total not found
        if not fee_val:
            for i, b in enumerate(boxes):
                text_lower = b.text.lower()
                for kw in sub_fee_kws:
                    if kw in text_lower:
                        after = text_lower.split(kw)[-1]
                        m = cls.AMOUNT_PATTERN.search(after)
                        if m:
                            fee_val, fee_conf = m.group(1).replace(",", ""), b.confidence
                            fee_label = "Fees Amount"
                            break
                        adj_r = BoxHelper.find_adjacent_right(i, boxes)
                        if adj_r:
                            m = cls.AMOUNT_PATTERN.search(adj_r.text)
                            if m:
                                fee_val, fee_conf = m.group(1).replace(",", ""), min(b.confidence, adj_r.confidence)
                                fee_label = "Fees Amount"
                                break
                if fee_val:
                    break

        # Tax search
        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            if not tax_val:
                for kw in tax_kws:
                    if kw in text_lower:
                        after = text_lower.split(kw)[-1]
                        m = cls.AMOUNT_PATTERN.search(after)
                        if m:
                            tax_val, tax_conf = m.group(1).replace(",", ""), b.confidence
                            break
                        adj_r = BoxHelper.find_adjacent_right(i, boxes)
                        if adj_r:
                            m = cls.AMOUNT_PATTERN.search(adj_r.text)
                            if m:
                                tax_val, tax_conf = m.group(1).replace(",", ""), min(b.confidence, adj_r.confidence)
                                break

        # Fallback to numeric amount in bottom region
        if not fee_val and boxes:
            candidates = []
            max_y = max(BoxHelper.get_bounds(b.box)[3] for b in boxes)
            for b in boxes:
                _, min_y, _, _, _, _ = BoxHelper.get_bounds(b.box)
                if min_y >= max_y * 0.35:
                    # Ignore dates
                    if parse_date_candidate(b.text):
                        continue
                    m = cls.AMOUNT_PATTERN.search(b.text)
                    if m:
                        try:
                            clean_str = m.group(1).replace(",", "")
                            val = float(clean_str)
                            if val > 10:
                                candidates.append((val, clean_str, b.confidence))
                        except ValueError:
                            pass
            if candidates:
                candidates.sort(key=lambda x: x[0], reverse=True)
                fee_val = candidates[0][1]
                fee_conf = candidates[0][2] * 0.75

        return fee_val, fee_conf, fee_label, tax_val, tax_conf

    @classmethod
    def _extract_receipt_or_bill_number(
        cls, boxes: List[ExtractedTextBox], raw_text: str
    ) -> Tuple[Optional[str], float, bool]:
        receipt_kws = ["receipt no", "receipt #", "fee receipt no", "receipt number", "challan no", "voucher no"]
        bill_kws = ["invoice no", "invoice #", "bill no", "bill #", "inv no", "inv #", "invoice number"]
        pattern = re.compile(r"([A-Z0-9\-_/]{2,25})", re.IGNORECASE)

        # 1. Receipt Check
        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            for kw in receipt_kws:
                if kw in text_lower:
                    after = text_lower.split(kw)[-1].strip(" :#-")
                    m = pattern.search(after)
                    if m and is_valid_identifier_code(m.group(1)):
                        return m.group(1).upper(), b.confidence, True
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r:
                        m = pattern.search(adj_r.text.strip(" :#"))
                        if m and is_valid_identifier_code(m.group(1)):
                            return m.group(1).upper(), min(b.confidence, adj_r.confidence), True
                    adj_b = BoxHelper.find_adjacent_below(i, boxes)
                    if adj_b:
                        m = pattern.search(adj_b.text.strip(" :#"))
                        if m and is_valid_identifier_code(m.group(1)):
                            return m.group(1).upper(), min(b.confidence, adj_b.confidence), True

        # 2. Bill / Invoice Check
        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            for kw in bill_kws:
                if kw in text_lower:
                    after = text_lower.split(kw)[-1].strip(" :#-")
                    m = pattern.search(after)
                    if m and is_valid_identifier_code(m.group(1)):
                        return m.group(1).upper(), b.confidence, False
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r:
                        m = pattern.search(adj_r.text.strip(" :#"))
                        if m and is_valid_identifier_code(m.group(1)):
                            return m.group(1).upper(), min(b.confidence, adj_r.confidence), False
                    adj_b = BoxHelper.find_adjacent_below(i, boxes)
                    if adj_b:
                        m = pattern.search(adj_b.text.strip(" :#"))
                        if m and is_valid_identifier_code(m.group(1)):
                            return m.group(1).upper(), min(b.confidence, adj_b.confidence), False

        return None, 0.0, False

    @classmethod
    def _extract_date(cls, boxes: List[ExtractedTextBox], raw_text: str) -> Tuple[Optional[str], float]:
        """Robust multi-pass date extractor supporting spaced OCR punctuation, textual months, and ISO dates."""
        date_keywords = [
            "date", "dated", "dt:", "dt.", "d.o.p", "receipt date", "payment date",
            "bill date", "invoice date", "challan date", "txn date", "issue date",
            "date of issue", "admission date", "txn dt"
        ]

        # Pass 1: Proximity search around explicit Date labels
        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            if any(kw in text_lower for kw in date_keywords):
                # 1.1 Check inline inside same box
                d = parse_date_candidate(b.text)
                if d:
                    return d, b.confidence

                # 1.2 Check adjacent right box
                adj_r = BoxHelper.find_adjacent_right(i, boxes)
                if adj_r:
                    d = parse_date_candidate(adj_r.text)
                    if d:
                        return d, min(b.confidence, adj_r.confidence)

                # 1.3 Check adjacent below box
                adj_b = BoxHelper.find_adjacent_below(i, boxes)
                if adj_b:
                    d = parse_date_candidate(adj_b.text)
                    if d:
                        return d, min(b.confidence, adj_b.confidence)

        # Pass 2: Search across all detected bounding boxes
        for b in boxes:
            d = parse_date_candidate(b.text)
            if d:
                return d, b.confidence

        # Pass 3: Search within raw text lines
        d = parse_date_candidate(raw_text)
        if d:
            return d, 0.85

        return None, 0.0

    @classmethod
    def _extract_payment_mode(cls, boxes: List[ExtractedTextBox], raw_text: str) -> Tuple[Optional[str], float]:
        raw_upper = raw_text.upper()
        modes = ["CASH", "CHEQUE", "DEMAND DRAFT", "DD", "ONLINE", "UPI", "NET BANKING", "NEFT", "RTGS", "DEBIT CARD", "CREDIT CARD"]
        for m in modes:
            if re.search(r"\b" + re.escape(m) + r"\b", raw_upper):
                return m.title(), 0.9

        keywords = ["payment mode", "mode:", "paid by", "payment type"]
        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            for kw in keywords:
                if kw in text_lower:
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r and len(adj_r.text.strip()) >= 2 and not is_table_header_or_disallowed(adj_r.text):
                        return adj_r.text.strip(" :-"), min(b.confidence, adj_r.confidence)
        return None, 0.0

    @classmethod
    def _extract_currency(cls, boxes: List[ExtractedTextBox]) -> Optional[str]:
        for b in boxes:
            m = cls.CURRENCY_PATTERN.search(b.text)
            if m:
                c = m.group(1).upper()
                if c in ("RS", "RS.", "₹"):
                    return "INR"
                elif c == "$":
                    return "USD"
                elif c == "€":
                    return "EUR"
                elif c == "£":
                    return "GBP"
                return c
        return "INR"

    @classmethod
    def _extract_generic_key_values(cls, boxes: List[ExtractedTextBox]) -> List[Tuple[str, str, float]]:
        """Parses lines and adjacent boxes for any Key: Value pairs present on the document."""
        discovered: List[Tuple[str, str, float]] = []
        seen = set()

        # 1. Inline colon/dash separator: "Label : Value"
        for b in boxes:
            line = b.text.strip()
            if ":" in line:
                parts = line.split(":", 1)
                k = parts[0].strip(" -#\t")
                v = parts[1].strip(" -#\t")
                if 2 <= len(k) <= 30 and len(v) >= 1 and not re.match(r"^[\d\W]+$", k):
                    if not is_table_header_or_disallowed(v) and not is_table_header_or_disallowed(k):
                        k_clean = k.title()
                        if k_clean.lower() not in seen:
                            seen.add(k_clean.lower())
                            discovered.append((k_clean, v, b.confidence))

        # 2. Adjacent right: [Label:] [Value]
        for i, b in enumerate(boxes):
            t = b.text.strip()
            if t.endswith(":") and 2 <= len(t) <= 30:
                k = t.rstrip(":").strip()
                if not re.match(r"^[\d\W]+$", k) and not is_table_header_or_disallowed(k):
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r and len(adj_r.text.strip()) >= 1:
                        v = adj_r.text.strip(" :-")
                        if not is_table_header_or_disallowed(v):
                            k_clean = k.title()
                            if k_clean.lower() not in seen:
                                seen.add(k_clean.lower())
                                discovered.append((k_clean, v, min(b.confidence, adj_r.confidence)))

        return discovered


class PassbookExtractor:
    """Extracts dynamic and structured fields from Bank Passbooks."""

    IFSC_PATTERN = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
    ACCOUNT_PATTERN = re.compile(r"\b([0-9]{9,18})\b")

    KNOWN_BANKS = [
        "State Bank of India", "SBI", "HDFC Bank", "ICICI Bank", "Punjab National Bank", "PNB",
        "Bank of Baroda", "Canara Bank", "Union Bank of India", "Axis Bank", "Bank of India",
        "Indian Bank", "Central Bank of India", "Kotak Mahindra Bank", "IndusInd Bank",
        "Yes Bank", "Federal Bank", "IDBI Bank", "UCO Bank", "Indian Overseas Bank"
    ]

    @classmethod
    def extract(cls, boxes: List[ExtractedTextBox], raw_text: str) -> PassbookData:
        data = PassbookData()
        details: Dict[str, FieldResult] = {}
        dynamic_list: List[DynamicField] = []
        added_labels = set()

        def add_dynamic(key: str, label: str, value: Optional[str], conf: float, cat: str = "general"):
            if not value:
                return
            cleaned = value.strip(" :-\t\r\n")
            if not cleaned or cleaned.lower() in ("null", "none"):
                return
            if is_table_header_or_disallowed(cleaned) and key not in ("account_type",):
                return
            norm_key = re.sub(r"[^a-zA-Z0-9_]", "", key.lower().replace(" ", "_"))
            if norm_key in added_labels:
                return
            added_labels.add(norm_key)
            dynamic_list.append(DynamicField(
                key=norm_key,
                label=label,
                value=cleaned,
                confidence=round(conf, 3),
                needs_review=conf < 0.72,
                category=cat
            ))
            details[norm_key] = FieldResult(
                value=cleaned,
                confidence=round(conf, 3),
                needs_review=conf < 0.72,
                source_label=label
            )

        # 1. Bank Name
        bank, b_conf = cls._extract_bank_name(boxes, raw_text)
        if bank:
            add_dynamic("bank_name", "Bank Name", bank, b_conf, "institution")
            data.bank_name = bank

        # 2. Account Holder Name
        name, n_conf = cls._extract_holder_name(boxes)
        if name:
            add_dynamic("account_holder_name", "Account Holder Name", name, n_conf, "identity")
            data.account_holder_name = name

        # 3. Account Number
        acc_num, a_conf = cls._extract_account_number(boxes, raw_text)
        if acc_num:
            add_dynamic("account_number", "Account Number", acc_num, a_conf, "financial")
            data.account_number = acc_num

        # 4. IFSC Code
        ifsc, i_conf = cls._extract_ifsc(boxes, raw_text)
        if ifsc:
            add_dynamic("ifsc_code", "IFSC Code", ifsc, i_conf, "financial")
            data.ifsc_code = ifsc

        # 5. Branch Name
        branch, br_conf = cls._extract_branch(boxes)
        if branch:
            add_dynamic("branch_name", "Branch Name", branch, br_conf, "institution")
            data.branch_name = branch

        # 6. Account Type
        acc_type, at_conf = cls._extract_account_type(boxes, raw_text)
        if acc_type:
            add_dynamic("account_type", "Account Type", acc_type, at_conf, "financial")
            data.account_type = acc_type

        # 7. Additional key-value pairs (CIF, Phone, etc.)
        for b in boxes:
            line = b.text.strip()
            if ":" in line:
                parts = line.split(":", 1)
                k = parts[0].strip(" -#\t")
                v = parts[1].strip(" -#\t")
                if 2 <= len(k) <= 25 and len(v) >= 1 and not re.match(r"^[\d\W]+$", k):
                    if not is_table_header_or_disallowed(v) and not is_table_header_or_disallowed(k):
                        add_dynamic(k, k.title(), v, b.confidence, "general")

        data.dynamic_fields = dynamic_list
        data.fields_detail = details

        if len(dynamic_list) >= 2:
            data.processing_status = "completed"
        elif len(dynamic_list) >= 1:
            data.processing_status = "partial"
        else:
            data.processing_status = "warning"

        return data

    @classmethod
    def _extract_bank_name(cls, boxes: List[ExtractedTextBox], raw_text: str) -> Tuple[Optional[str], float]:
        raw_upper = raw_text.upper()
        for bank in cls.KNOWN_BANKS:
            if bank.upper() in raw_upper:
                return bank, 0.95

        for b in boxes:
            if "bank" in b.text.lower():
                return b.text.strip(), b.confidence
        return None, 0.0

    @classmethod
    def _extract_account_number(
        cls, boxes: List[ExtractedTextBox], raw_text: str
    ) -> Tuple[Optional[str], float]:
        keywords = ["account no", "a/c no", "ac no", "account number", "a/c number", "account:", "a/c:"]

        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            for kw in keywords:
                if kw in text_lower:
                    after = b.text[text_lower.find(kw) + len(kw):]
                    m = cls.ACCOUNT_PATTERN.search(after)
                    if m:
                        return m.group(1), b.confidence
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r:
                        m = cls.ACCOUNT_PATTERN.search(adj_r.text)
                        if m:
                            return m.group(1), min(b.confidence, adj_r.confidence)
                    adj_b = BoxHelper.find_adjacent_below(i, boxes)
                    if adj_b:
                        m = cls.ACCOUNT_PATTERN.search(adj_b.text)
                        if m:
                            return m.group(1), min(b.confidence, adj_b.confidence)

        for b in boxes:
            m = cls.ACCOUNT_PATTERN.search(b.text)
            if m:
                return m.group(1), b.confidence * 0.75
        return None, 0.0

    @classmethod
    def _extract_ifsc(cls, boxes: List[ExtractedTextBox], raw_text: str) -> Tuple[Optional[str], float]:
        for i, b in enumerate(boxes):
            if "ifsc" in b.text.lower():
                m = cls.IFSC_PATTERN.search(b.text.upper())
                if m:
                    return m.group(0), b.confidence
                adj_r = BoxHelper.find_adjacent_right(i, boxes)
                if adj_r:
                    m = cls.IFSC_PATTERN.search(adj_r.text.upper())
                    if m:
                        return m.group(0), min(b.confidence, adj_r.confidence)
                adj_b = BoxHelper.find_adjacent_below(i, boxes)
                if adj_b:
                    m = cls.IFSC_PATTERN.search(adj_b.text.upper())
                    if m:
                        return m.group(0), min(b.confidence, adj_b.confidence)

        for b in boxes:
            m = cls.IFSC_PATTERN.search(b.text.upper())
            if m:
                return m.group(0), b.confidence
            # Space-tolerant IFSC check: ABCD 0 123456
            clean_t = b.text.upper().replace(" ", "")
            m = cls.IFSC_PATTERN.search(clean_t)
            if m:
                return m.group(0), b.confidence * 0.9
        return None, 0.0

    @classmethod
    def _extract_holder_name(cls, boxes: List[ExtractedTextBox]) -> Tuple[Optional[str], float]:
        keywords = ["account holder", "holder name", "name:", "mr.", "mrs.", "ms.", "shri", "smt", "cust name"]
        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            for kw in keywords:
                if kw in text_lower:
                    after = b.text[text_lower.find(kw) + len(kw):].strip(" :-")
                    if is_valid_person_name(after):
                        return after, b.confidence
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r and is_valid_person_name(adj_r.text):
                        return adj_r.text.strip(" :-"), min(b.confidence, adj_r.confidence)
                    adj_b = BoxHelper.find_adjacent_below(i, boxes)
                    if adj_b and is_valid_person_name(adj_b.text):
                        return adj_b.text.strip(" :-"), min(b.confidence, adj_b.confidence)
        return None, 0.0

    @classmethod
    def _extract_branch(cls, boxes: List[ExtractedTextBox]) -> Tuple[Optional[str], float]:
        keywords = ["branch name", "branch:", "br:", "branch code", "branch"]
        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            for kw in keywords:
                if kw in text_lower:
                    after = b.text[text_lower.find(kw) + len(kw):].strip(" :-")
                    if len(after) >= 3 and not is_table_header_or_disallowed(after):
                        return after, b.confidence
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r and len(adj_r.text) >= 3 and not is_table_header_or_disallowed(adj_r.text):
                        return adj_r.text.strip(" :-"), min(b.confidence, adj_r.confidence)
                    adj_b = BoxHelper.find_adjacent_below(i, boxes)
                    if adj_b and len(adj_b.text) >= 3 and not is_table_header_or_disallowed(adj_b.text):
                        return adj_b.text.strip(" :-"), min(b.confidence, adj_b.confidence)
        return None, 0.0

    @classmethod
    def _extract_account_type(cls, boxes: List[ExtractedTextBox], raw_text: str) -> Tuple[Optional[str], float]:
        raw_upper = raw_text.upper()
        if "SAVINGS" in raw_upper or "SB A/C" in raw_upper or "SAVING" in raw_upper:
            return "Savings", 0.9
        if "CURRENT" in raw_upper or "CA A/C" in raw_upper:
            return "Current", 0.9

        keywords = ["account type", "a/c type", "scheme:"]
        for i, b in enumerate(boxes):
            text_lower = b.text.lower()
            for kw in keywords:
                if kw in text_lower:
                    adj_r = BoxHelper.find_adjacent_right(i, boxes)
                    if adj_r:
                        return adj_r.text.strip(" :-"), min(b.confidence, adj_r.confidence)
        return "Savings", 0.6
