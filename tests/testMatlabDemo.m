function testMatlabDemo
    % The workflow starts matlab_demo_browser.py before this function.
    folder = fullfile(getenv('RUNNER_TEMP'), 'matlab-demo');
    csv = fullfile('demo', 'quantification.csv');
    original = fileread(csv);
    try
        app = mosaicDemo('OpenBrowser', false, 'OnLaunch', @(v) launch(folder, v.URL));
        cleanup = onCleanup(@() app.close());
        cells = app.cells;
        checkCounts(cells, [10991 2198 5907 510]);
        assert(all(ismember({'CD45_percentile','UMAP1','UMAP2','Cluster'}, ...
                            cells.Properties.VariableNames)));
        state = app.viewer.state();
        assert(state.dataset.rows == height(cells) && numel(state.dataset.rois) == 4);
        assert(all(state.dataset.scale == 4));
        assert(ismember('CD45_percentile', state.dataset.columns));

        assert(isempty(app.viewer.getSelection()));
        checkGate(app.apply(1500, 1500), cells, 1500);
        checkGate(app.apply(2000, 1500), cells, 2000);
        checkGate(app.apply(1500, 1500), cells, 1500);
        capture(app.figure, folder, 'gate.png');

        signal(folder, 'select-roi');
        waitFor(folder, @() numel(app.viewer.getSelection()) == 406);
        region = app.read();
        checkCounts(region, [406 306 97 43]);
        x = cells.X_centroid + 0.5;
        y = cells.Y_centroid + 0.5;
        inside = x >= 1065 & x <= 1435 & y >= 1235 & y <= 1505;
        assert(isequal(sort(region.CellID), sort(cells.CellID(inside))));
        capture(app.figure, folder, 'roi.png');
        app.zoom();
        zoomed = app.viewer.state();
        assert(zoomed.viewport(3) < zoomed.dataset.bounds(3));
        app.fit();
        assert(isequal(sort(double(app.viewer.getSelection())), sort(double(region.CellID))));

        signal(folder, 'select-union');
        waitFor(folder, @() numel(app.viewer.getSelection()) == 1492);
        combined = app.read();
        checkCounts(combined, [1492 673 746 165]);
        assert(all(ismember(region.CellID, combined.CellID)));
        capture(app.figure, folder, 'union.png');
        signal(folder, 'finish');
        waitFor(folder, @() isfile(fullfile(folder, 'done')));
        clear cleanup
        assert(~isgraphics(app.figure) && isempty(app.viewer.URL));
        assert(isequal(original, fileread(csv)), 'The source CSV changed.');
    catch err
        % MATLAB HTTP errors may include the private local session address.
        report = getReport(err, 'extended', 'hyperlinks', 'off');
        error('MosaicData:DemoTest', '%s', regexprep(report, 'http://127\.0\.0\.1:\S+', '[session]'));
    end
end

function launch(folder, url)
    % Publish the URL atomically inside the runner's private directory.
    temp = fullfile(folder, 'session.tmp');
    writelines(string(url), temp);
    movefile(temp, fullfile(folder, 'session'));
end

function signal(folder, name)
    writelines("ready", fullfile(folder, name));
end

function waitFor(folder, ready)
    started = tic;
    while ~ready()
        failure = fullfile(folder, 'error');
        if isfile(failure)
            error('MosaicData:BrowserTest', '%s', fileread(failure));
        end
        assert(toc(started) < 45, 'Chromium timed out waiting for %s.', func2str(ready));
        pause(0.1);
    end
end

function checkGate(selected, cells, cutoff)
    both = cells.CD45 >= cutoff & cells.ECAD >= 1500;
    assert(isequal(sort(selected.CellID), sort(cells.CellID(both))));
    fprintf('CD45 >= %g and ECAD >= 1500 selected %d cells.\n', cutoff, height(selected));
end

function checkCounts(rows, expected)
    assert(numel(unique(rows.CellID)) == height(rows));
    x = rows.CD45 >= 1500;
    y = rows.ECAD >= 1500;
    counts = [height(rows) nnz(x) nnz(y) nnz(x & y)];
    fprintf('Total %d, CD45+ %d, ECAD+ %d, both %d.\n', counts);
    assert(isequal(counts, expected));
end

function capture(fig, folder, name)
    % exportapp includes the controls on standard figures from R2025a.
    drawnow;
    exportapp(fig, fullfile(folder, name));
end
