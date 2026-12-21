"""Recursive LaTeX fragment renderer.

Parses the limited LaTeX found in the question bank (frac, sqrt, scripts,
pmatrix, greek/symbol commands) into a small node tree, then renders either:
  - to_omml(nodes):  Office Math XML -> real stacked Word equations
  - to_unicode(nodes): readable plain text with proper math glyphs

Never leaves 'frac', 'sqrt' or backslash commands visible in output.
"""
import re
from xml.sax.saxutils import escape

SYMBOLS = {
    'times': '\u00d7', 'div': '\u00f7', 'pm': '\u00b1', 'leq': '\u2264',
    'geq': '\u2265', 'ne': '\u2260', 'neq': '\u2260', 'equiv': '\u2261',
    'alpha': '\u03b1', 'beta': '\u03b2', 'gamma': '\u03b3', 'delta': '\u03b4',
    'epsilon': '\u03b5', 'theta': '\u03b8', 'lambda': '\u03bb', 'mu': '\u03bc',
    'pi': '\u03c0', 'sigma': '\u03c3', 'phi': '\u03c6', 'omega': '\u03c9',
    'Delta': '\u0394', 'Omega': '\u03a9', 'circ': '\u00b0', 'cdot': '\u00b7',
    'ldots': '...', 'dots': '...', 'approx': '\u2248', 'to': '\u2192',
    'infty': '\u221e', 'sum': '\u03a3', 'int': '\u222b', 'oint': '\u222e',
    'partial': '\u2202', 'angle': '\u2220', 'perp': '\u22a5', 'prime': "'",
    'cos': 'cos', 'sin': 'sin', 'tan': 'tan', 'log': 'log', 'ln': 'ln',
    'lim': 'lim', 'deg': 'deg',
    'left': '', 'right': '', 'displaystyle': '', 'textstyle': '',
    'bigl': '', 'bigr': '', 'Bigl': '', 'Bigr': '', 'quad': ' ', 'qquad': '  ',
    'text': None, 'mathrm': None, 'mbox': None,
}

SUP_DIGITS = str.maketrans('0123456789', '\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079')
SUB_DIGITS = str.maketrans('0123456789', '\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089')

BARE_CMDS = ('\\frac', '\\dfrac', '\\tfrac', '\\sqrt', '\\begin{', '\\binom')
MATH_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
MAT_BRACKETS = {
    'pmatrix': ('(', ')'), 'bmatrix': ('[', ']'), 'vmatrix': ('|', '|'),
    'Vmatrix': ('||', '||'), 'matrix': ('', ''), 'smallmatrix': ('(', ')'),
    'pmatrix*': ('(', ')'), 'cases': ('{', ''),
}


class ParseError(Exception):
    pass


# ----------------------------------------------------------------- parsing
def parse_latex(src):
    nodes, _ = _expr(src, 0, set())
    return nodes


def _expr(s, i, stop):
    nodes, buf = [], []

    def flush():
        if buf:
            nodes.append(('text', ''.join(buf)))
            buf.clear()

    while i < len(s):
        c = s[i]
        if c in stop:
            break
        if c == '\\':
            if s[i:i + 2] == '\\\\':
                flush()
                nodes.append(('text', ' '))
                i += 2
                continue
            flush()
            node, i = _backslash(s, i)
            if node is not None:
                nodes.append(node)
            continue
        if c == '^':
            flush()
            exp, i = _script_arg(s, i + 1)
            base = nodes.pop() if nodes else ('text', '')
            nodes.append(('sup', base, exp))
            continue
        if c == '_':
            flush()
            sub, i = _script_arg(s, i + 1)
            base = nodes.pop() if nodes else ('text', '')
            nodes.append(('sub', base, sub))
            continue
        if c == '{':
            flush()
            inner, i = _expr(s, i + 1, {'}'})
            if i < len(s) and s[i] == '}':
                i += 1
            nodes.append(('grp', inner))
            continue
        if c == '}':
            break
        buf.append(c)
        i += 1
    flush()
    return nodes, i


