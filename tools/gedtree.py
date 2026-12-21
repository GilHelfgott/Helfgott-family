#!/usr/bin/env python3
"""Keep the family tree as one small GEDCOM file per record, and build the full file from them.

Layout (all under tree/):
  header.ged                 the GEDCOM HEAD record
  people/<name>-<birth year>.ged
                             one file per person (INDI record), e.g. avigdor-helfgott-1920.ged.
                             No birth year: just the name. Same name and year: -2, -3 ... in tree-ID
                             order. Hebrew names stay in Hebrew. The tree ID is inside the file.
  families/F<id>.ged         one file per family (FAM record: husband, wife, children, marriage)
  sources/S<id>.ged          one file per source (SOUR record)
  helfgott.ged               the full tree, built from the files above. It is not kept in the
                             repository: pull requests change only the files above, and the full
                             file is built in the checks, for the website after a merge, and by
                             `build` on your own computer (git ignores it)

Commands:
  python3 tools/gedtree.py split [FILE]     split a full GEDCOM (default tree/helfgott.ged) into the files above
  python3 tools/gedtree.py build            write tree/helfgott.ged from the files above
  python3 tools/gedtree.py check [--base REF]
                                            check the files, and the full tree built from them.
                                            Fails on: tree/helfgott.ged committed to the repository,
                                            duplicate ids, broken or one-sided links between
                                            people and families, person files not named name-birthyear,
                                            files that are not valid GEDCOM 5.5.1 (encoding, line grammar,
                                            levels, tags, HEAD and TRLR, pointers), linked files
                                            missing from the repository, and with --base, external
                                            sources cited since REF without a copy in the repository.
                                            Warns on: impossible dates, likely duplicate people, dates not
                                            in GEDCOM date format, with --base, facts added since REF
                                            without a source, and facts with no source or source
                                            citations with no QUAY 0-3 (an error once QUAY_STRICT is on)
  python3 tools/gedtree.py rename           rename person files to name-birthyear.ged after a name or
                                            birth date changed
  python3 tools/gedtree.py compare A B      compare two GEDCOM files record by record

The record files keep each value on one line: no CONC splitting, and a line break inside a
value is written as a CONT line. The full file is written as standard GEDCOM 5.5.1 (UTF-8 with
BOM, CRLF, long values split with CONC on whole characters).

Standard library only, so it runs anywhere Python 3.8+ runs.
"""
import os
import re
import subprocess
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


def birth_year(node):
    for k in node.kids:
        if k.tag == 'BIRT':
            for d in k.kids:
                if d.tag == 'DATE':
                    m = re.search(r'\b(\d{4})\b', d.val)
                    if m:
                        return m.group(1)
    return ''


def person_base(node):
    """name-birthyear, e.g. avigdor-helfgott-1920; just the name when the birth year is unknown."""
    name = next((k.val for k in node.kids if k.tag == 'NAME'), '')
    s = slug(name.replace('/', ' ')) or 'unnamed'
    y = birth_year(node)
    return f'{s}-{y}' if y else s


def person_names(nodes):
    """File name for every person. When two people share a name and birth year, the one with
    the higher tree ID gets -2 (then -3 ...), so names stay the same from one run to the next."""
    out, used = {}, {}
    for n in sorted((n for n in nodes if n.tag == 'INDI'), key=lambda n: num(n.xref)):
        b = person_base(n)
        used[b] = used.get(b, 0) + 1
        out[n.xref] = f'{b}.ged' if used[b] == 1 else f'{b}-{used[b]}.ged'
    return out


def record_path(node, names=None):
    if node.tag == 'HEAD':
        return os.path.join(TREE, 'header.ged')
    d = DIRS.get(node.tag)
    if not d:
        raise ValueError(f'no folder for {node.tag} records ({node.xref})')
    if node.tag == 'INDI':
        name = (names or person_names([node]))[node.xref]
    else:
        name = node.xref.strip('@') + '.ged'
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


