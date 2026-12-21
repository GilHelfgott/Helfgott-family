#!/usr/bin/env python3
"""Regression tests for check 10 (QUAY) in gedtree.py. Run: python3 tools/test_quay.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gedtree  # noqa: E402

HEAD = '0 @I1@ INDI\n1 NAME A /B/\n'


def findings(body):
    recs = gedtree.parse((HEAD + body).encode('utf-8'), 'test')
    return ' '.join(msg for _, msg in gedtree.quay_problems(recs))


CASES = [
    # (record lines after the name, text the finding must contain, or '' for no finding)
    ('2 SOUR @S1@\n3 QUAY 3\n', ''),
    ('', '1 fact with no source'),
    ('2 SOUR @S1@\n', '1 source citation with no QUAY'),
    ('2 SOUR @S1@\n3 QUAY 4\n', 'QUAY 4'),
    ('2 SOUR @S1@\n3 QUAY 0\n3 QUAY 3\n', 'more than one QUAY'),
    ('2 SOUR @S1@\n3 QUAY 2\n1 SOUR @S1@\n', '1 source citation with no QUAY'),
    ('2 SOUR @S1@\n3 QUAY 2\n1 NOTE A note\n2 SOUR @S1@\n', '1 source citation with no QUAY'),
    ('2 SOUR @S1@\n3 QUAY 2\n1 BIRT\n2 NOTE On the birth\n3 SOUR @S1@\n4 QUAY 1\n', ''),
    ('2 SOUR @S1@\n3 QUAY 2\n1 BIRT\n2 NOTE On the birth\n3 SOUR @S1@\n', '1 source citation with no QUAY'),
]


def main():
    failed = 0
    for body, want in CASES:
        got = findings(body)
        if (want and want not in got) or (not want and got):
            failed += 1
            print(f'FAIL: {body!r}\n  wanted: {want or "no finding"!r}\n  got:    {got or "no finding"!r}')
    print(f'{len(CASES) - failed} of {len(CASES)} QUAY cases pass')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
