"""Safe online backup, encryption, retention, off-host copy, and restore utility for MindMitra SQLite.

Usage:
    python scripts/backup_db.py --db screening.db
    python scripts/backup_db.py --db screening.db --encrypt --keep-days 14 --keep-count 14
    python scripts/backup_db.py --restore backups/screening-20261227T120000Z.db.enc --target screening.db
    python scripts/backup_db.py --generate-key
    python scripts/backup_db.py --schedule-help

Environment variables:
    MINDMITRA_BACKUP_KEY          Fernet symmetric key for encrypting/decrypting backups (.db.enc).
    MINDMITRA_BACKUP_OFFHOST_DIR  Optional mounted off-host / object-sync folder for encrypted copy.
"""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time

from cryptography.fernet import Fernet, InvalidToken


def generate_backup_key():
    """Return a freshly generated URL-safe base64 Fernet key."""
    return Fernet.generate_key().decode("ascii")


def _fernet(key=None):
    raw = (key if key is not None else os.environ.get("MINDMITRA_BACKUP_KEY", "")).strip()
    if not raw:
        raise ValueError("Set MINDMITRA_BACKUP_KEY to encrypt or decrypt backups.")
    return Fernet(raw.encode("ascii"))


def verify_sqlite_integrity(db_path):
    with closing(sqlite3.connect(str(db_path), timeout=10)) as con:
        row = con.execute("PRAGMA integrity_check").fetchone()
        if not row or row[0] != "ok":
            raise RuntimeError("SQLite integrity_check failed.")


def backup_sqlite(source_path, dest_path, encrypt=False, encryption_key=None, offhost_dir=""):
    """Create a verified online SQLite backup (optionally Fernet-encrypted + off-host copy)."""
    src = Path(source_path)
    if not src.exists():
        raise FileNotFoundError(f"Database file not found: {src}")
    dst = Path(dest_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        raw_copy = Path(tmpdir) / "backup.db"
        with closing(sqlite3.connect(str(src), timeout=10)) as src_con:
            with closing(sqlite3.connect(str(raw_copy), timeout=10)) as dst_con:
                src_con.backup(dst_con)
        verify_sqlite_integrity(raw_copy)

        temp_final = dst.with_name(dst.name + ".tmp")
        if encrypt:
            cipher = _fernet(encryption_key)
            temp_final.write_bytes(cipher.encrypt(raw_copy.read_bytes()))
        else:
            shutil.copy2(raw_copy, temp_final)
        os.replace(temp_final, dst)

    if offhost_dir:
        target_dir = Path(offhost_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        off_tmp = target_dir / (dst.name + ".tmp")
        off_dst = target_dir / dst.name
        shutil.copy2(dst, off_tmp)
        os.replace(off_tmp, off_dst)
    return dst


def restore_sqlite(backup_path, target_path, encryption_key=None):
    """Verify and atomically restore a plain or Fernet-encrypted backup.

    Never overwrites an existing valid target database if decryption or integrity checks fail.
    """
    src = Path(backup_path)
    if not src.exists():
        raise FileNotFoundError(f"Backup file not found: {src}")
    dst = Path(target_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        candidate = Path(tmpdir) / "restored.db"
        if src.suffix == ".enc":
            cipher = _fernet(encryption_key)
            try:
                decrypted = cipher.decrypt(src.read_bytes())
            except InvalidToken as exc:
                raise RuntimeError("Backup decryption failed; invalid key or corrupted file.") from exc
            candidate.write_bytes(decrypted)
        else:
            shutil.copy2(src, candidate)
        verify_sqlite_integrity(candidate)

        staged = dst.with_name(dst.name + ".restore_tmp")
        shutil.copy2(candidate, staged)
        os.replace(staged, dst)
    return dst


def apply_retention(backup_dir, keep_days=14, keep_count=14):
    """Delete expired backups while NEVER deleting the last remaining backup file."""
    directory = Path(backup_dir)
    if not directory.exists():
        return []
    files = sorted(
        (p for p in directory.iterdir() if p.is_file() and (p.name.endswith(".db") or p.name.endswith(".db.enc"))),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if len(files) <= 1:
        return []
    cutoff = time.time() - max(1, keep_days) * 86400
    keep_min = max(1, keep_count)
    removed = []
    for idx, path in enumerate(files):
        if idx < keep_min:
            continue
        if path.stat().st_mtime < cutoff:
            path.unlink()
            removed.append(path)
    return removed


SCHEDULE_HELP = """Daily Backup Scheduling Examples:

Windows Task Scheduler (run daily at 02:30 AM):
  schtasks /Create /SC DAILY /TN "MindMitraBackup" /ST 02:30 ^
    /TR "C:\\projects\\mindmitra\\.venv\\Scripts\\python.exe C:\\projects\\mindmitra\\scripts\\backup_db.py --db C:\\projects\\mindmitra\\screening.db --encrypt --keep-days 14 --keep-count 14"

Linux cron (run daily at 02:30 UTC):
  30 2 * * * /opt/mindmitra/.venv/bin/python /opt/mindmitra/scripts/backup_db.py --db /home/screening.db --encrypt --keep-days 14 --keep-count 14
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description="Back up, encrypt, prune, and restore MindMitra SQLite database.")
    parser.add_argument("--db", default="screening.db", help="Source SQLite database path.")
    parser.add_argument("--out", default="", help="Destination backup file path.")
    parser.add_argument("--encrypt", action="store_true", help="Encrypt backup with MINDMITRA_BACKUP_KEY (Fernet).")
    parser.add_argument("--offhost-dir", default=os.environ.get("MINDMITRA_BACKUP_OFFHOST_DIR", ""), help="Optional off-host directory.")
    parser.add_argument("--keep-days", type=int, default=14, help="Retain backups newer than N days.")
    parser.add_argument("--keep-count", type=int, default=14, help="Always retain at least N most recent backups.")
    parser.add_argument("--restore", default="", help="Restore from backup file (.db or .db.enc).")
    parser.add_argument("--target", default="screening.db", help="Target path for --restore.")
    parser.add_argument("--generate-key", action="store_true", help="Print a new Fernet key for MINDMITRA_BACKUP_KEY.")
    parser.add_argument("--schedule-help", action="store_true", help="Print cron / Task Scheduler setup commands.")
    args = parser.parse_args(argv)

    if args.generate_key:
        print(generate_backup_key())
        return 0
    if args.schedule_help:
        print(SCHEDULE_HELP)
        return 0
    if args.restore:
        try:
            dst = restore_sqlite(args.restore, args.target)
        except Exception as exc:
            print(f"Restore failed: {exc}", file=sys.stderr)
            return 1
        print(f"Restore completed and verified (integrity_check=ok): {dst}")
        return 0

    suffix = ".db.enc" if args.encrypt else ".db"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = args.out or f"backups/screening-{stamp}{suffix}"
    try:
        dst = backup_sqlite(args.db, out, encrypt=args.encrypt, offhost_dir=args.offhost_dir)
        pruned = apply_retention(Path(dst).parent, keep_days=args.keep_days, keep_count=args.keep_count)
    except Exception as exc:
        print(f"Backup failed: {exc}", file=sys.stderr)
        return 1
    print(f"Backup completed and verified: {dst} (pruned: {len(pruned)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
