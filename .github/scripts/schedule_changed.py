"""After a fresh build, decide whether the NeurIPS 2026 site really changed.

The build stamps generatedAt on every run, so a rebuild of the same program still differs from the
last commit. This compares the page with that stamp removed, plus every other file under docs/, and
refuses a program that lost more than 5% of its events (a failed or blocked fetch, not a real change).

Writes changed=true|false and a one-line summary to $GITHUB_OUTPUT (or prints them without it).
Exit status: 0 decided, 1 the new program looks broken.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PAGE = 'docs/neurips/2026/index.html'
STAMP = re.compile(r'"generatedAt":"[^"]*"')
SCHEDULE_COLUMNS = ('kind', 'title', 'room', 'start', 'durationMinutes', 'location')
STRING_COLUMNS = {'kind', 'room', 'location'}
MIN_KEPT = 0.95


def git(*args: str) -> str:
    return subprocess.run(['git', *args], capture_output=True, text=True, check=True).stdout


def catalog(html: str) -> dict:
    start = html.index('id="catalog-data">') + len('id="catalog-data">')
    return json.loads(html[start:html.index('</script>', start)])


def sessions(cat: dict) -> dict:
    """id -> the fields a visitor plans with, string indexes resolved."""
    ev, strings = cat['events'], cat['strings']
    cols = [[strings[v] for v in ev[c]] if c in STRING_COLUMNS else ev[c] for c in SCHEDULE_COLUMNS]
    return {eid: row for eid, *row in zip(ev['id'], *cols)}


def main() -> int:
    old_html, new_html = git('show', f'HEAD:{PAGE}'), Path(PAGE).read_text(encoding='utf-8')
    old, new = sessions(catalog(old_html)), sessions(catalog(new_html))
    if len(new) < MIN_KEPT * len(old):
        print(f'::error::The new program has {len(new)} events, down from {len(old)}: not publishing it.')
        return 1

    other_files = [line[3:] for line in git('status', '--porcelain', '--', 'docs').splitlines() if line[3:] != PAGE]
    changed = bool(other_files) or STAMP.sub('', old_html, 1) != STAMP.sub('', new_html, 1)
    added = len(new.keys() - old.keys())
    removed = len(old.keys() - new.keys())
    moved = sum(1 for k in new.keys() & old.keys() if new[k] != old[k])
    summary = (f'{len(new):,} events: {added} new, {removed} removed, {moved} with a new time, room or title'
               if changed else f'No change ({len(new):,} events)')

    out = os.environ.get('GITHUB_OUTPUT')
    lines = f'changed={str(changed).lower()}\nsummary={summary}\n'
    if out:
        with open(out, 'a', encoding='utf-8') as fh:
            fh.write(lines)
    print(lines, end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
