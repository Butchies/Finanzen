import fcntl
import getpass
import os
import secrets
import pyotp
import vault


def main():
    os.umask(0o077)
    vault.ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (vault.ROOT / ".server.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if vault.FILE.exists():
            raise SystemExit("FinanzDaten.txt ist bereits vorhanden.")
        pw = getpass.getpass("Neues Passwort (mindestens 12 Zeichen): ")
        if len(pw) < 12 or pw != getpass.getpass("Passwort wiederholen: "):
            raise SystemExit("Passwörter zu kurz oder unterschiedlich.")
        secret = pyotp.random_base32()
        print(
            "Authenticator-App öffnen und diesen Einrichtungsschlüssel eintragen:",
            secret,
        )
        if not pyotp.TOTP(secret).verify(
            input("Sechsstelliger Code: ").strip(), valid_window=1
        ):
            raise SystemExit("Code ungültig.")
        salt = secrets.token_bytes(16)
        vault.write(vault.derive(pw, salt), salt, [["2", secret]])
        print("Konto eingerichtet.")


if __name__ == "__main__":
    main()
