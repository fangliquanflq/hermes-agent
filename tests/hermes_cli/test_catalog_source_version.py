"""The in-tree plugin catalog must not require a newer Hermes than this source release (#122054)."""

import pytest

from hermes_cli.plugin_catalog import load_catalog
from hermes_cli.plugins_manifest import version_satisfies
from hermes_cli.version_info import get_version_info


def test_source_release_satisfies_its_catalog_requirements():
    info = get_version_info()
    if info.source == "git" and info.base_version == "unknown":
        pytest.skip("release tags unavailable in this source checkout")

    entries = load_catalog()
    assert entries
    incompatible = [
        f"{entry.name}: {entry.requires_hermes}"
        for entry in entries
        if entry.requires_hermes and not version_satisfies(entry.requires_hermes, info.base_version)
    ]
    assert not incompatible, f"source release {info.base_version} cannot install: {incompatible}"
