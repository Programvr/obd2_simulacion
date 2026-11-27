%% validate_local.m
% Validacion LOCAL del OBDReplay.fmu SIN Simulink.
%
% Hace lo mismo que el modelo .slx pero solo con MATLAB base:
%   1) Simula el FMU real via fmpy (backend UniFMU + Python del venv)
%   2) Compara contra la telemetria registrada (obd_ref.mat)
%   3) MAPE y Pearson R por PID -> numeros de la Tabla 4
%   4) Rejilla 3x3 con ref (gris) vs twin (azul) -> la figura tipo Scope
%
% REQUISITO (una vez por sesion de MATLAB, ANTES de cualquier py.*):
%   pyenv('Version','C:\Repositorio_code\captura_datos_mazda_bt50\.venv\Scripts\python.exe')
% Si MATLAB ya cargo otro Python en la sesion, reinicia MATLAB primero.

clear; clc;

FMU = 'C:\Repositorio_code\obd2_simulacion\OBDReplay.fmu';
MAT = 'C:\Users\Marlon Valbuena\Downloads\obd_ref.mat';   % o el obd_ref.mat
                                                       % de prepare_validation_data

%% 1) Datos de referencia (telemetria real de la ECU)
S = load(MAT);          % obd_ref [t | 8 PIDs], stop_time, pid_names
fprintf('Log: %d muestras | ventana 0-%.1f s\n', ...
        size(S.obd_ref,1), S.stop_time);

%% 2) Simular el FMU (FMI 2.0 Co-Simulation, backend UniFMU)
step = 0.5;
fprintf('Simulando FMU (%d pasos de %.1f s)...\n', ...
        round(S.stop_time/step), step);
res = py.fmpy.simulate_fmu(FMU, ...
    pyargs('stop_time', S.stop_time, 'step_size', step));

%% 3) numpy record array -> matriz MATLAB
rows = cell(res.tolist());
m    = cellfun(@(r) cell2mat(cell(r)), rows, 'UniformOutput', false);
m    = vertcat(m{:});
names = cellfun(@char, cell(res.dtype.names), 'UniformOutput', false);
ct    = strcmp(names, 'time');
t     = m(:, ct);
Y     = m(:, ~ct);
sig   = names(~ct);

%% 4) MAPE + Pearson R por PID (ref = interpolacion del log en t_sim)
fprintf('\n%-28s %8s %10s\n', 'PID', 'MAPE%', 'Pearson R');
fprintf('%s\n', repmat('-', 1, 50));
resultados = zeros(numel(sig), 2);
for k = 1:numel(sig)
    j = find(strcmp(S.pid_names, sig{k}), 1);      % columna en obd_ref
    if isempty(j), continue, end
    ref = interp1(S.obd_ref(:,1), S.obd_ref(:, j+1), t);
    fmu = Y(:, k);
    err = abs(fmu - ref);
    e   = max(max(abs(ref)) * 0.01, 1e-9);
    mk  = abs(ref) > e;
    mape = mean(err(mk) ./ abs(ref(mk))) * 100;
    rc   = corrcoef(fmu, ref);   % base MATLAB (corr pide toolbox)
    R    = rc(1, 2);
    resultados(k,:) = [mape, R];
    fprintf('%-28s %8.2f %10.4f\n', sig{k}, mape, R);
end
fprintf('Target R4: MAPE < 15%% | R > 0.85\n');

%% 5) Rejilla 3x3: referencia (gris) vs twin FMU (azul)
%    Es el equivalente a la captura del Scope del .slx.
figure('Name', 'OBDReplay FMU vs logged ECU telemetry', ...
       'Position', [60 60 1250 800]);
for k = 1:numel(sig)
    j = find(strcmp(S.pid_names, sig{k}), 1);
    subplot(3, 3, k); hold on;
    plot(S.obd_ref(:,1), S.obd_ref(:, j+1), '-', ...
         'Color', [0.6 0.6 0.6], 'LineWidth', 1);
    plot(t, Y(:, k), 'b-', 'LineWidth', 1.2);
    title(sig{k}, 'Interpreter', 'none');
    grid on; xlim([0 S.stop_time]);
    if k > 6, xlabel('Tiempo (s)'); end
end
legend({'ECU log', 'FMU replay'}, 'Location', 'southeast');