PATHS = {}  # record id -> its file, relative to the repository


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
            elif n.tag != 'INDI' and os.path.basename(path) != n.xref.strip('@') + '.ged':
                problems.append(f'{rel}: file name should be {n.xref.strip("@")}.ged')
            if n.xref in seen:
                problems.append(f'{rel}: id {n.xref} is also used in {seen[n.xref]}')
            seen[n.xref] = rel
            PATHS[n.xref] = rel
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
    names = person_names(nodes)
    for n in nodes:
        if n.tag == 'TRLR':
            continue
        write_record(n, record_path(n, names))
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


# ---------------------------------------------------------------- checks

QUAL = ('ABT', 'EST', 'CAL', 'BEF', 'AFT', 'BET', 'FROM', 'TO', 'INT')
NOT_FACTS = {'_UPD', 'RIN', '_UID', 'FAMS', 'FAMC', 'HUSB', 'WIFE', 'CHIL', 'SOUR', 'OBJE', 'NOTE',
             'CHAN', 'SEX', 'REFN'}


def year_of(rec, tag):
    """(year, exact) of the first DATE under `tag`, or (None, False)."""
    for k in rec.kids:
        if k.tag == tag:
            for d in k.kids:
                if d.tag == 'DATE':
                    m = re.search(r'\b(\d{3,4})\b', d.val)
                    if m:
                        return int(m.group(1)), not d.val.strip().upper().startswith(QUAL)
    return None, False


def label(rec):
    name = next((k.val for k in rec.kids if k.tag == 'NAME'), '').replace('/', '').strip()
    name = re.sub(r'\s+', ' ', name) or 'unnamed'
    return f'{name} ({rec.xref.strip("@")})'


def date_warnings(recs):
    """Check 1: dates that can't be right. Years only, since most dates here are partial;
    approximate dates (ABT, BEF, ...) get 5 years of slack."""
    by = {r.xref: r for r in recs}
    out = []

    def slack(*exact):
        return 0 if all(exact) else 5

    for r in recs:
        if r.tag == 'INDI':
            (b, be), (d, de) = year_of(r, 'BIRT'), year_of(r, 'DEAT')
            if b and d and d + slack(be, de) < b:
                out.append((r.xref, f'{label(r)} died ({d}) before being born ({b})'))
    for f in recs:
        if f.tag != 'FAM':
            continue
        parents = [(k.tag, by.get(k.val)) for k in f.kids if k.tag in ('HUSB', 'WIFE')]
        kids = [by.get(k.val) for k in f.kids if k.tag == 'CHIL']
        for c in kids:
            if c is None:
                continue
            cb, ce = year_of(c, 'BIRT')
            if not cb:
                continue
            for role, p in parents:
                if p is None:
                    continue
                pb, pe = year_of(p, 'BIRT')
                pd, pde = year_of(p, 'DEAT')
                who = 'father' if role == 'HUSB' else 'mother'
                if pb:
                    age = cb - pb
                    sl = slack(ce, pe)
                    if age + sl < 0:
                        out.append((c.xref, f'{label(c)} was born ({cb}) before their {who} {label(p)} ({pb})'))
                    elif age + sl < 13:
                        out.append((c.xref, f'{label(c)} was born ({cb}) when their {who} {label(p)} was {age}'))
                    elif age - sl > 70:
                        out.append((c.xref, f'{label(c)} was born ({cb}) when their {who} {label(p)} was {age}'))
                if pd:
                    late = cb - pd - (1 if role == 'HUSB' else 0)  # a father can die before the birth
                    if late - slack(ce, pde) > 0:
                        out.append((c.xref, f'{label(c)} was born ({cb}) after their {who} {label(p)} died ({pd})'))
    return out


def duplicate_warnings(recs):
    """Check 3: two people with the same name and birth year; a person who is their own ancestor."""
    out, seen = [], {}
    for r in recs:
        if r.tag != 'INDI':
            continue
        b, _ = year_of(r, 'BIRT')
        name = next((k.val for k in r.kids if k.tag == 'NAME'), '').replace('/', ' ')
        key = (' '.join(name.lower().split()), b)
        if b and key[0]:
            if key in seen:
                out.append((r.xref, f'{label(r)} has the same name and birth year as {label(seen[key])}: the same person twice?'))
            else:
                seen[key] = r
    # parents of each person, through their FAMC families
    by = {r.xref: r for r in recs}
    parents = {}
    for f in recs:
        if f.tag == 'FAM':
            ps = [k.val for k in f.kids if k.tag in ('HUSB', 'WIFE')]
            for k in f.kids:
                if k.tag == 'CHIL':
                    parents.setdefault(k.val, set()).update(ps)
    for start in parents:
        stack, seen_a = list(parents[start]), set()
        while stack:
            a = stack.pop()
            if a == start:
                if start in by:
                    out.append((start, f'{label(by[start])} is listed as their own parent or ancestor'))
                break
            if a in seen_a:
                continue
            seen_a.add(a)
            stack.extend(parents.get(a, ()))
    return out


