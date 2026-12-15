"""Schema of the application database (one SQLite file the GUI reads).

Values are stored in SI units, exactly as in the normalized databases
(``data/database``) and the analysis results (``data/results``) they come from.
Bump ``SCHEMA_VERSION`` whenever a table or column changes, so an app that
finds an older file says so instead of failing halfway through loading.
"""

SCHEMA_VERSION = 2

TABLES = (
    "metadata",
    "sources",
    "oils",
    "experiments",
    "distributions",
    "ift_references",
    "ssdi_calibrations",
    "ssdi_model_selection",
    "ssdi_selection_guard",
    "ssdi_selection_criteria",
    "ssmd_calibrations",
    "ssmd_model_selection",
    "ssmd_selection_guard",
    "ssmd_selection_criteria",
    "f95_coefficients",
    "f95_decisions",
    "f95_comparisons",
    "f95_criteria",
)

SCHEMA = """
PRAGMA foreign_keys = ON;

-- Build information: schema_version, built_at, app_version.
CREATE TABLE metadata (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Files the database was built from, to detect a stale copy.
CREATE TABLE sources (
    name     TEXT PRIMARY KEY,
    path     TEXT NOT NULL,
    sha256   TEXT,              -- NULL: optional file that did not exist
    size     INTEGER,
    modified TEXT
);

-- Oil catalogue (data/database/oil_properties.xlsx).
CREATE TABLE oils (
    oil_id                             INTEGER PRIMARY KEY,
    oil_name                           TEXT NOT NULL,
    density                            REAL,
    assay_source_file                  TEXT,
    assay_density_15c                  REAL,
    api_gravity                        REAL,
    uopk                               REAL,
    sulfur_fraction                    REAL,
    total_nitrogen_fraction            REAL,
    basic_nitrogen_fraction            REAL,
    total_acid_number                  REAL,
    kinematic_viscosity_20c            REAL,
    kinematic_viscosity_40c            REAL,
    kinematic_viscosity_50c            REAL,
    assay_pour_point                   REAL,
    assay_wax_fraction                 REAL,
    asphaltenes_c7_fraction            REAL,
    micro_carbon_residue_fraction      REAL,
    ramsbottom_carbon_residue_fraction REAL,
    vanadium_fraction                  REAL,
    nickel_fraction                    REAL,
    iron_fraction                      REAL,
    dynamic_viscosity_20c_est          REAL,
    dynamic_viscosity_40c_est          REAL,
    dynamic_viscosity_50c_est          REAL
);

-- Laboratory experiments (data/database/experiments.xlsx).
CREATE TABLE experiments (
    experiment_id         TEXT PRIMARY KEY,
    oil_id                INTEGER NOT NULL REFERENCES oils (oil_id),
    dispersion_kind       TEXT NOT NULL,
    dispersion_tag        TEXT NOT NULL,
    nozzle_diameter       REAL NOT NULL,
    has_gas               INTEGER NOT NULL CHECK (has_gas IN (0, 1)),
    ift                   REAL,
    oil_flow              REAL,
    gas_flow              REAL,
    water_jet_fraction    REAL,
    water_flow            REAL,
    water_nozzle_diameter REAL,
    oil_viscosity         REAL,
    gas_density           REAL,
    oil_density           REAL,
    measured_d50          REAL,
    source_sheet          TEXT
);
CREATE INDEX experiments_oil ON experiments (oil_id);

-- Measured droplet-size distributions (data/database/distributions.xlsx).
CREATE TABLE distributions (
    experiment_id    TEXT NOT NULL REFERENCES experiments (experiment_id),
    droplet_diameter REAL NOT NULL,
    volume_fraction  REAL NOT NULL,
    PRIMARY KEY (experiment_id, droplet_diameter)
) WITHOUT ROWID;

-- Laboratory IFT per oil and treatment (N/m), derived from the experiments.
CREATE TABLE ift_references (
    oil_id    INTEGER NOT NULL REFERENCES oils (oil_id),
    treatment TEXT NOT NULL CHECK (treatment IN ('untreated', 'corexit', 'finasol')),
    ift       REAL NOT NULL CHECK (ift > 0),
    PRIMARY KEY (oil_id, treatment)
) WITHOUT ROWID;

-- SSDI coefficients. oil_id is NULL for global models, set for oil-wise ones.
CREATE TABLE ssdi_calibrations (
    model_version TEXT NOT NULL,
    oil_id        INTEGER REFERENCES oils (oil_id),
    a_coef        REAL NOT NULL,
    b_coef        REAL NOT NULL
);
CREATE UNIQUE INDEX ssdi_calibrations_key
    ON ssdi_calibrations (model_version, COALESCE(oil_id, -1));

-- Per-oil global vs oil-wise recommendation (analyze ssdi selection).
CREATE TABLE ssdi_model_selection (
    oil_id                               INTEGER PRIMARY KEY REFERENCES oils (oil_id),
    oil_name                             TEXT,
    recommended_version                  TEXT NOT NULL,
    primary_log_rmse_global              REAL,
    primary_log_rmse_oil_wise            REAL,
    primary_improvement                  REAL,
    primary_point_wins                   INTEGER,
    primary_points                       INTEGER,
    guard_log_rmse_global                REAL,
    guard_log_rmse_oil_wise              REAL,
    guard_ratio                          REAL,
    guard_points                         INTEGER,
    passes_improvement                   INTEGER CHECK (passes_improvement IN (0, 1)),
    passes_point_wins                    INTEGER CHECK (passes_point_wins IN (0, 1)),
    passes_guard                         INTEGER CHECK (passes_guard IN (0, 1)),
    guard_ratio_dispersant_only          REAL,
    recommended_if_guard_dispersant_only TEXT,
    oil_wise_a_cv                        REAL,
    oil_wise_b_range                     REAL,
    reason                               TEXT
);

CREATE TABLE ssdi_selection_guard (
    oil_id                   INTEGER NOT NULL REFERENCES oils (oil_id),
    oil_name                 TEXT,
    held_out_treatment       TEXT NOT NULL,
    log_rmse_global          REAL,
    log_rmse_oil_wise        REAL,
    ratio_oil_wise_to_global REAL,
    PRIMARY KEY (oil_id, held_out_treatment)
) WITHOUT ROWID;

CREATE TABLE ssdi_selection_criteria (
    criterion TEXT PRIMARY KEY,
    value     TEXT,
    meaning   TEXT
);

-- Operational SSMD models only (reference models remain in research files).
CREATE TABLE ssmd_calibrations (
    ssmd_model_version TEXT NOT NULL,
    oil_id INTEGER REFERENCES oils (oil_id),
    c_coef REAL,
    d_coef REAL,
    k_coef REAL,
    CHECK ((ssmd_model_version = 'global_cd' AND oil_id IS NULL
            AND c_coef IS NOT NULL AND d_coef IS NOT NULL AND k_coef IS NULL)
        OR (ssmd_model_version = 'oil_wise_factor' AND oil_id IS NOT NULL
            AND c_coef IS NULL AND d_coef IS NULL AND k_coef IS NOT NULL AND k_coef > 0))
);
CREATE UNIQUE INDEX ssmd_calibrations_key
    ON ssmd_calibrations (ssmd_model_version, COALESCE(oil_id, -1));
CREATE TABLE ssmd_model_selection (
    oil_id INTEGER PRIMARY KEY REFERENCES oils (oil_id),
    recommended_version TEXT NOT NULL CHECK (recommended_version IN ('global_cd', 'oil_wise_factor')),
    primary_log_rmse_global REAL NOT NULL,
    primary_log_rmse_oil_wise REAL NOT NULL,
    primary_improvement REAL NOT NULL,
    primary_point_wins INTEGER NOT NULL,
    primary_points INTEGER NOT NULL,
    guard_log_rmse_global REAL NOT NULL,
    guard_log_rmse_oil_wise REAL NOT NULL,
    guard_ratio REAL NOT NULL,
    guard_points INTEGER NOT NULL,
    passes_improvement INTEGER NOT NULL CHECK (passes_improvement IN (0, 1)),
    passes_point_wins INTEGER NOT NULL CHECK (passes_point_wins IN (0, 1)),
    passes_guard INTEGER NOT NULL CHECK (passes_guard IN (0, 1)),
    reason TEXT NOT NULL
);
CREATE TABLE ssmd_selection_guard (
    oil_id INTEGER NOT NULL REFERENCES oils (oil_id),
    fold TEXT NOT NULL,
    log_rmse_global REAL NOT NULL,
    log_rmse_oil_wise REAL NOT NULL,
    ratio_oil_wise_to_global REAL NOT NULL,
    PRIMARY KEY (oil_id, fold)
) WITHOUT ROWID;
CREATE TABLE ssmd_selection_criteria (
    criterion TEXT PRIMARY KEY, value TEXT NOT NULL
);

-- F95 uses the catalogue's string oil IDs, including the __unknown__ sentinel.
-- Non-sentinel oil references are checked by the bundle builder and loader.
CREATE TABLE f95_coefficients (
    model TEXT NOT NULL,
    oil_id TEXT NOT NULL,
    mechanism TEXT NOT NULL,
    f95 REAL NOT NULL CHECK (f95 >= 1),
    n_train INTEGER NOT NULL,
    n_train_oils INTEGER NOT NULL,
    PRIMARY KEY (model, oil_id, mechanism)
) WITHOUT ROWID;
CREATE TABLE f95_decisions (
    oil_id TEXT NOT NULL,
    mechanism TEXT NOT NULL,
    validation_scope TEXT NOT NULL,
    selected_model TEXT NOT NULL,
    f95 REAL NOT NULL CHECK (f95 >= 1),
    n INTEGER NOT NULL,
    rmse REAL NOT NULL,
    mae REAL NOT NULL,
    bias REAL NOT NULL,
    limit_rmse REAL NOT NULL,
    limit_mae REAL NOT NULL,
    limit_bias REAL NOT NULL,
    limit_overestimate_pct REAL NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (oil_id, mechanism)
) WITHOUT ROWID;
CREATE TABLE f95_comparisons (
    oil_id TEXT NOT NULL,
    mechanism TEXT NOT NULL,
    validation_scope TEXT NOT NULL,
    baseline TEXT NOT NULL,
    candidate TEXT NOT NULL,
    n INTEGER NOT NULL,
    baseline_rmse REAL NOT NULL,
    baseline_mae REAL NOT NULL,
    baseline_bias REAL NOT NULL,
    baseline_limit_rmse REAL NOT NULL,
    baseline_limit_mae REAL NOT NULL,
    baseline_limit_bias REAL NOT NULL,
    baseline_limit_overestimate_pct REAL NOT NULL,
    candidate_rmse REAL NOT NULL,
    candidate_mae REAL NOT NULL,
    candidate_bias REAL NOT NULL,
    candidate_limit_rmse REAL NOT NULL,
    candidate_limit_mae REAL NOT NULL,
    candidate_limit_bias REAL NOT NULL,
    candidate_limit_overestimate_pct REAL NOT NULL,
    relative_improvement REAL NOT NULL,
    point_wins INTEGER NOT NULL,
    required_wins INTEGER NOT NULL,
    guard_ratio REAL NOT NULL,
    improvement_pass INTEGER NOT NULL CHECK (improvement_pass IN (0, 1)),
    consistency_pass INTEGER NOT NULL CHECK (consistency_pass IN (0, 1)),
    guard_pass INTEGER NOT NULL CHECK (guard_pass IN (0, 1)),
    passed INTEGER NOT NULL CHECK (passed IN (0, 1)),
    PRIMARY KEY (oil_id, mechanism, candidate),
    FOREIGN KEY (oil_id, mechanism) REFERENCES f95_decisions (oil_id, mechanism)
) WITHOUT ROWID;
CREATE TABLE f95_criteria (
    criterion TEXT PRIMARY KEY, value TEXT NOT NULL
);
"""
