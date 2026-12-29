"""Exercise marker gates, linked groups and CSV exports through the live browser."""
import csv
import json
import os
from pathlib import Path
import re

from playwright.sync_api import sync_playwright

from integration import DEMO, Viewer, applied, idle, until


SAMPLE = DEMO / 'synthetic'
GATE = {'marker': 'CD3', 'threshold': 0.5}
MISSING = {'', 'na', 'nan', 'null', 'n/a'}


def fixtures():
    with (SAMPLE / 'cells.csv').open(encoding='utf-8-sig', newline='') as f:
        data = list(csv.DictReader(f))
    rows = {int(row['CellID']): row for row in data}
    assert len(rows) == len(data) and 'CD3p' not in data[0]
    # Derive expected marker membership directly from the authored groups.
    text = (SAMPLE / 'story.html').read_text(encoding='utf-8')
    start = re.search(r'<script\b[^>]*\bid=["\']payload["\'][^>]*>', text).end()
    exhibit = json.loads(text[start:text.index('</script>', start)])['exhibit']
    groups = {g['Name']: set(g['Channels']) for g in exhibit['Groups']}
    assert 'CD3' in groups['T cells']
    assert 'CD3' not in groups['Epithelium']
    return rows, groups


def expected(rows, threshold):
    return {i: None if r['CD3'].strip().lower() in MISSING else int(float(r['CD3']) >= threshold)
            for i, r in rows.items()}


def check_selection(viewer, labels, value):
    ids = viewer.get_selection()
    want = {i for i, label in labels.items() if label == value}
    assert want and len(ids) == len(want) and set(ids) == want, (ids, want)
    return want


def headers(page):
    cells = page.locator('#head th button').all_text_contents()
    names = [re.sub(r'\s*[↑↓]$', '', c).strip() for c in cells]
    assert len(names) == len(set(names)), names
    return set(names)


def check_group(page, state, groups, name):
    assert state['group'] == name and state['linkGroup'] is True
    assert page.locator('#group option:checked').inner_text() == name
    dataset = state['dataset']
    markers = set().union(*groups.values()) & set(dataset['columns'])
    enabled = groups[name] & markers
    assert enabled
    if 'CD3' in enabled:
        enabled = enabled | {'CD3p'}
    markers.add('CD3p')
    actual = headers(page)
    assert 'CellID' in actual and actual & markers == enabled, (name, actual, enabled)
    assert set(dataset['groupColumns']) & markers == enabled, dataset['groupColumns']


def check_export(page, rows, ids, labels=None):
    with page.expect_download() as download:
        page.click('#export')
    with download.value.path().open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        columns = list(next(iter(rows.values())))
        if labels is not None:
            columns.append('CD3p')
        assert reader.fieldnames == columns
        exported = list(reader)
    assert len(exported) == len(ids) and {int(r['CellID']) for r in exported} == ids
    for row in exported:
        i = int(row['CellID'])
        if labels is not None:
            assert row['CD3p'] == ('' if labels[i] is None else str(labels[i])), row
        for key, original in rows[i].items():
            value = row[key]
            if str(original) == value or (str(original).strip().lower() in MISSING and not value):
                continue
            # JavaScript serializes 1.0 as 1. Compare the numeric value exactly.
            assert float(original) == float(value), (i, key, original, value)


def reject_gates(viewer, gates):
    before = viewer.state()
    try:
        cmd = viewer.command(gates=gates)
    except RuntimeError as exc:
        # Shape and duplicate checks can reject the POST before a new revision.
        assert re.search(r'command failed \(4\d\d\)', str(exc)), exc
    else:
        # Semantic errors require the browser's loaded measurement table.
        until(lambda: viewer.state()['applied'] == cmd['revision'])
        assert viewer.state()['error'], ('accepted invalid gates', gates)
    after = viewer.state()
    for key in ('gates', 'ids', 'group', 'linkGroup', 'colorBy'):
        assert after[key] == before[key], (key, before[key], after[key])
    assert after['dataset']['columns'] == before['dataset']['columns']


