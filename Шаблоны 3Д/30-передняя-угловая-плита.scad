// Поз. 30, передняя угловая плита 130×80×6. Один шаблон для двух плит.
// Центры: generate_table_drawing.py, деталировка поз. 30. Печатать карманом вверх.

use <кондуктор.scad>

fit_x = 0; // 0.05
fit_y = 0; // 0.05
punch_tip_d = 1.6;

/* [Скрытые параметры] */
plate = [130, 80];
frame_centers = [for (x = [14, 110], y = [20, 60]) [x, y]];
crossmember_centers = [for (y = [20, 60]) [62, y]];

marking_jig(plate, concat(frame_centers, crossmember_centers),
            fit = [fit_x, fit_y], punch_tip_d = punch_tip_d, operator_view = true,
            labels = [[65, 40, "30"]]);
