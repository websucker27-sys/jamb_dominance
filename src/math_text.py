#!/usr/bin/env python3
"""
math_text.py — plain-text/HTML-safe math rendering for exports and the app UI.

Converts embedded LaTeX (\\(…\\), \\[…\\], $…$) into real Unicode glyphs via
math_render's parser/serializer. Standing rule: NO raw backslash commands may
survive in any user-facing output ("frac" leakage is forbidden), and no
character with ord > 0x2600 may appear in content (SVG icons only for UI marks).

Public API:
  render_text(s)  -> str   LaTeX-aware plain text
  scrub_glyphs(s) -> str   replace ord>0x2600 typographic glyphs with safe ASCII/Unicode
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import math_render as mr

# known glyph replacements (ord > 0x2600 -> safe equivalents below 0x2600)
GLYPH_MAP = {
    '\u2666': '\u25c7',  # black diamond suit -> white diamond
    '\u2714': 'yes',     # heavy check mark
    '\u2713': 'yes',     # check mark
    '\u2715': 'x',       # multiplication x
    '\u2716': 'x',       # heavy multiplication x
    '\u2717': 'no',      # ballot x
    '\u2718': 'no',      # heavy ballot x
    '\u274c': 'x',       # cross mark
    '\u2705': 'yes',     # white heavy check
    '\u2b50': '*',       # star
    '\u26a0': '!',       # warning
    '\u2757': '!',       # exclamation
}

_STRAY_CMD = re.compile(r'\\(?:hline|quad|qquad|displaystyle|limits|nolimits|left|right|big|Big|bigg|Bigg)\b')
_COLSPEC = re.compile(r'\\begin\{(array|tabular)\}\{[^{}]*\}')


def scrub_glyphs(s: str) -> str:
    if not s:
        return s
    out = []
    for c in s:
        if ord(c) > 0x2600:
            out.append(GLYPH_MAP.get(c, ' '))
        else:
            out.append(c)
    return ''.join(out)


def render_text(s: str) -> str:
    """Render embedded LaTeX to Unicode text; never leaves backslash commands."""
    if not s:
        return s
    # pre-clean: drop \hline and array column specs (noise in plain output)
    t = s.replace('\\hline', ' ')
    t = _COLSPEC.sub(lambda m: '\\begin{' + m.group(1) + '}', t)
    try:
        out = []
        for kind, val in mr.render_all(t):
            out.append(val if kind == 'text' else mr.to_unicode(val))
        t = ''.join(out)
    except Exception:
        # fallback: strip delimiters and commands rather than crash
        t = re.sub(r'\\[a-zA-Z]+\{?', ' ', s)
        t = t.replace('\\(', '').replace('\\)', '').replace('\\[', '').replace('\\]', '')
    # post-clean: any surviving stray commands / braces
    t = _STRAY_CMD.sub(' ', t)
    t = re.sub(r'\\[a-zA-Z]+', ' ', t)      # never leak \frac-like tokens
    t = t.replace('\\', '')
    t = t.replace('limits_(', '(')
    t = re.sub(r'_\(([A-Za-z0-9])\)', r'_\1', t)
    t = re.sub(r'[ \t]{2,}', ' ', t)
    return scrub_glyphs(t).strip() if t.strip() else t


def render_all_fields(*fields):
    return [render_text(f) for f in fields]


if __name__ == '__main__':
    demo = [
        r'Arrange \(\frac{3}{5}\), \(\frac{9}{16}\) in ascending order',
        r'\(\sqrt[3]{27} + \sqrt{16}\) and \(\left(\frac{1}{2}\right)^{3}\)',
        r'25cm\(^{3}\) of 0.2 mol dm\(^{-3}\) at \(37^{\circ}C\), \(\pm 2 \times 10^{-5}\)',
    ]
    for d in demo:
        print(render_text(d))
    print(render_text('The \u2666 mark \u2714 stays \u2715 safe'))
