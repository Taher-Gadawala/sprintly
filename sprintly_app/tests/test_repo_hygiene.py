"""FS2101-169: nobody can commit a database, a secret or cache files by accident."""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(__file__))


def _tracked():
    inside = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=ROOT, capture_output=True, text=True)
    if inside.returncode != 0:
        pytest.skip("not a git checkout")
    return subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()


def test_gitignore_covers_databases_secrets_and_caches():
    rules = open(os.path.join(ROOT, ".gitignore")).read().splitlines()
    for needed in ("instance/", "*.db", ".env", "__pycache__/"):          # the essentials; teams may add more
        assert needed in rules, f".gitignore is missing {needed}"


def test_no_database_cache_or_secret_file_is_tracked():
    bad = [f for f in _tracked() if f.endswith((".db", ".sqlite", ".sqlite3", ".pyc", ".pem", ".key"))
           or "__pycache__/" in f or f == ".env" or f.startswith("instance/")]
    assert bad == [], f"These files must not be in git: {bad}"


def test_env_example_has_no_real_secret():
    text = open(os.path.join(ROOT, ".env.example")).read()
    assert "SECRET_KEY=change-me" in text and "SMTP_PASSWORD=\n" in text


def test_no_hardcoded_secret_key_or_debug_in_source():
    source = open(os.path.join(ROOT, "app.py")).read()
    assert "debug=True" not in source and "secret_key = \"" not in source.lower()
