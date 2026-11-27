%% simulate_obd_replay.m
% Simula el FMU OBDReplay con fmpy (MATLAB -> Python) y grafica todas
% las senales en una cuadricula que se ajusta sola al numero de salidas.
%
% IMPORTANTE (una vez por sesion de MATLAB, ANTES de cualquier py.*):
%   pyenv('Version', 'C:\Repositorio_code\captura_datos_mazda_bt50\.venv\Scripts\python.exe')
% Ese venv tiene fmpy instalado. Si MATLAB ya cargo otro Python,
% reinicia MATLAB antes de ejecutar pyenv.

%% 1) Ruta del FMU (el que el dashboard copia a Descargas)
fmu_path = 'C:\Users\Marlon Valbuena\Downloads\OBDReplay.fmu';

stop_time = 60.0;   % segundos de simulacion
step_size = 0.01;   % paso del solver (s)

%% 2) Simular el FMU (FMI 2.0 Co-Simulation, backend UniFMU/Python)
result = py.fmpy.simulate_fmu(fmu_path, ...
    pyargs('stop_time', stop_time, 'step_size', step_size));

%% 3) Convertir el record array de numpy a matriz MATLAB
% result.tolist() devuelve una lista de tuplas Python; cada tupla es
% una fila con las columnas en el orden de result.dtype.names.
rows = cell(result.tolist());
res = cellfun(@(r) cell2mat(cell(r)), rows, 'UniformOutput', false);
res = vertcat(res{:});

%% 4) Nombres de senales; la columna de tiempo se localiza por nombre
nombres = cellfun(@char, cell(result.dtype.names), 'UniformOutput', false);
col_t   = find(strcmp(nombres, 'time'), 1);      % columna del tiempo
idx_sig = find(~strcmp(nombres, 'time'));         % columnas de senales
seniales = nombres(idx_sig);

%% 5) Cuadricula dinamica ~cuadrada segun el numero de senales
n = numel(seniales);
n_cols = ceil(sqrt(n));
n_rows = ceil(n / n_cols);

figure('Name', 'OBDReplay FMU', 'Position', [100 100 1200 800]);
for i = 1:n
    subplot(n_rows, n_cols, i);
    plot(res(:, col_t), res(:, idx_sig(i)), 'LineWidth', 1.5);
    title(seniales{i}, 'Interpreter', 'none');
    grid on;
    xlim([0 stop_time]);

    if i > (n_rows - 1) * n_cols
        xlabel('Tiempo (s)');
    end
    if mod(i - 1, n_cols) == 0
        ylabel('Valor');
    end
end
