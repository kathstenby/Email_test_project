"""
testCases_emailDelivery.py

Verifies that backEndApp.py delivers every email in inputTestEmailFiles to
the correct user folders, following these rules:

  1. Every To and Cc recipient gets a copy, with no Bcc addresses shown.
  2. Every Bcc recipient gets their own copy that shows only their own Bcc
     address, never the other Bcc recipients.
  3. The 'From' line is moved to the top of every copy.

If inputTestEmailFiles is missing or has no .eml files, the tests do not run:
the script quits with "ERROR: Test data is not properly set".

Delivery runs into a temporary folder, so the real inputUserFolder is never
changed. Expected results are worked out with Python's standard email parser,
independently of backEndApp's own code.

Each run writes test_Results_Req_159_YYYY_MM_DD_HHhr_MMmin.txt next to this
script (24-hour US Mountain time,
e.g. test_Results_Req_159_2026_12_10_14hr_30min.txt): every test case with
PASS or FAIL (and the exact email/recipient of any failure), followed by a
summary of the whole run. The results file code is shared in test_report.py.

Run with:  python testCases_emailDelivery.py
(python -m unittest also works, but does not write the results file.)
"""

import contextlib
import io
import os
import shutil
import tempfile
import unittest
from email import policy
from email.parser import Parser

import backEndApp
import test_report

INPUT_DIR = backEndApp.INPUT_EMAIL_DIR
CURRENT_USER_NAME = "Kath Stenby"
CURRENT_USER_ADDRESS = "kath@example.com"


# ---------------------------------------------------------------------------
# Independent "expected result" helpers
# ---------------------------------------------------------------------------

def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def parse(raw):
    # Decode as UTF-8 first: some test emails (e.g. 17_special_characters)
    # carry raw UTF-8 names in their headers, which the byte parser would
    # misread. Encoded names (=?utf-8?...?=) are still decoded by the policy.
    return Parser(policy=policy.default).parsestr(
        raw.decode("utf-8", errors="replace"))


def addresses(msg, field):
    """[(display_name, address)] for a header, with encoded names decoded."""
    header = msg[field]
    if header is None:
        return []
    return [(a.display_name, a.addr_spec) for a in header.addresses
            if "@" in a.addr_spec]


def body_of(raw):
    """Everything after the header block (body and attachments)."""
    for sep in (b"\r\n\r\n", b"\n\n"):
        if sep in raw:
            return raw.split(sep, 1)[1]
    return b""


