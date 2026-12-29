"""Check automatic color assignments and temporary channel controls on real images."""
import os
from playwright.sync_api import sync_playwright

from contrast_ui import panes
from gating_v03 import log_cut
from integration import DEMO, Viewer, applied, idle, until


def check_story(browser, story):
    with Viewer(story, mask=DEMO/'cell.ome.tif', table=DEMO/'quantification.csv',
                open_browser=False) as viewer:
        page = browser.new_page(viewport={'width': 1536, 'height': 940})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        command = viewer.command(group='Tissue', imageOnly=True)
        page.goto(viewer.url)
        initial = applied(viewer, command)
        idle(page)
        page.click('#gateTab')
        page.select_option('#marker', 'CD45')
        page.fill('#cut', log_cut(1500))
        assert page.is_hidden('#gateRGB')
        one_d = panes(page)
        page.click('#gate2D')
        page.select_option('#markerY', 'ECAD')
        page.fill('#cutY', log_cut(1500))

        def check_rgb(x, y):
            expected = [('DNA_6', '#0000ff', 'DNA'), (x, '#00ff00', 'X'), (y, '#ff0000', 'Y')]
            def active():
                layers = viewer.state()['dataset']['gateChannels'] or []
                return [(c['name'], c['color'], c['role']) for c in layers] == expected
            until(active)
            assert page.get_attribute('#gateRGB', 'aria-pressed') == 'true'
            assert page.locator('#channels .ch span').all_text_contents() == [n for n, _, _ in expected]
            assert page.locator('#channels input[type=color]').evaluate_all(
                'els => els.map(e=>e.value)') == [c for _, c, _ in expected]
            result = panes(page)
            assert page.inner_text('#overviewGroup') == f'{x} × {y}'
            return result

        rgb = check_rgb('CD45', 'ECAD')
        page.click('#swapGate')
        assert all(p != q for p, q in zip(rgb, check_rgb('ECAD', 'CD45')))
        page.click('#swapGate')
        assert check_rgb('CD45', 'ECAD') == rgb
        page.click('#gateFocus')
        until(lambda: viewer.state()['dataset']['focusChannel'] == 'ECAD')
        assert viewer.state()['dataset']['gateChannels'] is None
        page.click('#endFocus')
        assert check_rgb('CD45', 'ECAD') == rgb
        page.click('#gateRGB')
        original = panes(page)
        assert all(p != q for p, q in zip(original, rgb))
        page.click('#gateRGB')
        assert check_rgb('CD45', 'ECAD') == rgb
        page.click('#channels [aria-label="Toggle CD45"]')
        assert panes(page) != rgb
        until(lambda: len(viewer.state()['dataset']['gateChannels']) == 2)
        page.click('#reset')
        assert check_rgb('CD45', 'ECAD') == rgb

        # Without an independent plane, use the original group. Resume on a real marker.
        page.select_option('#markerY', 'Area')
        assert page.is_disabled('#gateRGB') and page.is_visible('#gateRGBHint')
        assert panes(page) == original
        page.select_option('#markerY', 'CD11B')
        check_rgb('CD45', 'CD11B')
        page.select_option('#markerY', 'DNA_6')
        until(lambda: (viewer.state()['dataset']['gateChannels'] or [{}])[-1].get('name') == 'DNA_6')
        layers = viewer.state()['dataset']['gateChannels']
        assert layers[-1]['color'] == '#ff0000' and layers[0]['name'] != 'DNA_6'
        assert len({c['name'] for c in layers}) == len(layers)
        page.click('#gate1D')
        restored = panes(page)
        assert restored == one_d, (restored, one_d)
        assert page.is_hidden('#gateRGB')
        until(lambda: viewer.state()['dataset']['gateChannels'] is None)
        for key in ('group', 'channels', 'gates'):
            assert viewer.state()[key] == initial[key]
        assert not errors, errors
        page.close()
        print(story.name, 'passed temporary DNA/X/Y channels, swap, focus, both panes and fallback')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for filename in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check_story(browser, DEMO/filename)
        browser.close()
