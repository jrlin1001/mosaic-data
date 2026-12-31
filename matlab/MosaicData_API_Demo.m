%% Exemplar-001 | Run this script from desktop MATLAB with the browser visible.
% Run the full script. At each prompt switch back to the Command Window.
% The example keeps v and selected in the workspace. Run v.close() to stop.
if exist('mosaicDemoOwner','var') && isa(mosaicDemoOwner,'mosaicData') && isvalid(mosaicDemoOwner)
    mosaicDemoOwner.close();
end
root = fileparts(fileparts(mfilename('fullpath')));
demo = fullfile(root,'demo');
story = fullfile(demo,'Exemplar-001-4x-ROIs.html');
if ~isfile(story)
    % Build just the annotated copy, leaving the CSV and GeoJSON untouched.
    oldFolder = pwd;
    cd(root)
    restoreFolder = onCleanup(@() cd(oldFolder));
    pyExe = 'python3';
    if ispc
        pyExe = 'python';
        if isfile(fullfile('runtime','python.exe'))
            pyExe = fullfile('runtime','python.exe');
        end
    end
    [status,msg] = system([pyExe ' -c "import runpy; runpy.run_path(''tools/demo_rois.py'')[''write_story'']()"']);
    clear restoreFolder
    assert(status==0,'Could not build the ROI preview. %s',msg)
end
cells = readtable(fullfile(demo,'quantification.csv'));
embedding = readtable(fullfile(demo,'Exemplar-001-umap.csv'));
assert(numel(unique(cells.CellID))==height(cells) && ...
    isequal(sort(cells.CellID),sort(embedding.CellID)),'Check CellID values.')
cells = join(cells,embedding,'Keys','CellID');
cells.LogCD45 = log1p(cells.CD45);
v = mosaicData(story,'Mask',fullfile(demo,'cell.ome.tif'), ...
    'Nuclei',fullfile(demo,'nuclei.ome.tif'),'Table',cells, ...
    'IdColumn','CellID','ColorBy','LogCD45');
mosaicDemoOwner = v;
initial = waitForViewer(v);
ds = initial.dataset;
assert(ds.rows==height(cells) && numel(ds.rois)==4,'Check the demo files.')

%% Locate a single row on the tissue
channels = {'DNA_6','CD45','ECAD'};
v.command('group','Tissue','channels',channels,'ids',2221,'zoomTo',2221);
waitForViewer(v);
disp(cells(cells.CellID==2221,{'CellID','CD45','ECAD'}))
input('Inspect cell 2221 in the viewer. Press Enter here to gate the slide. ','s');

%% Compare the browser selection with the raw measurements
cut = 1500; % Example only. Change and rerun to explore other thresholds.
x = struct('marker','CD45','threshold',cut);
y = struct('marker','ECAD','threshold',cut);
xy = struct('pair',{{'CD45','ECAD'}});
v.command('group','Tissue','channels',channels,'viewport',ds.bounds(:)', ...
    'gates',{x,y,xy},'selectGate','CD45pECADp');
checkDemo(v,ds);
both = cells.CD45 >= cut & cells.ECAD >= cut;
assert(isequal(sort(double(v.getSelection())),sort(cells.CellID(both))), ...
    'The viewer and MATLAB selected different IDs.')
fprintf('Exact ID match. %d of %d cells pass both gates (%.1f%%).\n', ...
    nnz(both),height(cells),100*mean(both));

%% Read a region back into MATLAB (repeat this section for other selections)
input('Open the ROI arrow and click 406 cells beside CD45-rich field. Then press Enter here. ','s');
checkDemo(v,ds);
ids = double(v.getSelection());
chosen = ismember(cells.CellID,ids);
assert(any(chosen) && nnz(chosen)==numel(ids),'Select a nonempty region in the demo.')
selected = cells(chosen,:);
selected.BothPositive = both(chosen);
fprintf('%d of %d selected cells pass both original gates (%.1f%%).\n', ...
    nnz(selected.BothPositive),height(selected),100*mean(selected.BothPositive));
figure('Name','Exemplar-001 | Selected cells in rose','Color','w');
tiledlayout(1,3,'TileSpacing','compact')
nexttile
showCells(cells.CD45,cells.ECAD,chosen)
xline(cut,'--'); yline(cut,'--'); xlabel('CD45'); ylabel('ECAD')
nexttile
showCells(cells.X_centroid,cells.Y_centroid,chosen)
axis equal tight; set(gca,'YDir','reverse'); title('Tissue')
nexttile
showCells(cells.UMAP1,cells.UMAP2,chosen)
xlabel('UMAP1'); ylabel('UMAP2')
% Optional: choose a new filename before exporting.
% writetable(selected,'Exemplar-001-selected.csv')
% v.close()

function showCells(x,y,chosen)
scatter(x,y,4,[.72 .77 .82],'filled'); hold on
scatter(x(chosen),y(chosen),8,[.86 .14 .34],'filled')
end

function checkDemo(v,ds)
s = waitForViewer(v);
assert(strcmp(s.dataset.title,ds.title) && s.dataset.rows==ds.rows && ...
    strcmp(s.dataset.idColumn,'CellID'),'Slide changed. Restart the demo.')
end

function s = waitForViewer(v)
started = tic;
while toc(started)<90
    s = v.state();
    if s.applied>=s.revision
        if ~isempty(s.error), error('Viewer error. %s',s.error), end
        if s.ready, return, end
    end
    pause(0.2)
end
error('Keep the viewer tab open and active, then rerun the demo.')
end
