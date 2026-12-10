"""
backEndApp.py

Delivers every .eml file in inputTestEmailFiles into the inputUserFolder
mailbox of each recipient.

For each email:
  * The 'From' header is moved to the top of the message.
  * Every To and Cc recipient gets a copy with the Bcc line removed.
  * Every Bcc recipient gets their own copy whose Bcc line lists only
    themselves, so no Bcc recipient can see the other Bcc recipients.

The message body and attachments are copied byte-for-byte; only the header
block is rewritten.
"""

import os
import re
import sys
from email.header import decode_header, make_header
from email.utils import getaddresses

from project_paths import get_project_dir

# <home>/Documents/Email_test_project on Windows or macOS (see project_paths.py)
BASE_DIR = str(get_project_dir())
INPUT_EMAIL_DIR = os.path.join(BASE_DIR, "inputTestEmailFiles")
USER_FOLDER_DIR = os.path.join(BASE_DIR, "inputUserFolder")
SPAM_FOLDER_NAME = "spamFolder"

# The user of this mail system.
CURRENT_USER = "Kath Stenby <kath@example.com>"


# ---------------------------------------------------------------------------
# Header handling
# ---------------------------------------------------------------------------

def split_message(raw):
    """Split raw bytes into (header_lines, newline, body).

    header_lines is a list of headers, each a list of its physical lines
    (first line plus any folded continuation lines), without line endings.
    body is everything after the blank line, untouched.
    """
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    separator = newline + newline
    if separator in raw:
        head, body = raw.split(separator, 1)
        body = separator + body
    else:
        head, body = raw, b""

    headers = []
    for line in head.split(newline):
        if line[:1] in (b" ", b"\t") and headers:
            headers[-1].append(line)          # folded continuation line
        else:
            headers.append([line])
    return headers, newline, body


def header_name(header):
    return header[0].split(b":", 1)[0].strip().lower().decode("ascii", "replace")


def header_value(header):
    first = header[0].split(b":", 1)[1] if b":" in header[0] else b""
    value = b" ".join([first] + [line.strip() for line in header[1:]])
    return value.decode("utf-8", "replace").strip()


def get_addresses(headers, name):
    """Return [(display_name, address)] for every header called name."""
    values = [header_value(h) for h in headers if header_name(h) == name]
    return [(n, a) for n, a in getaddresses(values) if "@" in a]


def format_address(name, address):
    """Rebuild 'Name <address>', quoting the name when it contains characters
    that have a special meaning in address headers (RFC 5322 'specials')."""
    if not name:
        return address
    if re.search(r'[()<>\[\]:;@\\,."]', name):
        name = '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return f"{name} <{address}>"


def build_message(headers, newline, body):
    lines = [line for header in headers for line in header]
    return newline.join(lines) + body


def from_first(headers):
    """Move the From header to the top, keeping the others in order."""
    from_headers = [h for h in headers if header_name(h) == "from"]
    others = [h for h in headers if header_name(h) != "from"]
    return from_headers + others


# ---------------------------------------------------------------------------
# Recipients and folders
# ---------------------------------------------------------------------------

def decode_name(name):
    """Turn an RFC 2047 encoded name such as '=?utf-8?q?J=C3=BCrgen?=' into
    readable text ('Jürgen'). Plain names are returned unchanged."""
    if "=?" not in name:
        return name
    try:
        return str(make_header(decode_header(name)))
    except (UnicodeDecodeError, LookupError, ValueError):
        return name


def build_name_directory(email_files):
    """Map address -> display name from every email we can see, so that a bare
    address such as 'kath@example.com' still lands in 'Kath Stenby'."""
    directory = {}
    name, address = getaddresses([CURRENT_USER])[0]
    directory[address.lower()] = name

    for path in email_files:
        with open(path, "rb") as f:
            headers, _, _ = split_message(f.read())
        for field in ("from", "to", "cc", "bcc"):
            for name, address in get_addresses(headers, field):
                if name and address.lower() not in directory:
                    directory[address.lower()] = decode_name(name)
    return directory


def folder_for(address, directory):
    name = directory.get(address.lower()) or address
    safe = re.sub(r'[<>:"/\\|?*]', "_", name).strip()
    return os.path.join(USER_FOLDER_DIR, safe)


def deliver(folder, filename, data):
    # Every user folder also gets an (initially empty) spamFolder.
    os.makedirs(os.path.join(folder, SPAM_FOLDER_NAME), exist_ok=True)
    with open(os.path.join(folder, filename), "wb") as f:
        f.write(data)


# ---------------------------------------------------------------------------
# Main processing
# ---------------------------------------------------------------------------

def process_email(path, directory):
    filename = os.path.basename(path)
    with open(path, "rb") as f:
        headers, newline, body = split_message(f.read())

    headers = from_first(headers)
    to_cc = get_addresses(headers, "to") + get_addresses(headers, "cc")
    bcc = get_addresses(headers, "bcc")

    without_bcc = [h for h in headers if header_name(h) != "bcc"]
    bcc_position = next(
        (i for i, h in enumerate(headers) if header_name(h) == "bcc"), None)

    delivered = set()

    # Rule 1: To and Cc recipients - no Bcc addresses shown.
    to_cc_copy = build_message(without_bcc, newline, body)
    for _, address in to_cc:
        key = address.lower()
        if key in delivered:
            continue
        delivered.add(key)
        deliver(folder_for(address, directory), filename, to_cc_copy)
        print(f"  {filename} -> {directory.get(key, address)} (To/Cc)")

    # Rule 2: each Bcc recipient one at a time - sees only their own address.
    for name, address in bcc:
        key = address.lower()
        if key in delivered:
            continue
        delivered.add(key)
        own_bcc = "Bcc: " + format_address(name, address)
        bcc_headers = list(without_bcc)
        bcc_headers.insert(bcc_position, [own_bcc.encode("utf-8")])
        bcc_copy = build_message(bcc_headers, newline, body)
        deliver(folder_for(address, directory), filename, bcc_copy)
        print(f"  {filename} -> {directory.get(key, address)} (Bcc)")


def find_test_emails():
    """Return the .eml files in INPUT_EMAIL_DIR, or quit with an error
    message if the folder is missing or has no .eml files."""
    if os.path.isdir(INPUT_EMAIL_DIR):
        email_files = sorted(
            os.path.join(INPUT_EMAIL_DIR, name)
            for name in os.listdir(INPUT_EMAIL_DIR)
            if name.lower().endswith(".eml")
        )
        if email_files:
            return email_files
    print(f"ERROR: Test data is not properly set. No .eml files found in "
          f"{INPUT_EMAIL_DIR}", file=sys.stderr)
    sys.exit(1)


def main():
    email_files = find_test_emails()
    directory = build_name_directory(email_files)

    print(f"Delivering {len(email_files)} email(s) into {USER_FOLDER_DIR}")
    for path in email_files:
        process_email(path, directory)


if __name__ == "__main__":
    main()
