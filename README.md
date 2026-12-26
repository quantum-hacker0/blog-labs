# blog-labs

Lab code, guest images, configs, and captured outputs for the posts on [ahmedmemon.io](https://ahmedmemon.io/).

Each directory corresponds to one post. Source and small configs are checked in; large inputs, generated binaries, kernel headers, VM images, and model weights are excluded and documented in each lab's README.

| Lab | Post | What is inside |
| --- | --- | --- |
| [`kvm-exit-cycles`](kvm-exit-cycles/) | [A userspace KVM exit costs 3,800 cycles](https://ahmedmemon.io/posts/a-userspace-kvm-exit-costs-3800-cycles/) | Minimal `/dev/kvm` harness, 32-bit guest assembly, perf summaries |
| [`gguf-parser`](gguf-parser/) | [A GGUF file is a 24-byte header, 33 keys, 272 tensor entries, and 269 MB of weights](https://ahmedmemon.io/posts/inside-a-gguf-file/), [Q4_0 packs 32 weights into 18 bytes and costs 16x the error of Q8_0](https://ahmedmemon.io/posts/gguf-quantization-q4-0-vs-q8-0/), [A GGUF parser in Python is 63 lines of struct.unpack](https://ahmedmemon.io/posts/parse-gguf-python/) | GGUF readers, block dequantizers, embedding and quantization checks, example dumps |
| [`ebpf-execve-sensor`](ebpf-execve-sensor/) | [An eBPF execve sensor misses execveat and truncates argv at 96 bytes](https://ahmedmemon.io/posts/hands-on-ebpf-for-security-execve-sensor/), [A 60-line eBPF getdents64 hook hides a process from ps and pgrep](https://ahmedmemon.io/posts/ebpf-process-hider-getdents64/) | `execsnoop` libbpf sensor, `hidepid` process hider, test helpers |
| [`log-scanner`](log-scanner/) | [A gigabyte of logs in 110 milliseconds](https://ahmedmemon.io/posts/gigabyte-of-logs-in-110-milliseconds/) | Multi-pattern scanner, synthetic log generator, benchmark script |
| [`apache-snort`](apache-snort/) | [The CVE-2021-41773 patch gives a Snort rule that catches 17 of 17 variants](https://ahmedmemon.io/posts/from-cve-2021-41773-to-snort-signature/), [One CVE-2021-41773 rule catches 17 of 17 in both Snort and Suricata](https://ahmedmemon.io/posts/snort-vs-suricata-cve-2021-41773/), [A Snort rule checklist that caught 17 of 17 variants with 0 benign alerts](https://ahmedmemon.io/posts/snort-rule-checklist/) | Three-container httpd lab, 25-request pcap, Snort and Suricata rules/configs, matrix scripts |
| [`nemesiis`](nemesiis/) | [One curly quote in NemesIIS opens pre-auth RCE on IIS (CVE-2026-142748)](https://ahmedmemon.io/posts/nemesiis-cve-2026-142748/) | Marker-request generator and VM notes |
| [`app-web-dll`](app-web-dll/) | [One App_Web DLL held 5 pages and the About page's secret](https://ahmedmemon.io/posts/app-web-dll-aspnet-generated-assembly/) | ASP.NET Web Site sample, compiled `App_Web_*.dll` assemblies, and decompilation notes |

## Other posts

These writeups on [ahmedmemon.io](https://ahmedmemon.io/posts/) do not have a separate lab directory yet:

- [Three KVM escapes lived in KVM's in-kernel emulation, not QEMU](https://ahmedmemon.io/posts/kvm-escape-trilogy-shadow-mmu/)
- [Run a 32-bit guest with /dev/kvm in 100 lines of C](https://ahmedmemon.io/posts/minimal-kvm-api-tutorial/)
- [DirtyWrap CVE-2026-145930 writes 34 bytes into /bin/su's page cache for root](https://ahmedmemon.io/posts/dirty-wrap-cve-2026-145930/)
- [CVE-2026-145705 leaks the IIS machineKey via one stale range slot](https://ahmedmemon.io/posts/iis2bleed-cve-2026-145705/)
- [NemesIIS Autohunt makes every infected IIS server the next scanner](https://ahmedmemon.io/posts/nemesiis-autohunt-worm/)

## Notes

- Each lab's README lists its exact environment and commands. Where the post reports a specific kernel or toolchain, use that as the reference.
- Perf `.data` files, 1 GiB synthetic logs, GGUF models, generated `vmlinux.h`/skeleton headers, compiled binaries, and Windows VM images are intentionally not committed; the READMEs give the commands to regenerate or locate them.
- Scripts use `python3`; `gguf-parser` analysis scripts need `numpy` (`gguf-parser/requirements.txt`).

## License

MIT — see [LICENSE](LICENSE).
