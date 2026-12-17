// Чертёж портала, поз. 22. На пласти — вид со стороны плиты Z.
// Группы A, C цековать спереди, B — сзади; D — глухие M5 спереди.
// Для трёх M5 в верхнем торце: edge = true. База по толщине — передняя пласть.
// Печатать упорами вверх.
use <кондуктор.scad>

edge = false;
punch_tip_d = 1.6;

/* [Скрытые параметры] */
x_carriages = [for (x = [47, 73, 127, 153], y = [35, 61, 99, 125]) [x, y]];
z_carriages = [for (x = [12, 38, 162, 188], y = [27, 53, 107, 133]) [x, y]];
bracket = [for (x = [91, 115], y = [153, 177]) [x, y]];
support = [[77, 240.5], [123, 240.5]];
motor_mount = [for (x = [75, 100, 125]) [x, 9]];

if (edge)
    aluminum_jig([200, 18], motor_mount, "22 TOP EDGE", [40, 9], punch_tip_d);
else
    aluminum_jig([200, 297], concat(x_carriages, z_carriages, bracket, support),
                 "22 FRONT", [100, 210], punch_tip_d);
