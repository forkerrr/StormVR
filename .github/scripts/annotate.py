#!/usr/bin/env python3
"""Publica o fim de um log como anotacao do job (o log completo do Actions nao e acessivel fora do site).
Uso: annotate.py "<titulo>" <arquivo-de-log> <codigo-de-saida> [linhas]"""
import re, sys
title, path, code = sys.argv[1], sys.argv[2], int(sys.argv[3])
n = int(sys.argv[4]) if len(sys.argv) > 4 else 60
try:
    text = open(path, encoding="utf-8", errors="replace").read()
except OSError:
    text = "(sem log)"
lines = text.splitlines()
key = [l for l in lines if re.search(r"(^e: |error:|FAILED|What went wrong|Caused by|Execution failed|BUILD (FAILED|SUCCESSFUL)|AAPT|Exception)", l)]
chosen = (key[:40] + ["..."] if code != 0 and key else []) + lines[-n:]
msg = "\n".join(chosen)[-60000:]
esc = msg.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
print("::%s title=%s::%s" % ("error" if code != 0 else "notice", title, esc))
