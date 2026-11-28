#!/usr/bin/env python3
"""Private native MySQL and WordPress backup. Backup contents stay off stdout."""
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys

import dev


def backup(directory: Path) -> Path:
    dev.require_private_path(directory)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    partial = directory / (stamp + ".incomplete")
    partial.mkdir(mode=0o700, parents=True)

    # Use MySQL's matching client. Alpine WP-CLI's client lacks caching_sha2_password.
    exports = (
        ("database.sql", "db", "sh", "-c",
         'MYSQL_PWD="$MYSQL_PASSWORD" mysqldump --single-transaction --no-tablespaces --hex-blob --default-character-set=utf8mb4 -u "$MYSQL_USER" "$MYSQL_DATABASE"'),
        ("wordpress.tar.gz", "--user", "33:33", "wordpress", "tar", "-C", "/var/www/html",
         "--exclude=./wp-config.php", "--exclude=./wp-cli.yml",
         "--exclude=./wp-content/themes/anotter-demo",
         "--exclude=./wp-content/plugins/anotter-demo-foundation", "-czf", "-", "."),
    )
    for name, *command in exports:
        path = partial / name
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            dev.compose("exec", "-T", *command, stream_to=stream)
        if path.stat().st_size < 1000:
            raise RuntimeError("Backup incomplete.")

    return partial.rename(directory / stamp)


def main() -> int:
    try:
        env = dev.read_env(dev.ENV_FILE)
        dev.validate_env(env)
        dev.require_local_demo(env)
        dev.require_docker()
        target = backup(dev.PRIVATE_WORK / "private-backups")
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        print("ERROR: Backup failed. Inspect the private destination and services before retrying.", file=sys.stderr)
        return 1
    print(f"PASS: private database and WordPress backups created under {target}.")
    print("Preserve .env privately as well. Backups contain private data; never export or commit them.")
    print("Host-mounted config/theme/plugin source is excluded; preserve the working tree separately.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
