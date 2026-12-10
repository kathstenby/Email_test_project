"""
backEndApp_check_Spam.py

Goes through every user folder in inputUserFolder and moves any email whose
'From' address is at a spam domain (spamEmail.com) into that user's
spamFolder.

Running it again never creates duplicates: if the same email (same
Message-ID, or same file name when there is no Message-ID) is already in the
user's spamFolder, the copy in the user's folder is just removed.
"""

import os

from backEndApp import USER_FOLDER_DIR, SPAM_FOLDER_NAME, split_message, \
    get_addresses, header_name, header_value

# Mail from these domains (or any of their subdomains) is treated as spam.
# Domains are case-insensitive, so spamEmail.com == spamemail.com.
SPAM_DOMAINS = {"spamemail.com"}


def read_headers(path):
    with open(path, "rb") as f:
        headers, _, _ = split_message(f.read())
    return headers


def is_spam(headers):
    for _, address in get_addresses(headers, "from"):
        domain = address.rsplit("@", 1)[-1].strip().lower()
        if any(domain == d or domain.endswith("." + d) for d in SPAM_DOMAINS):
            return True
    return False


def message_id(headers):
    for h in headers:
        if header_name(h) == "message-id":
            return header_value(h).lower()
    return None


def ids_in_folder(folder):
    """Message-IDs of every .eml already in folder."""
    ids = set()
    for name in os.listdir(folder):
        if name.lower().endswith(".eml"):
            mid = message_id(read_headers(os.path.join(folder, name)))
            if mid:
                ids.add(mid)
    return ids


def check_user(user_folder):
    spam_folder = os.path.join(user_folder, SPAM_FOLDER_NAME)
    os.makedirs(spam_folder, exist_ok=True)
    existing_ids = ids_in_folder(spam_folder)
    moved = skipped = 0

    for name in os.listdir(user_folder):
        path = os.path.join(user_folder, name)
        if not (os.path.isfile(path) and name.lower().endswith(".eml")):
            continue
        headers = read_headers(path)
        if not is_spam(headers):
            continue

        mid = message_id(headers)
        target = os.path.join(spam_folder, name)
        already_there = (mid in existing_ids) if mid else os.path.exists(target)

        if already_there:
            os.remove(path)            # duplicate: spamFolder already has it
            skipped += 1
            continue

        # Avoid overwriting a different email that happens to share the name.
        base, ext = os.path.splitext(name)
        counter = 1
        while os.path.exists(target):
            target = os.path.join(spam_folder, f"{base}_{counter}{ext}")
            counter += 1

        os.replace(path, target)
        if mid:
            existing_ids.add(mid)
        moved += 1

    return moved, skipped


def main():
    total_moved = total_skipped = 0
    for user in sorted(os.listdir(USER_FOLDER_DIR)):
        user_folder = os.path.join(USER_FOLDER_DIR, user)
        if not os.path.isdir(user_folder):
            continue
        moved, skipped = check_user(user_folder)
        if moved or skipped:
            print(f"  {user}: moved {moved} to {SPAM_FOLDER_NAME}, "
                  f"{skipped} duplicate(s) already there")
        total_moved += moved
        total_skipped += skipped
    print(f"Done. Moved {total_moved} spam email(s); "
          f"{total_skipped} duplicate(s) not copied again.")


if __name__ == "__main__":
    main()
