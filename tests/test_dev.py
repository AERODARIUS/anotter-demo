"""Host-side tests for credential safety and configuration validation; no Docker needed."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("dev", Path(__file__).resolve().parents[1] / "scripts/dev.py")
dev = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dev)


class EnvironmentTests(unittest.TestCase):
    def generated(self, directory):
        path = Path(directory) / ".env"
        dev.init_env(path)
        return path, dev.read_env(path)

    def test_generated_secrets_are_valid_distinct_and_not_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            path, env = self.generated(directory)
            dev.validate_env(env)
            before = path.read_bytes()
            dev.init_env(path)
            self.assertEqual(before, path.read_bytes())
            self.assertEqual(len(dev.SECRET_NAMES), len({env[key] for key in dev.SECRET_NAMES}))

    def test_example_is_rejected_without_secrets(self):
        with self.assertRaisesRegex(ValueError, "DB_PASSWORD"):
            dev.validate_env(dev.read_env(dev.ROOT / ".env.example"))

    def test_reused_secrets_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            _, env = self.generated(directory)
            env["WP_ADMIN_PASSWORD"] = env["DB_PASSWORD"]
            with self.assertRaisesRegex(ValueError, "distinct"):
                dev.validate_env(env)

    def test_local_url_must_match_port(self):
        with tempfile.TemporaryDirectory() as directory:
            _, env = self.generated(directory)
            env["HTTP_PORT"] = "8090"
            with self.assertRaisesRegex(ValueError, "port must match"):
                dev.validate_env(env)
            env["SITE_URL"] = "http://localhost:8090"
            dev.validate_env(env)

    def test_invalid_port_diagnostics_withhold_config_values(self):
        with tempfile.TemporaryDirectory() as directory:
            _, env = self.generated(directory)
            for key, value in (("HTTP_PORT", "synthetic-bytes"), ("SITE_URL", "http://localhost:synthetic-bytes")):
                with self.subTest(key=key), self.assertRaises(ValueError) as failure:
                    dev.validate_env(env | {key: value})
                self.assertNotIn("synthetic-bytes", str(failure.exception))

    def test_invalid_shipping_cost_and_gateway_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            _, env = self.generated(directory)
            env["DEMO_FLAT_RATE_COST"] = "-20"
            with self.assertRaisesRegex(ValueError, "nonnegative"):
                dev.validate_env(env)
            env["DEMO_FLAT_RATE_COST"] = "220.50"
            env["DEMO_ENABLE_COD"] = "true"
            with self.assertRaisesRegex(ValueError, "yes or no"):
                dev.validate_env(env)

    def test_unsafe_dotenv_and_duplicate_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            for content in ("VALUE=${TOKEN}\n", "VALUE=one\nVALUE=two\n"):
                path.write_text(content)
                with self.assertRaises(ValueError):
                    dev.read_env(path)

    def test_demo_port_publishing_checks_docker_server_version(self):
        for version, safe in (("27.5.1", False), ("28.0.0-rc.1", False), ("28.0.0", True), ("29.0.0+vendor", True)):
            with self.subTest(version=version), patch.object(
                dev, "execute", return_value=subprocess.CompletedProcess([], 0, f"linux {version}\n")
            ):
                dev.require_docker()
                if safe:
                    dev.require_docker(publishes_port=True)
                else:
                    with self.assertRaisesRegex(RuntimeError, "loopback port isolation"):
                        dev.require_docker(publishes_port=True)

    def test_isolated_settings_are_in_the_initial_env(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "qa.env"
            dev.init_env(path, settings={"COMPOSE_PROJECT_NAME": "qa", "HTTP_PORT": "8095",
                                         "SITE_URL": "http://localhost:8095"})
            env = dev.read_env(path)
            dev.validate_env(env)
            self.assertEqual(env["COMPOSE_PROJECT_NAME"], "qa")
            self.assertEqual(env["HTTP_PORT"], "8095")

    def test_compose_filters_ambient_defaults_without_mutating_parent(self):
        with patch.object(dev.os, "environ", {"PUBLIC_SITE_URL": "https://demo.trycloudflare.com",
                                              "HTTP_PORT": "8095", "DOCKER_CONTEXT": "desktop-linux"}), patch.object(
            dev, "execute"
        ) as execute:
            dev.compose("config", "--quiet")
            self.assertEqual(execute.call_args.kwargs["env"], {"DOCKER_CONTEXT": "desktop-linux"})
            self.assertEqual(os.environ["HTTP_PORT"], "8095")


if __name__ == "__main__":
    unittest.main()