def caption_warnings(recs):
    """Check 9: photo captions the viewer shows as-is, and raw HTML in notes.

    An OBJE with no TITL, or a numeric-only TITL (a scan or file number), shows
    visitors a meaningless caption; raw HTML in a NOTE or TEXT shows as literal
    tags. Warnings, not errors: the existing backlog (#122) is fixed group by
    group, and the warning list is that backlog.
    """
    out = []

    def walk(n, owner):
        if n.tag == 'OBJE':
            title = next((k.val.strip() for k in n.kids if k.tag == 'TITL'), '')
            if not title:
                out.append((owner, 'a photo (OBJE) has no TITL, so the viewer shows no caption'))
            elif re.fullmatch(r'[\d][\d_\-. ]*', title):
                out.append((owner, f'photo caption {title!r} is just a number; '
                                   'give it a caption from its _TYPE and act/entry number'))
        if n.tag in ('NOTE', 'TEXT') and re.search(r'</?[a-zA-Z][^>]*>', n.val):
            out.append((owner, f'raw HTML in a {n.tag} shows as literal text in the viewer; '
                               'strip or convert it'))
        for k in n.kids:
            walk(k, owner)

    for r in recs:
        walk(r, r.xref)
    return out


# Check 10. A warning for now; set to True once every existing fact has a QUAY, and these become errors.
QUAY_STRICT = False


def quay_problems(recs):
    """Check 10: every fact cites a source, and every source citation in a person or a family
    (on a fact, on a note, or on the record itself) carries exactly one QUAY from 0 to 3.
    One finding per record."""
    out = []

    def has_source(n):
        return any(k.tag == 'SOUR' or has_source(k) for k in n.kids)

    for r in recs:
        if r.tag not in ('INDI', 'FAM'):
            continue
        unsourced = sum(1 for k in r.kids if k.tag not in NOT_FACTS and not has_source(k))
        no_quay, several, bad = 0, 0, set()

        def walk(n):
            nonlocal no_quay, several
            for k in n.kids:
                if k.tag == 'SOUR':
                    q = [c.val.strip() for c in k.kids if c.tag == 'QUAY']
                    if not q:
                        no_quay += 1
                    elif len(q) > 1:
                        several += 1
                    bad.update(v for v in q if v not in ('0', '1', '2', '3'))
                walk(k)

        walk(r)
        parts = []
        if unsourced:
            parts.append(f'{unsourced} fact{"s" if unsourced > 1 else ""} with no source')
        if no_quay:
            parts.append(f'{no_quay} source citation{"s" if no_quay > 1 else ""} with no QUAY')
        if several:
            parts.append(f'{several} source citation{"s" if several > 1 else ""} with more than one QUAY')
        if bad:
            parts.append('QUAY ' + ', '.join(sorted(bad)) + ' (QUAY is 0, 1, 2 or 3)')
        if parts:
            who = label(r) if r.tag == 'INDI' else r.xref.strip('@')
            out.append((r.xref, f'{who}: ' + '; '.join(parts)
                        + '. Every fact needs a source, and every citation one QUAY (CONTRIBUTING.md)'))
    return out

def git_lines(*args):
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, check=True).stdout


