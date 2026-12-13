// Поз. 15, щека портала 160×100×6. Один шаблон для четырёх заготовок.
// Центры: generate_portal_drawing.py, лист 3. Перед слева, сварная кромка снизу.
// Размечать плоскую заготовку до разделки кромки и сварки. Печатать карманом вверх.

use <кондуктор.scad>

fit_x = 0; // 0.05
fit_y = 0; // 0.05
punch_tip_d = 1.6;

/* [Скрытые параметры] */
plate = [160, 100];
centers = [for (x = [90, 130], y = [30, 75]) [x, y]];

marking_jig(plate, centers, fit = [fit_x, fit_y], punch_tip_d = punch_tip_d,
            operator_view = true,
            labels = [[28, 15, "15  FRONT"], [80, 7, "WELD EDGE"]]);