def build_expected():
    """Return (email_files, expected) where expected is
    {filename: {"to_cc": {addr: folder}, "bcc": {addr: folder},
                "type": {addr: "To" | "CC" | "BCC"}}}."""
    files = sorted(f for f in os.listdir(INPUT_DIR) if f.lower().endswith(".eml"))
    messages = {f: parse(read_bytes(os.path.join(INPUT_DIR, f))) for f in files}

    # Address -> display name, from every email, so bare addresses such as
    # 'kath@example.com' are filed under the person's name.
    name_by_address = {CURRENT_USER_ADDRESS: CURRENT_USER_NAME}
    for msg in messages.values():
        for field in ("From", "To", "Cc", "Bcc"):
            for name, addr in addresses(msg, field):
                if name and addr.lower() not in name_by_address:
                    name_by_address[addr.lower()] = name

    def folder(addr):
        return name_by_address.get(addr.lower(), addr)

    expected = {}
    for f, msg in messages.items():
        to_cc, bcc, rtype = {}, {}, {}
        for field, label in (("To", "To"), ("Cc", "CC")):
            for _, addr in addresses(msg, field):
                if addr.lower() not in to_cc:
                    to_cc[addr.lower()] = folder(addr)
                    rtype[addr.lower()] = label
        for _, addr in addresses(msg, "Bcc"):
            if addr.lower() not in to_cc and addr.lower() not in bcc:
                bcc[addr.lower()] = folder(addr)
                rtype[addr.lower()] = "BCC"
        expected[f] = {"to_cc": to_cc, "bcc": bcc, "type": rtype}
    return files, expected


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class EmailDeliveryTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Quit with "Test data is not properly set" if there are no emails.
        backEndApp.find_test_emails()
        cls.files, cls.expected = build_expected()
        cls.tmp = tempfile.mkdtemp(prefix="email_delivery_test_")
        cls.user_dir = os.path.join(cls.tmp, "inputUserFolder")
        os.makedirs(cls.user_dir)

        # Point backEndApp at the temporary folder and run the delivery.
        cls._real_user_dir = backEndApp.USER_FOLDER_DIR
        backEndApp.USER_FOLDER_DIR = cls.user_dir
        with contextlib.redirect_stdout(io.StringIO()):
            backEndApp.main()

    @classmethod
    def tearDownClass(cls):
        backEndApp.USER_FOLDER_DIR = cls._real_user_dir
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # -- helpers ------------------------------------------------------------

    def delivered_path(self, folder, filename):
        return os.path.join(self.user_dir, folder, filename)

    def delivered(self, folder, filename):
        path = self.delivered_path(folder, filename)
        self.assertTrue(os.path.isfile(path),
                        f"{filename} missing from folder '{folder}'")
        return read_bytes(path)

    def recipient_check(self, f, addr):
        """A sub-check for one recipient, labelled To, CC or BCC."""
        return self.subTest(email=f, type=self.expected[f]["type"][addr],
                            recipient=addr)

    def all_expected_copies(self):
        for f in self.files:
            for kind in ("to_cc", "bcc"):
                for addr, folder in self.expected[f][kind].items():
                    yield f, kind, addr, folder

    # -- the tests ----------------------------------------------------------

    def test_to_and_cc_recipients_receive_email(self):
        """Every To and Cc recipient has the email in their folder."""
        for f in self.files:
            for addr, folder in self.expected[f]["to_cc"].items():
                with self.recipient_check(f, addr):
                    self.delivered(folder, f)

    def test_bcc_recipients_receive_email(self):
        """Every Bcc recipient has the email in their folder."""
        for f in self.files:
            for addr, folder in self.expected[f]["bcc"].items():
                with self.recipient_check(f, addr):
                    self.delivered(folder, f)

    def copies_of(self, f):
        """{folder: True if that folder's copy of email f shows a Bcc line}."""
        copies = {}
        for d in os.listdir(self.user_dir):
            path = self.delivered_path(d, f)
            if os.path.isfile(path):
                copies[d] = parse(read_bytes(path))["Bcc"] is not None
        return copies

    def test_only_bcc_recipients_get_bcc_copy(self):
        """Reverse test: only the Bcc recipients received a Bcc copy."""
        for f in self.files:
            with self.subTest(email=f):
                got_bcc_copy = {d for d, has_bcc in self.copies_of(f).items()
                                if has_bcc}
                self.assertEqual(got_bcc_copy,
                                 set(self.expected[f]["bcc"].values()))

    def test_only_to_cc_recipients_get_cc_copy(self):
        """Reverse test: only the To and Cc recipients received the To/Cc copy."""
        for f in self.files:
            with self.subTest(email=f):
                got_cc_copy = {d for d, has_bcc in self.copies_of(f).items()
                               if not has_bcc}
                self.assertEqual(got_cc_copy,
                                 set(self.expected[f]["to_cc"].values()))

    def test_to_and_cc_copies_show_no_bcc(self):
        """To and Cc copies show no Bcc line (rule 1)."""
        for f in self.files:
            for addr, folder in self.expected[f]["to_cc"].items():
                with self.recipient_check(f, addr):
                    msg = parse(self.delivered(folder, f))
                    self.assertIsNone(msg["Bcc"],
                                      f"{folder} can see the Bcc line")

    def test_bcc_copy_shows_only_own_address(self):
        """Each Bcc copy shows only that recipient's own Bcc address (rule 2)."""
        for f in self.files:
            for addr, folder in self.expected[f]["bcc"].items():
                with self.recipient_check(f, addr):
                    msg = parse(self.delivered(folder, f))
                    shown = [a.lower() for _, a in addresses(msg, "Bcc")]
                    self.assertEqual(shown, [addr],
                                     f"{folder} sees Bcc addresses {shown}")

    def test_from_line_is_first(self):
        """The From line is the first line of every copy."""
        for f, kind, addr, folder in self.all_expected_copies():
            with self.recipient_check(f, addr):
                first_line = self.delivered(folder, f).splitlines()[0]
                self.assertTrue(first_line.lower().startswith(b"from:"),
                                f"first line is {first_line!r}")

    def test_from_to_cc_subject_unchanged(self):
        """From, To, Cc, Subject and Message-ID are unchanged."""
        for f, kind, addr, folder in self.all_expected_copies():
            with self.recipient_check(f, addr):
                original = parse(read_bytes(os.path.join(INPUT_DIR, f)))
                copy = parse(self.delivered(folder, f))
                for field in ("From", "To", "Cc", "Subject", "Message-ID"):
                    self.assertEqual(str(copy[field]), str(original[field]),
                                     f"{field} changed")

    def test_body_and_attachments_unchanged(self):
        """Message body and attachments are identical to the original."""
        for f, kind, addr, folder in self.all_expected_copies():
            with self.recipient_check(f, addr):
                original = read_bytes(os.path.join(INPUT_DIR, f))
                self.assertEqual(body_of(self.delivered(folder, f)),
                                 body_of(original))

    def test_every_user_folder_has_spam_folder(self):
        """Every user folder has a spamFolder."""
        for folder in os.listdir(self.user_dir):
            with self.subTest(user=folder):
                self.assertTrue(os.path.isdir(os.path.join(
                    self.user_dir, folder, backEndApp.SPAM_FOLDER_NAME)))

    def test_spam_folders_are_empty(self):
        """No emails are in any spamFolder (the spam check is not run yet)."""
        total = 0
        for folder in os.listdir(self.user_dir):
            spam_dir = os.path.join(self.user_dir, folder,
                                    backEndApp.SPAM_FOLDER_NAME)
            with self.subTest(user=folder):
                found = [n for n in os.listdir(spam_dir)
                         if n.lower().endswith(".eml")] \
                    if os.path.isdir(spam_dir) else []
                total += len(found)
                self.assertEqual(found, [],
                                 f"{folder}'s spamFolder has {len(found)} email(s)")
        type(self).spam_email_count = total

    def test_running_again_creates_no_duplicates(self):
        """Running the delivery a second time creates no duplicate files."""
        def snapshot():
            return sorted(os.path.relpath(os.path.join(r, n), self.user_dir)
                          for r, _, names in os.walk(self.user_dir)
                          for n in names)
        before = snapshot()
        with contextlib.redirect_stdout(io.StringIO()):
            backEndApp.main()
        self.assertEqual(snapshot(), before)


