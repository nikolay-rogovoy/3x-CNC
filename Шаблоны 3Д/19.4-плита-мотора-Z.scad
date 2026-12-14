// Чертёж портала, поз. 19.4. Базы — левая и нижняя кромки на чертеже.
// Печатать упорами вверх.
use <кондуктор.scad>

punch_tip_d = 1.6;

/* [Скрытые параметры] */
motor_center = [35, 35];
half_pitch = 47.14 / 2;
saddle_thickness = 18;
motor_screws = [for (dx = [-half_pitch, half_pitch], dy = [-half_pitch, half_pitch])
                    motor_center + [dx, dy]];
saddle_screws = [for (x = [10, 35, 60]) [x, 60 + saddle_thickness / 2]];

aluminum_jig([70, 80], concat([motor_center], motor_screws, saddle_screws),
             "19.4 MOTOR", [35, 22], punch_tip_d);
