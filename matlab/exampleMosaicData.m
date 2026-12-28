% Run this script to open the bundled example in your default browser.
demoFolder = fullfile(fileparts(fileparts(mfilename('fullpath'))), 'demo');
cellData = readtable(fullfile(demoFolder, 'quantification.csv'));
demoStory = fullfile(demoFolder, 'Exemplar-001.html');
if ~isfile(demoStory)
    demoStory = fullfile(demoFolder, 'Exemplar-001-4x.html');
end
viewSession = mosaicData(demoStory, ...
    'Mask', fullfile(demoFolder, 'cell.ome.tif'), ...
    'Nuclei', fullfile(demoFolder, 'nuclei.ome.tif'), ...
    'Table', cellData, 'IdColumn', 'CellID', 'ColorBy', 'CD45');

% After the overlay appears, run these lines individually in the Command Window.
% viewSession.colorBy('ECAD')
% viewSession.select(cellData.CellID(1:3))
% viewSession.zoomTo(cellData.CellID(1:3))
% viewSession.command('mask', 'nucleus', 'mode', 'outline', 'opacity', 0.9)
% gate = struct('marker', 'CD45', 'threshold', 1500);
% viewSession.command('group', 'Lymphocytes', 'linkGroup', true, 'gates', gate, 'selectGate', 'CD45p')
% viewSession.selectGate('CD45p=0')
% cellData.LogCD45 = log1p(cellData.CD45);
% viewSession.updateTable(cellData)
% viewSession.colorBy('LogCD45')
% Click a labeled cell in the browser, then read its row below.
% ids = viewSession.getSelection()
% cellData(ismember(cellData.CellID, double(ids)), :)
% viewSession.select([])
% viewSession.close()
