"""
test_report.py

Shared code for the test scripts' results files
(test_Results_Req_<number>_..._YYYY_MM_DD_HHhr_MMmin.txt):

  * Mountain-time timestamps, shared by every test script in one
    test_all.py run (via the TEST_RUN_TIMESTAMP environment variable).
  * A unittest result class that records every test case and every check.
  * Writing the results file: each test case with PASS / FAIL, then a
    summary with the checks broken down by category.
"""

import os
import sys
import time
import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import backEndApp

from project_paths import get_project_dir

# Results files go in the project folder (see project_paths.py)
RESULTS_DIR = str(get_project_dir())
LINE = "=" * 78
TIMESTAMP_ENV = "TEST_RUN_TIMESTAMP"


# ---------------------------------------------------------------------------
# Time stamps
# ---------------------------------------------------------------------------

def mountain_now():
    """Current time in US Mountain time (MST/MDT, as in Denver)."""
    try:
        return datetime.now(ZoneInfo("America/Denver"))
    except ZoneInfoNotFoundError:
        pass  # no time zone database installed (common on Windows)

    # US daylight saving time: from 2:00 on the 2nd Sunday of March until
    # 2:00 on the 1st Sunday of November (09:00 and 08:00 UTC for Mountain).
    utc = datetime.now(timezone.utc)

    def nth_sunday(month, n):
        first = datetime(utc.year, month, 1, tzinfo=timezone.utc)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))

    dst_start = nth_sunday(3, 2) + timedelta(hours=9)
    dst_end = nth_sunday(11, 1) + timedelta(hours=8)
    if dst_start <= utc < dst_end:
        tz = timezone(timedelta(hours=-6), "MDT")
    else:
        tz = timezone(timedelta(hours=-7), "MST")
    return utc.astimezone(tz)


def encode_timestamp(when):
    """Text form of a time for TEST_RUN_TIMESTAMP, keeping the MST/MDT name."""
    return f"{when.isoformat()}|{when.tzname()}"


def run_started():
    """Start time of this test run. test_all.py sets TEST_RUN_TIMESTAMP so
    every results file of one run gets the same date and time."""
    stamp = os.environ.get(TIMESTAMP_ENV, "")
    try:
        iso, name = stamp.split("|", 1)
        when = datetime.fromisoformat(iso)
        return when.replace(tzinfo=timezone(when.utcoffset(), name))
    except (ValueError, TypeError):
        return mountain_now()


def results_path(prefix, started):
    """e.g. test_Results_Req_159_2026_12_10_08hr_24min.txt"""
    return os.path.join(RESULTS_DIR,
                        f"{prefix}_{started:%Y_%m_%d_%Hhr_%Mmin}.txt")


# ---------------------------------------------------------------------------
# Recording results
# ---------------------------------------------------------------------------

def _params(subtest):
    return ", ".join(f"{k}={v}" for k, v in subtest.params.items())


def _message(err):
    exc_type, exc, _ = err
    text = " ".join(str(exc).split())
    if not issubclass(exc_type, AssertionError):
        text = f"{exc_type.__name__}: {text}"
    return text if len(text) <= 300 else text[:297] + "..."


def _category(test, subtest=None):
    """Recipient checks are labelled To / CC / BCC by their 'type'; other
    checks use the category the test class gives their test method."""
    if subtest is not None and "type" in subtest.params:
        return subtest.params["type"]
    mapping = getattr(test, "CATEGORY_FOR_TEST", {})
    return mapping.get(getattr(test, "_testMethodName", ""), "Other")


