% From the project root, run addpath('matlab') and then exampleGates.
demo = fullfile(fileparts(fileparts(mfilename('fullpath'))), 'demo', 'synthetic');
v = mosaicData(fullfile(demo, 'story.html'), 'Mask', fullfile(demo, 'cell.tif'), ...
    'Nuclei', fullfile(demo, 'nuclei.tif'), 'Table', fullfile(demo, 'cells.csv'), ...
    'IdColumn', 'CellID');
gates = struct('marker', {'CD3', 'CD8'}, 'threshold', {0.5, 0.5});
v.command('group', 'T cells', 'linkGroup', true, 'gates', gates, 'colorBy', '@group/gates');
input('When both gates appear, press Enter to select CD3-positive cells. ', 's');
v.command('selectGate', 'CD3p');
disp('After the selection appears, run numel(v.getSelection()) to count it. Use v.close() when done.')
