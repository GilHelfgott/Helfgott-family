#!/usr/bin/env python3
"""Keep the family tree as one small GEDCOM file per record, and build the full file from them.

Layout (all under tree/):
  header.ged                 the GEDCOM HEAD record
  people/I<id>-<name>.ged    one file per person (INDI record)
  families/F<id>.ged         one file per family (FAM record: husband, wife, children, marriage)
  sources/S<id>.ged          one file per source (SOUR record)
  helfgott.ged               the full tree, generated from the files above; do not edit it by hand

Commands:
  python3 tools/gedtree.py split [FILE]     split a full GEDCOM (default tree/helfgott.ged) into the files above
  python3 tools/gedtree.py build            write tree/helfgott.ged from the files above
  python3 tools/gedtree.py check            check the files (ids, links between people and families)
                                            and whether tree/helfgott.ged is up to date
  python3 tools/gedtree.py compare A B      compare two GEDCOM files record by record

The record files keep each value on one line: no CONC splitting, and a line break inside a
value is written as a CONT line. The full file is written as standard GEDCOM 5.5.1 (UTF-8 with
BOM, CRLF, long values split with CONC on whole characters).

Standard library only, so it runs anywhere Python 3.8+ runs.
"""
import os
import re
import sys
import unicodedata

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
TREE = os.path.join(ROOT, 'tree')
FULL = os.path.join(TREE, 'helfgott.ged')
DIRS = {'INDI': 'people', 'FAM': 'families', 'SOUR': 'sources'}
ORDER = ['HEAD', 'SUBM', 'INDI', 'FAM', 'SOUR', 'REPO', 'OBJE', 'NOTE']
BOM = b'\xef\xbb\xbf'
LINE_RE = re.compile(rb'^\s*(\d+) (?:(@[^@ ]+@) )?([A-Za-z0-9_]+)(?: (.*))?$', re.S)
WRAP = 200  # bytes per line in the generated file before a value is continued with CONC


class Node:
    __slots__ = ('tag', 'xref', 'val', 'kids')

    def __init__(self, tag, xref='', val=''):
        self.tag, self.xref, self.val, self.kids = tag, xref, val, []

    def key(self):
        """Everything that matters about the node, for comparing two trees."""
        return (self.tag, self.xref, self.val, tuple(k.key() for k in self.kids))


# ---------------------------------------------------------------- reading

def parse(data, name='?'):
    """Parse GEDCOM bytes into top-level Nodes.

    CONC and CONT are joined into their parent's value. The join is done on bytes, so a
    letter that the exporter split in the middle of its UTF-8 bytes comes back whole.
    A line that does not start with a level number is a line break inside the previous
    value (MyHeritage writes those raw); it is joined in as a line break.
    """
    if data.startswith(BOM):
        data = data[3:]
    raw = data.split(b'\n')
    # first pass: logical lines as (level, xref, tag, [value byte pieces])
    lines = []
    for n, b in enumerate(raw, 1):
        if b.endswith(b'\r'):
            b = b[:-1]
        m = LINE_RE.match(b)
        if m is None:
            if not lines:
                if b.strip():
                    raise ValueError(f'{name}:{n}: text before the first record')
                continue
            lines[-1][3].append(b'\n' + b)
            continue
        lv, xref, tag, val = int(m.group(1)), (m.group(2) or b'').decode('ascii'), m.group(3).decode('ascii'), m.group(4) or b''
        if tag == 'CONC' and lines:
            lines[-1][3].append(val)
            continue
        if tag == 'CONT' and lines:
            lines[-1][3].append(b'\n' + val)
            continue
        lines.append([lv, xref, tag, [val], n])
    # trailing blank lines at the end of the file are not part of a value
    if lines:
        while len(lines[-1][3]) > 1 and lines[-1][3][-1].strip() == b'':
            lines[-1][3].pop()
    # second pass: build the tree
    top, stack = [], []
    for lv, xref, tag, pieces, n in lines:
        try:
            val = b''.join(pieces).decode('utf-8')
        except UnicodeDecodeError as e:
            raise ValueError(f'{name}:{n}: not valid UTF-8 ({e})')
        node = Node(tag, xref, val.replace('\r\n', '\n').replace('\r', '\n'))
        while stack and stack[-1][0] >= lv:
            stack.pop()
        if lv == 0:
            top.append(node)
        elif not stack or stack[-1][0] != lv - 1:
            raise ValueError(f'{name}:{n}: level {lv} has no parent line')
        else:
            stack[-1][1].kids.append(node)
        stack.append((lv, node))
    return top


def read(path):
    with open(path, 'rb') as f:
        return parse(f.read(), os.path.relpath(path, ROOT))