def _script_arg(s, i):
    while i < len(s) and s[i] == ' ':
        i += 1
    if i >= len(s):
        return ('text', ''), i
    if s[i] == '{':
        inner, i = _expr(s, i + 1, {'}'})
        if i < len(s) and s[i] == '}':
            i += 1
        return ('grp', inner), i
    if s[i] == '\\':
        node, i = _backslash(s, i)
        return node or ('text', ''), i
    return ('text', s[i]), i + 1


def _arg(s, i):
    while i < len(s) and s[i] in ' \t':
        i += 1
    if i < len(s) and s[i] == '[':
        inner, i = _expr(s, i + 1, {']'})
        if i < len(s) and s[i] == ']':
            i += 1
        return ('grp', inner), i
    return _script_arg(s, i)


def _backslash(s, i):
    j = i + 1
    if j < len(s) and s[j].isalpha():
        while j < len(s) and s[j].isalpha():
            j += 1
        name = s[i + 1:j]
    else:
        name = s[i + 1:i + 2]
        j = i + 2

    if name in ('text', 'mathrm', 'mbox'):
        inner, j = _arg(s, j)
        return ('grp', [inner]), j
    if name in ('frac', 'dfrac', 'tfrac', 'binom'):
        num, j = _arg(s, j)
        den, j = _arg(s, j)
        if name == 'binom':
            return ('grp', [('text', '('), ('frac', num, den), ('text', ')')]), j
        return ('frac', num, den), j
    if name == 'sqrt':
        if j < len(s) and s[j] == '[':
            deg, j = _arg(s, j)
            body, j = _arg(s, j)
        else:
            deg = None
            body, j = _arg(s, j)
        return ('rad', deg, body), j
    if name == 'begin':
        env, j = _arg(s, j)
        env_name = _plain(env)
        raw, j = _read_env(s, j, env_name)
        return _make_matrix(env_name, raw), j
    if name in ('left', 'right'):
        ch = s[j:j + 1]
        mapped = {'(': '(', ')': ')', '[': '[', ']': ']', '|': '|', '.': '', '{': '(', '}': ')', '/': '/'}.get(ch, ch)
        return ('text', mapped), j + 1
    if name in SYMBOLS:
        val = SYMBOLS[name]
        return (None if val is None else ('text', val)), j
    return ('text', name), j


def _plain(node):
    return to_unicode([node]).strip()


def _read_env(s, i, env):
    """Collect raw cell text until \\end{env} (depth-aware on nested same env)."""
    depth = 1
    start = i
    while i < len(s):
        if s[i] == '\\':
            m = re.match(r'\\(begin|end)\{([^{}]*)\}', s[i:])
            if m:
                kind, name = m.group(1), m.group(2)
                if name == env:
                    if kind == 'begin':
                        depth += 1
                    else:
                        depth -= 1
                        if depth == 0:
                            return s[start:i], i + m.end()
                i += m.end()
                continue
            i += 2
            continue
        i += 1
    return s[start:], i


def _make_matrix(env, raw):
    open_b, close_b = MAT_BRACKETS.get(env, ('[', ']'))
    rows_raw = _split_top(raw, '\\\\')
    rows = []
    for r in rows_raw:
        if r.strip(' \t\n') == '':
            continue
        cells = [_expr(c, 0, set())[0] for c in _split_top(r, '&')]
        rows.append(cells)
    return ('mat', rows, open_b, close_b)


def _split_top(s, sep):
    """Split s on sep occurrences at brace depth zero."""
    out, buf, i, depth = [], [], 0, 0
    while i < len(s):
        if s[i] == '{':
            depth += 1
        elif s[i] == '}':
            depth -= 1
        if depth == 0 and s.startswith(sep, i):
            out.append(''.join(buf))
            buf = []
            i += len(sep)
            continue
        buf.append(s[i])
        i += 1
    out.append(''.join(buf))
    return out


# ------------------------------------------------------------- unicode text
def _is_simple(node):
    if node[0] == 'grp':
        return all(_is_simple(c) for c in node[1]) and len(node[1]) == 1
    return node[0] == 'text' and not any(c in node[1] for c in ' +-*/=\u00d7\u00f7()')


def _u(node):
    return to_unicode([node])


def _wrapped(u):
    if len(u) >= 2 and u[0] == '(' and u[-1] == ')':
        depth = 0
        for i, c in enumerate(u):
            if c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
            if depth == 0 and i < len(u) - 1:
                return False
        return depth == 0
    return False


