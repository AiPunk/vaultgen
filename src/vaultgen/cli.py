"""Command line interface: ``vaultgen generate|diagram|load|demo``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import sql
from .model import ModelError, VaultModel


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vaultgen", description="Data Vault 2.0 from a YAML model.")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="write ddl.sql, load.sql and model.mmd")
    g.add_argument("model", type=Path)
    g.add_argument("-o", "--out", type=Path, default=Path("build"))

    d = sub.add_parser("diagram", help="print a Mermaid diagram of the model")
    d.add_argument("model", type=Path)

    ld = sub.add_parser("load", help="create and load the vault in a DuckDB file")
    ld.add_argument("model", type=Path)
    ld.add_argument("--db", required=True, help="DuckDB database with the staging tables")
    ld.add_argument("--staging", type=Path, help="folder of CSV files to stage first")
    ld.add_argument("--load-dts", default=None, help="load timestamp, default: now")

    sub.add_parser("demo", help="run the brewery example on two load days")

    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            from .runner import demo

            demo()
            return 0

        model = VaultModel.from_yaml(a.model)
        if a.cmd == "generate":
            a.out.mkdir(parents=True, exist_ok=True)
            for name, text in (("ddl.sql", sql.ddl(model)), ("load.sql", sql.load(model)),
                               ("model.mmd", sql.mermaid(model))):
                (a.out / name).write_text(text, encoding="utf-8")
                print(f"wrote {a.out / name}")
        elif a.cmd == "diagram":
            print(sql.mermaid(model), end="")
        elif a.cmd == "load":
            from datetime import datetime

            import duckdb

            from .runner import counts, run, stage_csv

            con = duckdb.connect(a.db)
            if a.staging:
                stage_csv(con, a.staging)
            run(con, model, a.load_dts or datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            for t, n in counts(con, model).items():
                print(f"{t:<30}{n:>8}")
    except (ModelError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
