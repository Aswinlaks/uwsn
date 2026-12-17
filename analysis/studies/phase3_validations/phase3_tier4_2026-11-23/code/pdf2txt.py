#!/usr/bin/env python3
"""Text of a downloaded (untrusted) PDF, page by page. Usage: python3 -I pdf2txt.py in.pdf out.txt"""
import sys
sys.path.insert(0, "/home/aswinlaks/uwsn-runs/tools/pylib")
import pymupdf
doc = pymupdf.open(sys.argv[1])
with open(sys.argv[2], "w") as fh:
    for i, p in enumerate(doc):
        fh.write(f"\n===== page {i+1} =====\n" + p.get_text())
print(sys.argv[1], len(doc), "pages")
