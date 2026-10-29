"""Rules updater: link finding, validation, diff, and the full file flow with a fake Wizards site. Offline."""
import json
import re
from pathlib import Path

import httpx
import pytest

from stack_sage.judge.cr import ComprehensiveRules
from stack_sage.services import rules_update as ru

ROOT = Path(__file__).resolve().parents[2]
CURRENT = (ROOT / "data" / "comprehensive_rules.txt").read_text(encoding="utf-8")
CURRENT_DATE = ComprehensiveRules(text=CURRENT).effective_date  # whatever release is installed
FUTURE_DATE, FUTURE_ISO = "December 31, 2099", "2099-12-31"
TXT_URL = "https://media.wizards.com/2026/downloads/MagicCompRules%2020260925.txt"


def newer_release(text: str = CURRENT) -> str:
    t = text.replace(f"effective as of {CURRENT_DATE}", f"effective as of {FUTURE_DATE}")
    return t.replace(
        "702.19b The controller of an attacking creature with trample first assigns",
        "702.19b The controller of an attacking creature with trample first assigns lethal",
    )


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    """Point the updater at temp files and a fake rules page / download server."""
    cr_file = tmp_path / "comprehensive_rules.txt"
    cr_file.write_text(CURRENT, encoding="utf-8")
    monkeypatch.setattr(ru, "CR_FILE", cr_file)
    monkeypatch.setattr(ru, "VERSION_FILE", tmp_path / "rules_version.json")
    monkeypatch.setattr(ru, "CHANGES_DIR", tmp_path / "rules_changes")
    served = {"page": f'<a href="{TXT_URL}">TXT</a>', "txt": newer_release().encode("utf-8")}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "magic.wizards.com":
            return httpx.Response(200, text=served["page"])
        return httpx.Response(200, content=served["txt"])

    real_client = httpx.Client
    monkeypatch.setattr(ru.httpx, "Client", lambda *a, **k: real_client(transport=httpx.MockTransport(handler)))
    return cr_file, served, tmp_path


def test_find_latest_url_picks_newest_txt():
    html = (
        '<a href="https://media.wizards.com/2026/downloads/MagicCompRules%2020260807.txt">old</a>'
        f'<a href="{TXT_URL}">new</a>'
        '<a href="https://media.wizards.com/2026/downloads/MagicCompRules%2020260925.pdf">pdf</a>'
    )
    assert ru.find_latest_url(html) == TXT_URL
    assert ru.find_latest_url("<html>no links</html>") is None


def test_validate_rejects_broken_files():
    old = ComprehensiveRules(text=CURRENT)
    assert ru.validate(old, old) == []
    problems = ru.validate(ComprehensiveRules(text=CURRENT[:150_000]), old)
    assert any("rules parsed" in p for p in problems)


def test_diff_finds_changes_and_renumbering():
    old = ComprehensiveRules(text=CURRENT)
    last = [r for r in old.order if re.fullmatch(r"702\.19[a-z]", r)][-1]  # e.g. 702.19g
    renamed = newer_release().replace(f"\n{last} ", f"\n{last[:-1]}{chr(ord(last[-1]) + 1)} ")
    d = ru.diff(old, ComprehensiveRules(text=renamed))
    assert "702.19b" in d.changed
    assert d.renumbered and d.renumbered[0][0] == last
    assert not d.removed


def test_covers_parent_and_section_refs():
    assert ru._covers("702.19", "702.19b")
    assert ru._covers("704", "704.5j")
    assert not ru._covers("702.1", "702.19b")
    assert not ru._covers("702.19b", "702.19c")


def test_update_writes_file_version_and_report(sandbox):
    cr_file, _, tmp = sandbox
    assert ru.run(url=None, check_only=False, embed=False, force=False) == 0
    assert FUTURE_DATE in cr_file.read_text()
    version = json.loads((tmp / "rules_version.json").read_text())
    assert version["effective_date"] == FUTURE_ISO
    report = (tmp / "rules_changes" / f"{FUTURE_ISO}.md").read_text()
    assert "702.19b" in report and "Test questions to recheck" in report


def test_second_run_changes_nothing(sandbox):
    cr_file, _, _ = sandbox
    ru.run(url=None, check_only=False, embed=False, force=False)
    before = cr_file.stat().st_mtime_ns
    assert ru.run(url=None, check_only=False, embed=False, force=False) == 0
    assert cr_file.stat().st_mtime_ns == before


def test_check_mode_changes_nothing(sandbox):
    cr_file, _, tmp = sandbox
    assert ru.run(url=None, check_only=True, embed=False, force=False) == 0
    assert CURRENT_DATE in cr_file.read_text()
    assert not (tmp / "rules_changes").exists()


def test_invalid_download_leaves_current_file(sandbox):
    cr_file, served, _ = sandbox
    served["txt"] = b"<html>Service unavailable</html>"
    assert ru.run(url=None, check_only=False, embed=False, force=False) == 3
    assert cr_file.read_text() == CURRENT


def test_missing_link_asks_for_url(sandbox):
    _, served, _ = sandbox
    served["page"] = "<html>redesigned page</html>"
    assert ru.run(url=None, check_only=False, embed=False, force=False) == 2
    assert ru.run(url=TXT_URL, check_only=False, embed=False, force=False) == 0
