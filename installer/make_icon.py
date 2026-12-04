#!/usr/bin/env python3
"""Gera o stormvr.ico (varios tamanhos) a partir do logo PNG. Uso: python make_icon.py <logo.png> <saida.ico>"""
import sys
from PIL import Image

src, dst = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGBA")
side = max(im.size)
canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))          # quadrado, centralizado, sem distorcer
canvas.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
canvas.save(dst, format="ICO", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
print("ok:", dst)
