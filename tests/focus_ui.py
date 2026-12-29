"""Verify visible channels, log/linear selection and the CD45 reference in Chromium."""
import math
import os

from playwright.sync_api import sync_playwright
from integration import DEMO, Viewer, applied, idle, until
from gating_v03 import RULES, ROWS, BOTH, check_cut, download, log_cut


def pixels(page, selector='#field'):
    idle(page)
    # Compare the actual canvas rather than the status text alone.
    return page.locator(selector).evaluate("""c=>{
      const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
      let hash=2166136261, color=0, light=0;
      for(let i=0;i<d.length;i+=4){
        const r=d[i],g=d[i+1],b=d[i+2];
        if(Math.max(r,g,b)-Math.min(r,g,b)>1)color++;
        if(r>12)light++;
        hash=Math.imul(hash^((r<<16)+(g<<8)+b),16777619)
      }
      return {hash,color,light}
    }""")


def focus(page, v, marker):
    until(lambda: v.state()['dataset'].get('focusChannel') == marker)
    p=pixels(page)
    assert p['color']==0 and p['light']>200, (marker,p)
    return p


def counts(page):
    return tuple(int(page.inner_text('#q'+q+' b').replace(',','')) for q in ('NN','PN','NP','PP'))


def check_cycif_fit(page):
    """FOXP3 has a sparse low tail that stretches the CyCIF axis down to ln(5)."""
    page.click('#gateTab')
    page.uncheck('#gateLock')
    page.select_option('#markerY', 'FOXP3')
    page.select_option('#gateScale', 'cycif')
    page.select_option('#gateScaleY', 'cycif')
    page.fill('#cut', '6.964')
    page.fill('#cutY', '5.445')
    page.check('#gateLock')
    assert 'CyCIF ticks ln(x+5)' in page.inner_text('#gateUnits')
    assert page.is_visible('#gateFit') and page.is_visible('#gateFull')
    assert page.inner_text('#gateEdges') == '36 hidden'
    # Capture the Y tick labels actually drawn on the canvas, independently
    # of the range calculation. X labels are centered, Y labels right-aligned.
    page.locator('#gateScatter').evaluate("""c=>{
      const ctx=c.getContext('2d'), draw=ctx.fillText;
      ctx.fillText=function(label,...args){
        if(this.textAlign==='right') c.yTicks.push(+label);
        else c.yTicks=[];
        return draw.call(this,label,...args)
      }
    }""")
    saved = download(page, '#exportAll')

    def check(fitted):
        assert page.get_attribute('#gateFit', 'aria-pressed') == str(fitted).lower()
        assert page.get_attribute('#gateFull', 'aria-pressed') == str(not fitted).lower()
        assert page.inner_text('#gateEdges') == ('36 hidden' if fitted else '')
        assert ('10,955 plotted' in page.inner_text('#gateHint')) == fitted
        assert page.is_checked('#gateLock') and page.is_disabled('#cut')
        assert page.input_value('#cut') == '6.964' and page.input_value('#cutY') == '5.445'
        assert counts(page) == (129, 10, 6885, 3967)
        assert download(page, '#exportAll') == saved
        return page.locator('#gateScatter').evaluate('c=>c.yTicks')

    assert page.get_attribute('#gateFit', 'aria-pressed') == 'true'
    page.click('#gateFull')
    full = check(False)
    page.click('#gateFit')
    fit = check(True)
    assert min(full) < 2 and min(fit) > 4, (full, fit)


def check_density(page, selector):
    idle(page)
    assert page.is_visible('#jetKey')
    bands=page.locator(selector).evaluate("""c=>{
      const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
      let sparse=0,mid=0,dense=0;
      for(let i=0;i<d.length;i+=4){
        const r=d[i],g=d[i+1],b=d[i+2];
        if(b>200&&g<165&&r<95)sparse++;
        if(g>185&&b<185&&r<115)mid++;
        if(r>225&&g<135&&b<60)dense++;
      }
      return [sparse,mid,dense]
    }""")
    assert min(bands)>25, (selector,bands)


