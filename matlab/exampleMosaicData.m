% Run this script to open the bundled example in your default browser.
demoFolder = fullfile(fileparts(fileparts(mfilename('fullpath'))), 'demo');
cellData = readtable(fullfile(demoFolder, 'quantification.csv'));
viewSession = mosaicData(fullfile(demoFolder, 'Exemplar-001.html'), ...
    'Mask', fullfile(demoFolder, 'cell.ome.tif'), ...
    'Nuclei', fullfile(demoFolder, 'nuclei.ome.tif'), ...
    'Table', cellData, 'IdColumn', 'CellID', 'ColorBy', 'CD45');

% After the overlay appears, run these lines individually in the Command Window.
% viewSession.colorBy('ECAD')
% viewSession.select(cellData.CellID(1:3))
% viewSession.zoomTo(cellData.CellID(1:3))
% viewSession.command('mask', 'nucleus', 'mode', 'outline', 'opacity', 0.9)
% cellData.LogCD45 = log1p(cellData.CD45);
% viewSession.updateTable(cellData)
% viewSession.colorBy('LogCD45')
% Click a labeled cell in the browser, then read its row below.
% ids = viewSession.getSelection()
% cellData(ismember(cellData.CellID, double(ids)), :)
% viewSession.select([])
% viewSession.close()
