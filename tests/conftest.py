"""Builds one fresh warehouse per test run, from newly simulated source files.

The tests therefore cover the whole path, and never depend on files left by an earlier run.
"""

from __future__ import annotations

import duckdb
import pytest

from olive_analytics.load import load_raw
from olive_analytics.pipeline import run_dbt
from olive_analytics.simulate.raw_files import write_raw_files
from olive_analytics.simulate.world import World, simulate


@pytest.fixture(scope="session")
def world() -> World:
    """What really happened in the simulated company: the truth to compare against."""
    return simulate()


@pytest.fixture(scope="session")
def raw_files(world, tmp_path_factory):
    folder = tmp_path_factory.mktemp("source") / "raw"
    folder.mkdir()
    problems = write_raw_files(world, folder, folder.parent / "answer_key.json")
    return folder, problems


@pytest.fixture(scope="session")
def warehouse(raw_files, tmp_path_factory):
    path = tmp_path_factory.mktemp("warehouse") / "test.duckdb"
    load_raw(raw_files[0], path)
    run_dbt("build", warehouse=path)
    with duckdb.connect(str(path)) as con:
        yield con