def test_story(browser, small):
    errors=[]
    story=DEMO/('Exemplar-001-4x.html' if small else 'Exemplar-001.html')
    with Viewer(story,mask=DEMO/'cell.ome.tif',nuclei=DEMO/'nuclei.ome.tif',
                table=DEMO/'quantification.csv',open_browser=False) as v:
        page=browser.new_page(viewport={'width':1440,'height':900})
        page.on('pageerror',lambda e:errors.append(str(e)))
        setup=v.command(gates=RULES,mode='both',opacity=.7,group='Tissue',colorBy='CD45p')
        page.goto(v.url)
        original=applied(v,setup)
        idle(page)
        page.click('#gateTab')
        page.select_option('#marker','CD45')
        assert page.input_value('#gateScale')=='ln'
        check_cut(page, 1500)
        assert '7.313' in page.inner_text('#gateUnits')  # ln(1500)
        count=page.inner_text('#positive b')
        assert count.replace(',','')=='2198'
        log_hist=pixels(page,'#hist')
        page.select_option('#gateScale','raw')
        assert log_hist!=pixels(page,'#hist') and page.inner_text('#positive b')==count
        check_cut(page, 1500)
        page.select_option('#gateScale','log1p')
        assert math.isclose(float(page.input_value('#cut')), math.log1p(1500), abs_tol=1e-6)
        assert '7.314' in page.inner_text('#gateUnits')  # ln(1501)
        assert page.inner_text('#positive b') == count
        # Halfway across ln(1+x), the field should contain the axis midpoint.
        values=[float(r['CD45']) for r in ROWS]
        middle=(math.log1p(min(values))+math.log1p(max(values)))/2
        box=page.locator('#hist').bounding_box()
        page.mouse.click(box['x']+box['width']/2,box['y']+18)
        assert math.isclose(float(page.input_value('#cut')),middle,abs_tol=.012)
        page.select_option('#gateScale','ln')
        page.click('#gateRevert')
        check_cut(page, 1500)
        page.focus('#gate1D')
        page.keyboard.press('g')
        page.keyboard.press('m')
        focus(page,v,'CD45')
        page.click('#gate2D')
        page.select_option('#markerY','ECAD')
        assert page.input_value('#gateScaleY')=='ln'
        check_cut(page, 1500, '#cutY')
        assert page.is_checked('#gateLock') and page.is_disabled('#cut')
        assert page.input_value('#gateFilter')=='y'
        gray=focus(page,v,'ECAD')
        page.locator('#focusGain').evaluate("e=>{e.value=65;e.dispatchEvent(new Event('input'))}")
        assert focus(page,v,'ECAD')!=gray
        page.select_option('#markerY','SMA')
        assert focus(page,v,'SMA')!=gray
        page.select_option('#markerY','ECAD')
        assert page.input_value('#focusGain')=='65'
        page.click('#endFocus')
        assert not page.is_checked('#gateLock') and page.input_value('#gateFilter')=='all'
        mix=pixels(page)
        assert mix['color']>1000
        page.click('#gateFocus')
        page.click('#raw')
        assert counts(page)==(3396,1688,5397,510)
        assert page.is_visible('#gateFit')
        assert page.get_attribute('#gateFit', 'aria-pressed') == 'true'
        page.click('#gateFull')
        assert counts(page)==(3396,1688,5397,510)
        page.click('#gateFit')
        page.fill('#cutY', log_cut(3906.315))
        check_cut(page, 1500)
        page.uncheck('#gateLock')
        page.fill('#cut', log_cut(872.0919))
        assert counts(page)==(5619,4706,448,218)
        assert 'X 6.771 · Y 8.27' in page.inner_text('#gateUnits')
        check_density(page,'#gateScatter')
        page.click('#gateOptions')
        page.check('#gateRawTicks')
        page.click('#gateOptionsClose')
        assert counts(page)==(5619,4706,448,218)
        page.fill('#cut', log_cut(1500))
        page.fill('#cutY', log_cut(1500))
        page.check('#gateLock')
        saved=download(page,'#exportAll')
        # Filtering changes the tissue, never the underlying calls.
        layers=set()
        for mode in ['all','x','y','both']:
            page.select_option('#gateFilter',mode)
            layers.add(pixels(page)['hash'])
            assert counts(page)==(3396,1688,5397,510)
        assert len(layers)==4
        assert saved==download(page,'#exportAll')
        page.click('#raw')
        page.click('#endFocus')
        assert pixels(page)==mix
        page.click('#raw')
        page.click('#qPP')
        until(lambda:len(v.get_selection())==510)
        page.click('#plotTab')
        assert page.input_value('#plotScale')=='ln'
        assert page.is_checked('#plotRawTicks')
        # Scatter computes the fitted extent on the first animation frame after opening.
        page.locator('#plotFit').wait_for(state='visible')
        assert '15 at edge' in page.inner_text('#plotFit')
        page.select_option('#plotScale', 'log1p')
        page.locator('#plotFit').filter(has_text='30 at edge').wait_for()
        page.select_option('#plotScale', 'ln')
        page.locator('#plotFit').filter(has_text='15 at edge').wait_for()
        raw_labels=pixels(page,'#plot')
        assert page.input_value('#plotInk')=='density'
        check_density(page,'#plot')
        page.select_option('#plotInk','table')
        assert page.is_hidden('#jetKey') and pixels(page,'#plot')!=raw_labels
        page.select_option('#plotInk','density')
        assert pixels(page,'#plot')==raw_labels and len(v.get_selection())==510
        page.uncheck('#plotRawTicks')
        fitted=pixels(page,'#plot')
        assert fitted!=raw_labels and not page.is_checked('#gateRawTicks')
        page.click('#plotFit')
        page.locator('#plotFit[aria-pressed="false"]').wait_for(state='visible')
        full=pixels(page,'#plot')
        assert fitted!=full
        page.select_option('#plotScale','raw')
        page.locator('#plotFit').wait_for(state='hidden')
        assert full!=pixels(page,'#plot')
        page.select_option('#plotScale','ln')
        page.locator('#plotTools small').filter(has_text='10,976 plotted').wait_for()
        assert 'positive X and Y only' in page.inner_text('#plotTools small')
        assert len(v.get_selection())==510 and not errors,errors
        state=v.state()
        assert state['gates']==RULES and state['channels']==original['channels']
        assert state['dataset']['gateCounts'][BOTH]['positive']==510
        check_cycif_fit(page)
        assert v.state()['gates'] == RULES and len(v.get_selection()) == 510 and not errors, errors
        print(story.name,'passed CD45 × FOXP3 CyCIF Fit / Full with 36 hidden outliers and 10,991 cells counted')
        page.close()
        print(story.name,'passed Jet density, log axes, fit, grayscale X/Y, locked reference, filters and restored mix')


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--disable-gpu'])
        for low_res in (True,False):
            test_story(browser,low_res)
        browser.close()
