// Чертёж портала, поз. 19.3. Вид со стороны мотора.
// Базы — левая и нижняя кромки на чертеже. Печатать упорами вверх.
use <кондуктор.scad>

punch_tip_d = 1.6;

/* [Скрытые параметры] */
motor_center = [30, 50];
half_pitch = 47.14 / 2;
motor_screws = [for (dx = [-half_pitch, half_pitch], dy = [-half_pitch, half_pitch])
                    motor_center + [dx, dy]];

aluminum_jig([60, 85], concat([motor_center, [22, 20], [38, 20]], motor_screws),
             "19.3 MOTOR", [30, 10], punch_tip_d);
