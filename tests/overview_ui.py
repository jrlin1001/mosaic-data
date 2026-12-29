"""Check the floating overview, pane dividers and navigation on both Exemplar-001 stories."""
import math
import os

from playwright.sync_api import sync_playwright
from integration import DEMO, Viewer, applied, idle, until
from gating_v03 import RULES, check_cut, log_cut
from focus_ui import counts, focus, pixels


def width(page, selector):
    return page.locator(selector).bounding_box()['width']


def height(page, selector):
    return page.locator(selector).bounding_box()['height']


def check_overview(page):
    # The title, channel and hint share the canvas area, leaving only the
    # horizontal handle outside it. An overlay must not catch pan/zoom events.
    gap = height(page, '#heightDivider') if page.is_visible('#heightDivider') else 0
    assert height(page, '#overview') >= height(page, '#overviewPanel') - gap - 2
    assert width(page, '#overview') >= width(page, '#overviewPanel') - 2
    for selector in ('.overviewTitle h2', '#overviewGroup', '.overviewHint'):
        label = page.locator(selector)
        if selector == '.overviewHint' and label.is_hidden():
            continue
        label.wait_for(state='visible')
        assert label.evaluate("""el=>{
          const r=el.getBoundingClientRect();
          return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.id==='overview'
        }"""), selector


def check_divider(page, handle, before, delta, after=None):
    """Resize the pane above or left of the handle, then restore it."""
    divider = page.locator(handle)
    assert divider.is_visible() and divider.get_attribute('role') == 'separator', handle
    assert divider.get_attribute('aria-label'), handle
    vertical = divider.get_attribute('aria-orientation') == 'vertical'
    dimension = width if vertical else height
    initial = dimension(page, before)
    if after:
        other = dimension(page, after)
    direction = 1 if delta > 0 else -1
    backward, forward = ('ArrowLeft', 'ArrowRight') if vertical else ('ArrowUp', 'ArrowDown')
    divider.press(forward if delta > 0 else backward)
    assert (dimension(page, before) - initial) * direction > 1, handle
    divider.press('Enter')
    assert abs(dimension(page, before) - initial) < 1, handle
    rect = divider.bounding_box()
    x, y = rect['x'] + rect['width']/2, rect['y'] + rect['height']/2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + (delta if vertical else 0), y + (0 if vertical else delta), steps=5)
    page.mouse.up()
    moved = dimension(page, before) - initial
    assert moved * direction > abs(delta)/2, (handle, delta, moved)
    if after:
        assert (other - dimension(page, after)) * direction > abs(delta)/2, handle
    divider.dblclick()
    assert abs(dimension(page, before) - initial) < 1, handle
    if after:
        assert abs(dimension(page, after) - other) < 1, handle


def check_layout(page, chart):
    box = lambda k: page.locator(k).bounding_box()
    plot, overview, divider, image = map(box, (chart, '#overview', '#heightDivider', '#field'))
    check_overview(page)
    assert plot['height'] > 300 and overview['height'] > 210
    assert plot['x'] + plot['width'] <= image['x']
    assert overview['y'] + overview['height'] <= divider['y']
    assert divider['y'] + divider['height'] <= plot['y']
    assert plot['y'] + plot['height'] <= page.viewport_size['height']
    assert abs(overview['x'] - plot['x']) < 15
    controls = {
        '#hist': ['#marker', '#cut', '#positive', '#saveGate'],
        '#gateScatter': ['#marker', '#cutY', '#qPP', '#saveGate'],
        '#plot': ['#xCol', '#yCol', '#plotScale'],
    }
    for item in controls[chart]:
        rect = box(item)
        assert rect['y'] >= image['y'] + image['height'] - 1
        assert rect['x'] > image['x'] and rect['y'] + rect['height'] <= page.viewport_size['height']


