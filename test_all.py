"""
test_all.py

First prints which project folder is used (project_paths.py: operating
system, every folder looked in, and the folder chosen). Then runs the email
pipeline from a clean state and tests it, in this order:

  1. clear_all_data.py           - delete all delivered .eml files (folders kept)
  2. backEndApp.py               - deliver the test emails to every user folder
  3. testCases_emailDelivery.py  - delivery test cases (Requirement 159), write
                                   test_Results_Req_159_<stamp>.txt
  4. backEndApp_check_Spam.py    - move spam into each user's spamFolder
  5. testCases_spamCheck.py      - spam test cases (Requirement 42), write
                                   test_Results_Req_42_user_identified_spam_<stamp>.txt

Both results files get the same <stamp> (YYYY_MM_DD_HHhr_MMmin, Mountain
time): the time this run started.

If any step fails (for example, the test data is not properly set, or a test
case fails), the remaining steps are not run and test_all.py exits with that
step's error code.

Run with:  python test_all.py
"""

import os
import subprocess
import sys

import test_report

from project_paths import get_project_dir, print_project_dir_report

# <home>/Documents/Email_test_project on Windows or macOS (see project_paths.py)
BASE_DIR = str(get_project_dir())

STEPS = [
    "clear_all_data.py",
    "backEndApp.py",
    "testCases_emailDelivery.py",
    "backEndApp_check_Spam.py",
    "testCases_spamCheck.py",
]


def main():
    # Show which project folder this run uses (project_paths.py).
    print("=" * 70)
    print("Project folder check: project_paths.py")
    print("=" * 70)
    print_project_dir_report()
    print()

    # One time stamp for the whole run, so every results file written by
    # this run has the same date and time in its name.
    started = test_report.mountain_now()
    os.environ[test_report.TIMESTAMP_ENV] = test_report.encode_timestamp(started)
    print(f"Test run time stamp: {started:%Y_%m_%d_%Hhr_%Mmin} "
          f"({started.tzname()})\n")

    for number, script in enumerate(STEPS, start=1):
        print("=" * 70)
        print(f"Step {number} of {len(STEPS)}: {script}")
        print("=" * 70, flush=True)    # flush so headers appear in order
        result = subprocess.run([sys.executable, os.path.join(BASE_DIR, script)],
                                cwd=BASE_DIR)
        if result.returncode != 0:
            print(f"\nSTOPPED: {script} failed with exit code "
                  f"{result.returncode}. Remaining steps were not run.",
                  file=sys.stderr)
            sys.exit(result.returncode)
        print(flush=True)
    print(f"All {len(STEPS)} steps completed successfully.")


if __name__ == "__main__":
    main()