# ---------------------------------------------------------------- writing

def wrap(val, width):
    """Split a value into CONC pieces of at most `width` UTF-8 bytes, on whole characters,
    never just before or after a space (some programs drop spaces at the end of a line)."""
    if width is None or len(val.encode('utf-8')) <= width:
        return [val]
    out = []
    while len(val.encode('utf-8')) > width:
        cut, size = 0, 0
        while cut < len(val) and size + len(val[cut].encode('utf-8')) <= width:
            size += len(val[cut].encode('utf-8'))
            cut += 1
        end = cut
        while cut > 1 and (val[cut - 1] == ' ' or val[cut] == ' '):
            cut -= 1
        if cut <= 1:  # a long run of spaces: split anyway
            cut = end
        out.append(val[:cut])
        val = val[cut:]
    out.append(val)
    return out


def lines_of(node, lv=0, width=None):
    head = f'{lv} ' + (f'{node.xref} ' if node.xref else '') + node.tag
    parts = node.val.split('\n')
    out = []
    for i, part in enumerate(parts):
        pieces = wrap(part, width)
        for j, p in enumerate(pieces):
            if i == 0 and j == 0:
                out.append(head + (' ' + p if p else ''))
            else:
                tag = 'CONC' if j else 'CONT'
                out.append(f'{lv + 1} {tag}' + (' ' + p if p else ''))
    for k in node.kids:
        out += lines_of(k, lv + 1, width)
    return out


def num(xref):
    m = re.search(r'\d+', xref)
    return (int(m.group()) if m else 0, xref)


def slug(text):
    text = text.replace('ł', 'l').replace('Ł', 'L')
    text = ''.join(c for c in unicodedata.normalize('NFKD', text) if not unicodedata.combining(c))
    text = re.sub(r'[^\w]+', '-', text.lower(), flags=re.U).strip('-_')
    return text[:60].strip('-')


def person_file(node):
    name = next((k.val for k in node.kids if k.tag == 'NAME'), '')
    s = slug(name.replace('/', ' '))
    base = node.xref.strip('@')
    return f'{base}-{s}.ged' if s else f'{base}.ged'


def record_path(node):
    if node.tag == 'HEAD':
        return os.path.join(TREE, 'header.ged')
    d = DIRS.get(node.tag)
    if not d:
        raise ValueError(f'no folder for {node.tag} records ({node.xref})')
    name = person_file(node) if node.tag == 'INDI' else node.xref.strip('@') + '.ged'
    return os.path.join(TREE, d, name)


def write_record(node, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines_of(node)) + '\n')


# ---------------------------------------------------------------- commands

def record_files():
    files = [os.path.join(TREE, 'header.ged')]
    for d in DIRS.values():
        p = os.path.join(TREE, d)
        if os.path.isdir(p):
            files += sorted(os.path.join(p, f) for f in os.listdir(p) if f.endswith('.ged'))
    return files


def load_records():
    """Read every record file. Returns (records, problems)."""
    recs, problems, seen = [], [], {}
    for path in record_files():
        rel = os.path.relpath(path, ROOT)
        if not os.path.exists(path):
            problems.append(f'{rel}: missing')
            continue
        try:
            nodes = read(path)
        except ValueError as e:
            problems.append(str(e))
            continue
        if len(nodes) != 1:
            problems.append(f'{rel}: should hold exactly one record, holds {len(nodes)}')
            continue
        n = nodes[0]
        want = 'HEAD' if rel.endswith('header.ged') else {v: k for k, v in DIRS.items()}[os.path.basename(os.path.dirname(path))]
        if n.tag != want:
            problems.append(f'{rel}: holds a {n.tag} record, expected {want}')
        if n.tag != 'HEAD':
            if not n.xref:
                problems.append(f'{rel}: record has no @id@')
            elif not os.path.basename(path).startswith(n.xref.strip('@') + ('-' if n.tag == 'INDI' else '.')) \
                    and os.path.basename(path) != n.xref.strip('@') + '.ged':
                problems.append(f'{rel}: file name does not start with the record id {n.xref.strip("@")}')
            if n.xref in seen:
                problems.append(f'{rel}: id {n.xref} is also used in {seen[n.xref]}')
            seen[n.xref] = rel
        recs.append(n)
    return recs, problems