def check_layers(page, viewer, ids):
    # Use the same full-field scale in both renderers for an independent
    # pixel comparison. Only the overview adds the mint viewport outline.
    size = page.add_style_tag(content='#field,#overview{width:240px;height:300px}')
    idle(page)
    page.click('#fit')

    def sample(centroids=False, *, contours=False):
        idle(page)
        page.locator('#overview[aria-busy="false"]').wait_for(state='visible')
        difference, edge_fraction, detail, overview = page.evaluate("""()=>{
          const [a,b]=['field','overview'].map(id=>{
            const c=document.getElementById(id);
            return c.getContext('2d').getImageData(8,8,c.width-16,c.height-16).data
          });
          let difference=0, edges=0;
          for(let i=0;i<a.length;i+=4){
            const delta=Math.max(Math.abs(a[i]-b[i]),Math.abs(a[i+1]-b[i+1]),Math.abs(a[i+2]-b[i+2]));
            difference=Math.max(difference,delta);
            if(delta>1)edges++;
          }
          function stats(data){
            let hash=2166136261, color=0, light=0, both=0, yOnly=0;
            for(let i=0;i<data.length;i+=4){
              const r=data[i],g=data[i+1],b=data[i+2];
              if(Math.max(r,g,b)-Math.min(r,g,b)>2)color++;
              if(r>12)light++;
              if(r===255&&g===220&&b===105)both++;
              if(r===255&&g===105&&b===133)yOnly++;
              hash=Math.imul(hash^((r<<16)+(g<<8)+b),16777619)
            }
            return {hash,color,light,both,yOnly}
          }
          return [difference,4*edges/a.length,stats(a),stats(b)]
        }""")
        if centroids:
            # Marker radii adapt to the size of the overview.
            assert detail['color'] > 100 and overview['color'] > 100
        else:
            # The two antialiased strokes (halo and line) can each round
            # separately on the cached canvas. Bound both error and area.
            if contours:
                assert difference <= 3 and edge_fraction < .0002, (difference, edge_fraction)
                assert detail['color'] == overview['color'] == 0
            else:
                assert difference <= 1, (difference, detail, overview)
            assert (detail['both'], detail['yOnly']) == (overview['both'], overview['yOnly'])
        return overview

    def slider(selector, value):
        page.locator(selector).evaluate("""(e,v)=>{
          e.value=v;e.dispatchEvent(new Event('input'))
        }""", value)

    gray = sample()
    assert gray['color'] == 0 and gray['light'] > 500, gray
    assert page.inner_text('#overviewGroup') == 'ECAD'
    slider('#focusGain', 45)
    dim = sample()
    assert dim['hash'] != gray['hash'] and dim['color'] == 0
    slider('#focusGain', 100)
    assert sample() == gray
    page.click('#gateFocus')
    assert sample()['color'] > 1000
    page.click('#gateFocus')
    page.click('#raw')
    selected = sample()
    page.click('#clear')
    nuclei = sample()
    assert selected != nuclei and nuclei['color'] > 100
    page.click('#visible')
    assert sample() == gray
    page.click('#visible')
    assert sample() == nuclei
    page.click('#cell')
    cells = sample()
    assert cells != nuclei
    page.select_option('#mode', 'fill')
    slider('#alpha', 100)
    y = sample()
    assert y['both'] > 0 and y['yOnly'] > 0
    page.select_option('#gateFilter', 'both')
    both = sample()
    assert both['both'] == y['both'] and both['yOnly'] == 0
    cutoff = page.input_value('#cutY')
    page.fill('#cutY', log_cut(3906.315))
    assert 0 < sample()['both'] < both['both']
    page.fill('#cutY', cutoff)
    assert sample() == both
    slider('#alpha', 0)
    assert sample() == gray
    slider('#alpha', 70)
    partial = sample()
    assert partial != both and partial != gray
    page.click('[data-view="intensity"]')
    intensity = sample()
    page.click('[data-view="density"]')
    density = sample(contours=True)
    assert len({s['hash'] for s in [gray,partial,intensity,density]}) == 4
    # On a grayscale image, both panes must have neutral, gate-dependent contours.
    assert page.locator('#previewKey .contourKey').is_visible()
    assert page.locator('#previewKey .heatbar').count() == 0
    assert 'Double-positive density contours' in page.inner_text('#gateLegend')
    assert page.input_value('#contourCount') == '10'
    initial_counts = counts(page)
    scatter = pixels(page, '#gateScatter')
    shapes = {density['hash']}
    for n in ('5', '15', '20'):
        page.select_option('#contourCount', n)
        shapes.add(sample(contours=True)['hash'])
    assert len(shapes) == 4
    assert counts(page) == initial_counts and pixels(page, '#gateScatter') == scatter
    page.select_option('#contourCount', '10')
    assert sample(contours=True) == density
    slider('#alpha', 0)
    assert sample() == gray
    slider('#alpha', 70)
    assert sample(contours=True) == density
    page.select_option('#contourCount', '20')
    page.fill('#cutY', '30')
    assert page.input_value('#contourCount') == '20' and sample() == gray
    page.fill('#cutY', cutoff)
    assert page.input_value('#contourCount') == '20'
    page.select_option('#contourCount', '10')
    assert sample(contours=True) == density
    page.click('[data-view="gates"]')
    page.select_option('#gateFilter', 'y')
    page.select_option('#mode', 'center')
    sample(centroids=True)
    page.select_option('#mode', 'both')
    page.click('#nucleus')
    page.click('#qPP')
    until(lambda: viewer.get_selection() == ids)
    page.click('#raw')
    assert sample() == gray
    size.evaluate('style=>style.remove()')
    idle(page)
    applied(viewer, viewer.command(viewport=[896, 1204, 120, 120]))
    idle(page)