def _wrap(u):
    return u if _wrapped(u) else '(' + u + ')'


def to_unicode(nodes):
    out = []
    for n in nodes:
        kind = n[0]
        if kind == 'text':
            out.append(n[1])
        elif kind == 'grp':
            if len(n[1]) == 1:
                out.append(_u(n[1][0]))
            else:
                inner = to_unicode(n[1])
                out.append(inner if all(_is_simple(c) for c in n[1]) else '(' + inner + ')')
        elif kind == 'frac':
            num, den = _u(n[1]), _u(n[2])
            if _is_simple(n[1]) and _is_simple(n[2]):
                out.append(num + '/' + den)
            else:
                out.append(_wrap(num) + '/' + _wrap(den))
        elif kind == 'rad':
            body = _u(n[2])
            deg = _u(n[1]) if n[1] else ''
            out.append(deg + '\u221a(' + body + ')')
        elif kind == 'sup':
            base, exp = _u(n[1]), _u(n[2])
            if re.fullmatch(r'-?[0-9]+', exp):
                e = ('\u207b' if exp.startswith('-') else '') + exp.lstrip('-').translate(SUP_DIGITS)
                out.append(base + e)
            elif len(exp) == 1 and not exp.isalnum():
                out.append(base + exp)
            elif _wrapped(exp):
                out.append(base + '^' + exp)
            else:
                out.append(base + '^(' + exp + ')')
        elif kind == 'sub':
            base, sub = _u(n[1]), _u(n[2])
            if re.fullmatch(r'-?[0-9]+', sub):
                out.append(base + sub.translate(SUB_DIGITS))
            elif len(sub) == 1 and not sub.isalnum():
                out.append(base + sub)
            elif _wrapped(sub):
                out.append(base + '_' + sub)
            else:
                out.append(base + '_(' + sub + ')')
        elif kind == 'mat':
            rows = [' '.join(to_unicode(c) for c in r) for r in n[1]]
            out.append(n[2] + '; '.join(rows) + n[3])
    return ''.join(out)


# ------------------------------------------------------------------- OMML
def _omml_run(t):
    if not t:
        return ''
    return '<m:r><m:t xml:space="preserve">%s</m:t></m:r>' % escape(t)


def _o(node):
    return _omml([node]) if node else ''


def _omml(nodes):
    out = []
    for n in nodes:
        kind = n[0]
        if kind == 'text':
            out.append(_omml_run(n[1]))
        elif kind == 'grp':
            out.append(_omml(n[1]))
        elif kind == 'frac':
            out.append('<m:f><m:num>%s</m:num><m:den>%s</m:den></m:f>' % (_o(n[1]), _o(n[2])))
        elif kind == 'rad':
            if n[1]:
                out.append('<m:rad><m:radPr><m:degHide m:val="0"/></m:radPr><m:deg>%s</m:deg><m:e>%s</m:e></m:rad>'
                           % (_o(n[1]), _o(n[2])))
            else:
                out.append('<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>%s</m:e></m:rad>'
                           % _o(n[2]))
        elif kind == 'sup':
            out.append('<m:sSup><m:e>%s</m:e><m:sup>%s</m:sup></m:sSup>' % (_o(n[1]), _o(n[2])))
        elif kind == 'sub':
            out.append('<m:sSub><m:e>%s</m:e><m:sub>%s</m:sub></m:sSub>' % (_o(n[1]), _o(n[2])))
        elif kind == 'mat':
            rows = ''.join('<m:mr>%s</m:mr>' % ''.join('<m:e>%s</m:e>' % _omml(c) for c in r) for r in n[1])
            out.append(
                '<m:d><m:dPr><m:begChr m:val="%s"/><m:endChr m:val="%s"/></m:dPr><m:e><m:m>%s</m:m></m:e></m:d>'
                % (escape(n[2]), escape(n[3]), rows))
    return ''.join(out)


def to_omml(nodes):
    return _omml(nodes)


def omml_element(nodes):
    """Return a parsed lxml element for python-docx insertion."""
    from docx.oxml import parse_xml
    xml = '<m:oMath xmlns:m="%s">%s</m:oMath>' % (MATH_NS, to_omml(nodes))
    return parse_xml(xml)


