"""Synchronize the canonical oasira_common package into HACS repositories."""

from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "oasira_common"
SOURCE_BLUEPRINTS = ROOT / "blueprints"
TARGETS = (
    ROOT.parent / "Oasira_B2C" / "custom_components" / "oasira_b2c" / "oasira_common",
    ROOT.parent / "oasira_b2b" / "custom_components" / "oasira_b2b" / "oasira_common",
)


def main() -> None:
    for target in TARGETS:
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(SOURCE, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        target_blueprints = target / "blueprints"
        if target_blueprints.exists():
            shutil.rmtree(target_blueprints)
        shutil.copytree(SOURCE_BLUEPRINTS, target_blueprints)
        print(f"Synced {SOURCE} -> {target}")
        print(f"Synced {SOURCE_BLUEPRINTS} -> {target_blueprints}")


if __name__ == "__main__":
    main()
