// Поз. 31, задняя моторная плита 130×80×6.
// Источник центров: generate_table_drawing.py, деталировка поз. 31.
// Печатать наружной плоскостью на столе, карманом вверх.

use <кондуктор.scad>

/* [Посадка плиты] */
// Поправки к полному размеру кармана по X и Y. Ноль — в размер чертежа.
// После замера отпечатка поправьте каждую ось отдельно.
fit_x = 0; // 0.05
fit_y = 0; // 0.05
wall = 3.5;
// У плиты толщиной 6 мм останется 2 мм снаружи, чтобы вытянуть её.
pocket_depth = 4;
entry_chamfer = 0.6;
corner_relief_d = 3;

/* [Отверстия под керн] */
face_thickness = 3;
punch_tip_d = 1.6;
// Толщина пластика вокруг малого отверстия со стороны стали.
punch_land = 0.4;
punch_angle = 90;

/* [Скрытые параметры] */
plate = [130, 80];

motor_center = [59, 32];
motor_half_pitch = 47.14 / 2;
mount_centers = [for (x = [14, 110], y = [20, 60]) [x, y]];
motor_screw_centers = [
    for (dx = [-motor_half_pitch, motor_half_pitch],
         dy = [-motor_half_pitch, motor_half_pitch])
        motor_center + [dx, dy]
];
mark_centers = concat(mount_centers, [motor_center], motor_screw_centers);

marking_jig(plate, mark_centers, fit = [fit_x, fit_y], wall = wall,
            pocket_depth = pocket_depth, entry_chamfer = entry_chamfer,
            corner_relief_d = corner_relief_d, face_thickness = face_thickness,
            punch_tip_d = punch_tip_d, punch_land = punch_land, punch_angle = punch_angle);
