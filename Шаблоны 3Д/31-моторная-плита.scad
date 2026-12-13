// Поз. 31, задняя моторная плита 130×80×6.
// Источник центров: generate_table_drawing.py, деталировка поз. 31.
// Печатать наружной плоскостью на столе, карманом вверх.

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
$fn = 48;
eps = 0.01;
plate = [130, 80];
fit = [fit_x, fit_y];
pocket_size = plate + fit;
pocket_origin = -fit / 2;
height = face_thickness + pocket_depth;

motor_center = [59, 32];
motor_half_pitch = 47.14 / 2;
mount_centers = [for (x = [14, 110], y = [20, 60]) [x, y]];
motor_screw_centers = [
    for (dx = [-motor_half_pitch, motor_half_pitch],
         dy = [-motor_half_pitch, motor_half_pitch])
        motor_center + [dx, dy]
];
mark_centers = concat(mount_centers, [motor_center], motor_screw_centers);

module plate_pocket() {
    translate([pocket_origin.x, pocket_origin.y, face_thickness])
        cube([pocket_size.x, pocket_size.y, pocket_depth + eps]);

    // Фаска только у входа; ниже неё стенки остаются параллельными.
    hull() {
        translate([pocket_origin.x, pocket_origin.y, height - entry_chamfer])
            cube([pocket_size.x, pocket_size.y, eps]);
        translate([
            pocket_origin.x - entry_chamfer,
            pocket_origin.y - entry_chamfer,
            height
        ])
            cube([pocket_size.x + 2 * entry_chamfer,
                  pocket_size.y + 2 * entry_chamfer, eps]);
    }

    // Острые углы стали проходят мимо скруглений печатных стенок.
    for (x = [0, pocket_size.x], y = [0, pocket_size.y])
        translate([pocket_origin.x + x, pocket_origin.y + y, face_thickness])
            cylinder(d = corner_relief_d, h = pocket_depth + eps);
}

module punch_hole() {
    cone_depth = face_thickness - punch_land;
    mouth_d = punch_tip_d + 2 * (cone_depth + eps) * tan(punch_angle / 2);
    translate([0, 0, -eps])
        cylinder(d1 = mouth_d, d2 = punch_tip_d, h = cone_depth + eps);
    // Небольшое перекрытие конуса и цилиндра для надёжного вычитания.
    translate([0, 0, cone_depth - eps])
        cylinder(d = punch_tip_d, h = punch_land + 2 * eps);
}

difference() {
    translate([pocket_origin.x - wall, pocket_origin.y - wall, 0])
        cube([pocket_size.x + 2 * wall, pocket_size.y + 2 * wall, height]);
    plate_pocket();
    for (center = mark_centers)
        translate([center.x, center.y, 0])
            punch_hole();
}
