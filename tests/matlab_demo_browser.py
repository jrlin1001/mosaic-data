"""Use the actual ROI buttons in the session started by testMatlabDemo.m."""
import os
from pathlib import Path
import time

from playwright.sync_api import sync_playwright


def wait_for(folder, name, timeout=120):
    deadline = time.monotonic() + timeout
    while not (folder / name).is_file():
        if time.monotonic() >= deadline:
            raise TimeoutError(name)
        time.sleep(0.1)
    return folder / name


def run(folder):
    stage = 'opening the MATLAB session'
    try:
        session = wait_for(folder, 'session', timeout=300)
        url = session.read_text().strip()
        session.unlink()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
            page = browser.new_page(viewport={'width': 1480, 'height': 920})
            errors = []
            page.on('pageerror', lambda exc: errors.append(exc))
            page.goto(url)

            stage = 'selecting the CD45-rich field'
            wait_for(folder, 'select-roi')
            page.click('#roiMenu')
            page.get_by_role('button', name='Select CD45-rich field', exact=True).click()

            stage = 'selecting the four checked regions'
            wait_for(folder, 'select-union')
            if not page.is_visible('#roiUnion'):
                page.click('#roiMenu')
            page.click('#roiUnion')
            wait_for(folder, 'finish')
            browser.close()
            assert not errors
        (folder / 'done').touch()
    except Exception as exc:
        # Playwright tracebacks and console messages can include the session URL.
        (folder / 'error').write_text(f'{type(exc).__name__} while {stage}')
        raise SystemExit(1) from None


if __name__ == '__main__':
    run(Path(os.environ['RUNNER_TEMP']) / 'matlab-demo')
