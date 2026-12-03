import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "data-privacy-governance" / "scripts" / "pii_scan.py"

sys.path.insert(0, str(SCRIPT.parent))
import pii_scan  # noqa: E402


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)


@pytest.fixture
def csv_file(tmp_path):
    p = tmp_path / "customers.csv"
    p.write_text(
        "customer_id,email,phone,card,signup_date,amount,notes,ip,dob,first_name\n"
        "1,jane.doe@example.com,+44 20 7946 0958,4111 1111 1111 1111,2026-11-17 10:00:00,1234567.89,"
        "call 555-123-4567,192.168.1.10,1990-01-02,Jane\n"
        "2,bob@test.org,(555) 123-4567,5500000000000004,2026-11-18,12.5,"
        "IBAN GB82 WEST 1234 5698 7654 32,10.0.0.1,1985-05-05,Bob\n"
        "3,,,,2026-11-19,7,SSN 123-45-6789,,,\n"
    )
    return p


def test_validators():
    assert pii_scan.luhn_ok("4111111111111111")
    assert not pii_scan.luhn_ok("4111111111111112")
    assert pii_scan.iban_ok("GB82 WEST 1234 5698 7654 32")
    assert not pii_scan.iban_ok("GB00 WEST 1234 5698 7654 32")
    assert pii_scan.card_ok("5500 0000 0000 0004")
    assert not pii_scan.card_ok("0000000000000000")


def test_phone_rejects_dates_amounts_and_ids():
    assert pii_scan.phone_ok("+44 20 7946 0958")
    assert pii_scan.phone_ok("(555) 123-4567")
    assert not pii_scan.phone_ok("2026-11-17 10")
    assert not pii_scan.phone_ok("1234567.89")
    assert not pii_scan.phone_ok("123456789012")


def test_mask_never_reveals_full_value():
    assert pii_scan.mask("email", "jane.doe@example.com") == "j***@e***.com"
    assert pii_scan.mask("credit_card", "4111 1111 1111 1111").endswith("1111")
    assert "4111111111111111" not in pii_scan.mask("credit_card", "4111 1111 1111 1111")


def test_name_hints():
    assert pii_scan.name_hint("Date_of_Birth") == "date_of_birth"
    assert pii_scan.name_hint("customer email") == "email"
    assert pii_scan.name_hint("api_key") == "credentials"
    assert pii_scan.name_hint("amount") is None


def test_csv_scan_detects_columns(csv_file):
    res = pii_scan.scan([str(csv_file)])[str(csv_file)]
    cols = {c["column"]: c for c in res["columns"]}
    assert "email" in cols["email"]["detected"]
    assert "phone" in cols["phone"]["detected"]
    assert "credit_card" in cols["card"]["detected"]
    assert {"iban", "us_ssn", "phone"} <= set(cols["notes"]["detected"])
    assert "ipv4" in cols["ip"]["detected"]
    assert cols["dob"]["name_hint"] == "date_of_birth"
    assert cols["first_name"]["name_hint"] == "person_name"
    assert "signup_date" not in cols and "amount" not in cols and "customer_id" not in cols


def test_output_contains_no_raw_values(csv_file):
    r = run(csv_file, "--format", "json")
    assert r.returncode == 0
    for raw in ("jane.doe@example.com", "4111 1111 1111 1111", "123-45-6789", "7946 0958"):
        assert raw not in r.stdout
    json.loads(r.stdout)


def test_fail_on_find_exit_codes(csv_file, tmp_path):
    assert run(csv_file, "--fail-on-find").returncode == 1
    clean = tmp_path / "clean.csv"
    clean.write_text("region,orders\nnorth,10\nsouth,20\n")
    r = run(clean, "--fail-on-find")
    assert r.returncode == 0
    assert "No likely PII detected" in r.stdout


def test_text_file_and_directory(tmp_path):
    (tmp_path / "log.txt").write_text("user a@b.co logged in from 8.8.8.8\nnothing here\n")
    res = pii_scan.scan([str(tmp_path)])
    found = res[str(tmp_path / "log.txt")]["patterns"]
    assert set(found) == {"email", "ipv4"}
    assert found["email"]["masked_samples"][0].startswith("line 1:")