def source_warnings(base):
    """Check 5: facts added or changed since `base` (a git ref) that cite no source."""
    old = {}
    names = git_lines('ls-tree', '-r', '-z', '--name-only', base, '--', 'tree/people', 'tree/families').decode('utf-8').split('\0')
    if not any(n.endswith('.ged') for n in names):
        print(f'NOTE {base} has no per-person files yet, so new facts are not checked for sources')
        return []
    for path in names:
        if path.endswith('.ged'):
            try:
                for n in parse(git_lines('show', f'{base}:{path}'), path):
                    old[n.xref] = n
            except (ValueError, subprocess.CalledProcessError):
                pass
    recs, _ = load_records()
    out = []

    def has_source(n):
        return n.tag == 'SOUR' or any(has_source(k) for k in n.kids)

    for r in recs:
        if r.tag not in ('INDI', 'FAM'):
            continue
        before = {k.key() for k in old[r.xref].kids} if r.xref in old else set()
        for k in r.kids:
            if k.tag in NOT_FACTS or k.key() in before or has_source(k):
                continue
            what = k.tag + (f' {k.val}' if k.val and len(k.val) < 40 else '')
            out.append((r.xref, f'{label(r) if r.tag == "INDI" else r.xref.strip("@")}: new or changed {what} has no source'))
    return out


URL_RE = re.compile(r'https?://', re.I)
NOT_STORED = 'Not stored in this repository'


def stored_copy(n):
    """True if n (a source record or a citation) links a file kept in this repository, or says
    in a NOTE why it can't be kept here ("Not stored in this repository: ...")."""
    return any(k.tag == 'OBJE' and any(f.tag == 'FILE' for f in k.kids) for k in n.kids) or \
        any(k.tag == 'NOTE' and k.val.startswith(NOT_STORED) for k in n.kids)


def has_url(n):
    return bool(URL_RE.search(n.val)) or any(has_url(k) for k in n.kids)


def missing_files(recs):
    """Check 7: every OBJE FILE must be a file in this repository (a path like photos/I500004.jpg,
    not a web address), so a link that breaks or a page that is taken down loses nothing."""
    out = []

    def walk(n, owner):
        if n.tag == 'OBJE':
            for f in n.kids:
                if f.tag != 'FILE':
                    continue
                path = f.val.strip()
                if URL_RE.match(path) or path.startswith('/') or '..' in path.split('/'):
                    out.append((owner.xref, f'FILE {path} should be a file in this repository, not a web address; '
                                            'save the document in photos/ and link that'))
                elif not os.path.isfile(os.path.join(ROOT, path)):
                    out.append((owner.xref, f'FILE {path} is not in the repository'))
        for k in n.kids:
            walk(k, owner)

    for r in recs:
        if r.tag != 'HEAD':
            for k in r.kids:
                walk(k, r)
    return out


def source_copy_problems(base):
    """Check 8: an external source cited by a fact added or changed since `base` must have a copy
    in this repository. A source with a web address in it (a new or changed SOUR record, or a
    citation written out in full) needs an OBJE with a FILE in the repository, next to the
    address it came from, or a NOTE starting "Not stored in this repository:" saying why not
    (for example, the site's terms don't allow copies)."""
    old = {}
    names = git_lines('ls-tree', '-r', '-z', '--name-only', base, '--', 'tree/people', 'tree/families',
                      'tree/sources').decode('utf-8').split('\0')
    for path in names:
        if path.endswith('.ged'):
            try:
                for n in parse(git_lines('show', f'{base}:{path}'), path):
                    old[n.xref] = n
            except (ValueError, subprocess.CalledProcessError):
                pass
    recs, _ = load_records()
    by = {r.xref: r for r in recs if r.xref}
    out, flagged = [], set()

    def need_copy(src):
        return src is not None and has_url(src) and not stored_copy(src)

    for r in recs:
        if r.tag == 'SOUR' and (r.xref not in old or old[r.xref].key() != r.key()) and need_copy(r):
            flagged.add(r.xref)
            out.append((r.xref, f'source {r.xref.strip("@")} has a web address but no copy in the repository: '
                                'add the document to photos/ and link it with 1 OBJE / 2 FILE, or add '
                                f'1 NOTE {NOT_STORED}: <why>'))

    def citations(n):
        if n.tag == 'SOUR':
            yield n
        for k in n.kids:
            yield from citations(k)

    for r in recs:
        if r.tag not in ('INDI', 'FAM'):
            continue
        before = {k.key() for k in old[r.xref].kids} if r.xref in old else set()
        who = label(r) if r.tag == 'INDI' else r.xref.strip('@')
        for k in r.kids:
            if k.key() in before:
                continue
            for c in citations(k):
                v = c.val.strip()
                if re.fullmatch(r'@[^@ ]+@', v):
                    if v not in flagged and need_copy(by.get(v)):
                        flagged.add(v)
                        out.append((r.xref, f'{who}: new or changed {k.tag} cites {v.strip("@")}, which has a web '
                                            'address but no copy in the repository; add the document to photos/ '
                                            f'and link it from {v.strip("@")} with 1 OBJE / 2 FILE'))
                elif need_copy(c):
                    out.append((r.xref, f'{who}: new or changed {k.tag} cites a web address with no copy in the '
                                        'repository; add the document to photos/ and link it under the citation '
                                        'with OBJE / FILE'))
    return out


