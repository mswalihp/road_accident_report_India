# Data dictionary

All files are UTF-8 CSV. Codes: `geo` is a 2-letter State/UT code (`data/reference/states.csv`),
`IN` for India, or a city name for city rows.

## data/processed/facts_long.csv — every extracted value (master table)

| column | meaning |
|---|---|
| edition | Report edition the value came from (e.g. 2024) |
| source | Annexure / table in that edition (e.g. `Annexure 35`) |
| pdf_page | Page in the PDF (first page of the annexure) |
| geo_type | `state`, `city` or `india` (printed Total row) |
| geo, geo_name, state_code | Area code, name, parent state (for cities) |
| year | Reference year of the value |
| road_category | `All roads`, `National Highways` (incl. expressways), `State Highways`, `Other roads` |
| dim1, cat1 | First breakdown (e.g. `traffic_violation` = `Over-speeding`) |
| dim2, cat2 | Second breakdown (e.g. `nh_agency` = `NHAI`, `sex` = `Female`) |
| victim_group | For age×sex tables: All victims / Drivers / Passengers / Pedestrians |
| metric | `accidents`, `fatal_accidents`, `killed`, `injured`, `grievous_injured`, `minor_injured`, `*_rank`, `*_share_pct`, `*_per_lakh_pop`, `*_per_10k_vehicles`, `*_per_10k_km_road`, `severity`, `registered_vehicles_share_pct`, `*_change` |
| value | Number |
| note | Set when a value was repaired (see `data/validation/repairs_2024.csv`) |

Breakdown dimensions available: accident_type, nh_agency, victim_road_user, impacting_vehicle,
traffic_violation, collision_type, road_environment, road_feature, junction_type, traffic_control,
weather, vehicle_age, load_condition, age_group × sex, safety_device_not_used × person_type,
driver_licence, area (urban/rural), month, time_of_day.

## Other processed files

| file | grain | content |
|---|---|---|
| national_timeseries.csv | India × year (1970–2024) | accidents, killed, injured, fatal accidents (2005+), population, vehicles, road length, rates |
| city_totals.csv | city × year (2023–24) | accidents, killed, injured, ranks, severity |
| state_denominators.csv | state × denominator × year | population 2021–24, vehicles 2022, road km 2022, with error bound |
| state_core.csv | state × year × road category | counts, KSI, severity, rates per lakh / 10k vehicles / 1,000 km, share of state |
| ksi_by_dimension_2024.csv | area × dimension × category | accidents, killed, grievous, minor, KSI, severity, shares |
| state_indicators_2024.csv | state | ~95 derived indicators (see indicator_dictionary.csv) |
| reporting_quality_2024.csv | state | under-reporting diagnostics, composite score, tier, flags |
| indicator_dictionary.csv | indicator | definition, formula, source annexures, caveat |

## Validation outputs (data/validation/)

| file | content |
|---|---|
| column_total_checks_2024.csv | Every count column: sum of States/UTs vs printed Total (957/957 match) |
| validation_issues_2024.csv | Any failing check (empty for 2024) |
| repairs_2024.csv | 24 cells (in 13 small States/UTs) in Annexure 30 where the PDF printed two cells run together; split using row and column totals |
