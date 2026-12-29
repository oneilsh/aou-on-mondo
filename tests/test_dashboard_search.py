"""The dashboard graph's search is a layer on browsing (maintainer, 2026-12-29): matches
always show, marked; expand, collapse and click keep working and never clear the search;
clearing the box drops the matches you did not work on. Driven in headless Chrome by
tests/dashboard/search_harness.html against dashboard/index.html and the sample payload.
Skipped where Chrome is not installed."""
import functools
import http.server
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CHROME = next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           shutil.which("google-chrome") or "", shutil.which("chromium") or "")
               if p and Path(p).exists()), None)


def run_harness(d, harness, files):
    """Serve `files` from dashboard/ plus tests/dashboard/<harness> (as harness.html) from
    folder `d`, open the harness in headless Chrome, and return its JSON result."""
    for f in files:
        shutil.copy(ROOT / "dashboard" / f, d / f)
    shutil.copy(ROOT / "tests" / "dashboard" / harness, d / "harness.html")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(d))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        dom = subprocess.run(
            [CHROME, "--headless=new", "--disable-gpu", "--virtual-time-budget=90000",
             "--window-size=1500,1000", "--dump-dom",
             f"http://127.0.0.1:{srv.server_address[1]}/harness.html"],
            capture_output=True, text=True, timeout=240).stdout
    finally:
        srv.shutdown()
    m = re.search(r'<pre id="result">(.*?)</pre>', dom, re.S)
    assert m, "harness wrote no result"
    out = json.loads(m.group(1).replace("&quot;", '"').replace("&lt;", "<")
                     .replace("&gt;", ">").replace("&amp;", "&"))
    assert "error" not in out, out.get("error")
    return out


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    if CHROME is None:
        pytest.skip("Chrome not installed")
    return run_harness(tmp_path_factory.mktemp("dash"), "search_harness.html",
                       ("index.html", "mondo_usage.sample.json", "review.sample.json"))


def test_a_match_shows_with_its_lineage(result):
    assert result["a_match_shown"] and result["a_lineage_shown"]


def test_expanding_a_match_keeps_the_search_and_shows_its_children(result):
    assert result["a_query_kept_after_expand"] and result["a_search_box_kept"]
    assert result["a_children_shown_after_expand"]


def test_a_match_you_worked_on_stays_after_clearing(result):
    assert result["a_kept_after_clear"]


def test_an_untouched_match_goes_away_after_clearing(result):
    assert result["b_match_shown"] and result["b_gone_after_clear"]


def test_collapsing_a_matchs_parent_keeps_the_match(result):
    assert result["c_query_kept_after_collapse"] and result["c_match_shown_after_collapse"]


def test_clicking_a_match_keeps_the_search(result):
    assert result["d_query_kept_after_click"] and result["d_match_shown_after_click"]
    assert result["d_match_class"]
