# blog-labs

Lab code, guest images, configs, and captured outputs for the posts on [ahmedmemon.io](https://ahmedmemon.io/).

Each directory corresponds to one post. Source and small configs are checked in; large inputs, generated binaries, kernel headers, VM images, and model weights are excluded and documented in each lab's README.

| Lab | Post | What is inside |
| --- | --- | --- |
| [`kvm-exit-cycles`](kvm-exit-cycles/) | [A userspace KVM exit costs 3,800 cycles](https://ahmedmemon.io/posts/a-userspace-kvm-exit-costs-3800-cycles/) | Minimal `/dev/kvm` harness, 32-bit guest assembly, perf summaries |
| [`gguf-parser`](gguf-parser/) | [Inside a GGUF file: 24 bytes, 33 keys, 272 tensors](https://ahmedmemon.io/posts/inside-a-gguf-file/) | GGUF readers, block dequantizers, embedding check, example dumps |
| [`ebpf-execve-sensor`](ebpf-execve-sensor/) | [Hands-on eBPF for security](https://ahmedmemon.io/posts/hands-on-ebpf-for-security-execve-sensor/) | `execsnoop` libbpf sensor, `hidepid` process hider, test helpers |
| [`log-scanner`](log-scanner/) | [A gigabyte of logs in 110 milliseconds](https://ahmedmemon.io/posts/gigabyte-of-logs-in-110-milliseconds/) | Multi-pattern scanner, synthetic log generator, benchmark script |
| [`apache-snort`](apache-snort/) | [From CVE-2021-41773 to a Snort signature](https://ahmedmemon.io/posts/from-cve-2021-41773-to-snort-signature/) | Three-container httpd lab, 25-request pcap, Snort rules/configs, matrix scripts |
| [`nemesiis`](nemesiis/) | [CVE-2026-142748 (NemesIIS)](https://ahmedmemon.io/posts/nemesiis-cve-2026-142748/) | Marker-request generator and VM notes |

## Notes

- Each lab's README lists its exact environment and commands. Where the post reports a specific kernel or toolchain, use that as the reference.
- Perf `.data` files, 1 GiB synthetic logs, GGUF models, generated `vmlinux.h`/skeleton headers, compiled binaries, and Windows VM images are intentionally not committed; the READMEs give the commands to regenerate or locate them.
- Scripts use `python3`; `gguf-parser` analysis scripts need `numpy` (`gguf-parser/requirements.txt`).

## License

MIT — see [LICENSE](LICENSE).