# ---------------------------------------------------------------- GEDCOM validity (check 6)

# GEDCOM 5.5.1 standard tags. Anything else must be a custom tag starting with "_".
STANDARD_TAGS = set("""
ABBR ADDR ADR1 ADR2 ADR3 ADOP AFN AGE AGNC ALIA ANCE ANCI ANUL ASSO AUTH BAPL BAPM BARM BASM BIRT BLES
BURI CALN CAST CAUS CENS CHAN CHAR CHIL CHR CHRA CITY CONC CONF CONL CONT COPR CORP CREM CTRY DATA DATE
DEAT DESC DESI DEST DIV DIVF DSCR EDUC EMAIL EMIG ENDL ENGA EVEN FACT FAM FAMC FAMF FAMS FAX FCOM FILE
FONE FORM GEDC GIVN GRAD HEAD HUSB IDNO IMMI INDI LANG LATI LONG MAP MARB MARC MARL MARR MARS MEDI NAME
NATI NATU NCHI NICK NMR NOTE NPFX NSFX OBJE OCCU ORDI ORDN PAGE PEDI PHON PLAC POST PROB PROP PUBL QUAY
REFN RELA RELI REPO RESI RESN RETI RFN RIN ROLE ROMN SEX SLGC SLGS SOUR SPFX SSN STAE STAT SUBM SUBN SURN
TEMP TEXT TIME TITL TRLR TYPE VERS WIFE WILL WWW
""".split())
STRICT_LINE = re.compile(r'(0|[1-9][0-9]?) (?:(@[A-Za-z0-9_][^@]*@) )?([A-Za-z0-9_]+)(?: (.*))?')
POINTER = re.compile(r'@[A-Za-z0-9_][^@#]*@')
MAX_LINE = 255  # GEDCOM 5.5.1: characters, counting the line terminator

_MONTHS = 'JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC'
_HEB = 'TSH|CSH|KSL|TVT|SHV|ADR|ADS|NSN|IYR|SVN|TMZ|AAV|ELL'
_FR = 'VEND|BRUM|FRIM|NIVO|PLUV|VENT|GERM|FLOR|PRAI|MESS|THER|FRUC|COMP'
_DATE = (rf'(?:@#DGREGORIAN@ |@#DJULIAN@ )?(?:(?:\d{{1,2}} )?(?:{_MONTHS}) )?\d{{3,4}}(?:/\d{{2}})?(?: B\.C\.)?'
         rf'|@#DHEBREW@ (?:(?:\d{{1,2}} )?(?:{_HEB}) )?\d{{1,4}}'
         rf'|@#DFRENCH R@ (?:(?:\d{{1,2}} )?(?:{_FR}) )?\d{{1,4}}')
DATE_VALUE = re.compile(rf'(?:(?:ABT|CAL|EST|BEF|AFT|TO) )?(?:{_DATE})'
                        rf'|BET (?:{_DATE}) AND (?:{_DATE})|FROM (?:{_DATE})(?: TO (?:{_DATE}))?'
                        rf'|INT (?:{_DATE}) \([^()]*\)|\([^()]*\)')