def navigate(page, viewer, u, v, drag=False):
    """Target a fraction of the full, unrotated image, including any letterboxing."""
    page.locator('#overview[aria-busy="false"]').wait_for(state='visible')
    rect = page.locator('#overview').bounding_box()
    state = viewer.state()
    data = state['dataset']
    w, h = data['width'], data['height']
    k = min(rect['width'] / w, rect['height'] / h)
    cx = rect['x'] + rect['width'] / 2
    cy = rect['y'] + rect['height'] / 2
    x, y = cx + (u - .5) * w * k, cy + (v - .5) * h * k
    if drag:
        page.mouse.move(cx, cy)
        page.mouse.down()
        page.mouse.move(x, y, steps=6)
        page.mouse.up()
    else:
        page.mouse.click(x, y)
    # Compare against the independently reported full-resolution mask coordinates.
    scale = data['scale'][0]
    target = u * w * scale, v * h * scale

    def reached():
        left, top, vw, vh = viewer.state()['viewport']
        return math.dist((left + vw/2, top + vh/2), target) < 2 * scale / k

    until(reached)
    idle(page)


def test_story(browser, small):
    errors = []
    story = DEMO / ('Exemplar-001-4x.html' if small else 'Exemplar-001.html')
    with Viewer(story, mask=DEMO/'cell.ome.tif', nuclei=DEMO/'nuclei.ome.tif',
                table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width':1366, 'height':768},
                                device_scale_factor=1.5 if small else 1)
        page.on('pageerror', lambda error: errors.append(str(error)))
        setup = viewer.command(gates=RULES, group='Tissue', waypoint=0, mask='nucleus',
                               mode='both', viewport=[896, 1204, 120, 120])
        page.goto(viewer.url)
        original = applied(viewer, setup)
        idle(page)
        # Shortcut letters entered in the cell search must stay in the input.
        page.click('#search')
        page.keyboard.type('bv')
        assert page.input_value('#search') == 'bv'
        page.fill('#search', '')
        assert page.get_attribute('#toggleSidebar', 'aria-expanded') == 'true'
        assert page.get_attribute('#splitView', 'aria-pressed') == 'true'
        assert page.is_visible('aside') and page.is_visible('#overview')
        assert original['dataset']['splitView']
        check_overview(page)
        page.click('#gateTab')
        page.select_option('#marker', 'CD45')
        check_layout(page, '#hist')
        field, hist = width(page, '#field'), width(page, '#hist')
        page.click('#toggleSidebar')
        page.locator('aside').wait_for(state='hidden')
        assert page.get_attribute('#toggleSidebar', 'aria-expanded') == 'false'
        assert width(page, '#field') > field + 150
        assert width(page, '#hist') > hist + 90
        check_cut(page, 1500)
        page.keyboard.press('b')
        page.locator('aside').wait_for(state='visible')
        page.click('#gate2D')
        page.select_option('#markerY', 'ECAD')
        page.click('#qPP')
        until(lambda: len(viewer.get_selection()) == 510)
        ids = viewer.get_selection()
        page.keyboard.press('g')
        page.keyboard.press('m')
        focus(page, viewer, 'ECAD')
        check_layout(page, '#gateScatter')
        chart = width(page, '#gateScatter')
        page.click('#splitView')
        assert page.is_hidden('#overview') and page.is_hidden('#heightDivider')
        until(lambda: not viewer.state()['dataset']['splitView'])
        full_height = height(page, '#gateScatter')
        page.click('#splitView')
        page.locator('#overview').wait_for(state='visible')
        until(lambda: viewer.state()['dataset']['splitView'])
        assert page.get_attribute('#splitView', 'aria-pressed') == 'true'
        assert width(page, '#overview') < width(page, '#field')
        assert abs(width(page, '#field') - field) < 1
        check_layout(page, '#gateScatter')
        assert full_height > height(page, '#gateScatter') + 200
        assert abs(width(page, '#gateScatter') - chart) < 1
        assert viewer.get_selection() == ids and counts(page) == (3396, 1688, 5397, 510)
        # Both panes follow the grayscale focus, annotation settings and preview.
        focus(page, viewer, 'ECAD')
        check_layers(page, viewer, ids)
        navigate(page, viewer, .5, .5)
        center = pixels(page, '#overview')
        navigate(page, viewer, .39, .41, drag=True)
        assert pixels(page, '#overview') != center
        current = viewer.state()['viewport']
        page.mouse.wheel(0, -110)
        until(lambda: viewer.state()['viewport'][2] < .9 * current[2])
        # Dragging a panel edge must not move the gate or the viewport center.
        camera = viewer.state()['viewport']
        check_divider(page, '#heightDivider', '#overview', 40, '#gateScatter')
        assert width(page, '#field') == field
        check_divider(page, '#divider', '#overview', 40, '#field')
        check_divider(page, '#drawerDivider', '#field', -40, '.ge-left')
        check_divider(page, '#sidebarDivider', '#work', -40, '#sidebar')
        check_divider(page, '#controlDivider', '.ge-left', 30, '.ge-right')
        idle(page)
        until(lambda: math.dist(viewer.state()['viewport'], camera) < 1)
        assert page.input_value('#markerY') == 'ECAD'
        assert abs(width(page, '#gateScatter') - chart) < 1
        page.keyboard.press('b')
        page.locator('aside').wait_for(state='hidden')
        assert width(page, '#gateScatter') > chart + 90
        page.set_viewport_size({'width':1024, 'height':768})
        idle(page)
        assert page.is_visible('#overview') and page.is_visible('#gateScatter')
        assert page.is_hidden('#sidebarDivider') and page.is_checked('#gateLock')
        check_cut(page, 1500, '#cutY')
        assert counts(page) == (3396, 1688, 5397, 510)
        assert viewer.get_selection() == ids
        page.keyboard.press('m')
        # Waypoint 3 rotates the main image by -32 degrees.
        applied(viewer, viewer.command(waypoint=3, group='Tissue', viewport=[896, 1204, 120, 120]))
        idle(page)
        navigate(page, viewer, .58, .56)
        page.keyboard.press('v')
        page.locator('#overview').wait_for(state='hidden')
        assert page.get_attribute('#splitView', 'aria-pressed') == 'false'
        state = viewer.state()
        assert state['gates'] == RULES and state['ids'] == ids
        until(lambda: not viewer.state()['dataset']['splitView'])
        assert not viewer.state()['dataset']['sidebarVisible']
        assert state['channels'] == original['channels'] and state['mask'] == 'nucleus'
        page.set_viewport_size({'width':1366, 'height':768})
        page.click('#plotTab')
        assert page.is_hidden('#overview') and page.is_hidden('#heightDivider')
        full_height = height(page, '#plot')
        page.click('#splitView')
        idle(page)
        check_layout(page, '#plot')
        assert full_height > height(page, '#plot') + 200
        assert page.is_visible('#plotInk')
        check_divider(page, '#drawerDivider', '#field', -32, '#plotTools')
        page.click('#collapse')
        assert page.is_hidden('#drawerDivider')
        assert page.is_hidden('#plot') and page.is_hidden('#heightDivider')
        page.click('#collapse')
        page.click('#expand')
        assert page.is_hidden('#plot') and page.is_visible('#field')
        assert page.is_hidden('#drawerDivider') and page.is_hidden('#sidebarDivider')
        page.click('#expand')
        check_layout(page, '#plot')
        page.click('#gridTab')
        assert page.is_visible('#sheet') and page.is_hidden('#heightDivider')
        assert page.get_attribute('#divider', 'aria-valuenow') == '23'
        check_divider(page, '#divider', '#overview', 40, '#field')
        check_divider(page, '#drawerDivider', '#field', -32, '#drawer')
        # Compact screens move the plot below the tissue and may stack
        # the two sets of gate controls under the plot.
        page.click('#toggleSidebar')
        page.set_viewport_size({'width':900, 'height':820})
        page.click('#plotTab')
        idle(page)
        check_divider(page, '#plotDivider', '#plotTools', 28, '.plotCanvas')
        page.click('#gateTab')
        idle(page)
        assert page.is_hidden('#heightDivider') and page.is_hidden('#countDivider')
        check_divider(page, '#drawerDivider', '#field', -30, '#drawer')
        check_divider(page, '#chartDivider', '.ge-center', -25, '.ge-left')
        check_divider(page, '#controlDivider', '.ge-left', 30, '.ge-right')
        page.set_viewport_size({'width':710, 'height':920})
        idle(page)
        assert page.is_hidden('#chartDivider')
        check_divider(page, '#controlDivider', '.ge-left', 24, '.ge-center')
        check_divider(page, '#countDivider', '.ge-center', -24, '.ge-right')
        check_divider(page, '#sidebarDivider', '#work', -28)
        assert counts(page) == (3396, 1688, 5397, 510)
        assert viewer.get_selection() == ids and viewer.state()['gates'] == RULES
        assert not errors, errors
        page.close()
        print(story.name, 'passed sidebar, default overview above histogram and scatter plots, '
              'floating labels, wide and compact dividers, navigation, rotation, synchronized masks, focus and gates')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for low_res in (True, False):
            test_story(browser, low_res)
        browser.close()
