#!/usr/bin/env python3
# Copyright (c) 2026 lachine. AGPL v3 + Commons Clause - see LICENSE.md
"""Summarise a soak run: uptime %, AFK %, reconnects, RSS drift, bandwidth, earnings, process restarts."""
import json, sys, collections, re

path = sys.argv[1]
log = sys.argv[2] if len(sys.argv) > 2 else None
rows = [json.loads(l) for l in open(path) if l.strip()]
rows = [r for r in rows if not r.get("done")]
if not rows:
    print("no samples"); sys.exit()
t0, t1 = rows[0]["ts"], rows[-1]["ts"]
hrs = (t1 - t0) / 3600
ok = [r for r in rows if r.get("api_ok")]
print(f"czas: {hrs:.2f} h, próbek {len(rows)}, API odpowiada {len(ok)}/{len(rows)}")

children = [r.get("child") for r in rows if r.get("child")]
restarts = sum(1 for a, b in zip(children, children[1:]) if a != b)
print(f"restarty procesu botów (guardian): {restarts}")

rss = [r["rss_kb"] for r in ok if r.get("rss_kb")]
if rss:
    q = max(1, len(rss) // 6)
    print(f"RAM: start {rss[0]/1024:.1f} MB, min {min(rss)/1024:.1f}, max {max(rss)/1024:.1f}, "
          f"średnia 1. szóstej {sum(rss[:q])/q/1024:.1f} → ostatniej {sum(rss[-q:])/q/1024:.1f} MB")
thr = [r["threads"] for r in ok if r.get("threads")]
fds = [r["fds"] for r in ok if r.get("fds")]
if thr: print(f"wątki: {min(thr)}–{max(thr)}, fd: {min(fds)}–{max(fds)} (ostatnio {fds[-1]})")

warp_bad = sum(1 for r in rows if not r.get("warp_ok"))
print(f"WARP 1201 niedostępny w {warp_bad}/{len(rows)} próbkach")

names = sorted({b["n"] for r in ok for b in r["bots"]})
print("\nbot          AFK%   online%  zmiany fazy  rozłączenia  saldo start→koniec  zarobił")
for n in names:
    seq = [next((b for b in r["bots"] if b["n"] == n), None) for r in ok]
    seq = [s for s in seq if s]
    afk = sum(1 for s in seq if s["l"] == "afk") / len(seq) * 100
    on = sum(1 for s in seq if s["c"]) / len(seq) * 100
    changes = sum(1 for a, b in zip(seq, seq[1:]) if a["l"] != b["l"])
    drops = sum(1 for a, b in zip(seq, seq[1:]) if a["c"] and not b["c"])
    bals = [s["b"] for s in seq if s["b"] is not None]
    bal = f"{bals[0]:.0f}→{bals[-1]:.0f}$" if bals else "—"
    print(f"{n:<12} {afk:5.1f}  {on:6.1f}   {changes:5d}       {drops:5d}        {bal:>12}      {seq[-1]['e']:.0f}$")

reasons = collections.Counter(b["r"] for r in ok for b in r["bots"] if b.get("r") and not b["c"])
if reasons:
    print("\npowody rozłączeń (próbki offline):")
    for k, v in reasons.most_common(8): print(f"  {v:4d}× {k}")

if ok and ok[-1].get("rx") is not None and ok[0].get("rx") is not None:
    rx = ok[-1]["rx"] - ok[0]["rx"]; tx = ok[-1]["tx"] - ok[0]["tx"]
    n = max(1, len(names)); dt = max(1, t1 - t0)
    print(f"\ntransfer: ↓ {rx/1e6:.1f} MB ({rx/dt/1024:.2f} KB/s, {rx/dt/1024/n:.2f} KB/s na bota), ↑ {tx/1e6:.2f} MB")
    print(f"zarobione wg licznika: {ok[-1]['earned']:.0f}$ · klucze: {ok[-1]['keys']}")

if log:
    txt = open(log, errors="replace").read()
    pats = {"panic": r"panicked at", "DEADLOCK": r"DEADLOCK", "watchdog": r"watchdog", "guardian restart": r"\[guardian\]",
            "zbyt często": r"zbyt często", "rozłączono": r"rozłączono", "AFK — zarabia": r"AFK — zarabia", "+$": r"\] \+[\d.,]+\$"}
    print("\nlog: " + ", ".join(f"{k} {len(re.findall(v, txt))}" for k, v in pats.items()))
    for m in re.findall(r".*panicked at.*", txt)[:3]: print("  " + m[:200])
