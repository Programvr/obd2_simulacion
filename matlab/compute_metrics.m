function compute_metrics(sim_out, obd_ref, pid_names)
% COMPUTE_METRICS  MAPE y Pearson R del OBDReplay.fmu vs telemetria log.
%
% Uso (despues de simular el modelo):
%   compute_metrics(sim_out, obd_ref, pid_names)
%
%   sim_out   : salida del bloque To Workspace en formato "Array",
%               matriz Mx9 [tiempo | 8 salidas del FMU] en el mismo
%               orden que obd_ref (alfabetico).
%   obd_ref   : matriz Nx9 [tiempo | 8 PIDs] de prepare_validation_data.
%   pid_names : cell 1x8 con los nombres (de prepare_validation_data).
%
% Metodologia: la salida FMU (zero-order-hold) se compara contra la
% referencia interpolada del log en los tiempos de simulacion. MAPE solo
% en muestras |ref| > 1% del maximo (evita dividir por ~0).

if nargin < 3, pid_names = compose('PID%d', 1:8); end

t_sim = sim_out(:, 1);
Y_sim = sim_out(:, 2:9);
t_ref = obd_ref(:, 1);
Y_ref = obd_ref(:, 2:9);

fprintf('\n%-28s %8s %10s\n', 'PID', 'MAPE%', 'Pearson R');
fprintf('%s\n', repmat('-', 1, 50));
for k = 1:8
    ref = interp1(t_ref, Y_ref(:, k), t_sim, 'linear', 'extrap');
    fmu = Y_sim(:, k);
    err = abs(fmu - ref);
    eps_ = max(max(abs(ref)) * 0.01, 1e-9);
    m   = abs(ref) > eps_;
    mape = mean(err(m) ./ abs(ref(m))) * 100;
    rc  = corrcoef(fmu(:), ref(:));   % base MATLAB (corr pide toolbox)
    R   = rc(1, 2);
    fprintf('%-28s %8.2f %10.4f\n', pid_names{k}, mape, R);
end
end
