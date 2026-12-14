#!/usr/bin/env python3
"""Build the full tree from the record files and read it with a second, independent GEDCOM parser
(python-gedcom, strict mode); check that it finds the same people, families and sources as the
record files. The full tree is written to a temporary file, not to tree/helfgott.ged.

    python3 -m pip install python-gedcom==1.0.0
    python3 tools/parse_check.py

Fails if the parser rejects a line of the file, or if the counts differ.
"""
import os
import sys
import tempfile

from gedcom.parser import Parser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gedtree  # noqa: E402


def main():
    recs, problems = gedtree.load_records()
    if problems:
        print('ERROR the record files could not be read; see the check above')
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'helfgott.ged')
        with open(path, 'wb') as f:
            f.write(gedtree.assemble(recs))
        parser = Parser()
        try:
            parser.parse_file(path, strict=True)
        except Exception as e:  # the parser raises its own error types
            print(f'ERROR python-gedcom could not read the built tree/helfgott.ged: {e}')
            return 1
    found = {}
    for element in parser.get_root_child_elements():
        found[element.get_tag()] = found.get(element.get_tag(), 0) + 1
    errors = 0
    for tag, what in (('INDI', 'people'), ('FAM', 'families'), ('SOUR', 'sources')):
        want = sum(r.tag == tag for r in recs)
        if found.get(tag, 0) != want:
            print(f'ERROR python-gedcom found {found.get(tag, 0)} {what} in the built tree/helfgott.ged, '
                  f'the record files have {want}')
            errors += 1
    print(f'python-gedcom read the built tree/helfgott.ged: {found.get("INDI", 0)} people, '
          f'{found.get("FAM", 0)} families, {found.get("SOUR", 0)} sources: {errors} errors')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
