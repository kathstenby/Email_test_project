"""
testCases_spamCheck.py

Requirement 42 - user identified spam.

Verifies that backEndApp_check_Spam.py, run after backEndApp.py, handles
spam correctly for every user:

  1. Every email whose 'From' address is at the spam domain (spamEmail.com,
     any letter case, including subdomains) is moved into the spamFolder of
     every To, Cc and Bcc recipient.
  2. The spam is removed from the user's main folder and is not changed.
  3. Email that is not spam stays in the user's main folder.
  4. Running the spam check again, or delivering the mail again and then
     running the spam check, never puts a duplicate in a spamFolder.

If inputTestEmailFiles is missing or has no .eml files, the tests do not run:
the script quits with "ERROR: Test data is not properly set".

Delivery and the spam check run in a temporary folder, so the real
inputUserFolder is never changed. Which emails are spam, and who should have
them, is worked out independently of the app's code.

Each run writes test_Results_Req_42_user_identified_spam_YYYY_MM_DD_HHhr_MMmin.txt
next to this script (24-hour US Mountain time).

Run with:  python testCases_spamCheck.py
"""

import contextlib
import io
import os
import shutil
import tempfile
import unittest

import backEndApp
import backEndApp_check_Spam
import test_report
from testCases_emailDelivery import addresses, build_expected, parse, read_bytes

INPUT_DIR = backEndApp.INPUT_EMAIL_DIR
SPAM = backEndApp.SPAM_FOLDER_NAME

# The requirement: mail from this domain (any letter case, or a subdomain)
# is spam. Kept here, separately from the app, so the test checks the app.
SPAM_DOMAINS = {"spamemail.com"}


def is_spam_email(msg):
    for _, addr in addresses(msg, "From"):
        domain = addr.rsplit("@", 1)[-1].lower()
        if any(domain == d or domain.endswith("." + d) for d in SPAM_DOMAINS):
            return True
    return False


def run_quietly(func):
    with contextlib.redirect_stdout(io.StringIO()):
        func()


class SpamCheckTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Quit with "Test data is not properly set" if there are no emails.
        backEndApp.find_test_emails()
        cls.files, cls.expected = build_expected()
        cls.spam_files = [
            f for f in cls.files
            if is_spam_email(parse(read_bytes(os.path.join(INPUT_DIR, f))))]

        # Which spam emails each user folder should end up with.
        cls.expected_spam = {}
        for f in cls.spam_files:
            for folder in list(cls.expected[f]["to_cc"].values()) + \
                    list(cls.expected[f]["bcc"].values()):
                cls.expected_spam.setdefault(folder, set()).add(f)

        # Point both scripts at a temporary folder.
        cls.tmp = tempfile.mkdtemp(prefix="spam_check_test_")
        cls.user_dir = os.path.join(cls.tmp, "inputUserFolder")
        os.makedirs(cls.user_dir)
        cls._real = (backEndApp.USER_FOLDER_DIR,
                     backEndApp_check_Spam.USER_FOLDER_DIR)
        backEndApp.USER_FOLDER_DIR = cls.user_dir
        backEndApp_check_Spam.USER_FOLDER_DIR = cls.user_dir

        # Deliver, remember every delivered copy, then run the spam check.
        run_quietly(backEndApp.main)
        cls.delivered_before = cls.snapshot()
        run_quietly(backEndApp_check_Spam.main)

    @classmethod
    def tearDownClass(cls):
        backEndApp.USER_FOLDER_DIR, backEndApp_check_Spam.USER_FOLDER_DIR = \
            cls._real
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # -- helpers ------------------------------------------------------------

    @classmethod
    def snapshot(cls):
        """{relative path: file bytes} for every file under the user folder."""
        files = {}
        for root, _, names in os.walk(cls.user_dir):
            for n in names:
                path = os.path.join(root, n)
                files[os.path.relpath(path, cls.user_dir)] = read_bytes(path)
        return files

    def main_path(self, folder, f):
        return os.path.join(self.user_dir, folder, f)

    def spam_path(self, folder, f):
        return os.path.join(self.user_dir, folder, SPAM, f)

    def recipients(self, f):
        """[(address, folder)] for every To, Cc and Bcc recipient of f."""
        return list(self.expected[f]["to_cc"].items()) + \
            list(self.expected[f]["bcc"].items())

    def recipient_check(self, f, addr):
        """A sub-check for one recipient, labelled To, CC or BCC."""
        return self.subTest(email=f, type=self.expected[f]["type"][addr],
                            recipient=addr)

    # -- the tests ----------------------------------------------------------

    def test_test_data_has_spam(self):
        """The test data contains at least one spam email to check."""
        self.assertGreater(len(self.spam_files), 0,
                           "no email from a spam domain in the test data")

    def test_spam_moved_to_spam_folder(self):
        """Every To, Cc and Bcc recipient of a spam email has it in their spamFolder."""
        for f in self.spam_files:
            for addr, folder in self.recipients(f):
                with self.recipient_check(f, addr):
                    self.assertTrue(os.path.isfile(self.spam_path(folder, f)),
                                    f"{f} missing from {folder}'s spamFolder")

    def test_spam_removed_from_main_folder(self):
        """No spam email is left in any recipient's main folder."""
        for f in self.spam_files:
            for addr, folder in self.recipients(f):
                with self.subTest(email=f, recipient=addr):
                    self.assertFalse(os.path.exists(self.main_path(folder, f)),
                                     f"{f} still in {folder}'s main folder")

    def test_spam_unchanged_after_move(self):
        """Each spam email in a spamFolder is byte-for-byte the copy that was delivered."""
        for f in self.spam_files:
            for addr, folder in self.recipients(f):
                with self.subTest(email=f, recipient=addr):
                    before = self.delivered_before.get(os.path.join(folder, f))
                    self.assertIsNotNone(before, f"{f} was never delivered to {folder}")
                    self.assertTrue(os.path.isfile(self.spam_path(folder, f)),
                                    f"{f} missing from {folder}'s spamFolder")
                    self.assertEqual(read_bytes(self.spam_path(folder, f)), before)

    def test_non_spam_stays_in_main_folder(self):
        """Email that is not spam stays in the main folder, not the spamFolder."""
        for f in self.files:
            if f in self.spam_files:
                continue
            for addr, folder in self.recipients(f):
                with self.subTest(email=f, recipient=addr):
                    self.assertTrue(os.path.isfile(self.main_path(folder, f)),
                                    f"{f} missing from {folder}'s main folder")
                    self.assertFalse(os.path.exists(self.spam_path(folder, f)),
                                     f"{f} wrongly in {folder}'s spamFolder")

    def test_only_spam_recipients_have_spam(self):
        """Reverse test: each spamFolder holds exactly that user's spam, nothing else."""
        for folder in sorted(os.listdir(self.user_dir)):
            with self.subTest(user=folder):
                spam_dir = os.path.join(self.user_dir, folder, SPAM)
                found = {n for n in os.listdir(spam_dir)} \
                    if os.path.isdir(spam_dir) else set()
                self.assertEqual(found, self.expected_spam.get(folder, set()))

    def test_spam_folder_email_count(self):
        """The total number of emails in all spamFolders is as expected."""
        found = sum(len(os.listdir(os.path.join(self.user_dir, d, SPAM)))
                    for d in os.listdir(self.user_dir)
                    if os.path.isdir(os.path.join(self.user_dir, d, SPAM)))
        expected = sum(len(s) for s in self.expected_spam.values())
        type(self).spam_email_count = (found, expected)
        self.assertEqual(found, expected)

    def test_rerun_spam_check_no_duplicates(self):
        """Running the spam check again changes nothing (no duplicates)."""
        before = self.snapshot()
        run_quietly(backEndApp_check_Spam.main)
        self.assertEqual(sorted(self.snapshot()), sorted(before))

    def test_redeliver_then_spam_check_no_duplicates(self):
        """Delivering all mail again, then the spam check, creates no duplicates."""
        before = self.snapshot()
        run_quietly(backEndApp.main)
        run_quietly(backEndApp_check_Spam.main)
        self.assertEqual(sorted(self.snapshot()), sorted(before))


