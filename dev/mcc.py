#!/usr/bin/env python3
"""Tiny logged-in client for the local MCCodes v2 site (adapted from the MCCodes v2.5 harness, dev/mcc.py).
Usage: python3 -I mcc.py [--user U --pass P] [--raw] GET <path> | POST <path> k=v [k=v ...]
Logs in as the installer admin from test-accounts.env unless --user/--pass are given; prints the page as text."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import Session, ENV, text

args = sys.argv[1:]
user, pw, raw = ENV["ADMIN_USER"], ENV["ADMIN_PASS"], False
while args and args[0].startswith("--"):
    flag = args.pop(0)
    if flag == "--raw":
        raw = True
        continue
    val = args.pop(0)
    if flag == "--user": user = val
    if flag == "--pass": pw = val
s = Session(user, pw)
method, path = args[0], args[1]
if method == "POST":
    code, page = s.post(path, dict(a.split("=", 1) for a in args[2:]))
else:
    code, page = s.get(path)
print(page if raw else f"[{code}]\n{text(page)}")
