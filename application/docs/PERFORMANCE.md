# Fabric performance · synthetic lab

Three completed runs of 24 sequential registrations took 38.3816 seconds combined. All 72 transaction IDs were distinct.

| Metric | Observed |
|---|---:|
| Confirmed registrations per second | 1.876 |
| Median | 528.87 ms |
| P95 (nearest rank) | 552.02 ms |
| Range | 525.24–609.31 ms |

Each timed request opened a local HTTP client, alternated police and laboratory submissions for independent synthetic subjects, waited for commit and checked three peer reads. One host, one outstanding request, one Raft orderer and a 500 ms batch timeout. These numbers describe sequential registration latency. They do not measure concurrent capacity or full transfer throughput.

An additional attempt between runs 2 and 3 stopped with HTTP 503 during registration after successful browser checks. The cause was unresolved. Its incomplete timings are excluded. Run 3 includes bounded post-commit read retries. The first two runs predate that change. No reliability percentage is inferred.

See Fabric-Benchmark.csv and docs/fabric-run*.json for samples and separate custody transactions. Run 2's accepted transfer was read back with the same transaction ID after restarting the entire network. The network is private and these IDs cannot be queried on a public explorer.
