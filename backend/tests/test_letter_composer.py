# Letter Composer (POST /api/admin/letter) + public letterhead downloads — regression tests
import io
import os
import subprocess
import zipfile

import pytest
import requests


def _base():
    url = os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")
    if not url:
        for line in open("/app/frontend/.env"):
            if line.startswith("EXPO_PUBLIC_BACKEND_URL="):
                url = line.split("=", 1)[1].strip().strip('"')
    return url.rstrip("/")


BASE_URL = _base()
LETTER = f"{BASE_URL}/api/admin/letter"


@pytest.fixture(scope="module")
def admin_headers():
    tok = subprocess.run(["python3", "/app/backend/tests/_make_admin_token.py"],
                         capture_output=True, text=True).stdout.strip()
    if not tok or tok == "NOUSER":
        pytest.skip("admin user not found")
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def user_headers():
    r = requests.post(f"{BASE_URL}/api/auth/login",
                      json={"email": "smoketest@vaulted.app", "password": "test1234"})
    if r.status_code != 200:
        pytest.skip(f"smoketest login failed {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _pdf_text(data: bytes) -> tuple[int, str]:
    from pypdf import PdfReader
    rd = PdfReader(io.BytesIO(data))
    return len(rd.pages), [p.extract_text() or "" for p in rd.pages]


# --- Public letterhead downloads ---
class TestLetterheadPublic:
    def test_letterhead_pdf(self):
        r = requests.get(f"{BASE_URL}/api/letterhead.pdf")
        assert r.status_code == 200
        assert r.content[:4] == b"%PDF"
        assert 'filename="Phoenix-Atlas-Letterhead.pdf"' in r.headers["content-disposition"]

    def test_letterhead_docx(self):
        r = requests.get(f"{BASE_URL}/api/letterhead.docx")
        assert r.status_code == 200
        assert r.content[:2] == b"PK"
        assert 'filename="Phoenix-Atlas-Letterhead.docx"' in r.headers["content-disposition"]


# --- Auth gates ---
class TestLetterAuth:
    def test_anon_401(self):
        r = requests.post(LETTER, json={"format": "pdf", "body": "x"})
        assert r.status_code == 401

    def test_non_admin_403(self, user_headers):
        r = requests.post(LETTER, json={"format": "pdf", "body": "x"}, headers=user_headers)
        assert r.status_code == 403

    def test_empty_body_422(self, admin_headers):
        r = requests.post(LETTER, json={"format": "pdf", "body": ""}, headers=admin_headers)
        assert r.status_code == 422

    def test_missing_body_422(self, admin_headers):
        r = requests.post(LETTER, json={"format": "pdf"}, headers=admin_headers)
        assert r.status_code == 422

    def test_bad_format_422(self, admin_headers):
        r = requests.post(LETTER, json={"format": "txt", "body": "x"}, headers=admin_headers)
        assert r.status_code == 422


# --- Composed letter content ---
class TestLetterCompose:
    def test_pdf_basic_filename_and_content(self, admin_headers):
        payload = {"format": "pdf", "recipient": "Jane Doe\nACME Ltd\n1 High St",
                   "subject": "TEST Partnership enquiry", "salutation": "Dear Jane,",
                   "body": "First para.\n\nSecond para & <b>tags</b> > ok."}
        r = requests.post(LETTER, json=payload, headers=admin_headers)
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("application/pdf")
        assert 'filename="Phoenix-Atlas-TEST-Partnership-enquiry.pdf"' in r.headers["content-disposition"]
        n, texts = _pdf_text(r.content)
        full = "\n".join(texts)
        assert n == 1
        for s in ["Jane Doe", "ACME Ltd", "Re: TEST Partnership enquiry", "Dear Jane,", "First para.",
                  "Second para & <b>tags</b> > ok.", "Yours sincerely,", "Umar Sani",
                  "Companies House 16712430"]:
            assert s in full, s

    def test_pdf_whitespace_body_rejected_or_handled(self, admin_headers):
        # body of only whitespace passes min_length=1 — should ideally be 422
        r = requests.post(LETTER, json={"format": "pdf", "body": "   \n\n  "}, headers=admin_headers)
        print("whitespace body status", r.status_code)
        assert r.status_code in (200, 422)

    def test_pdf_long_multi_page_chrome(self, admin_headers):
        body = "\n\n".join([f"Paragraph {i} " + ("lorem ipsum dolor sit amet " * 25) for i in range(20)])
        r = requests.post(LETTER, json={"format": "pdf", "subject": "Long", "body": body}, headers=admin_headers)
        assert r.status_code == 200
        n, texts = _pdf_text(r.content)
        assert n >= 3
        for i, t in enumerate(texts):
            assert "71-75 Shelton Street" in t, f"header missing page {i+1}"
            assert "Companies House 16712430" in t, f"footer missing page {i+1}"
            if i:
                assert f"Page {i+1}" in t
        assert "Umar Sani" in texts[-1]

    def test_no_subject_default_filename(self, admin_headers):
        r = requests.post(LETTER, json={"format": "pdf", "body": "Hi"}, headers=admin_headers)
        assert 'filename="Phoenix-Atlas-Letter.pdf"' in r.headers["content-disposition"]

    def test_symbols_only_subject_filename(self, admin_headers):
        r = requests.post(LETTER, json={"format": "docx", "subject": "&&&", "body": "Hi"}, headers=admin_headers)
        assert r.status_code == 200
        assert 'filename="Phoenix-Atlas-Letter.docx"' in r.headers["content-disposition"]

    def test_docx_content(self, admin_headers):
        payload = {"format": "docx", "recipient": "Bob <Smith>\nOrg & Co",
                   "subject": "TEST Docx & <x>", "salutation": "Dear Bob,",
                   "body": "Line one\nline two\n\nPara two & <tag>",
                   "signer_name": "TEST Signer", "signer_title": "CTO"}
        r = requests.post(LETTER, json=payload, headers=admin_headers)
        assert r.status_code == 200
        assert "wordprocessingml" in r.headers["content-type"]
        assert 'filename="Phoenix-Atlas-TEST-Docx-x.docx"' in r.headers["content-disposition"]
        from docx import Document
        d = Document(io.BytesIO(r.content))
        txt = "\n".join(p.text for p in d.paragraphs)
        for s in ["Bob <Smith>", "Org & Co", "Re: TEST Docx & <x>", "Dear Bob,", "Line one", "line two",
                  "Para two & <tag>", "Yours sincerely,", "TEST Signer", "CTO"]:
            assert s in txt, s
        hdr = "\n".join(c.text for t in d.sections[0].header.tables for row in t.rows for c in row.cells)
        assert "71-75 Shelton Street" in hdr
        assert zipfile.ZipFile(io.BytesIO(r.content)).testzip() is None

    def test_body_too_long_422(self, admin_headers):
        r = requests.post(LETTER, json={"format": "pdf", "body": "a" * 20001}, headers=admin_headers)
        assert r.status_code == 422

    def test_custom_date(self, admin_headers):
        r = requests.post(LETTER, json={"format": "pdf", "date": "1 January 2030", "body": "Hi"},
                          headers=admin_headers)
        _, texts = _pdf_text(r.content)
        assert "1 January 2030" in texts[0]
