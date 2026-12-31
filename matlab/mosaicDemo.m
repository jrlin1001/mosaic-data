function app = mosaicDemo(varargin)
%MOSAICDEMO Explore Exemplar-001 in desktop MATLAB and a local Mosaic Data tab.
%   app = mosaicDemo;                    % or mosaicDemo('Python', executable)
%   positive = app.apply(1500,1500);     % raw CD45 and ECAD, inclusive
%   % Select a region or cells in the browser, then refresh the three plots.
%   selected = app.read();
%   app.zoom(); app.fit(); app.close();
%
% The demo uses a temporary table. No gate calls are written to the source CSV.

root = fileparts(fileparts(mfilename('fullpath')));
folder = fullfile(root,'demo');
python = 'python3';
if ispc
    python = fullfile(root,'runtime','python.exe');
    if ~isfile(python), python = 'python'; end
end
p = inputParser;
addParameter(p,'Python',python);
addParameter(p,'OpenBrowser',true);
addParameter(p,'OnLaunch',[]);  % Optional browser launcher for automated tests
parse(p,varargin{:});
o = p.Results;
story = fullfile(folder,'Exemplar-001-4x-ROIs.html');
if ~isfile(story)
    prepareStory(o.Python,fullfile(root,'tools','demo_rois.py'));
end

% Join by mask label, independent of row order. Average tied percentile ranks.
T = readtable(fullfile(folder,'quantification.csv'));
U = readtable(fullfile(folder,'Exemplar-001-umap.csv'));
[matched,loc] = ismember(T.CellID,U.CellID);
assert(all(matched) && height(T)==height(U) && numel(unique(T.CellID))==height(T), ...
    'The demo tables must have one row per matching CellID.');
T.UMAP1 = U.UMAP1(loc);
T.UMAP2 = U.UMAP2(loc);
T.Cluster = U.Cluster(loc,:);
[~,~,bin] = unique(T.CD45);
counts = accumarray(bin,1);
ranks = cumsum(counts) - (counts-1)/2;
T.CD45_percentile = 100*ranks(bin)/height(T);

v = mosaicData(story,'Mask',fullfile(folder,'cell.ome.tif'), ...
    'Nuclei',fullfile(folder,'nuclei.ome.tif'),'Table',T,'IdColumn','CellID', ...
    'ColorBy','CD45_percentile','OpenBrowser',o.OpenBrowser,'Python',o.Python);
fig = [];
cut = [1500 1500];
try
    if ~isempty(o.OnLaunch), o.OnLaunch(v); end
    state = waitForView(v,0);
    ds = state.dataset;
    fullView = reshape(ds.bounds,1,[]);
    checkSlide(state);
    fig = figure('Name','Mosaic Data   |   Exemplar-001','NumberTitle','off', ...
        'MenuBar','none','ToolBar','none','Color','w','Units','pixels', ...
        'Position',[50 80 1280 620],'CloseRequestFcn',@(~,~) stopDemo());
    movegui(fig,'center');
    label([.03 .895 .75 .07],'Exemplar-001   /   Linked cell selection',16);
    label([.03 .818 .12 .05],'CD45 >=',11);
    xEdit = control('edit',[.101 .82 .081 .06],'1500');
    label([.20 .818 .12 .05],'ECAD >=',11);
    yEdit = control('edit',[.269 .82 .081 .06],'1500');
    control('pushbutton',[.367 .82 .125 .06],'Apply gates',@(~,~) applyInputs());
    control('pushbutton',[.503 .82 .143 .06],'Read selection',@(~,~) readCells());
    control('pushbutton',[.657 .82 .134 .06],'Zoom to first',@(~,~) zoomFirst());
    control('pushbutton',[.802 .82 .11 .06],'Fit slide',@(~,~) fitSlide());
    status = label([.03 .715 .95 .066],'',12);
    ax = gobjects(1,3);
    points = gobjects(1,3);
    xy = {log(positive(T.CD45)),log(positive(T.ECAD)); ...
          T.X_centroid,T.Y_centroid; T.UMAP1,T.UMAP2};
    names = {'Marker intensities','Tissue centroids','Precomputed UMAP'};
    labels = {'ln(CD45)','ln(ECAD)';'X (mask pixels)','Y (mask pixels)';'UMAP 1','UMAP 2'};
    for k = 1:3
        a = axes('Parent',fig,'Position',[.065+.324*(k-1) .17 .246 .46], ...
            'Box','off','FontSize',10,'TickDir','out');
        ax(k) = a;
        hold(a,'on');
        scatter(a,xy{k,1},xy{k,2},7,[.61 .68 .76],'filled','MarkerFaceAlpha',.38);
        points(k) = scatter(a,NaN,NaN,12,[.83 .10 .31],'filled','MarkerFaceAlpha',.8);
        xlabel(a,labels{k,1}); ylabel(a,labels{k,2});
        title(a,names{k},'FontSize',12);
    end
    axis(ax(2),'equal');
    axis(ax(2),[0 ds.maskSize(1) 0 ds.maskSize(2)]);
    set(ax(2),'YDir','reverse');
    xLine = xline(ax(1),log(cut(1)),'--','Color',[.04 .48 .4]);
    yLine = yline(ax(1),log(cut(2)),'--','Color',[.7 .2 .28]);
    label([.03 .019 .95 .063], ...
        'Rose = selected cells    |    Raw cutoffs above    |    Log plot shows positive intensities only',10);
    readCells();
    app = struct('viewer',v,'cells',T,'figure',fig,'apply',@applyGates, ...
        'read',@readCells,'zoom',@zoomFirst,'fit',@fitSlide,'close',@stopDemo);
