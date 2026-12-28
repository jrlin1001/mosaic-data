"""Run python -i python/example.py from the project root for an interactive session."""
from pathlib import Path
import sys

from mosaicdata import Viewer


def example():
    demo = Path(__file__).resolve().parents[1] / 'demo'
    story = demo / 'Exemplar-001.html'
    if not story.is_file():
        story = demo / 'Exemplar-001-4x.html'
    return Viewer(
        story,
        mask=demo / 'cell.ome.tif',
        nuclei=demo / 'nuclei.ome.tif',
        table=demo / 'quantification.csv',
        id_column='CellID', color_by='CD45',
    )


if __name__ == '__main__':
    v = example()
    if sys.flags.interactive:
        print("Select a cell in the browser, then run v.get_selection(). Use v.close() to finish.")
    else:
        try:
            input("Select cells in the browser. Press Enter here to read the IDs and close. ")
            print("Selected cells", v.get_selection())
        finally:
            v.close()
