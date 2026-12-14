#!/usr/bin/env python3
"""Pictures of how a pull request changes the tree, for the pull request's preview comment.

  python3 tools/preview.py ids BASE_REF            tree IDs of the people a change touches (one per line)
  python3 tools/preview.py documents BASE_REF      documents newly linked since BASE_REF (one path per line)
  python3 tools/preview.py comment OUT_DIR IMAGES_URL FILES_URL DOC...
                                                   the pull request comment (Markdown): the pictures
                                                   in OUT_DIR as published under IMAGES_URL, and each
                                                   DOC as it is in the pull request, under FILES_URL
  python3 tools/preview.py shoot BASE_DIR HEAD_DIR OUT_DIR ID...
                                                   open the viewer from BASE_DIR (before) and HEAD_DIR
                                                   (after) on each person, with their details open, and
                                                   save OUT_DIR/<id>-before.jpg and <id>-after.jpg

`ids` and `documents` compare the working tree with BASE_REF using git. `shoot` needs Playwright
with Chromium (pip install playwright; python3 -m playwright install --with-deps chromium).
The GitHub workflow .github/workflows/preview.yml runs all three and posts the result.
"""
import functools
import http.server
import os
import re
import subprocess
import sys
import threading

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
MAX_PEOPLE = 8


def git(*args):
    # core.quotePath=false: file names in Hebrew come out as they are, not quoted and escaped
    return subprocess.run(['git', '-c', 'core.quotePath=false', *args], cwd=ROOT, capture_output=True, check=True).stdout.decode('utf-8', 'replace')


def changed_files(base, *paths):
    out = git('diff', '--name-only', '--diff-filter=AM', base, '--', *paths)
    return [p for p in out.splitlines() if p.endswith('.ged')]


def first_xref(path):
    with open(os.path.join(ROOT, path), encoding='utf-8-sig') as f:
        m = re.match(r'0 @([A-Za-z]+)(\d+)@', f.readline())
    return m.group(2) if m else None


def cmd_ids(base):
    ids = []
    for p in changed_files(base, 'tree/people'):
        x = first_xref(p)
        if x and x not in ids:
            ids.append(x)
    # a changed family is shown on its husband or wife (or a child, for a family with neither)
    for p in changed_files(base, 'tree/families'):
        with open(os.path.join(ROOT, p), encoding='utf-8-sig') as f:
            members = re.findall(r'^1 (HUSB|WIFE|CHIL) @I(\d+)@', f.read(), re.M)
        members.sort(key=lambda m: ('HUSB', 'WIFE', 'CHIL').index(m[0]))
        if members and not any(m[1] in ids for m in members):
            ids.append(members[0][1])
    for x in ids[:MAX_PEOPLE]:
        print(x)
    if len(ids) > MAX_PEOPLE:
        print(f'{len(ids) - MAX_PEOPLE} more not shown', file=sys.stderr)


def cmd_documents(base):
    diff = git('diff', '-U0', base, '--', 'tree/people', 'tree/families', 'tree/sources')
    docs = []
    for line in diff.splitlines():
        m = re.match(r'\+\s*\d+ FILE (.+)$', line)
        if m:
            path = m.group(1).strip()
            if path not in docs and os.path.isfile(os.path.join(ROOT, path)):
                docs.append(path)
    for d in docs:
        print(d)


def serve(directory):
    handler = functools.partial(QuietHandler, directory=directory)
    httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def cmd_shoot(base_dir, head_dir, out_dir, ids):
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    servers = {'before': serve(base_dir), 'after': serve(head_dir)}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 1440, 'height': 1100}, device_scale_factor=1)
        for pid in ids:
            for side, httpd in servers.items():
                url = f'http://127.0.0.1:{httpd.server_address[1]}/index.html#p{pid}'
                page.set_viewport_size({'width': 1440, 'height': 1100})
                page.goto('about:blank')
                page.goto(url, wait_until='networkidle')
                card = page.locator(f'.n[data-id="{pid}"]')
                try:
                    card.wait_for(timeout=8000)
                except Exception:
                    print(f'{pid} {side}: not in the tree')
                    continue
                card.click()
                page.wait_for_timeout(700)  # the details panel slides in
                page.wait_for_load_state('networkidle')
                # make the window tall enough for the whole details panel, so no fact is cut off
                tall = page.evaluate("(() => { const d = document.getElementById('det'); "
                                     "return d ? d.scrollHeight + d.getBoundingClientRect().top + 20 : 0 })()")
                if tall > 1100:
                    page.set_viewport_size({'width': 1440, 'height': min(int(tall), 6000)})
                    page.wait_for_timeout(400)
                    page.wait_for_load_state('networkidle')
                path = os.path.join(out_dir, f'{pid}-{side}.jpg')
                page.screenshot(path=path, type='jpeg', quality=80)
                print(f'{pid} {side}: {path}')
        browser.close()
    for httpd in servers.values():
        httpd.shutdown()


MARKER = '<!-- tree-preview -->'


def person_name(pid):
    for name in os.listdir(os.path.join(ROOT, 'tree', 'people')):
        path = os.path.join(ROOT, 'tree', 'people', name)
        with open(path, encoding='utf-8-sig') as f:
            text = f.read()
        if text.startswith(f'0 @I{pid}@ INDI'):
            m = re.search(r'^1 NAME (.*)$', text, re.M)
            return re.sub(r'\s+', ' ', m.group(1).replace('/', '')).strip() if m else f'I{pid}'
    return f'I{pid}'


def cmd_comment(out_dir, images_url, files_url, docs):
    ids = []
    for f in sorted(os.listdir(out_dir)) if os.path.isdir(out_dir) else []:
        m = re.match(r'(\d+)-(before|after)\.jpg$', f)
        if m and m.group(1) not in ids:
            ids.append(m.group(1))
    lines = [MARKER, '## How this looks in the tree', '']
    if not ids and not docs:
        lines.append('This pull request changes no one in the tree.')
    for pid in ids:
        before = os.path.exists(os.path.join(out_dir, f'{pid}-before.jpg'))
        after = os.path.exists(os.path.join(out_dir, f'{pid}-after.jpg'))
        lines += [f'### {person_name(pid)}', '', '| Before | After |', '|---|---|',
                  '| ' + (f'![before]({images_url}/{pid}-before.jpg)' if before else '*Not in the tree yet*') +
                  ' | ' + (f'![after]({images_url}/{pid}-after.jpg)' if after else '*No longer in the tree*') + ' |', '']
    if docs:
        lines += ['## Documents linked in this pull request', '']
        for d in docs:
            url = f'{files_url}/{d}'
            if re.search(r'\.(jpe?g|png|gif|webp)$', d, re.I):
                lines += [f'**`{d}`**', '', f'<a href="{url}"><img src="{url}" width="600" alt="{d}"></a>', '']
            else:
                lines += [f'- [`{d}`]({url})']
    lines += ['', '<sub>Posted automatically by the preview workflow; it updates on every push. '
              'Before is `main`, after is `main` with this pull request merged in.</sub>']
    print('\n'.join(lines))


def main(argv):
    if len(argv) >= 3 and argv[1] == 'ids':
        return cmd_ids(argv[2])
    if len(argv) >= 3 and argv[1] == 'documents':
        return cmd_documents(argv[2])
    if len(argv) >= 5 and argv[1] == 'comment':
        return cmd_comment(argv[2], argv[3], argv[4], argv[5:])
    if len(argv) >= 5 and argv[1] == 'shoot':
        return cmd_shoot(argv[2], argv[3], argv[4], argv[5:])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv) or 0)
