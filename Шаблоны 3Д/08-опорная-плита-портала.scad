// Поз. 8, опорная плита портала 91×160, сталь 10 мм (после фрезеровки 9 мм).
// Центры: generate_portal_drawing.py, лист 3, вид сверху.
// FRONT — передняя кромка. R — правая плита, L — левая.
// Печатать карманом вверх. Для левой плиты экспортировать с left = true.

use <кондуктор.scad>

left = false;
fit_x = 0; // 0.05
fit_y = 0; // 0.05
punch_tip_d = 1.6;

/* [Скрытые параметры] */
plate = [91, 160];
carriage_centers = [for (x = [52, 78], y = [17, 43, 117, 143]) [x, y]];
post_center = [65, 90];
bracket_centers = [for (x = [10, 28], y = [28, 72]) [x, y]];
right_centers = concat(carriage_centers, [post_center], bracket_centers);
centers = left ? [for (p = right_centers) [plate.x - p.x, p.y]] : right_centers;

marking_jig(plate, centers, fit = [fit_x, fit_y], pocket_depth = 7,
            punch_tip_d = punch_tip_d, operator_view = true,
            labels = [[45.5, 8, left ? "08 L  FRONT" : "08 R  FRONT"]]);
