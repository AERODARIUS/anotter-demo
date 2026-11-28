#!/usr/bin/env python3
"""Create private, separate M05 QA credentials/volumes without touching the demo .env."""
import dev

target = dev.PRIVATE_WORK / "qa.env"
settings = {
    "COMPOSE_PROJECT_NAME": "anotter-m05-qa",
    "HTTP_PORT": "8095",
    "SITE_URL": "http://localhost:8095",
    "APP_ENV": "local",
    "PUBLIC_SITE_URL": "",
}
dev.require_private_path(target)
target.parent.mkdir(parents=True, exist_ok=True)
dev.init_env(target, settings=settings)
env = dev.read_env(target)
dev.validate_env(env)
if any(env.get(key, "") != value for key, value in settings.items()):
    raise SystemExit("Existing QA environment does not match the isolated project configuration.")
print(f"QA file: {target}. Project anotter-m05-qa, loopback port 8095.")
print("Set ANOTTER_ENV_FILE to that absolute path for setup/tests. Never publish it.")