# ---------------------------------------------------------------------------
# Results file: test_Results_Req_159_YYYY_MM_DD_HHhr_MMmin.txt
# ---------------------------------------------------------------------------

RESULTS_PREFIX = "test_Results_Req_159"
TITLE = "TEST RESULTS - REQUIREMENT 159: EMAIL DELIVERY (To / Cc / Bcc)"

# Order and labels of the check categories in the summary. Recipient checks
# are labelled To / CC / BCC; the other checks use the category of their test.
CATEGORIES = [
    ("To", "To recipients"),
    ("CC", "CC recipients"),
    ("BCC", "BCC recipients"),
    ("EmailBCC", "Whole email (reverse test where users did not receive BCC copy)"),
    ("EmailCC", "Whole email (reverse test where users did not receive CC copy)"),
    ("Folders", "User folder exists (spamFolder)"),
    ("SpamEmails", "User (spamFolder) emails"),
    ("Re-run", "Re-run (no duplicates)"),
    ("Other", "Other"),
]
EmailDeliveryTests.CATEGORY_FOR_TEST = {
    "test_only_bcc_recipients_get_bcc_copy": "EmailBCC",
    "test_only_to_cc_recipients_get_cc_copy": "EmailCC",
    "test_every_user_folder_has_spam_folder": "Folders",
    "test_spam_folders_are_empty": "SpamEmails",
    "test_running_again_creates_no_duplicates": "Re-run",
}


def spam_emails_line(width, label, ok, bad):
    # Number of spam emails found (expected 0), and spamFolders checked.
    found = getattr(EmailDeliveryTests, "spam_email_count", "?")
    return (f"    {label:<{width}}: {found:>4} "
            f"({ok + bad} spamFolders checked: {ok} passed, {bad} failed)")


def main():
    test_report.run_and_report(
        EmailDeliveryTests, RESULTS_PREFIX, TITLE,
        os.path.basename(__file__), CATEGORIES,
        custom_lines={"SpamEmails": spam_emails_line})


if __name__ == "__main__":
    main()
