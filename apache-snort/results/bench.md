# Snort 2.9.15.1 vs Suricata 8.0.9 replay benchmark

Pcap: 1048000 packets, 100000 HTTP requests (4000 copies of the 25-request CVE-2021-41773 capture, new client ports per copy, wrapping after 2560 copies). 3 runs per configuration; median shown.

| Configuration | Wall s | CPU s | Alerts | Peak RSS MiB | Alert output MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Snort 2.9.15.1, alert file (-A fast) | 2.03 | 1.32 | 128000 | 38.0 | 54.1 |
| Snort 2.9.15.1, no alert output (-N -A console) | 2.02 | 1.14 | n/a | 38.0 | 0.0 |
| Suricata 8.0.9 default (autofp, 12 workers), eve.json + fast.log | 2.71 | 16.47 | 164307 | 926.5 | 361.0 |
| Suricata 8.0.9 default (autofp, 12 workers), no alert output | 1.67 | 7.41 | n/a | 892.0 | 0.0 |
| Suricata 8.0.9 --runmode single, eve.json + fast.log | 4.50 | 9.47 | 172000 | 64.5 | 376.4 |
| Suricata 8.0.9 --runmode single, no alert output | 1.94 | 3.87 | n/a | 66.5 | 0.0 |

- Snort 2.9.15.1, alert file (-A fast): wall 2.04 cpu 1.32; wall 2.03 cpu 1.31; wall 2.03 cpu 1.35
- Snort 2.9.15.1, no alert output (-N -A console): wall 2.02 cpu 1.14; wall 2.04 cpu 1.15; wall 2.02 cpu 1.14
- Suricata 8.0.9 default (autofp, 12 workers), eve.json + fast.log: wall 2.69 cpu 16.44; wall 2.76 cpu 16.61; wall 2.71 cpu 16.47
- Suricata 8.0.9 default (autofp, 12 workers), no alert output: wall 1.54 cpu 7.41; wall 1.86 cpu 7.43; wall 1.67 cpu 7.39
- Suricata 8.0.9 --runmode single, eve.json + fast.log: wall 4.70 cpu 9.81; wall 4.31 cpu 9.05; wall 4.50 cpu 9.47
- Suricata 8.0.9 --runmode single, no alert output: wall 1.96 cpu 3.89; wall 1.91 cpu 3.79; wall 1.94 cpu 3.87
