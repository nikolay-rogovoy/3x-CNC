// Общая геометрия. Модель лежит наружной стороной на столе.
module marking_jig(plate, centers, fit = [0, 0], wall = 3.5,
                   pocket_depth = 4, entry_chamfer = 0.6, corner_relief_d = 3,
                   face_thickness = 3, punch_tip_d = 1.6, punch_land = 0.4,
                   punch_angle = 90, operator_view = false, labels = [],
                   open_sides = false) {
    $fn = 48;
    eps = 0.01;
    pocket_size = plate + fit;
    pocket_origin = -fit / 2;
    height = face_thickness + pocket_depth;

    module plate_pocket() {
        translate([pocket_origin.x, pocket_origin.y, face_thickness])
            cube([pocket_size.x, pocket_size.y, pocket_depth + eps]);

        // Фаска только у входа; ниже неё стенки параллельны.
        hull() {
            translate([pocket_origin.x, pocket_origin.y, height - entry_chamfer])
                cube([pocket_size.x, pocket_size.y, eps]);
            translate([pocket_origin.x - entry_chamfer,
                       pocket_origin.y - entry_chamfer, height])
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
        // Небольшое перекрытие конуса и цилиндра.
        translate([0, 0, cone_depth - eps])
            cylinder(d = punch_tip_d, h = punch_land + 2 * eps);
    }

    difference() {
        if (open_sides) {
            // В координатах чертежа упоры слева и снизу. Угол открыт.
            cube([plate.x, plate.y, face_thickness]);
            translate([-wall, 0, 0])
                cube([wall + eps, plate.y - 2, height]);
            translate([2, plate.y - eps, 0])
                cube([plate.x - 2, wall + eps, height]);
        } else {
            difference() {
                translate([pocket_origin.x - wall, pocket_origin.y - wall, 0])
                    cube([pocket_size.x + 2 * wall, pocket_size.y + 2 * wall, height]);
                plate_pocket();
            }
        }
        // Для вида со стороны керна обращаем Y: при печати эта сторона снизу.
        for (center = centers)
            translate([center.x, operator_view ? plate.y - center.y : center.y, 0])
                punch_hole();
        for (label = labels)
            translate([label[0], plate.y - label[1], -eps])
                mirror([0, 1, 0])
                    linear_extrude(height = 0.5 + eps)
                        text(label[2], size = 4, halign = "center", valign = "center");
    }
}

module aluminum_jig(plate, centers, label, label_center, punch_tip_d = 1.6) {
    marking_jig(plate, centers, punch_tip_d = punch_tip_d, operator_view = true,
                labels = [[label_center.x, label_center.y, label]], open_sides = true);
}
