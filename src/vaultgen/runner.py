"""Execute generated SQL against DuckDB, and the brewery demo."""

from __future__ import annotations

from importlib.resources import as_file, files
from pathlib import Path

from . import sql
from .model import VaultModel


def stage_csv(con, folder: Path) -> list[str]:
    """(Re)create one staging table per CSV file in ``folder``."""
    names = []
    for csv in sorted(folder.glob("*.csv")):
        con.execute(
            f"CREATE OR REPLACE TABLE {csv.stem} AS SELECT * FROM read_csv(?, header = true)",
            [str(csv)],
        )
        names.append(csv.stem)
    return names


def run(con, model: VaultModel, load_dts: str) -> None:
    con.execute(sql.ddl(model))
    con.execute(sql.load(model, f"TIMESTAMP '{load_dts}'"))


def counts(con, model: VaultModel) -> dict[str, int]:
    tables = (
        [sql.table("hub", h) for h in model.hubs]
        + [sql.table("link", x) for x in model.links]
        + [sql.table("sat", s) for s in model.satellites]
    )
    return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}


def demo(db: str = ":memory:", verbose: bool = True) -> dict:
    import duckdb

    con = duckdb.connect(db)
    root = files("vaultgen").joinpath("demo")
    with as_file(root) as demo_dir:
        model = VaultModel.from_yaml(demo_dir / "model.yaml")
        results = {}
        for day, ts in (("day1", "2026-12-01 06:00:00"), ("day2", "2026-12-02 06:00:00")):
            stage_csv(con, demo_dir / day)
            run(con, model, ts)
            results[day] = counts(con, model)

    history = con.execute(
        """
        SELECT h.ingredient_code, s.load_dts, s.price_per_kg
        FROM hub_ingredient h JOIN sat_ingredient_details s USING (hk_ingredient)
        WHERE h.ingredient_code = 'HOP-HALL' ORDER BY s.load_dts
        """
    ).fetchall()
    results["hop_price_history"] = history

    if verbose:
        print(f"{'table':<30}{'after day 1':>12}{'after day 2':>12}")
        for t in results["day1"]:
            print(f"{t:<30}{results['day1'][t]:>12}{results['day2'][t]:>12}")
        print("\nHistory of HOP-HALL in sat_ingredient_details:")
        for code, ts, price in history:
            print(f"  {ts}  {code}  {price} EUR/kg")
    return results
