# Phase 3 Module 9: Model Evaluation Methodology

## Reproduction

From `backend/`, run `python -m scripts.evaluate_models --source synthetic --seed 7` or `python -m scripts.evaluate_models --source actual --seed 7`. Evaluation writes source-separated JSON and Markdown reports under `evaluation_reports/<source>/`; these generated reports are ignored by git. The evaluation command never saves or overwrites model artifacts. Synthetic files are generated only in the synthetic dataset directory and are never inserted into PostgreSQL.

## Dataset and targets

The audit records required columns, nulls, invalid types and targets, duplicate restaurant-date rows, date and restaurant coverage, missing calendar dates, available features, and target distribution. Absence of a restaurant-date row means unknown exposure and is never converted to zero. Demand is recorded booking quantity, including bookings later cancelled or marked no-show; it is not latent customer demand. Surplus is the sum of `new_quantity` from `initial_stock` movements only. Reservations, cancellations, manual adjustments, current inventory and food waste are not the target.

Actual and synthetic data are explicitly selected, separately labeled and reported. Synthetic metrics demonstrate pipeline behavior only and do not estimate real-world accuracy.

## Chronology and model selection

Rows are partitioned by distinct calendar dates: earliest 70% training, next 15% validation, latest 15% final test (integer boundaries are deterministic). Every restaurant row for a date stays in that period. Validation MAE selects historical mean or Random Forest; ties favor the simpler historical mean. The selected model is refit on training plus validation and the final period is scored once. Recursive multi-day predictions append predictions, not held-out outcomes. The test period does not select the model. Insufficient partitions or lag history return an explicit insufficient-data status.

Lags use preceding observations independently per restaurant. Surplus lags require each of the preceding seven calendar dates. Demand lacks reliable exposure records, so missing dates remain missing; its lags describe previous observed rows, not necessarily adjacent calendar days. This remains a forecasting limitation.

Final-test evaluation recursively forecasts the complete holdout without using its actual targets as inputs. Separate rolling-origin horizon metrics evaluate lead times 1, 7, 14 and 30 days: each origin uses observed history only through the origin, and only the endpoint at that lead is scored. Prior final-test observations may be used at a later rolling origin because they are then in the past; they never feed a forecast made before they were observed. Insufficient final-test coverage or lag history yields an explicit unavailable status. Small origin counts require caution.

## Metrics

- MAE = mean absolute error.
- RMSE = square root of mean squared error.
- R-squared is reported only when at least two targets have nonzero variance; negative values are retained.
- Sample counts report scored restaurant-date labels. Coverage is reported as scored observations divided by test rows; it is not customer or market coverage.
- Ranking fixtures report Precision@K, Recall@K and NDCG@K; controlled fixtures do not represent real recommendation quality.

Pricing and event matching are rules/evidence ranking systems, not predictive accuracy tasks. Their deterministic invariants and authorization are covered by tests, not invented accuracy scores. Food waste and admin analytics are operational calculations, likewise validated with tests rather than model scores.

## Artifacts

Only explicit training commands write fixed, source-specific artifact directories. Newly saved metadata includes evaluation protocol, dates, metrics, features, source, hyperparameters and SHA-256 checksum. Loaders validate metadata and checksum before deserialization and only load artifacts from the trusted local registry; do not accept user-supplied Joblib files. Legacy artifacts without checksums are unavailable until explicitly retrained. A checksum detects accidental corruption but does not make an untrusted pickle safe. Inference uses single-worker prediction; fitting can use parallel training workers. Same-date restaurant predictions are batched, while forecast dates remain sequential.

## Runtime profile

On the supplied 8-restaurant, 14-day surplus test window (112 per-restaurant/date predictions), a local comparison of the former one-row prediction pattern with `n_jobs=-1` took 5.5608 seconds and made 112 `predict` calls. The batched same-date pattern with `n_jobs=1` took 0.2568 seconds and made 14 calls, about 21.7 times faster for that inference loop. The complete synthetic evaluation command took about 8.70 seconds, including both models and rolling horizon scoring. This is a single local run, not a general performance guarantee. A completed before-change end-to-end run was unavailable because the earlier attempt had been interrupted; the controlled inference comparison reproduces its repeated single-row prediction pattern.

## API smoke checks

Use an isolated local test database and four separately provisioned roles (student, restaurant partner, event organizer, admin). Obtain credentials locally and keep tokens in process memory; never paste them into shell history or reports. Authenticate each role, call the Phase 3 demand, surplus, pricing, recommendation, event matching, waste analytics and admin analytics routes, then verify role denials, cross-owner isolation and unchanged listing, booking, inventory and event rows. Admin analytics must deny all non-admin roles. Existing `unittest` API tests are the repeatable authorization workflow.

## Limits and Module 10 guidance

Actual history may not support a reliable three-way split. Recorded booking totals do not recover unobserved stockout demand. Current mutable prices and inventory are not valid historical features without snapshots. Historical completed interactions and candidate exposure are insufficient for unbiased recommendation evaluation; unbooked listings are not negative labels. The available surplus target is listed supply, not waste. Module 10 should show unavailable/insufficient states, preserve source and demonstration labels, retain negative R-squared, and avoid interpreting fixtures or synthetic metrics as operational quality.
