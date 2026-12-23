#!/usr/bin/env python3
"""tests/test_smoke.py: does Revision Radar still read, compare and sort a script?

Builds two small MADE-UP script PDFs (no real show pages), then checks:
  1. the reader finds both scenes in the first draft,
  2. the comparison sees a changed line and a brand-new scene in the second,
  3. a new scene goes to departments, and a dialogue-only change is marked as such,
  4. the web app starts and its home page and health check answer.

No network, no database writes, no keys.

Run from the Revision Radar folder:
    python3 tests/test_smoke.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from reportlab.pdfgen import canvas

from revision_radar.parser import (
    parse_script, X_ACTION, X_CHARACTER, X_DIALOGUE,
    X_SCENE_NUM_LEFT, X_SCENE_NUM_RIGHT,
)
from revision_radar.differ import diff_scripts
from revision_radar.classifier import classify_all

FAILS = []


def check(ok, msg):
    print(('PASS  ' if ok else 'FAIL  ') + msg)
    if not ok:
        FAILS.append(msg)


def make_pdf(path, scenes):
    """scenes: list of (number, slug, [(kind, text), ...])."""
    c = canvas.Canvas(str(path), pagesize=(612, 792))
    c.setFont('Courier', 12)
    y = 680
    for num, slug, lines in scenes:
        c.drawString(X_SCENE_NUM_LEFT, y, num)
        c.drawString(X_ACTION, y, slug)
        c.drawString(X_SCENE_NUM_RIGHT, y, num)
        y -= 24
        for kind, text in lines:
            x = {'action': X_ACTION, 'character': X_CHARACTER,
                 'dialogue': X_DIALOGUE}[kind]
            c.drawString(x, y, text)
            y -= 12 if kind == 'character' else 24
        y -= 12
    c.save()


SCENE_1 = ('1', 'INT. BAKERY - DAY', [
    ('action', 'Maple wipes the counter. A bell rings.'),
    ('character', 'MAPLE'),
    ('dialogue', 'We open in five minutes.'),
])
SCENE_2_OLD = ('2', 'EXT. PARKING LOT - NIGHT', [
    ('action', 'Otis leans on a blue pickup truck.'),
    ('character', 'OTIS'),
    ('dialogue', 'I brought the red umbrella.'),
])
SCENE_2_NEW = ('2', 'EXT. PARKING LOT - NIGHT', [
    ('action', 'Otis leans on a blue pickup truck.'),
    ('character', 'OTIS'),
    ('dialogue', 'I forgot the umbrella at home.'),
])
SCENE_3 = ('3', 'INT. KITCHEN - NIGHT', [
    ('action', 'A dog sleeps under the table.'),
])

with tempfile.TemporaryDirectory() as tmp:
    old_pdf = Path(tmp) / 'old.pdf'
    new_pdf = Path(tmp) / 'new.pdf'
    make_pdf(old_pdf, [SCENE_1, SCENE_2_OLD])
    make_pdf(new_pdf, [SCENE_1, SCENE_2_NEW, SCENE_3])

    old = parse_script(old_pdf)
    new = parse_script(new_pdf)
    check(len(old.scenes) == 2, f'first draft has 2 scenes (found {len(old.scenes)})')
    check(len(new.scenes) == 3, f'second draft has 3 scenes (found {len(new.scenes)})')

    same = diff_scripts(old, old)
    check(len(same) == 0, f'a draft compared with itself shows no changes (found {len(same)})')

    changes = diff_scripts(old, new)
    text = ' '.join(repr(ch) for ch in changes)
    check(len(changes) >= 2, f'the comparison finds at least 2 changes (found {len(changes)})')
    check('umbrella' in text.lower(), 'the changed umbrella line is reported')
    check('KITCHEN' in text.upper(), 'the new kitchen scene is reported')

    classify_all(changes)
    added = [ch for ch in changes if ch.kind == 'scene_added']
    check(bool(added) and all(ch.departments for ch in added),
          'a new scene is handed to at least one department')
    talk = [ch for ch in changes if ch.block_kind == 'dialogue']
    check(bool(talk) and all(ch.dialogue_flag in ('pure', 'tbd') for ch in talk),
          'a dialogue-only change is marked as dialogue, not sent to every department')

import app as web  # noqa: E402

client = web.app.test_client()
r = client.get('/health')
check(r.status_code == 200 and r.get_json().get('status') == 'ok', 'health check answers ok')
r = client.get('/')
check(r.status_code == 200, f'home page loads (status {r.status_code})')

print()
if FAILS:
    print(f'{len(FAILS)} FAILED')
    sys.exit(1)
print('ALL PASS')