# ---------------------------------------------------------------------------
# Results file: test_Results_Req_42_user_identified_spam_YYYY_MM_DD_HHhr_MMmin.txt
# ---------------------------------------------------------------------------

RESULTS_PREFIX = "test_Results_Req_42_user_identified_spam"
TITLE = "TEST RESULTS - REQUIREMENT 42: USER IDENTIFIED SPAM"

CATEGORIES = [
    ("Data", "Test data contains spam"),
    ("To", "To recipients (spam moved to spamFolder)"),
    ("CC", "CC recipients (spam moved to spamFolder)"),
    ("BCC", "BCC recipients (spam moved to spamFolder)"),
    ("MainClean", "Spam removed from user's main folder"),
    ("Unchanged", "Spam email unchanged after move"),
    ("NonSpam", "Non-spam email stays in user's main folder"),
    ("Reverse", "Reverse test where users did not receive spam in spamFolder"),
    ("SpamEmails", "User (spamFolder) emails"),
    ("Re-run", "Re-run spam check (no duplicates)"),
    ("Re-deliver", "Re-deliver + spam check (no duplicates)"),
    ("Other", "Other"),
]
SpamCheckTests.CATEGORY_FOR_TEST = {
    "test_test_data_has_spam": "Data",
    "test_spam_removed_from_main_folder": "MainClean",
    "test_spam_unchanged_after_move": "Unchanged",
    "test_non_spam_stays_in_main_folder": "NonSpam",
    "test_only_spam_recipients_have_spam": "Reverse",
    "test_spam_folder_email_count": "SpamEmails",
    "test_rerun_spam_check_no_duplicates": "Re-run",
    "test_redeliver_then_spam_check_no_duplicates": "Re-deliver",
}


def spam_emails_line(width, label, ok, bad):
    found, expected = getattr(SpamCheckTests, "spam_email_count", ("?", "?"))
    return (f"    {label:<{width}}: {found:>4} "
            f"(expected {expected}: {ok} passed, {bad} failed)")


def main():
    test_report.run_and_report(
        SpamCheckTests, RESULTS_PREFIX, TITLE,
        os.path.basename(__file__), CATEGORIES,
        custom_lines={"SpamEmails": spam_emails_line})


if __name__ == "__main__":
    main()
