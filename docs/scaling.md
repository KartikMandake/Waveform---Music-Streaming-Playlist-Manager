# Scaling assumptions and calculations

These are capacity estimates, not load-test results. Assume 1M daily users × 30 plays = 30M plays/day, 347.22 plays/s average and a 5× peak (1,736.11/s). Assume three persisted events per play: 90M events/day, 1,041.67/s average, 5,208.33/s peak. Batching reduces HTTP requests, not stored-event count.

At 180 seconds per track and 80% average listening completion, each play transfers 144 seconds of audio. At a 70% 96 kbps / 30% 192 kbps mix, average bitrate is 124.8 kbps: 2.2464 MB/play, 67.392 TB/day decimal before protocol overhead. At 96 kbps alone it is 51.84 TB/day; at 192 kbps it is 103.68 TB/day. Store one rendition of each bitrate, serve one selected rendition per listener. A CDN and scoped edge authorization become necessary well before this traffic level.

At an assumed 300 bytes/event including row payload, 90M events/day require 27 GB/day or 9.855 TB/year raw. Assuming 2× for indexes and row overhead and three total durable copies gives 59.13 TB/year. Actual row/index/WAL sizes must be measured. Partition by time; define retention and aggregate old events before scaling history queries.

384 float32 values require 1,536 bytes/vector. Ten million vectors require 15.36 GB of vector payload. An assumed 50–150% additional HNSW/storage overhead gives 23.04–38.40 GB before catalog rows, replicas and operational headroom. This is a sizing range, not a measured pgvector footprint. Review filtered ANN latency, recall and memory residency before choosing another vector service. Changing to CLAP requires a versioned schema/index migration and re-embedding.

| Traffic | Likely constraint | Next measurement/action |
| --- | --- | --- |
| 1× assumptions above | Media egress, event writes, per-request history aggregation | CDN, connection pooling, event partitions, bounded profile aggregates; benchmark actual ANN recall/latency |
| 10×: 10M DAU | 900M events/day, 673.92 TB/day media | Partition/aggregate history, independent ingestion scaling, database replicas, rate-limit consistency across API processes |
| 100×: 100M DAU | 9B events/day, 6.7392 PB/day media | Durable event stream, regional media delivery, independently scaled retrieval/profile services; extract only after measurements justify it |

The twelve-track demo does not validate these loads. Local fallback rate limits are per process during Redis failure and are weaker across replicas. The current 500-event profile window bounds request work but is not an analytical history system. No production latency or availability guarantee is claimed.
