# vaultgen

**Data Vault 2.0 from a 40-line YAML model: tables, load SQL and a diagram,
runnable on DuckDB in seconds.**

Data Vault separates *what exists* (hubs with business keys), *how things
relate* (links) and *what we know about them over time* (satellites). The
pattern is simple, but writing the hash keys, hashdiffs and insert-only loads
by hand for hundreds of source tables is slow and error-prone. vaultgen
generates them from a model description.

```mermaid
flowchart LR
    hub_ingredient["HUB ingredient<br/><small>ingredient_code</small>"]
    hub_brew["HUB brew<br/><small>brew_no</small>"]
    link_brew_ingredient{{"LINK brew_ingredient"}}
    link_brew_ingredient --- hub_brew
    link_brew_ingredient --- hub_ingredient
    sat_ingredient_details(["SAT ingredient_details<br/><small>4 attributes</small>"])
    hub_ingredient --- sat_ingredient_details
    sat_brew_status(["SAT brew_status<br/><small>4 attributes</small>"])
    hub_brew --- sat_brew_status
    sat_brew_ingredient_amount(["SAT brew_ingredient_amount<br/><small>1 attribute</small>"])
    link_brew_ingredient --- sat_brew_ingredient_amount
    classDef hub fill:#222,color:#fff,stroke:#222
    classDef link fill:#888,color:#fff,stroke:#888
    classDef sat fill:#fff,color:#222,stroke:#222
    class hub_ingredient,hub_brew hub
    class link_brew_ingredient link
    class sat_ingredient_details,sat_brew_status,sat_brew_ingredient_amount sat
```

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
vaultgen demo
```

The demo loads two days of data from Sepplpetters, a fictitious
microbrewery. On day 2 the hop price changes, two brews change status, a new
brew arrives with a sloppily typed key (`b-2026-003 `) and a new malt is used:

```
table                          after day 1 after day 2
hub_ingredient                           5           6
hub_brew                                 2           3
link_brew_ingredient                     7          10
sat_ingredient_details                   5           7
sat_brew_status                          2           5
sat_brew_ingredient_amount               7          10

History of HOP-HALL in sat_ingredient_details:
  2026-12-01 06:00:00  HOP-HALL  24.00 EUR/kg
  2026-12-02 06:00:00  HOP-HALL  27.50 EUR/kg
```

Hubs and links only grow; satellites add a row only when an attribute
changed. The sloppy key ends up in the same hub entry as `B-2026-003` from the
recipe table, because hash keys are built from trimmed, upper-cased values.

## Use it on your own model

```yaml
name: brewery
record_source: brewery_erp

hubs:
  - name: brew
    business_key: brew_no
    source: stg_brews

links:
  - name: brew_ingredient
    hubs: [brew, ingredient]
    source: stg_brew_ingredients     # key columns default to the hubs' business keys

satellites:
  - name: brew_status
    parent: brew                     # a hub or a link
    source: stg_brews
    attributes: {beer_style: VARCHAR, volume_l: INTEGER, status: VARCHAR}
```

The full example is in [`src/vaultgen/demo/model.yaml`](src/vaultgen/demo/model.yaml).

```bash
vaultgen generate model.yaml -o build      # ddl.sql, load.sql, model.mmd
vaultgen diagram model.yaml                # Mermaid diagram on stdout
vaultgen load model.yaml --db vault.duckdb --staging ./csv --load-dts "2026-12-01 06:00:00"
```

See the generated [DDL](examples/brewery-output/ddl.sql) and
[load SQL](examples/brewery-output/load.sql) for the brewery model.

## Conventions

* Hash keys: `MD5` over upper-cased, trimmed business keys joined with `||`
* Every row carries `load_dts` and `record_source`
* Hubs are also fed from link sources, so a link never points to a missing hub
* Satellites compare a `hashdiff` with the latest row per key and insert only
  new or changed records; loading the same data twice changes nothing
* Staging tables are expected to hold one row per key and load

The SQL targets DuckDB and stays close to ANSI SQL, so porting it to
Snowflake, Databricks or PostgreSQL is mostly a matter of types.

## Not (yet) covered

Multi-active satellites, same-as and hierarchical links, effectivity
satellites, deletes, point-in-time and bridge tables. For production work at
scale, dbt packages such as AutomateDV or datavault4dbt are the more complete
choice; vaultgen is meant to make the pattern easy to understand and try.

## Background

I designed a Data Mesh and Data Vault 2.0 architecture for an insurer's core
system and built tooling that moved more than 1,500 source tables into the
vault. vaultgen is a new, independent and much smaller implementation of the
idea. It contains no code from client projects.

## Development

```bash
pip install -e ".[dev]"
ruff check .
pytest -q
```

## License

MIT
