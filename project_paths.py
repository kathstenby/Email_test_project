"""
project_paths.py

One place that decides where the Email_test_project folder is, so no script
has a user name or drive letter written into it. Works on Windows, macOS and
Linux.

The project folder is the first of these that exists:

  1. The folder in the EMAIL_TEST_PROJECT_DIR environment variable, if set
     (lets anyone run the project from any location).
  2. <home>/Documents/Email_test_project
       Windows: C:\\Users\\<user>\\Documents\\Email_test_project
       macOS  : /Users/<user>/Documents/Email_test_project
  3. On Windows, the OneDrive Documents folder, which many PCs use instead:
       C:\\Users\\<user>\\OneDrive\\Documents\\Email_test_project
  4. The folder these scripts are in (so a copy of the project anywhere
     else still works).

Usage:
    from project_paths import get_project_dir
    project_dir = get_project_dir()
"""

import os
import platform
from pathlib import Path

PROJECT_FOLDER_NAME = "Email_test_project"
ENV_OVERRIDE = "EMAIL_TEST_PROJECT_DIR"


def documents_folders():
    """The user's Documents folder(s) to look in, for this operating system."""
    # Path.home() is the user's home folder on every OS (C:\Users\<user> on
    # Windows, /Users/<user> on macOS, /home/<user> on Linux). It does not
    # need the login name, a drive letter or a path separator.
    home = Path.home()
    folders = [home / "Documents"]

    # platform.system() returns 'Windows', 'Darwin' (macOS) or 'Linux'.
    if platform.system() == "Windows":
        # Documents is often moved into OneDrive on Windows.
        for var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
            onedrive = os.environ.get(var)
            if onedrive:
                folders.append(Path(onedrive) / "Documents")
    return folders


def candidate_project_dirs():
    """Every place the project folder is looked for, in order."""
    candidates = []
    override = os.environ.get(ENV_OVERRIDE)
    if override:
        candidates.append(Path(override).expanduser())
    candidates += [docs / PROJECT_FOLDER_NAME for docs in documents_folders()]
    candidates.append(Path(__file__).resolve().parent)

    unique = []                       # drop repeats, keep the order
    for c in candidates:
        if str(c).lower() not in (str(u).lower() for u in unique):
            unique.append(c)
    return unique


def get_project_dir():
    """Return the Email_test_project folder as a Path (see module notes)."""
    for folder in candidate_project_dirs():
        if folder.is_dir():
            return folder.resolve()
    # Cannot normally happen: the scripts' own folder always exists.
    raise FileNotFoundError(
        f"Could not find the {PROJECT_FOLDER_NAME} folder. Looked in: "
        + ", ".join(str(c) for c in candidate_project_dirs()))


def print_project_dir_report():
    """Print the operating system, every folder looked in, and the project
    folder that will be used. Returns the project folder."""
    project_dir = get_project_dir()
    print(f"Operating system : {platform.system()} {platform.release()}")
    print("Looked in        :")
    for c in candidate_project_dirs():
        print(f"    {'found  ' if c.is_dir() else 'missing'}  {c}")
    print(f"Project folder   : {project_dir}", flush=True)
    return project_dir


if __name__ == "__main__":
    print_project_dir_report()