# ------------------------------------------------------- segmentation API
WRAPPED = re.compile(r'\\\((.+?)\\\)|\\\[(.+?)\\\]', re.S)
STRAY_SUP = re.compile(r'\^\{(-?[0-9]+)\}')
STRAY_SUP2 = re.compile(r'(?<![a-zA-Z\\])\^(-?[0-9]+)')
STRAY_SUB = re.compile(r'(?<![a-zA-Z\\])_\{([^{}]*)\}')


def _fix_text(chunk):
    for a, b in [('\\%', '%'), ('\\$', '$'), ('\\&', '&'), ('\\{', '{'), ('\\}', '}'),
                 ('\\_', '_'), ('\\ ', ' '), ('\\quad', ' '), ('\\ ', ' ')]:
        chunk = chunk.replace(a, b)
    chunk = chunk.replace('sqrt', '\u221a')
    chunk = STRAY_SUP.sub(
        lambda m: ('' if not m.group(1).startswith('-') else '\u207b') + m.group(1).lstrip('-').translate(SUP_DIGITS),
        chunk)
    chunk = STRAY_SUP2.sub(
        lambda m: ('' if not m.group(1).startswith('-') else '\u207b') + m.group(1).lstrip('-').translate(SUP_DIGITS),
        chunk)
    chunk = STRAY_SUB.sub(
        lambda m: m.group(1).translate(SUB_DIGITS) if re.fullmatch(r'[0-9]+', m.group(1)) else '_(' + m.group(1) + ')',
        chunk)
    return chunk


def _find_bare(chunk, i):
    best = None
    for cmd in BARE_CMDS:
        k = chunk.find(cmd, i)
        if k != -1 and (best is None or k < best):
            best = k
    return best


def _cmd_end(s, start):
    i = start + 1
    if i < len(s) and s[i].isalpha():
        while i < len(s) and s[i].isalpha():
            i += 1
    else:
        i += 1
    name_m = re.match(r'\\([a-zA-Z]+)', s[start:])
    name = name_m.group(1) if name_m else ''
    while True:
        k = i
        while k < len(s) and s[k] in ' \t':
            k += 1
        if k < len(s) and s[k] in '{[':
            depth, open_c = 0, s[k]
            close_c = '}' if open_c == '{' else ']'
            while k < len(s):
                if s[k] == open_c:
                    depth += 1
                elif s[k] == close_c:
                    depth -= 1
                k += 1
                if depth == 0:
                    break
            i = k
        else:
            break
    if name == 'begin':
        m = re.match(r'\{([^{}]*)\}', s[start + 7:])
        if m:
            env = m.group(1)
            _, end = _read_env(s, i, env)
            i = end
    while i < len(s) and s[i] in '^_':
        i += 1
        if i < len(s) and s[i] == '{':
            depth = 0
            while i < len(s):
                if s[i] == '{':
                    depth += 1
                elif s[i] == '}':
                    depth -= 1
                i += 1
                if depth == 0:
                    break
        elif i < len(s):
            i += 1
    return i


def _split_bare(chunk):
    segs = []
    i = 0
    while i < len(chunk):
        nxt = _find_bare(chunk, i)
        if nxt is None:
            segs.append(('text', _fix_text(chunk[i:])))
            break
        if nxt > i:
            segs.append(('text', _fix_text(chunk[i:nxt])))
        end = _cmd_end(chunk, nxt)
        segs.append(('math', parse_latex(chunk[nxt:end])))
        i = end
    return [s for s in segs if s[1] != ('' if s[0] == 'text' else None)]


def render_all(text):
    """Split raw text into segments: ('text', str) | ('math', nodes)."""
    if not text:
        return []
    text = (text.replace('\\!', ' ').replace('\\,', ' ').replace('\\;', ' ')
            .replace('~', ' '))
    out, pos = [], 0
    for m in WRAPPED.finditer(text):
        if m.start() > pos:
            out.extend(_split_bare(text[pos:m.start()]))
        inner = m.group(1) if m.group(1) is not None else m.group(2)
        out.append(('math', parse_latex(inner)))
        pos = m.end()
    if pos < len(text):
        out.extend(_split_bare(text[pos:]))
    return [s for s in out if not (s[0] == 'text' and s[1].strip() == '')]
