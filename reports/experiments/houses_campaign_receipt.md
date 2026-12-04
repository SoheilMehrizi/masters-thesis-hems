# Houses campaign execution receipt — interim snapshot

Development houses only; no API calls or held-out test evaluation.

Campaign remains running and was not interrupted for this report. The gzip is a snapshot of files enumerated by the packer, not the final 33,264-run dataset. Snapshot time (UTC): 2026-12-02T21:31:31.7171955+00:00. The output directory was created at 2026-12-02T20:38:13.1723885Z; this is a startup proxy, not a measured command start. Exact command start/end and wall time will be written by the running wrapper to houses_campaign_timing.json when it exits. End time and final wall time are unavailable now.

Execution commit: `0594fec` (observed at launch).

| Start (UTC) | End (UTC) | Wall seconds | Workers | First exit | Retry exit |
| --- | --- | --- | --- | --- | --- |
| None | None | None | 15 | None | None |

The campaign began with 33,264 runs to execute. API pilots ran concurrently during part of this period.

Pack console:

```text
7327 runs packed (0 not completed) -> reports\experiments\houses_runs.jsonl.gz
```

Packed records independently counted: 7327. Non-completed among packed records: 0. Planned records absent from this snapshot: 25937; these are not classified as failed.

| House | completed | Total |
| --- | --- | --- |
| resstock-amy2018-2021-release-1-133435 | 0 | 0 |
| resstock-amy2018-2021-release-1-133518 | 0 | 0 |
| resstock-amy2018-2021-release-1-139908 | 3696 | 3696 |
| resstock-amy2018-2021-release-1-147002 | 0 | 0 |
| resstock-amy2018-2021-release-1-179247 | 0 | 0 |
| resstock-amy2018-2021-release-1-230680 | 0 | 0 |
| resstock-amy2018-2021-release-1-387179 | 0 | 0 |
| resstock-amy2018-2021-release-1-406573 | 0 | 0 |
| resstock-amy2018-2021-release-1-464108 | 3631 | 3631 |

## Failed runs grouped by exact error

No failed runs in the packed snapshot.
