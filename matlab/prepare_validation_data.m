function prepare_validation_data(csv_path)
% PREPARE_VALIDATION_DATA  Telemetria registrada -> entrada From Workspace.
%
%   prepare_validation_data                    % busca el CSV solo (local)
%   prepare_validation_data('obd_2026....csv') % ruta del CSV en Drive
%
% Genera obd_ref.mat junto a este script con:
%   obd_ref    : matriz Nx9 [t | 8 PIDs en orden alfabetico del FMU]
%   stop_time  : duracion del log (s) -> usar en Stop Time del modelo
%   pid_names  : cell 1x8 con el nombre de cada columna
%
% Funciona igual en MATLAB Online: subir el obd_*.csv a MATLAB Drive y
% pasar su ruta (o usar el modo automatico si esta en ../data).

if nargin < 1 || isempty(csv_path)
    here = fileparts(mfilename('fullpath'));
    d = dir(fullfile(here, '..', 'data', 'obd_2*.csv'));
    if isempty(d)
        error('Sin CSV: pasa la ruta al obd_*.csv subido a Drive.');
    end
    [~, i] = max([d.datenum]);
    csv_path = fullfile(d(i).folder, d(i).name);
end
fprintf('CSV origen: %s\n', csv_path);

%% 2) Leer y convertir timestamp a segundos relativos
T = readtable(csv_path, 'PreserveVariableNames', true);
t_raw = datetime(T.timestamp, 'InputFormat', 'yyyy-MM-dd HH:mm:ss.SSSSSS');
t  = seconds(t_raw - t_raw(1));
X  = T{:, 2:end};                 % columnas PID en orden alfabetico
pid_names = T.Properties.VariableNames(2:end);
fprintf('Muestras: %d | ventana: 0 - %.1f s | PIDs: %d\n', ...
        numel(t), t(end), numel(pid_names));

%% 3) Rellenar huecos de captura (dropouts BLE)
%    Interpolacion lineal para que la referencia sea la senal continua
%    estimada; bordes con valor constante mas cercano.
X = fillmissing(X, 'linear', 'EndValues', 'nearest');

%% 4) Matriz [tiempo | senales] para el bloque From Workspace
obd_ref  = [t, X];
stop_time = t(end);

mat_path = fullfile(fileparts(mfilename('fullpath')), 'obd_ref.mat');
save(mat_path, 'obd_ref', 'stop_time', 'pid_names');
fprintf('OK: %s\n', mat_path);
fprintf('En Simulink: Stop Time = %.4f | columnas = %s\n', ...
        stop_time, strjoin(pid_names, ', '));
end
