// Поз. 32, плита BK12/BF12 64×80×6; кернить со стороны опоры BK/BF.
// Центры: generate_table_drawing.py, деталировка поз. 32. R — правая, L — левая.
// Печатать карманом вверх. Для левой плиты экспортировать с left = true.

use <кондуктор.scad>

left = false;
fit_x = 0; // 0.05
fit_y = 0; // 0.05
punch_tip_d = 1.6;

/* [Скрытые параметры] */
plate = [64, 80];
frame_centers = [for (x = [10, 27], y = [20, 60]) [x, y]];
support_centers = [for (y = [9, 55]) [46.5, y]];
right_centers = concat(frame_centers, support_centers);
centers = left ? [for (p = right_centers) [plate.x - p.x, p.y]] : right_centers;

marking_jig(plate, centers, fit = [fit_x, fit_y], punch_tip_d = punch_tip_d,
            operator_view = true,
            labels = [[32, 40, left ? "32 L" : "32 R"]]);
