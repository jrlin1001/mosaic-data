classdef mosaicData < handle
    %MOSAICDATA Launch a local Mosaic Data viewer and exchange label IDs.
    %   v = mosaicData(story, 'Mask', labels, 'Table', cells, ...
    %       'IdColumn', 'CellID', 'ColorBy', 'CD45');
    %   v.select([1 7 11]); v.colorBy('ECAD');
    %   ids = v.getSelection();  % uint32 column of IDs in the viewer
    %   v.close();
    %
    %   story is a local Mosaic story or supported image path. Mask accepts
    %   a filename or a 2-D matrix, as does Nuclei. Table accepts a filename
    %   or MATLAB table. v = mosaicData.attach(url) controls an existing viewer.
    %   Bounds is [x y width height] in zero-based full-mask pixels.
    %   Python is an executable name or path. OpenBrowser defaults to true.
    %   Keep the handle alive for the lifetime of the browser session.

    properties (SetAccess = private, Transient)
        URL = ''
    end

    properties (Access = private, Transient)
        Worker = []
        Folder = ''
    end

    methods (Static)
        function obj = attach(url)
            % Connect to another session. Closing this handle detaches it.
            obj = mosaicData(checkedURL(url));
        end
    end

    methods
        function obj = mosaicData(story, varargin)
            if ~usejava('jvm')
                error('MosaicData:JVM', 'Start MATLAB with Java enabled.');
            end
            if nargin == 1 && isText(story) && startsWith(story, 'http://')
                obj.URL = checkedURL(story);
                obj.state();
                return
            end
            root = fileparts(fileparts(mfilename('fullpath')));
            python = 'python3';
            if ispc
                python = fullfile(root, 'runtime', 'python.exe');
                if ~isfile(python)
                    python = 'python';
                end
            end
            p = inputParser;
            p.PartialMatching = false;
            addParameter(p, 'Mask', '');
            addParameter(p, 'Nuclei', '');
            addParameter(p, 'Table', '');
            addParameter(p, 'Bounds', []);
            addParameter(p, 'IdColumn', '', @isText);
            addParameter(p, 'ColorBy', '', @isText);
            addParameter(p, 'Python', python, @isText);
            addParameter(p, 'OpenBrowser', true, @(v) islogical(v) && isscalar(v));
            parse(p, varargin{:});
            o = p.Results;
            config = struct('story', localFile(story), 'mask', '', 'table', '', ...
                'idColumn', char(o.IdColumn), 'colorBy', char(o.ColorBy));
            if ~isempty(o.Bounds)
                validateattributes(o.Bounds, {'numeric'}, ...
                    {'vector','numel',4,'real','finite','integer','nonnegative'});
                if any(o.Bounds(3:4) == 0)
                    error('MosaicData:Bounds', 'Width and height must be positive.');
                end
                config.bounds = double(o.Bounds(:).');
            end
            bridge = localFile(fullfile(root, 'bridge.py'));
            % An atomic directory creation keeps each session's files separate.
            attrs = javaArray('java.nio.file.attribute.FileAttribute', 0);
            temp = java.nio.file.Files.createTempDirectory('mosaic-data-', attrs);
            obj.Folder = char(temp.toString());
            try
                for name = {'Mask', 'Nuclei'}
                    data = o.(name{1});
                    key = lower(name{1});
                    if isnumeric(data) || islogical(data)
                        config.(key) = fullfile(obj.Folder, [key '.tif']);
                        writeLabels(config.(key), data);
                    elseif ~isBlank(data)
                        config.(key) = localFile(data);
                    end
                end
                if istable(o.Table)
                    config.table = fullfile(obj.Folder, 'cells.csv');
                    writetable(o.Table, config.table, 'Encoding', 'UTF-8');
                elseif ~isBlank(o.Table)
                    config.table = localFile(o.Table);
                end
                configFile = fullfile(obj.Folder, 'config.json');
                readyFile = fullfile(obj.Folder, 'ready.json');
                logFile = fullfile(obj.Folder, 'bridge.log');
                writeConfig(configFile, config);
                args = {char(o.Python), bridge, '--config', configFile, '--ready', readyFile};
                list = java.util.ArrayList();
                for k = 1:numel(args)
                    list.add(java.lang.String(args{k}));
                end
                builder = java.lang.ProcessBuilder(list);
                builder.redirectErrorStream(true);
                builder.redirectOutput(java.io.File(logFile));
                try
                    obj.Worker = builder.start();
                catch err
                    error('MosaicData:Python', ...
                        'Could not start %s. Set ''Python'' to the executable path. %s', ...
                        char(o.Python), err.message);
                end
                obj.URL = waitForBridge(obj.Worker, readyFile, logFile);
            catch err
                obj.close();
                rethrow(err);
            end
            if o.OpenBrowser
                obj.open();
            end
        end

        function open(obj)
            % Open or reopen this session in the default system browser.
            obj.checkRunning();
            try
                status = web(obj.URL, '-browser');
            catch
                status = 1;
            end
            if status ~= 0
                warning('MosaicData:Browser', 'Open the session URL in your browser using the URL property.');
            end
        end

        function ids = getSelection(obj)
            % Read the latest selection from any connected client.
            obj.checkRunning();
            data = webread([obj.URL 'selection'], weboptions('ContentType','json','Timeout',5));
            ids = checkedIds(data.ids);
        end

        function data = state(obj)
            % Compare data.applied with data.revision and check data.error.
            obj.checkRunning();
            data = webread([obj.URL 'state'], weboptions('ContentType','json','Timeout',5));
        end

        function result = command(obj, varargin)
            % Send several changes at once using the bridge's field names.
            if isempty(varargin) || mod(numel(varargin), 2)
                error('MosaicData:Command', 'Supply name and value pairs.');
            end
            payload = struct();
            for k = 1:2:numel(varargin)
                field = char(varargin{k});
                value = varargin{k+1};
                switch field
                    case {'ids','zoomTo'}
                        ids = unique(checkedIds(value), 'stable');
                        % Ensure one ID is encoded as an array too.
                        value = num2cell(double(ids(:).'));
                    case 'channels'
                        names = string(value);
                        value = cellstr(names(:).');
                    case 'gates'
                        % A scalar struct normally encodes as a single object.
                        % Always send an array, even for one gate.
                        if isstruct(value)
                            value = arrayfun(@(s) s, reshape(value, 1, []), 'UniformOutput', false);
                        elseif isnumeric(value) && isempty(value)
                            value = {};
                        elseif iscell(value) && all(cellfun(@(s) isstruct(s) && isscalar(s), value(:)))
                            value = value(:).';
                        else
                            error('MosaicData:Gates', 'Supply gate structs or [] to clear the gates.');
                        end
                    case {'colorBy','mask','mode','opacity','viewport','visible','imageOnly', ...
                          'waypoint','group','linkGroup','selectGate'}
                        % The bridge validates the requested display values.
                    otherwise
                        error('MosaicData:Command', 'Unknown command field %s.', field);
                end
                payload.(field) = value;
            end
            obj.checkRunning();
            result = postJSON([obj.URL 'command'], payload);
        end

        function result = select(obj, ids)
            % Replace the selection asynchronously. An empty array clears it.
            result = obj.command('ids', ids);
        end

        function result = zoomTo(obj, ids)
            result = obj.command('zoomTo', ids);
        end

        function result = setGates(obj, gates)
            % Replace all gates. Pass [] to clear them.
            result = obj.command('gates', gates);
        end

        function result = selectGate(obj, output)
            % Select a gate once, for example CD45p or CD45p=0.
            result = obj.command('selectGate', output);
        end

        function result = updateTable(obj, data)
            % Replace data with a new CSV or MATLAB table using the same IDs.
            obj.checkRunning();
            if istable(data)
                path = [tempname '.csv'];
                cleanup = onCleanup(@() removeTemporaryFile(path));
                writetable(data, path, 'Encoding', 'UTF-8');
            else
                path = localFile(data);
            end
            fid = fopen(path, 'rb');
            if fid < 0
                error('MosaicData:Read', 'Cannot read the CSV file.');
            end
            reader = onCleanup(@() fclose(fid));
            csv = native2unicode(fread(fid, Inf, '*uint8').', 'UTF-8');
            clear reader
            result = postJSON([obj.URL 'table'], struct('csv', csv));
        end

        function result = colorBy(obj, column)
            % Request the exact column name in the loaded table.
            if ~isText(column) || isBlank(column)
                error('MosaicData:Column', 'Specify a table column name.');
            end
            result = obj.command('colorBy', char(column));
        end

        function close(obj)
            % Stop only this session's process and remove its temporary files.
            if ~isempty(obj.Worker) && obj.Worker.isAlive()
                if ~isempty(obj.URL)
                    try
                        postJSON([obj.URL 'close'], struct());
                    catch
                        % The process can exit before returning an HTTP response.
                    end
                    started = tic;
                    while obj.Worker.isAlive() && toc(started) < 2
                        pause(0.05);
                    end
                end
                if obj.Worker.isAlive()
                    obj.Worker.destroyForcibly();
                    obj.Worker.waitFor();
                end
            end
            obj.Worker = [];
            obj.URL = '';
            if ~isempty(obj.Folder) && isfolder(obj.Folder)
                [removed, msg] = rmdir(obj.Folder, 's');
                if ~removed
                    warning('MosaicData:Cleanup', 'Remove temporary folder %s. %s', obj.Folder, msg);
                    return
                end
            end
            obj.Folder = '';
        end

        function delete(obj)
            obj.close();
        end
    end

    methods (Access = private)
        function checkRunning(obj)
            if isempty(obj.URL) || (~isempty(obj.Worker) && ~obj.Worker.isAlive())
                error('MosaicData:Closed', 'This Mosaic Data session is closed.');
            end
        end
    end
end

function tf = isText(v)
    tf = (ischar(v) && (isrow(v) || isempty(v))) || ...
         (isstring(v) && isscalar(v) && ~ismissing(v));
end

function tf = isBlank(v)
    tf = isText(v) && isempty(char(v));
end

function path = localFile(name)
    if ~isText(name) || isBlank(name)
        error('MosaicData:Path', 'Expected a local file path.');
    end
    file = java.io.File(char(name));
    if ~file.isAbsolute()
        file = java.io.File(pwd, char(name));
    end
    path = char(file.getCanonicalPath());
    if ~isfile(path)
        error('MosaicData:Missing', 'File does not exist. %s', path);
    end
end

function ids = checkedIds(value)
    if ~isnumeric(value) || ~isreal(value) || (~isempty(value) && ~isvector(value))
        error('MosaicData:Ids', 'Expected a vector of positive integer label IDs.');
    end
    ids = double(value(:));
    if any(~isfinite(ids) | ids ~= floor(ids) | ids < 1 | ids > 4294967295)
        error('MosaicData:Ids', 'Label IDs must be integers from 1 to 4294967295.');
    end
    ids = uint32(ids);
end

function writeLabels(path, labels)
    if ~ismatrix(labels) || isempty(labels) || ~isreal(labels) || issparse(labels)
        error('MosaicData:Mask', 'Expected a nonempty real, full 2-D label matrix.');
    end
    [h, w] = size(labels);
    mode = 'w';
    if 4*numel(labels) >= 3.9e9
        mode = 'w8';
    end
    t = Tiff(path, mode);
    cleanup = onCleanup(@() close(t));
    rows = min(h, max(1, floor(262144/w)));
    tags = struct('ImageLength',h, 'ImageWidth',w, 'RowsPerStrip',rows, ...
        'Photometric',Tiff.Photometric.MinIsBlack, 'SamplesPerPixel',1, ...
        'BitsPerSample',32, 'SampleFormat',Tiff.SampleFormat.UInt, ...
        'PlanarConfiguration',Tiff.PlanarConfiguration.Chunky, ...
        'Compression',Tiff.Compression.None);
    setTag(t, tags);
    for first = 1:rows:h
        block = double(labels(first:min(first+rows-1,h), :));
        v = block(:);
        if any(~isfinite(v) | v ~= floor(v) | v < 0 | v > 4294967295)
            error('MosaicData:Mask', 'Labels must be integers from 0 to 4294967295.');
        end
        writeEncodedStrip(t, 1+(first-1)/rows, uint32(block));
    end
end

function writeConfig(path, config)
    [fid, msg] = fopen(path, 'wb');
    if fid < 0
        error('MosaicData:Write', '%s', msg);
    end
    cleanup = onCleanup(@() fclose(fid));
    bytes = unicode2native(jsonencode(config), 'UTF-8');
    if fwrite(fid, bytes, 'uint8') ~= numel(bytes)
        error('MosaicData:Write', 'Could not finish writing the session configuration.');
    end
end

function url = waitForBridge(worker, path, logFile)
    started = tic;
    while ~isfile(path) && worker.isAlive() && toc(started) < 30
        pause(0.05);
    end
    if ~isfile(path)
        error('MosaicData:Start', ...
            'The bridge did not start. Check your Python executable. %s', fileread(logFile));
    end
    info = jsondecode(fileread(path));
    if isfield(info, 'error')
        error('MosaicData:Start', '%s', info.error);
    end
    url = checkedURL(info.url);
end

function removeTemporaryFile(path)
    if isfile(path)
        delete(path);
    end
end

function url = checkedURL(url)
    url = [regexprep(char(url), '/+$', '') '/'];
    if isempty(regexp(url, '^http://127\.0\.0\.1:[0-9]+/[A-Za-z0-9_-]+/$', 'once'))
        error('MosaicData:Start', 'Expected a loopback session URL.');
    end
end

function result = postJSON(url, payload)
    options = weboptions('MediaType','application/json', 'Timeout',30, 'RequestMethod','post');
    result = webwrite(url, jsonencode(payload), options);
end
