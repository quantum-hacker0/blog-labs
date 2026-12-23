# cert-path-validation

Synthetic X.509 chain validation benchmark and failure matrix. Companion to
[the X.509 path-building post](https://ahmedmemon.io/posts/x509-path-building-cost/).

`certlab.py` builds ECDSA P-256 certificate chains in a temporary directory and
runs two validators over the same DER/PEM inputs:

- `cryptography.x509.verification.ServerVerifier` (Python cryptography 51.0.1,
  in-process Rust verifier)
- `openssl verify` (OpenSSL 3.0.2 CLI, with `-purpose sslserver`,
  `-verify_hostname`, and `-attime`)

## Run

```bash
python3 -m pip install 'cryptography>=43'
python3 certlab.py
```

Writes `results/results.json` and prints the tables captured in
`results/summary.txt`.

## What it measures

1. **Depth cost** (`depth_benchmark`): chains with 0 to 64 intermediates.
   cryptography is timed in-process (median of repeated calls after 10 warmups:
   200 calls through depth 8, 40 calls at depths 16 and 32, and 20 calls at
   depth 64). The default policy is used up to depth 8; depths 16, 32, and 64
   call `PolicyBuilder.max_chain_depth(64)`. OpenSSL runs once per chain for the
   verdict.
2. **OpenSSL depth limit** (`openssl_depth_limit`): `openssl verify` on chains
   of 0 to 101 intermediates, with CLI wall time (process start and PEM parsing
   included).
3. **Ambiguous subjects** (`ambiguous_paths`): k intermediates with the same
   subject DN, one of which signs the leaf. `aki=signer` points the leaf's
   Authority Key Identifier at the real signer; `aki=decoy` points it at
   another candidate.
4. **Failure matrix** (`failure_matrix`): 23 chain variants with the exact
   verdict and error text from both validators.

## Environment used for `results/`

- 12th Gen Intel Core i5-1235U, Linux 6.8.0-149-generic, glibc 2.35
- Python 3.10.19, cryptography 51.0.1
- OpenSSL 3.0.2 (15 Mar 2022)
- ECDSA P-256 keys, SHA-256 signatures
- Fixed verification time: 2026-12-23T00:00:00Z
- Hostname checked: `leaf.example.test`

## Results

### Depth cost (cryptography ServerVerifier, µs)

| Intermediates | Policy | Median µs | OpenSSL |
| ---: | --- | ---: | --- |
| 0 | default | 74.8 | OK |
| 1 | default | 154.0 | OK |
| 2 | default | 233.7 | OK |
| 3 | default | 313.7 | OK |
| 4 | default | 397.8 | OK |
| 6 | default | 555.9 | OK |
| 8 | default | 719.4 | OK |
| 16 | `max_chain_depth(64)` | 1396.6 | OK |
| 32 | `max_chain_depth(64)` | 2829.2 | OK |
| 64 | `max_chain_depth(64)` | 5944.8 | OK |

With the default policy, depth 9 fails with
`candidates exhausted: chain construction exceeds max depth`; explicit
`max_chain_depth(9)` accepts it. `openssl verify` accepts depth 100 and fails
at depth 101 with `error 22 at 101 depth lookup: certificate chain too long`.
OpenSSL CLI median wall time was 6.0 ms at depth 0 and 32.6 ms at depth 100.

### Ambiguous intermediates (µs)

| k | matching AKI | decoy AKI | OpenSSL, decoy AKI |
| ---: | ---: | ---: | --- |
| 1 | 154.2 | 153.3 | OK |
| 2 | 155.2 | 233.8 | error 7 at 0 depth lookup: certificate signature failure |
| 4 | 157.5 | 392.2 | error 7 at 0 depth lookup: certificate signature failure |
| 8 | 160.6 | 709.6 | error 7 at 0 depth lookup: certificate signature failure |
| 16 | 169.1 | 1349.0 | error 7 at 0 depth lookup: certificate signature failure |
| 32 | 183.6 | 2640.2 | error 7 at 0 depth lookup: certificate signature failure |

OpenSSL accepts the matching-AKI chains for every k. cryptography accepts both
sets; with a decoy AKI it tries each same-subject candidate.

### Failure matrix

See `results/summary.txt` or `results/results.json` for all 23 variants and
the exact error strings.
