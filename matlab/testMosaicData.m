function testMosaicData(varargin)
    %TESTMOSAICDATA Verify the MATLAB client and local bridge without a tab.
    %   testMosaicData('Python', 'C:\Python312\python.exe')
    folder = tempname();
    mkdir(folder);
    cleanup = onCleanup(@() rmdir(folder, 's'));
    imageFile = fullfile(folder, 'field with spaces.png');
    imwrite(uint8([100 110 0; 0 0 255]), imageFile);
    L = uint32([9 9 0; 0 0 4294967295]);
    T = table(uint32([9; 4294967295]), [0.1; 12.4], ...
        'VariableNames', {'CellID', 'CD45'});
    args = [{'OpenBrowser', false}, varargin];
    v = mosaicData(imageFile, args{:}, 'Mask', L, 'Table', T, ...
        'IdColumn', 'CellID', 'ColorBy', 'CD45');
    finish = onCleanup(@() v.close());
    assert(isempty(v.getSelection()));
    mask = websave(fullfile(folder, 'test.tif'), [v.URL 'file/mask']);
    assert(isequal(imread(mask), L), 'Mask orientation or label values changed.');
    csv = websave(fullfile(folder, 'test.csv'), [v.URL 'file/table']);
    saved = readtable(csv);
    assert(isequal(double(saved.CellID), double(T.CellID)));
    assert(isequal(saved.CD45, T.CD45));
    other = mosaicData.attach(v.URL);
    v.select(9);
    assert(isequal(other.getSelection(), uint32(9)));
    gate = struct('marker', 'CD45', 'threshold', 0.5);
    other.command('group', 'Tissue', 'linkGroup', true, 'gates', gate, 'selectGate', 'CD45p');
    state = v.state();
    assert(strcmp(state.version, '1.7.0') && strcmp(state.group, 'Tissue') && state.linkGroup);
    assert(strcmp(state.gates(1).marker, 'CD45') && state.gates(1).threshold == 0.5);
    assert(~isfield(state, 'selectGate'));
    v.selectGate('CD45p=0');
    v.setGates([]);
    state = v.state();
    assert(isempty(state.gates) && isequal(v.getSelection(), uint32(9)));
    other.command('mode', 'fill', 'opacity', 0.4);
    other.close();
    v.colorBy('CD45');
    v.select([]);
    v.select(T.CellID);
    T.CD45(2) = 0.75;
    v.updateTable(T);
    assert(isequal(sort(v.getSelection()), T.CellID));
    % Emulate the browser reporting its selected IDs to the bridge.
    opts = weboptions('MediaType','application/json', 'Timeout',5);
    webwrite([v.URL 'selection'], '{"ids":[9,4294967295]}', opts);
    assert(isequal(sort(v.getSelection()), T.CellID));
    mustFail(@() v.select(0), 'MosaicData:Ids');
    mustFail(@() v.select(1.2), 'MosaicData:Ids');
    mustFail(@() v.select(4294967296), 'MosaicData:Ids');
    v.close();
    mustFail(@() v.getSelection(), 'MosaicData:Closed');
    mustFail(@() mosaicData(imageFile, args{:}, 'Mask', [0 NaN]), 'MosaicData:Mask');
    mustFail(@() mosaicData(imageFile, args{:}, 'Bounds', [1 2 3 0]), 'MosaicData:Bounds');
    disp('Mosaic Data MATLAB bridge checks passed.')
end

function mustFail(fn, identifier)
    try
        fn();
    catch err
        assert(strcmp(err.identifier, identifier), '%s', err.message);
        return
    end
    error('MosaicData:Test', 'Expected %s.', identifier);
end