def check_gates(browser):
    rows, groups = fixtures()
    labels = expected(rows, 0.5)
    assert set(labels.values()) == {0, 1, None}
    equal = {i for i, r in rows.items() if labels[i] is not None and float(r['CD3']) == 0.5}
    assert equal, 'Synthetic data must exercise equality at the threshold.'
    errors = []
    with Viewer(SAMPLE / 'story.html', mask=SAMPLE / 'cell.tif', nuclei=SAMPLE / 'nuclei.tif',
                table=SAMPLE / 'cells.csv', open_browser=False) as v:
        cmd = v.command(group='T cells', linkGroup=True, gates=[GATE], colorBy='CD3p', selectGate='CD3p')
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(v.url)
        st = applied(v, cmd)
        idle(page)
        assert st['gates'] == [GATE] and st['colorBy'] == 'CD3p'
        assert st['dataset']['columns'] == [*next(iter(rows.values())), 'CD3p']
        assert st['dataset']['gateCounts']['CD3p']==dict(positive=164,negative=491,missing=1)
        assert st['dataset']['rows'] == len(rows)
        check_group(page, st, groups, 'T cells')
        positive = check_selection(v, labels, 1)
        assert equal <= positive

        # Changing the UI group hides CD3 here. All source measurements and
        # the result of the gate must remain available to the CSV exporter.
        original_headers = headers(page)
        page.select_option('#group', label='Epithelium')
        until(lambda: v.state().get('group') == 'Epithelium')
        check_group(page, v.state(), groups, 'Epithelium')
        changed = (groups['T cells'] ^ groups['Epithelium']) & set(st['dataset']['columns'])
        assert headers(page) ^ original_headers == changed | {'CD3p'}
        check_selection(v, labels, 1)
        check_export(page, rows, positive, labels)
        st = applied(v, v.command(group='T cells'))
        check_group(page, st, groups, 'T cells')
        assert headers(page) == original_headers
        check_selection(v, labels, 1)
        applied(v, v.command(selectGate='CD3p=0'))
        negative = check_selection(v, labels, 0)
        check_export(page, rows, negative, labels)

        # Recomputing a threshold must reuse the measured values, preserve
        # missing measurements, and replace the one derived column in place.
        updated = dict(GATE, threshold=0.75)
        st = applied(v, v.command(gates=[updated], linkGroup=False, ids=list(rows)))
        assert st['gates'] == [updated] and st['dataset']['columns'].count('CD3p') == 1
        assert headers(page) == set(st['dataset']['columns'])
        updated_labels = expected(rows, 0.75)
        check_export(page, rows, set(rows), updated_labels)
        reject_gates(v, [{'marker': 'UnknownMarker', 'threshold': 0.3}])
        reject_gates(v, [GATE, updated])
        check_export(page, rows, set(rows), updated_labels)

        # Compatible replacements keep the rule and recalculate from new data.
        replacement = {i: dict(r, CD3='0.75') if i in equal else r for i, r in rows.items()}
        st = applied(v, v.update_table(replacement.values()))
        assert st['gates'] == [updated] and st['dataset']['columns'].count('CD3p') == 1
        applied(v, v.select(list(rows)))
        check_export(page, replacement, set(rows), expected(replacement, 0.75))

        # A pre-existing output belongs to the caller. Replacing the table
        # removes the incompatible rule. Explicitly retrying it must fail.
        # Keep CellID second on export even though it is pinned first on screen.
        source = {i: {'CD3': r['CD3'], **r, 'CD3p': str(100 + i)} for i, r in rows.items()}
        st = applied(v, v.update_table(source.values()))
        assert st['gates'] == [] and st['dataset']['columns'].count('CD3p') == 1
        applied(v, v.select(list(rows)))
        reject_gates(v, [GATE])
        check_export(page, source, set(rows))

        # Removing the input marker also clears the dependent derived column.
        applied(v, v.update_table(rows.values()))
        applied(v, v.command(gates=[GATE]))
        reduced = {i: {k: val for k, val in r.items() if k != 'CD3'} for i, r in rows.items()}
        st = applied(v, v.update_table(reduced.values()))
        assert st['gates'] == [] and 'CD3p' not in st['dataset']['columns']
        applied(v, v.select(list(rows)))
        check_export(page, reduced, set(rows))
        page.close()
    assert not errors, errors
    print('PASSED linked groups, gate boundaries, missing values, exports and collision checks')


if __name__ == '__main__':
    with sync_playwright() as playwright:
        path = os.getenv('CHROMIUM') or ('/tmp/chromium' if Path('/tmp/chromium').exists() else None)
        chromium = playwright.chromium.launch(executable_path=path, args=['--no-sandbox', '--disable-gpu'])
        try:
            check_gates(chromium)
        finally:
            chromium.close()
