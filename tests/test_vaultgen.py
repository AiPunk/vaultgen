from importlib.resources import files

import duckdb
import pytest

from vaultgen import sql
from vaultgen.cli import main
from vaultgen.model import ModelError, VaultModel
from vaultgen.runner import counts, demo, run, stage_csv

DEMO = files("vaultgen").joinpath("demo")


@pytest.fixture
def model():
    return VaultModel.from_yaml(DEMO / "model.yaml")


def test_model_defaults(model):
    link = model.links["brew_ingredient"]
    assert link.keys == {"brew": ["brew_no"], "ingredient": ["ingredient_code"]}
    assert model.satellites["brew_ingredient_amount"].keys == ["brew_no", "ingredient_code"]


@pytest.mark.parametrize(
    "bad, message",
    [
        ({"hubs": []}, "at least one hub"),
        ({"hubs": [{"name": "a", "source": "s"}]}, "missing business_key"),
        ({"hubs": [{"name": "a", "business_key": "k", "source": "s"}],
          "links": [{"name": "l", "hubs": ["a", "b"], "source": "s"}]}, "unknown hub"),
        ({"hubs": [{"name": "a", "business_key": "k", "source": "s"}],
          "satellites": [{"name": "a", "parent": "a", "source": "s", "attributes": ["x"]}]}, "unique"),
    ],
)
def test_invalid_models_are_rejected(bad, message):
    with pytest.raises(ModelError, match=message):
        VaultModel.from_dict(bad)


def test_hash_ignores_case_and_whitespace():
    con = duckdb.connect()
    expr = sql.hash_expr(["k"])
    a = con.execute(f"SELECT {expr} FROM (SELECT 'b-2026-003 ' AS k)").fetchone()[0]
    b = con.execute(f"SELECT {expr} FROM (SELECT 'B-2026-003' AS k)").fetchone()[0]
    assert a == b and len(a) == 32


def test_demo_tracks_history():
    r = demo(verbose=False)
    assert r["day1"]["hub_brew"] == 2
    assert r["day2"]["hub_brew"] == 3  # 'b-2026-003 ' and 'B-2026-003' are one key
    assert r["day2"]["sat_brew_status"] == 5  # two status changes, one new brew
    prices = [float(p) for _, _, p in r["hop_price_history"]]
    assert prices == [24.0, 27.5]


def test_loading_the_same_day_twice_changes_nothing(model):
    con = duckdb.connect()
    stage_csv(con, DEMO / "day1")
    run(con, model, "2026-12-01 06:00:00")
    first = counts(con, model)
    run(con, model, "2026-12-01 07:00:00")
    assert counts(con, model) == first


def test_generate_writes_files(tmp_path):
    assert main(["generate", str(DEMO / "model.yaml"), "-o", str(tmp_path)]) == 0
    assert "CREATE TABLE IF NOT EXISTS hub_brew" in (tmp_path / "ddl.sql").read_text()
    assert (tmp_path / "model.mmd").read_text().startswith("flowchart LR")