def gedcom_problems(data, name, full=False):
    """Check 6: is this valid GEDCOM 5.5.1, line by line? Returns (errors, warnings).
    Errors: not UTF-8, a line that breaks the line grammar (level, optional @id@, tag, value),
    a level that jumps by more than one, an @id@ below level 0, a tag that is neither standard
    nor custom (_TAG), CONC or CONT at level 0. With full=True (the whole tree) also: HEAD first
    and TRLR last, each once, lines over 255 characters with their terminator, and pointers to
    records that don't exist.
    Warnings: dates that are not in GEDCOM date format, SEX other than M, F or U, and (whole tree)
    lines over 255 bytes with their terminator, which programs that count bytes may cut."""
    errors, warnings = [], []
    if data.startswith(BOM):
        data = data[3:]
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError as e:
        return [f'{name}: not valid UTF-8 ({e})'], []
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    prev, defined, used, top = -1, set(), [], []
    for n, line in enumerate(lines, 1):
        end = 2 if line.endswith('\r') else 1  # CR LF or LF
        line = line[:-1] if end == 2 else line
        where = f'{name}:{n}'
        if full and len(line) + end > MAX_LINE:
            errors.append(f'{where}: line is longer than {MAX_LINE} characters with its line ending')
        elif full and len(line.encode('utf-8')) + end > MAX_LINE:
            warnings.append(f'{where}: line is longer than {MAX_LINE} bytes with its line ending; '
                            'valid GEDCOM, but programs that count bytes may cut it')
        m = STRICT_LINE.fullmatch(line)
        if m is None:
            errors.append(f'{where}: not a GEDCOM line (level, optional @id@, tag, value): {line[:60]!r}')
            continue
        lv, xref, tag, val = int(m.group(1)), m.group(2), m.group(3), m.group(4) or ''
        if lv > prev + 1:
            errors.append(f'{where}: level {lv} follows level {prev}; a level can only go up by one')
        prev = lv
        if lv == 0:
            top.append(tag)
        if xref:
            if lv != 0:
                errors.append(f'{where}: an @id@ is only allowed on a level 0 record')
            defined.add(xref)
        if not (tag in STANDARD_TAGS or tag.startswith('_')):
            errors.append(f'{where}: {tag} is not a GEDCOM 5.5.1 tag (custom tags start with _)')
        if tag in ('CONC', 'CONT') and lv == 0:
            errors.append(f'{where}: {tag} cannot be a record')
        if POINTER.fullmatch(val):
            used.append((val, where))
        if tag == 'DATE' and val and not DATE_VALUE.fullmatch(val.strip()):
            warnings.append(f'{where}: DATE {val!r} is not in GEDCOM date format')
        if tag == 'SEX' and val not in ('M', 'F', 'U'):
            warnings.append(f'{where}: SEX should be M, F or U, not {val!r}')
    if full:
        if not top or top[0] != 'HEAD':
            errors.append(f'{name}: the file must start with a HEAD record')
        if not top or top[-1] != 'TRLR':
            errors.append(f'{name}: the file must end with a TRLR record')
        for t in ('HEAD', 'TRLR'):
            if top.count(t) > 1:
                errors.append(f'{name}: {top.count(t)} {t} records, there should be one')
        for val, where in used:
            if val not in defined:
                errors.append(f'{where}: points to {val}, which is not a record in this file')
    return errors, warnings


def say(kind, xref, msg):
    """Print a finding; inside GitHub Actions also as an annotation on the file."""
    path = PATHS.get(xref, '')
    print(f'{kind} {path}: {msg}' if path else f'{kind} {msg}')
    if os.environ.get('GITHUB_ACTIONS'):
        level = 'error' if kind == 'ERROR' else 'warning'
        print(f'::{level} file={path}::{msg}' if path else f'::{level}::{msg}')


