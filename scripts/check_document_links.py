"""Check local Markdown/HTML references in the Git index or a committed tree.

Run after staging reviewed changes: python scripts/check_document_links.py
Inspect a published tree: python scripts/check_document_links.py --ref origin/main
Reads Git objects so unrelated, unstaged edits do not affect the result.
"""
from __future__ import annotations

import argparse
from functools import lru_cache
from html.parser import HTMLParser
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def git(*args: str) -> bytes:
    return subprocess.check_output(['git', *args], cwd=ROOT)


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[str] = []
        self.anchors: set[str] = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('id'):
            self.anchors.add(attrs['id'])
        if tag == 'a' and attrs.get('name'):
            self.anchors.add(attrs['name'])
        for key in ('href', 'src', 'poster'):
            if attrs.get(key):
                self.links.append(attrs[key])


def parse(text: str, suffix: str):
    html = References()
    html.feed(text)
    if suffix == '.html':
        return html.links, html.anchors
    clean = re.sub(r'^\s*(```|~~~).*?^\s*\1\s*$', '', text,
                   flags=re.MULTILINE | re.DOTALL)
    links = [a or b for a, b in re.findall(
        r'!?\[[^\]\n]*\]\((?:<([^>]+)>|([^\s)]+))(?:\s+"[^"]*")?\)', clean)]
    anchors = set(html.anchors)
    counts: dict[str, int] = {}
    for heading in re.findall(r'^#{1,6}\s+(.+?)\s*#*$', clean, flags=re.MULTILINE):
        heading = re.sub(r'<[^>]+>', '', heading).lower()
        slug = re.sub(r'[^\w\- ]', '', heading).replace(' ', '-')
        count = counts.get(slug, 0)
        anchors.add(slug + (f'-{count}' if count else ''))
        counts[slug] = count + 1
    return links + html.links, anchors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ref', help='Committed tree to check; default is Git index')
    args = parser.parse_args()
    paths = git('ls-tree', '-rz', '--name-only', args.ref) if args.ref else git('ls-files', '-z')
    files = set(paths.decode('utf-8').split('\0')) - {''}

    @lru_cache(maxsize=None)
    def read(path):
        return git('show', f'{args.ref or ""}:{path}').decode('utf-8-sig')

    @lru_cache(maxsize=None)
    def anchors(path):
        return parse(read(path), PurePosixPath(path).suffix)[1]

    issues, count, documents = [], 0, 0
    for path in sorted(files):
        suffix = PurePosixPath(path).suffix
        if suffix not in {'.md', '.html'}:
            continue
        documents += 1
        for link in dict.fromkeys(parse(read(path), suffix)[0]):
            if re.match(r'^(?:https?:|mailto:|tel:|data:|javascript:|//)', link, re.I):
                continue
            count += 1
            url = urlsplit(link)
            target = unquote(url.path)
            if re.match(r'^[A-Za-z]:', target) or target.startswith('/'):
                issues.append(dict(file=path, link=link, problem='absolute_local_path'))
                continue
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), target)) if target else path
            is_dir = any(p.startswith(target.rstrip('/') + '/') for p in files)
            if target not in files and not is_dir:
                issues.append(dict(file=path, link=link, target=target, problem='not_in_git'))
            elif url.fragment and PurePosixPath(target).suffix in {'.md', '.html'}:
                if unquote(url.fragment) not in anchors(target):
                    issues.append(dict(file=path, link=link, target=target, problem='missing_anchor'))
    print(json.dumps(dict(tree=args.ref or 'index', documents=documents,
                         local_references=count, issues=issues), ensure_ascii=False, indent=2))
    return bool(issues)


if __name__ == '__main__':
    raise SystemExit(main())
