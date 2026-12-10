# High-Priority Issues — Production Deployment PRs (Dec 7, 2026)

| PR | Repo | High-priority issues |
|---|---|---|
| [#341](https://github.com/nike-gemini/pdp-materialsdevelopment-publishing/pull/341) | pdp-materialsdevelopment-publishing | 6 |
| [#237](https://github.com/nike-gemini/material-management/pull/237) | material-management | 5 |
| [#252](https://github.com/nike-gemini/material-taxonomy-service/pull/252) | material-taxonomy-service | 0 |
| [#363](https://github.com/nike-gemini/pdp-materialsdevelopment-integration/pull/363) | pdp-materialsdevelopment-integration | 0 |

**Fix order:** Publishing #1–#4 → Publishing #5–#6 → Material-management #1–#5.

## Deployment order (prod)

| Step | PR | Why this position |
|---|---|---|
| 0 | Pre-checks | Create the `nike.pd.materialsdevelopment/pdh-api-key` secret in prod, fix `config/prod.yml` (publishing #1–#4), and confirm the `pdp-dynamodb-prod` stack exports `MaterialManagementStageTableName`. |
| 1 | [material-taxonomy-service #252](https://github.com/nike-gemini/material-taxonomy-service/pull/252) | No dependencies, and it still accepts older schema versions. Material-management validates against it, so it goes first. |
| 2 | [pdp-materialsdevelopment-integration #363](https://github.com/nike-gemini/pdp-materialsdevelopment-integration/pull/363) | Creates the BOM topic and its `BomTopicArn` output, which publishing needs. |
| 3 | [pdp-materialsdevelopment-publishing #341](https://github.com/nike-gemini/pdp-materialsdevelopment-publishing/pull/341) | Its PDH BOM queue reads `${cf:pdp-md-int-prod.BomTopicArn}`, so the deploy fails if integration isn't already in prod. |
| 4 | [material-management #237](https://github.com/nike-gemini/material-management/pull/237) | Depends only on taxonomy. Going last means publishing (which consumes material-management events) is already running the new code. |

After each step, check that step's Lambda errors and DLQ depth on the `mm-flow-prod` dashboard before starting the next one.

---

## pdp-materialsdevelopment-publishing — [PR #341](https://github.com/nike-gemini/pdp-materialsdevelopment-publishing/pull/341)

| # | File:Line | Priority | Issue | Fix | Status |
|---|---|---|---|---|---|
| 1 | `config/prod.yml:56` | Blocker | `PDH_INGEST_URL: ''` (marked TODO). `pdhPublisher` and `pdhBomPublisher` still deploy, and `PdhPublishQueue` subscribes to every material-management event (`sqsFilter: ALL`). `pdhClient.js:76` throws on the empty URL, so every message retries 3 times and lands in the DLQ. | Set the prod URL, or leave the PDH functions and subscriptions out of prod until it's ready. | [ ] |
| 2 | `templates/common/sqsResources.yml:1539`, `:1593`; `templates/staging/functions.yml:515`, `:541` | Blocker | Neither PDH publisher has an on/off switch, so a PDH outage or config gap can't be stopped without a redeploy. | Add a `PDH_ENABLED` flag (default `false` in prod) that acknowledges messages and skips them. | [ ] |
| 3 | `config/prod.yml:58` | High | The PDH API key secret is marked "TODO store x-api-key in Secrets Manager". If it doesn't exist in prod, every PUT fails. | Create `nike.pd.materialsdevelopment/pdh-api-key` in the prod account before deploying. | [ ] |
| 4 | `config/prod.yml:50` | High | `USE_ALLASSETS_API` changes from `'false'` to `'true'` in prod, which switches on the allassets API calls there. | Confirm the prod allassets secret exists and the prod endpoint is reachable, or keep this off for the first prod deploy. | [ ] |
| 5 | `src/staging/utils/goldTableUtil.js:99` | High | The **existing** prod gold-table flow now reshapes rows before writing them. Strings become `{ subField: value }` objects, `'yes'`/`'no'` become booleans, and null fields are deleted. | Check that every gold-table reader (integration, reprocess, migration with `gold` source) accepts the new shape. | [ ] |
| 6 | `src/staging/utils/goldTableUtil.js:123`, `:144` → `src/reference-data/data/all-reference-data.json` | High | Gold rows are enriched from a 2.2 MB reference-data snapshot. The dump script defaults to `--stage test`, so prod could get test reference codes. | Regenerate with `--stage prod`, or confirm the codes are identical across environments. | [ ] |

---

## material-management — [PR #237](https://github.com/nike-gemini/material-management/pull/237)

| # | File:Line | Priority | Issue | Fix | Status |
|---|---|---|---|---|---|
| 1 | [`src/usecases/supplied-material/add-supplied-material-locations.ts:182-184`](https://github.com/nike-gemini/material-management/pull/237#discussion_r4820813147) | High | New locations are saved before `copyDocumentsForAddedLocations` runs, and copy errors aren't caught. A failure returns an error after the locations already exist and skips publishing. A retry can create duplicate locations. | Catch and log the copy failure and still publish, or make the copy retryable. | [ ] |
| 2 | [`src/usecases/supplied-material/save-supplied-material.ts:207-216`](https://github.com/nike-gemini/material-management/pull/237#discussion_r4820824171) | High | Documents are rebound to the new vendor **before** `patchSuppliedMaterial`. If the patch fails (for example a stale version), the documents point at a vendor the supplied material doesn't have. | Patch first, then rebind, or undo the rebind on failure. | [ ] |
| 3 | [`src/data-access/repositories/document-repository.ts:39`](https://github.com/nike-gemini/material-management/pull/237#discussion_r4820824089) | High | `saveAll` now splits writes into 100-item transactions. Documents × locations can exceed 100, so a failed later chunk leaves a partial copy. | Reject batches over 100, or make the copy resumable. | [ ] |
| 4 | [`src/data-access/repositories/document-repository.ts:209`](https://github.com/nike-gemini/material-management/pull/237#discussion_r4820824110) | High | Same partial-commit problem when rebinding more than 100 documents on a location change. | Same as #3. | [ ] |
| 5 | [`scripts/delete-gold-from-manifest.ts:24`, `:40`](https://github.com/nike-gemini/material-management/pull/237#discussion_r4820824052) | High (if run on prod) | `--dry-run --apply` together quietly runs the delete. There's also no confirmation threshold or `--yes`, unlike `delete-materials-by-identifier`. | Fail when both flags are passed, and require `--yes` above a threshold. | [ ] |

---

## material-taxonomy-service — [PR #252](https://github.com/nike-gemini/material-taxonomy-service/pull/252)

No high-priority issues.

## pdp-materialsdevelopment-integration — [PR #363](https://github.com/nike-gemini/pdp-materialsdevelopment-integration/pull/363)

No high-priority issues. Deploy it to prod **before** publishing #341: the publishing PR's PDH BOM queue (`templates/common/sqsResources.yml:1593`) needs the `BomTopicArn` output that this PR adds.