def cmd_check(base=None):
    """Errors (fail): unreadable files, duplicate ids, broken or one-sided links (check 2),
    person files not named name-birthyear.ged (check 4), files that are not valid GEDCOM 5.5.1 (6),
    an OBJE FILE that is not a file in the repository (7), and with --base, an external source
    cited since REF with no copy in the repository (8).
    Warnings (don't fail): impossible dates (1), likely duplicates (3), with --base,
    new facts without a source (5), dates not in GEDCOM date format (6), and photo
    captions that are missing or just a number, or raw HTML in notes (9), and facts with no source or
    source citations with no QUAY from 0 to 3 (10; an error once QUAY_STRICT is True)."""
    recs, problems = load_records()
    # check 6 on each record file, and on the whole tree, built here in memory, for what only shows
    # there (HEAD and TRLR, line length, pointers); the rest would only repeat the record files' findings
    format_errors, format_warnings = 0, []
    checks = [(open(path, 'rb').read(), os.path.relpath(path, ROOT), False) for path in record_files()]
    if not problems:
        checks.append((assemble(recs), 'tree/helfgott.ged (built)', True))
    for data, name, whole in checks:
        errs, warns = gedcom_problems(data, name, full=whole)
        if whole:
            errs = [e for e in errs if any(w in e for w in ('longer than', 'must start', 'must end', 'should be one', 'points to'))]
            warns = [w for w in warns if 'longer than' in w]
        for e in errs:
            say('ERROR', None, e)
            format_errors += 1
        format_warnings += [(None, w) for w in warns]
    for p in problems:
        say('ERROR', None, p)
    if problems:
        return 1
    errors = format_errors
    for w in link_problems(recs):
        say('ERROR', None, w)
        errors += 1
    for old, new in misnamed(recs):
        say('ERROR', None, f'{os.path.relpath(old, ROOT)} should be named {os.path.basename(new)} '
                           '(its name and birth year); run: python3 tools/gedtree.py rename')
        errors += 1
    warnings = (format_warnings + date_warnings(recs) + duplicate_warnings(recs)
                + caption_warnings(recs))
    for xref, msg in quay_problems(recs):
        if QUAY_STRICT:
            say('ERROR', xref, msg)
            errors += 1
        else:
            warnings.append((xref, msg))
    for xref, msg in missing_files(recs):
        say('ERROR', xref, msg)
        errors += 1
    if base:
        warnings += source_warnings(base)
        for xref, msg in source_copy_problems(base):
            say('ERROR', xref, msg)
            errors += 1
    for xref, msg in warnings:
        say('WARNING', xref, msg)
    if committed_full():
        say('ERROR', None, 'tree/helfgott.ged is in the repository, but it is built automatically after '
                           'a merge and should not be part of a pull request; remove it with: '
                           'git rm --cached tree/helfgott.ged')
        errors += 1
    print(f'{sum(r.tag == "INDI" for r in recs)} people, {sum(r.tag == "FAM" for r in recs)} families, '
          f'{sum(r.tag == "SOUR" for r in recs)} sources: {errors} errors, {len(warnings)} warnings')
    return 1 if errors else 0


def committed_full():
    """Is tree/helfgott.ged tracked by git (committed, or staged to be)?"""
    try:
        r = subprocess.run(['git', 'ls-files', '--error-unmatch', 'tree/helfgott.ged'], cwd=ROOT,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    return r.returncode == 0


def misnamed(recs):
    """(current path, expected path) for person files not named name-birthyear.ged."""
    names = person_names(recs)
    out = []
    for path in record_files():
        if os.path.basename(os.path.dirname(path)) != 'people':
            continue
        try:
            n = read(path)[0]
        except (ValueError, IndexError):
            continue
        want = os.path.join(TREE, 'people', names.get(n.xref, os.path.basename(path)))
        if os.path.basename(path) != os.path.basename(want):
            out.append((path, want))
    return out


def cmd_rename():
    recs, problems = load_records()
    if problems:
        print('\n'.join('ERROR ' + p for p in problems))
        return 1
    moves = misnamed(recs)
    tmp = []
    for old, new in moves:  # two steps, so that swapping two names works
        t = old + '.renaming'
        os.rename(old, t)
        tmp.append((t, new, old))
    for t, new, old in tmp:
        os.rename(t, new)
        print(f'{os.path.relpath(old, ROOT)} -> {os.path.relpath(new, ROOT)}')
    print(f'renamed {len(moves)} files')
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
    if len(argv) < 2 or argv[1] not in ('split', 'build', 'check', 'rename', 'compare'):
        print(__doc__)
        return 2
    c = argv[1]
    if c == 'split':
        return cmd_split(argv[2] if len(argv) > 2 else FULL) or 0
    if c == 'build':
        return cmd_build()
    if c == 'check':
        base = argv[argv.index('--base') + 1] if '--base' in argv[2:-1] else None
        return cmd_check(base)
    if c == 'rename':
        return cmd_rename()
    return cmd_compare(argv[2], argv[3])


if __name__ == '__main__':
    sys.exit(main(sys.argv))
