#!/usr/bin/env python3
"""Synthetic X.509 chain validation benchmark and failure matrix.

Generates ECDSA P-256 certificate chains in a temporary directory and runs two
independent validators over them:

  * cryptography.x509.verification.ServerVerifier (in-process, Rust verifier)
  * OpenSSL 3.0 `openssl verify` (CLI, with -purpose sslserver and hostname check)

Measurements:
  1. Linear chains of depth 0..64 (verification latency and depth limits).
  2. Ambiguous chains with k same-subject intermediates (path-building cost).
  3. A failure matrix of 22 chain variants with the exact error from each tool.

Usage:
    python3 certlab.py [--out results/results.json]

Requires: Python 3.10+, cryptography >= 43, openssl CLI 3.x.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509 import verification
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID, ObjectIdentifier

NOW = dt.datetime(2026, 12, 23, tzinfo=dt.timezone.utc)
NB = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
NA = dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc)
PAST = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
FUTURE = dt.datetime(2027, 1, 15, tzinfo=dt.timezone.utc)
FUTURE_NA = dt.datetime(2027, 2, 1, tzinfo=dt.timezone.utc)
HOST = "leaf.example.test"
NOW_TS = int(NOW.timestamp())

CA_KU = dict(
    digital_signature=True, content_commitment=False, key_encipherment=False,
    data_encipherment=False, key_agreement=False, key_cert_sign=True, crl_sign=True,
    encipher_only=False, decipher_only=False,
)
LEAF_KU = dict(
    digital_signature=True, content_commitment=False, key_encipherment=True,
    data_encipherment=False, key_agreement=False, key_cert_sign=False, crl_sign=False,
    encipher_only=False, decipher_only=False,
)
UNKNOWN_EXT = x509.UnrecognizedExtension(ObjectIdentifier("1.2.3.4.5.6.7"), b"\x05\x00")


def new_key():
    return ec.generate_private_key(ec.SECP256R1())


def dn(cn: str) -> x509.Name:
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])


def make_cert(
    subject, issuer, pub, signer_key, *, ca, issuer_pub, pathlen=None,
    keyusage="default", san=None, eku=None, name_constraints=None,
    nb=NB, na=NA, extra_ext=None, basic_constraints=True, ski=True, aki=True,
    aki_pub=None, critical_nc=True,
):
    b = (
        x509.CertificateBuilder()
        .subject_name(subject).issuer_name(issuer).public_key(pub)
        .serial_number(x509.random_serial_number())
        .not_valid_before(nb).not_valid_after(na)
    )
    if basic_constraints:
        b = b.add_extension(x509.BasicConstraints(ca=ca, path_length=pathlen), critical=True)
    if ski:
        b = b.add_extension(x509.SubjectKeyIdentifier.from_public_key(pub), critical=False)
    if aki:
        ap = aki_pub if aki_pub is not None else issuer_pub
        b = b.add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ap), critical=False)
    ku = CA_KU if keyusage == "default" and ca else LEAF_KU if keyusage == "default" else keyusage
    if ku is not None:
        b = b.add_extension(x509.KeyUsage(**ku), critical=True)
    if san is not None:
        b = b.add_extension(x509.SubjectAlternativeName(san), critical=False)
    if eku is not None:
        b = b.add_extension(x509.ExtendedKeyUsage(eku), critical=False)
    if name_constraints is not None:
        b = b.add_extension(name_constraints, critical=critical_nc)
    for ext in extra_ext or []:
        b = b.add_extension(ext, critical=True)
    return b.sign(signer_key, hashes.SHA256())


def pem(cert) -> bytes:
    return cert.public_bytes(serialization.Encoding.PEM)


def clean_crypto_error(exc: Exception) -> str:
    msg = str(exc).replace("validation failed: ", "", 1)
    return re.sub(r" \(encountered processing .*\)$", "", msg)


class Lab:
    def __init__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="certlab-"))
        self.root_key = new_key()
        self.root_name = dn("Test Root CA")
        self.root = make_cert(
            self.root_name, self.root_name, self.root_key.public_key(), self.root_key,
            ca=True, issuer_pub=self.root_key.public_key(),
        )
        self.root_pem = self.tmp / "root.pem"
        self.root_pem.write_bytes(pem(self.root))

    def cleanup(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def chain(self, depth: int = 1, leaf_overrides: dict | None = None,
              inter_overrides: dict | None = None):
        """Return (intermediates, leaf) for root -> depth intermediates -> leaf."""
        inter_key, inter_name, inter_pub = self.root_key, self.root_name, self.root_key.public_key()
        inters = []
        for i in range(depth):
            k = new_key()
            n = dn(f"Intermediate CA {i + 1}")
            kw = dict(ca=True, issuer_pub=inter_pub)
            kw.update((inter_overrides or {}).get(i, {}))
            c = make_cert(n, inter_name, k.public_key(), inter_key, **kw)
            inters.append((k, n, c))
            inter_key, inter_name, inter_pub = k, n, k.public_key()
        lk = new_key()
        lov = dict(san=[x509.DNSName(HOST)], eku=[ExtendedKeyUsageOID.SERVER_AUTH])
        if leaf_overrides:
            lov.update(leaf_overrides)
        signer = inters[-1][0] if inters else self.root_key
        issuer_pub = inters[-1][0].public_key() if inters else self.root_key.public_key()
        leaf = make_cert(dn(HOST), inter_name, lk.public_key(), signer, ca=False,
                         issuer_pub=issuer_pub, **lov)
        return inters, leaf

    # --- validators -----------------------------------------------------
    def crypto_verify(self, inters, leaf, *, host=HOST, root=None, max_depth=None,
                      repeats=1, warmup=0):
        roots = [root or self.root]
        builder = (
            verification.PolicyBuilder()
            .store(verification.Store(roots))
            .time(NOW)
        )
        if max_depth is not None:
            builder = builder.max_chain_depth(max_depth)
        verifier = builder.build_server_verifier(verification.DNSName(host))
        certs = [c for _, _, c in inters]
        err = None
        for _ in range(warmup):
            try:
                verifier.verify(leaf, certs)
                err = None
            except Exception as exc:
                err = clean_crypto_error(exc)
        times = []
        for _ in range(repeats):
            t0 = time.perf_counter_ns()
            try:
                verifier.verify(leaf, certs)
                err = None
            except Exception as exc:
                err = clean_crypto_error(exc)
            times.append((time.perf_counter_ns() - t0) / 1e3)
        return {"ok": err is None, "error": err, "times_us": times}

    def openssl_verify(self, inters, leaf, *, host=HOST, extra=None, repeats=1):
        d = self.tmp / f"run-{os.getpid()}-{time.time_ns()}"
        d.mkdir()
        try:
            lp = d / "leaf.pem"
            lp.write_bytes(pem(leaf))
            cmd = [
                "openssl", "verify", "-attime", str(NOW_TS),
                "-purpose", "sslserver", "-verify_hostname", host,
                "-CAfile", str(self.root_pem),
            ]
            if inters:
                ip = d / "inter.pem"
                ip.write_bytes(b"".join(pem(c) for _, _, c in inters))
                cmd += ["-untrusted", str(ip)]
            cmd += extra or []
            cmd.append(str(lp))
            times, rc, out = [], None, ""
            for _ in range(repeats):
                t0 = time.perf_counter_ns()
                p = subprocess.run(cmd, capture_output=True, text=True)
                times.append((time.perf_counter_ns() - t0) / 1e6)
                rc, out = p.returncode, (p.stdout + p.stderr)
            errors = re.findall(r"error \d+ at \d+ depth lookup: [^\n]+", out)
            return {
                "ok": rc == 0,
                "returncode": rc,
                "errors": errors,
                "times_ms": times,
            }
        finally:
            shutil.rmtree(d, ignore_errors=True)


def _stats(times: list[float]) -> dict:
    ordered = sorted(times)
    p95 = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]
    return {
        "median": round(statistics.median(times), 1),
        "mean": round(statistics.mean(times), 1),
        "p95": round(p95, 1),
        "min": round(min(times), 1),
    }


def bench_depth(lab: Lab, repeats: int = 200) -> list[dict]:
    rows = []
    plan = [(d, None) for d in (0, 1, 2, 3, 4, 6, 8)] + [(d, 64) for d in (16, 32, 64)]
    for depth, max_depth in plan:
        inters, leaf = lab.chain(depth)
        reps = repeats if depth <= 8 else (40 if depth <= 32 else 20)
        r = lab.crypto_verify(inters, leaf, max_depth=max_depth, repeats=reps, warmup=10)
        o = lab.openssl_verify(inters, leaf)
        rows.append({
            "depth": depth,
            "max_chain_depth": max_depth or "default",
            "crypto_ok": r["ok"],
            "crypto_error": r["error"],
            "crypto_us": _stats(r["times_us"]),
            "openssl_ok": o["ok"],
            "openssl_errors": o["errors"],
        })
    return rows


def bench_openssl_depth(lab: Lab, repeats: int = 15) -> list[dict]:
    rows = []
    for depth in (0, 1, 8, 64, 100, 101):
        inters, leaf = lab.chain(depth)
        r = lab.openssl_verify(inters, leaf, repeats=repeats if depth <= 100 else 1)
        rows.append({
            "depth": depth,
            "openssl_ok": r["ok"],
            "openssl_errors": r["errors"],
            "wall_ms": _stats(r["times_ms"]),
        })
    return rows


def build_ambiguous(lab: Lab, k: int, aki_mode: str):
    cands = []
    for _ in range(k):
        ik = new_key()
        iname = dn("Shared Intermediate CA")
        ic = make_cert(iname, lab.root_name, ik.public_key(), lab.root_key, ca=True,
                       issuer_pub=lab.root_key.public_key())
        cands.append((ik, iname, ic))
    valid_key, valid_name, _ = cands[-1]
    lk = new_key()
    aki_pub = valid_key.public_key() if aki_mode == "signer" else cands[0][0].public_key()
    leaf = make_cert(
        dn(HOST), valid_name, lk.public_key(), valid_key, ca=False,
        issuer_pub=valid_key.public_key(), san=[x509.DNSName(HOST)],
        eku=[ExtendedKeyUsageOID.SERVER_AUTH], aki_pub=aki_pub,
    )
    return cands, leaf


def bench_ambiguous(lab: Lab) -> list[dict]:
    rows = []
    for mode in ("signer", "decoy"):
        for k in (1, 2, 4, 8, 16, 32):
            cands, leaf = build_ambiguous(lab, k, mode)
            r = lab.crypto_verify(cands, leaf, repeats=200, warmup=10)
            o = lab.openssl_verify(cands, leaf)
            rows.append({
                "aki": mode, "candidates": k,
                "crypto_ok": r["ok"], "crypto_error": r["error"],
                "crypto_us": _stats(r["times_us"]),
                "openssl_ok": o["ok"], "openssl_errors": o["errors"],
            })
    return rows


def failure_variants(lab: Lab):
    out = []

    def add(name, inters, leaf, host=HOST, root=None):
        out.append({"name": name, "inters": inters, "leaf": leaf, "host": host, "root": root})

    inters, leaf = lab.chain(1)
    add("valid", inters, leaf)

    inters, leaf = lab.chain(1, leaf_overrides=dict(na=PAST))
    add("expired_leaf", inters, leaf)

    inters, leaf = lab.chain(1, leaf_overrides=dict(nb=FUTURE, na=FUTURE_NA))
    add("not_yet_valid_leaf", inters, leaf)

    inters, leaf = lab.chain(1, inter_overrides={0: dict(na=PAST)})
    add("expired_intermediate", inters, leaf)

    inters, leaf = lab.chain(1, inter_overrides={0: dict(ca=False, keyusage=CA_KU)})
    add("intermediate_ca_false", inters, leaf)

    inters, leaf = lab.chain(1, inter_overrides={0: dict(basic_constraints=False)})
    add("intermediate_no_basic_constraints", inters, leaf)

    inters, leaf = lab.chain(2, inter_overrides={0: dict(pathlen=0)})
    add("pathlen_zero_with_second_intermediate", inters, leaf)

    ku = dict(CA_KU)
    ku["key_cert_sign"] = False
    inters, leaf = lab.chain(1, inter_overrides={0: dict(keyusage=ku)})
    add("intermediate_no_keycertsign", inters, leaf)

    inters, leaf = lab.chain(1, leaf_overrides=dict(eku=None))
    add("leaf_no_eku", inters, leaf)

    inters, leaf = lab.chain(1, leaf_overrides=dict(eku=[ExtendedKeyUsageOID.CLIENT_AUTH]))
    add("leaf_client_auth_only", inters, leaf)

    inters, leaf = lab.chain(1, leaf_overrides=dict(san=[x509.DNSName("other.example.test")]))
    add("leaf_san_mismatch", inters, leaf)

    nc = x509.NameConstraints(permitted_subtrees=None, excluded_subtrees=[x509.DNSName("example.test")])
    inters, leaf = lab.chain(1, inter_overrides={0: dict(name_constraints=nc)})
    add("name_constraint_excluded", inters, leaf)

    nc = x509.NameConstraints(permitted_subtrees=[x509.DNSName("example.test")], excluded_subtrees=None)
    inters, leaf = lab.chain(1, inter_overrides={0: dict(name_constraints=nc)})
    add("name_constraint_permitted_hit", inters, leaf)

    nc = x509.NameConstraints(permitted_subtrees=[x509.DNSName("allowed.test")], excluded_subtrees=None)
    inters, leaf = lab.chain(1, inter_overrides={0: dict(name_constraints=nc)})
    add("name_constraint_permitted_miss", inters, leaf)

    nc = x509.NameConstraints(permitted_subtrees=[x509.DNSName(".example.test")], excluded_subtrees=None)
    inters, leaf = lab.chain(1, inter_overrides={0: dict(name_constraints=nc)})
    add("name_constraint_permitted_leading_dot", inters, leaf)

    inters, leaf = lab.chain(1, leaf_overrides=dict(extra_ext=[UNKNOWN_EXT]))
    add("unknown_critical_leaf", inters, leaf)

    inters, leaf = lab.chain(1, inter_overrides={0: dict(extra_ext=[UNKNOWN_EXT])})
    add("unknown_critical_intermediate", inters, leaf)

    inters, leaf = lab.chain(1)
    ik, iname, ic = inters[0]
    lk = new_key()
    wrong = new_key()
    leaf = make_cert(dn(HOST), iname, lk.public_key(), wrong, ca=False,
                     issuer_pub=ik.public_key(), san=[x509.DNSName(HOST)],
                     eku=[ExtendedKeyUsageOID.SERVER_AUTH])
    add("leaf_signature_wrong_key", inters, leaf)

    inters, leaf = lab.chain(1)
    ik, iname, ic = inters[0]
    lk = new_key()
    leaf = make_cert(dn(HOST), dn("Other CA"), lk.public_key(), ik, ca=False,
                     issuer_pub=ik.public_key(), san=[x509.DNSName(HOST)],
                     eku=[ExtendedKeyUsageOID.SERVER_AUTH])
    add("unknown_issuer_name", inters, leaf)

    rk = new_key()
    rn = dn("Expired Root CA")
    root = make_cert(rn, rn, rk.public_key(), rk, ca=True, issuer_pub=rk.public_key(), na=PAST)
    ik = new_key()
    iname = dn("Intermediate CA 1")
    ic = make_cert(iname, rn, ik.public_key(), rk, ca=True, issuer_pub=rk.public_key())
    lk = new_key()
    leaf = make_cert(dn(HOST), iname, lk.public_key(), ik, ca=False,
                     issuer_pub=ik.public_key(), san=[x509.DNSName(HOST)],
                     eku=[ExtendedKeyUsageOID.SERVER_AUTH])
    add("expired_root", [(ik, iname, ic)], leaf, root=root)

    inters, leaf = lab.chain(1)
    ik, iname, ic = inters[0]
    lk = new_key()
    leaf = make_cert(dn(HOST), iname, lk.public_key(), ik, ca=False,
                     issuer_pub=ik.public_key(), san=[x509.DNSName(HOST)],
                     eku=[ExtendedKeyUsageOID.SERVER_AUTH], aki=False)
    add("leaf_no_aki", inters, leaf)

    inters, leaf = lab.chain(1, inter_overrides={0: dict(ski=False)})
    add("intermediate_no_ski", inters, leaf)

    ku = dict(LEAF_KU)
    ku["digital_signature"] = False
    inters, leaf = lab.chain(1, leaf_overrides=dict(keyusage=ku))
    add("leaf_no_digital_signature", inters, leaf)

    return out


def run_failure_matrix(lab: Lab) -> list[dict]:
    rows = []
    for v in failure_variants(lab):
        r = lab.crypto_verify(v["inters"], v["leaf"], host=v["host"], root=v["root"], repeats=1)
        o = lab.openssl_verify(v["inters"], v["leaf"], host=v["host"])
        rows.append({
            "variant": v["name"],
            "crypto_ok": r["ok"],
            "crypto_error": r["error"],
            "openssl_ok": o["ok"],
            "openssl_errors": o["errors"],
        })
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="results/results.json")
    ap.add_argument("--repeats", type=int, default=200)
    args = ap.parse_args(argv)

    lab = Lab()
    try:
        env = {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "cpu": platform.processor() or "unknown",
            "cryptography": __import__("cryptography").__version__,
            "openssl": subprocess.run(["openssl", "version"], capture_output=True, text=True).stdout.strip(),
            "verify_time": NOW.isoformat(),
            "host": HOST,
            "signature": "ECDSA P-256 / SHA-256",
        }
        data = {
            "environment": env,
            "depth_benchmark": bench_depth(lab, args.repeats),
            "openssl_depth_limit": bench_openssl_depth(lab),
            "ambiguous_paths": bench_ambiguous(lab),
            "failure_matrix": run_failure_matrix(lab),
        }
    finally:
        lab.cleanup()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    print("environment:", json.dumps(env))
    print("\n== depth (cryptography ServerVerifier, us) ==")
    for row in data["depth_benchmark"]:
        print(f"depth={row['depth']:>2} max={row['max_chain_depth']!s:<7} "
              f"crypto={'OK' if row['crypto_ok'] else 'ERR'} "
              f"med={row['crypto_us']['median']} p95={row['crypto_us']['p95']} "
              f"openssl={'OK' if row['openssl_ok'] else 'ERR'}")
    print("\n== openssl depth limit ==")
    for row in data["openssl_depth_limit"]:
        print(f"depth={row['depth']:>3} openssl={'OK' if row['openssl_ok'] else 'ERR'} "
              f"wall_ms={row['wall_ms']['median']} errors={row['openssl_errors']}")
    print("\n== ambiguous intermediates (us) ==")
    for row in data["ambiguous_paths"]:
        print(f"aki={row['aki']:<6} k={row['candidates']:>2} "
              f"crypto={'OK' if row['crypto_ok'] else 'ERR'} med={row['crypto_us']['median']} "
              f"openssl={'OK' if row['openssl_ok'] else 'ERR'} {row['openssl_errors']}")
    print("\n== failure matrix ==")
    for row in data["failure_matrix"]:
        c = "OK" if row["crypto_ok"] else row["crypto_error"]
        o = "OK" if row["openssl_ok"] else "; ".join(row["openssl_errors"])
        print(f"{row['variant']:<42} crypto={c}\n{'':<42} openssl={o}")
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
