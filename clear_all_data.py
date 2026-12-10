"""
clear_all_data.py

Deletes every delivered .eml file from the mailbox folders so the system can
be re-tested from a clean state.

  * Each user's main folder (e.g. inputUserFolder/Kath Stenby) is cleared.
  * Each user's spamFolder (e.g. inputUserFolder/Kath Stenby/spamFolder) is
    cleared.
  * All folders are kept, only the .eml files inside them are removed.
  * The source test emails in inputTestEmailFiles / outputTestEmailFiles are
    NOT touched.
"""

import os

from project_paths import get_project_dir

# <home>/Documents/Email_test_project on Windows or macOS (see project_paths.py)
BASE_DIR = str(get_project_dir())

# Folders whose .eml contents are cleared, including every user's spamFolder.
FOLDERS_TO_CLEAR = ["inputUserFolder", "outputUserFolder", "spamFolder"]
SPAM_FOLDER_NAME = "spamFolder"


def clear_eml_files(folder):
    """Delete .eml files under folder. Returns (mail_removed, spam_removed)."""
    mail_removed = spam_removed = 0
    for root, _dirs, files in os.walk(folder):
        in_spam = os.path.basename(root) == SPAM_FOLDER_NAME
        for name in files:
            if name.lower().endswith(".eml"):
                os.remove(os.path.join(root, name))
                if in_spam:
                    spam_removed += 1
                else:
                    mail_removed += 1
    return mail_removed, spam_removed


def main():
    total_mail = total_spam = 0
    for name in FOLDERS_TO_CLEAR:
        folder = os.path.join(BASE_DIR, name)
        if not os.path.isdir(folder):
            print(f"  {name}: not found, skipped")
            continue
        mail, spam = clear_eml_files(folder)
        total_mail += mail
        total_spam += spam
        print(f"  {name}: removed {mail} email(s) and {spam} spam email(s)")
    print(f"Done. Removed {total_mail} email(s) and {total_spam} spam email(s); "
          f"user folders and spamFolders were kept.")


if __name__ == "__main__":
    main()
