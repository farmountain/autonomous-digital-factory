import subprocess
import sys
from pathlib import Path


def run_checker(name: str) -> subprocess.CompletedProcess:
    root = Path(__file__).resolve().parents[1]

    return subprocess.run(
        [sys.executable, f"scripts/{name}"],
        cwd=root,
        capture_output=True,
        text=True,
    )


def test_models_conform_to_week1_spec():

    result = run_checker("verify_models.py")

    assert result.returncode == 0, result.stdout + result.stderr


def test_adrs_conform_to_week1_spec():

    result = run_checker("verify_adrs.py")

    assert result.returncode == 0, result.stdout + result.stderr


def test_adversarial_workshop_matches_the_spec():
    """Section 11: every attack must produce the documented outcome."""

    result = run_checker("adversarial_workshop.py")

    assert result.returncode == 0, result.stdout + result.stderr