catch err
    stopDemo();
    rethrow(err)
end

    function h = label(pos,str,sz)
        h = uicontrol(fig,'Style','text','Units','normalized','Position',pos, ...
            'String',str,'HorizontalAlignment','left','FontSize',sz, ...
            'BackgroundColor','white','ForegroundColor',[.09 .18 .30]);
    end

    function h = control(style,pos,str,callback)
        h = uicontrol(fig,'Style',style,'Units','normalized','Position',pos, ...
            'String',str,'FontSize',11);
        if nargin==4, set(h,'Callback',callback); end
    end

    function checkSlide(s)
        d = s.dataset;
        assert(~d.browserFile && d.rows==height(T) && strcmp(d.idColumn,'CellID') ...
            && strcmp(d.title,ds.title) && isequal(d.maskSize,ds.maskSize), ...
            'The viewer dataset has changed. Close and restart mosaicDemo.');
    end

    function applyInputs()
        applyGates(str2double(xEdit.String),str2double(yEdit.String));
    end

    function cells = applyGates(cd45,ecad)
        validateattributes(cd45,{'numeric'},{'scalar','real','positive','finite'});
        validateattributes(ecad,{'numeric'},{'scalar','real','positive','finite'});
        checkSlide(v.state());
        x = struct('marker','CD45','threshold',cd45);
        y = struct('marker','ECAD','threshold',ecad);
        pair = struct('pair',{{'CD45','ECAD'}});
        change = v.command('group','Tissue','channels',{'DNA_6','CD45','ECAD'}, ...
            'linkGroup',false,'gates',{x,y,pair},'selectGate','CD45pECADp', ...
            'mask','cell','mode','both','visible',true,'imageOnly',false, ...
            'opacity',0.72,'colorBy','@group/gates','viewport',fullView);
        waitForView(v,change.revision);
        cut = double([cd45 ecad]);
        xEdit.String = num2str(cd45,15); yEdit.String = num2str(ecad,15);
        xLine.Value = log(cd45); yLine.Value = log(ecad);
        cells = readCells();
        expected = T.CellID(T.CD45>=cd45 & T.ECAD>=ecad);
        assert(isequal(sort(cells.CellID(:)),sort(expected(:))), ...
            'Selection differs from MATLAB. Apply again without changing the browser selection.');
    end

    function cells = readCells()
        checkSlide(v.state());
        ids = double(v.getSelection());
        [found,rows] = ismember(ids(:),T.CellID);
        assert(all(found),'Selection contains an unknown CellID.');
        cells = T(rows,:);
        for j = 1:3
            set(points(j),'XData',xy{j,1}(rows),'YData',xy{j,2}(rows));
        end
        both = T.CD45>=cut(1) & T.ECAD>=cut(2);
        if isempty(rows)
            summary = 'Select cells in Mosaic Data or apply gates';
        else
            summary = sprintf('%d selected    |    %d double positive (%.1f%%)', ...
                height(cells),sum(both(rows)),100*mean(both(rows)));
        end
        status.String = sprintf('%s    |    Slide %d / %d (%.1f%%) at MATLAB cutoffs', ...
            summary,sum(both),height(T),100*mean(both));
        drawnow
    end

    function zoomFirst()
        cells = readCells();
        if ~isempty(cells)
            change = v.zoomTo(cells.CellID(1));
            waitForView(v,change.revision);
        end
    end

    function fitSlide()
        checkSlide(v.state());
        change = v.command('viewport',fullView);
        waitForView(v,change.revision);
    end

    function stopDemo()
        if isgraphics(fig), delete(fig); end
        v.close();
    end
end

function x = positive(x)
x(x<=0) = NaN;
end

function s = waitForView(v,revision)
started = tic;
while toc(started)<90
    s = v.state();
    if s.applied>=revision
        if ~isempty(s.error), error('MosaicData:Viewer','%s',s.error); end
        if s.ready, return; end
    end
    pause(.15)
end
error('MosaicData:Timeout','The viewer did not respond. Keep the Mosaic Data tab open.');
end

function prepareStory(python,script)
% Build only the annotated preview, preserving the project CSV and GeoJSON.
args = {char(python),'-c','import runpy,sys; runpy.run_path(sys.argv[1])["write_story"]()',script};
list = java.util.ArrayList();
for i = 1:numel(args), list.add(java.lang.String(args{i})); end
builder = java.lang.ProcessBuilder(list);
builder.inheritIO();
try
    process = builder.start();
catch err
    error('MosaicData:Python','Set ''Python'' to a Python 3 executable. %s',err.message);
end
assert(process.waitFor()==0,'Cannot create the ROI preview. Check that demo/ is writable.');
end
