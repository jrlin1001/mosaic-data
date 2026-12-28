"""Run python python/example_gates.py from the project root."""
from pathlib import Path
from mosaicdata import Viewer

demo = Path(__file__).resolve().parents[1] / 'demo' / 'synthetic'
with Viewer(demo/'story.html', mask=demo/'cell.tif', nuclei=demo/'nuclei.tif',
            table=demo/'cells.csv', id_column='CellID') as v:
    gates = [{'marker': name, 'threshold': 0.5} for name in ('CD3', 'CD8')]
    v.command(group='T cells', linkGroup=True, gates=gates, colorBy='@group/gates')
    input('When both gates appear, press Enter to select CD3-positive cells. ')
    v.command(selectGate='CD3p')
    input('When the selection appears, press Enter to print the count and close. ')
    print(len(v.get_selection()), 'CD3-positive cells')