class RecordingResult(unittest.TextTestResult):
    """Shows results on screen as usual and also records, for every test
    case, how many checks ran and which of them failed, and totals the
    checks per category."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.records = {}
        self.by_category = {}          # category -> [passed, failed]

    def _record(self, test):
        return self.records.setdefault(
            test.id(), {"test": test, "checks": 0, "failures": []})

    def _count(self, category, failed):
        counts = self.by_category.setdefault(category, [0, 0])
        counts[1 if failed else 0] += 1

    def startTest(self, test):
        super().startTest(test)
        self._record(test)

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        rec = self._record(test)
        rec["checks"] += 1
        self._count(_category(test, subtest), err is not None)
        if err is not None:
            rec["failures"].append((_params(subtest), _message(err)))

    def addSuccess(self, test):
        super().addSuccess(test)
        rec = self._record(test)
        if rec["checks"] == 0:         # a test without sub-checks
            rec["checks"] = 1
            self._count(_category(test), False)

    def addFailure(self, test, err):
        super().addFailure(test, err)
        rec = self._record(test)
        rec["checks"] += 1
        self._count(_category(test), True)
        rec["failures"].append(("", _message(err)))

    def addError(self, test, err):
        super().addError(test, err)
        rec = self._record(test)
        rec["checks"] += 1
        self._count(_category(test), True)
        rec["failures"].append(("", _message(err)))


# ---------------------------------------------------------------------------
# Writing the results file
# ---------------------------------------------------------------------------

def _header(title, script, started):
    return [
        LINE,
        title,
        LINE,
        f"Script     : {script}",
        f"Run started: {started:%Y-%m-%d %H:%M} {started.tzname()} (Mountain time)",
        f"Test data  : {backEndApp.INPUT_EMAIL_DIR}",
    ]


def write_report(path, title, script, started, result, duration, email_count,
                 categories, custom_lines=None):
    """categories: [(key, label)] in summary order.
    custom_lines: {key: function(label_width, label, passed, failed) -> str}
    for categories whose summary line needs its own wording."""
    custom_lines = custom_lines or {}
    lines = _header(title, script, started) + [
        f"Emails     : {email_count} test email(s)",
        "",
        "TEST CASES",
        "-" * 78,
    ]

    passed = failed = total_checks = failed_checks = 0
    for number, rec in enumerate(result.records.values(), start=1):
        test = rec["test"]
        name = getattr(test, "_testMethodName", str(test))
        doc = (getattr(test, "_testMethodDoc", None) or "").strip()
        checks, fails = rec["checks"], rec["failures"]
        status = "FAIL" if fails else "PASS"
        passed += status == "PASS"
        failed += status == "FAIL"
        total_checks += checks
        failed_checks += len(fails)

        lines.append(f"TC-{number:02d}  {status}  {name}")
        if doc:
            lines.append(f"            {doc}")
        lines.append(f"            Checks: {checks - len(fails)} passed, "
                     f"{len(fails)} failed")
        for where, message in fails:
            prefix = f"{where}: " if where else ""
            lines.append(f"              FAILED  {prefix}{message}")
        lines.append("")

    overall = "PASS" if failed == 0 and passed > 0 else "FAIL"
    lines += [
        LINE,
        "SUMMARY",
        LINE,
        f"Test cases run    : {passed + failed}",
        f"Test cases passed : {passed}",
        f"Test cases failed : {failed}",
        f"Individual checks : {total_checks} "
        f"({total_checks - failed_checks} passed, {failed_checks} failed)",
    ]
    width = max(len(label) for _, label in categories) + 1
    for key, label in categories:
        if key not in result.by_category:
            continue
        ok, bad = result.by_category[key]
        if key in custom_lines:
            lines.append(custom_lines[key](width, label, ok, bad))
        else:
            lines.append(f"    {label:<{width}}: {ok + bad:>4} "
                         f"({ok} passed, {bad} failed)")
    lines += [
        f"Duration          : {duration:.2f} seconds",
        f"OVERALL RESULT    : {overall}",
        LINE,
    ]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def write_no_data_report(path, title, script, started):
    lines = _header(title, script, started) + [
        "",
        "No test cases were run.",
        "",
        "ERROR: Test data is not properly set. No .eml files found in",
        f"       {backEndApp.INPUT_EMAIL_DIR}",
        "",
        LINE,
        "SUMMARY",
        LINE,
        "Test cases run    : 0",
        "OVERALL RESULT    : FAIL (test data is not properly set)",
        LINE,
    ]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Running a test class and writing its results file
# ---------------------------------------------------------------------------

def run_and_report(test_class, prefix, title, script, categories,
                   custom_lines=None):
    started = run_started()
    path = results_path(prefix, started)

    # Check the test data before anything else; quits with an error
    # message if inputTestEmailFiles has no .eml files.
    try:
        email_files = backEndApp.find_test_emails()
    except SystemExit:
        write_no_data_report(path, title, script, started)
        print(f"Results written to {path}", file=sys.stderr)
        raise

    # Run the test cases in the order they are written in the class.
    names = [n for n in test_class.__dict__ if n.startswith("test_")]
    suite = unittest.TestSuite(test_class(n) for n in names)

    runner = unittest.TextTestRunner(verbosity=2, resultclass=RecordingResult)
    start = time.perf_counter()
    result = runner.run(suite)
    write_report(path, title, script, started, result,
                 time.perf_counter() - start, len(email_files),
                 categories, custom_lines)

    print(f"\nResults written to {path}")
    sys.exit(0 if result.wasSuccessful() else 1)