def link_problems(recs):
    """Pointers that lead nowhere, and person/family links that are only written on one side."""
    by = {r.xref: r for r in recs if r.xref}
    out = []

    def walk(n, owner):
        if re.fullmatch(r'@[^@ ]+@', n.val) and n.val not in by:
            out.append(f'{owner.xref} {n.tag} points to {n.val}, which does not exist')
        for k in n.kids:
            walk(k, owner)

    for r in recs:
        for k in r.kids:
            walk(k, r)
    for r in recs:
        if r.tag == 'INDI':
            for k in r.kids:
                f = by.get(k.val)
                if k.tag == 'FAMS' and f is not None and not any(c.tag in ('HUSB', 'WIFE') and c.val == r.xref for c in f.kids):
                    out.append(f'{r.xref} says it is a spouse in {k.val}, but {k.val} does not list it as HUSB or WIFE')
                if k.tag == 'FAMC' and f is not None and not any(c.tag == 'CHIL' and c.val == r.xref for c in f.kids):
                    out.append(f'{r.xref} says it is a child in {k.val}, but {k.val} does not list it as CHIL')
        if r.tag == 'FAM':
            for k in r.kids:
                p = by.get(k.val)
                if k.tag in ('HUSB', 'WIFE') and p is not None and not any(c.tag == 'FAMS' and c.val == r.xref for c in p.kids):
                    out.append(f'{r.xref} lists {k.val} as {k.tag}, but {k.val} has no FAMS {r.xref}')
                if k.tag == 'CHIL' and p is not None and not any(c.tag == 'FAMC' and c.val == r.xref for c in p.kids):
                    out.append(f'{r.xref} lists {k.val} as CHIL, but {k.val} has no FAMC {r.xref}')
    return out


def assemble(recs):
    def order(r):
        return (ORDER.index(r.tag) if r.tag in ORDER else len(ORDER), num(r.xref))
    lines = []
    for r in sorted(recs, key=order):
        lines += lines_of(r, 0, WRAP)
    lines.append('0 TRLR')
    return BOM + ('\r\n'.join(lines) + '\r\n').encode('utf-8')


def cmd_split(src=FULL):
    nodes = read(src)
    written = 0
    for d in list(DIRS.values()):
        p = os.path.join(TREE, d)
        if os.path.isdir(p):
            for f in os.listdir(p):
                if f.endswith('.ged'):
                    os.remove(os.path.join(p, f))
    for n in nodes:
        if n.tag == 'TRLR':
            continue
        write_record(n, record_path(n))
        written += 1
    print(f'wrote {written} record files from {os.path.relpath(src, ROOT)}')


def cmd_build():
    recs, problems = load_records()
    if problems:
        print('\n'.join('ERROR ' + p for p in problems))
        return 1
    data = assemble(recs)
    with open(FULL, 'wb') as f:
        f.write(data)
    count = {t: sum(r.tag == t for r in recs) for t in DIRS}
    print(f'wrote tree/helfgott.ged: {count["INDI"]} people, {count["FAM"]} families, {count["SOUR"]} sources')
    for w in link_problems(recs):
        print('WARNING ' + w)
    return 0


def cmd_check():
    recs, problems = load_records()
    for p in problems:
        print('ERROR ' + p)
    if problems:
        return 1
    links = link_problems(recs)
    for w in links:
        print('ERROR ' + w)
    if links:
        return 1
    current = open(FULL, 'rb').read() if os.path.exists(FULL) else b''
    if current != assemble(recs):
        print('NOTE tree/helfgott.ged is not up to date with the record files; '
              'it is rebuilt automatically after merging, or run: python3 tools/gedtree.py build')
    else:
        print('tree/helfgott.ged is up to date')
    print(f'{sum(r.tag == "INDI" for r in recs)} people, {sum(r.tag == "FAM" for r in recs)} families, '
          f'{sum(r.tag == "SOUR" for r in recs)} sources: OK')
    return 0


def cmd_compare(a, b):
    A = {(n.tag, n.xref): n for n in read(a)}
    B = {(n.tag, n.xref): n for n in read(b)}
    diff = 0
    for k in sorted(set(A) | set(B), key=lambda k: (k[0], num(k[1]))):
        if k not in A or k not in B:
            print(f'only in {a if k in A else b}: {k[0]} {k[1]}')
            diff += 1
        elif A[k].key() != B[k].key():
            print(f'differs: {k[0]} {k[1]}')
            diff += 1
    print(f'{len(A)} and {len(B)} records, {diff} differences')
    return 1 if diff else 0


def main(argv):
    if len(argv) < 2 or argv[1] not in ('split', 'build', 'check', 'compare'):
        print(__doc__)
        return 2
    c = argv[1]
    if c == 'split':
        return cmd_split(argv[2] if len(argv) > 2 else FULL) or 0
    if c == 'build':
        return cmd_build()
    if c == 'check':
        return cmd_check()
    return cmd_compare(argv[2], argv[3])


if __name__ == '__main__':
    sys.exit(main(sys.argv))
