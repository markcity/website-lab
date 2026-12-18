"""Generate one Apache bcrypt login locally. Never pass passwords as arguments."""
import getpass
import os
import re
import subprocess
import warnings
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "var/staging/.htpasswd"


def main():
    if OUT.exists():
        raise SystemExit("Password file already exists. Refusing to overwrite it.")
    username = input("Staging username: ").strip()
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", username):
        raise SystemExit("Use 1-64 letters, digits, dots, underscores or hyphens.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("Unique staging password (20-64 ASCII characters, no spaces): ")
        confirmation = getpass.getpass("Confirm password: ")
    if not re.fullmatch(r"[!-~]{20,64}", password) or password != confirmation:
        raise SystemExit("Invalid or mismatched passwords.")
    digest = subprocess.check_output(
        ["php", "-r", "echo password_hash(stream_get_contents(STDIN), PASSWORD_BCRYPT, ['cost'=>12]);"],
        input=password.encode("ascii"),
    ).decode("ascii")
    if not re.fullmatch(r"\$2y\$\d\d\$[./a-zA-Z0-9]{53}", digest):
        raise SystemExit("PHP did not produce a valid hash.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(OUT, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as file:
        file.write(f"{username}:{digest}\n".encode("ascii"))
    print("Created var/staging/.htpasswd. Upload only to /var/www/assessment-private/.")


if __name__ == "__main__":
    main()
