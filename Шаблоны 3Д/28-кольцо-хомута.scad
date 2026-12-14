// Чертёж портала, поз. 28. face — центр Ø80; mount — кромка к плите Z;
// clamp — боковые торцы под стяжку. База отсчёта стяжки — кромка к плите Z.
// Размечать плоскую заготовку; Ø80 H7 растачивать пакетом по чертежу.
// Печатать упорами вверх.
use <кондуктор.scad>

surface = "face"; // [face,mount,clamp]
punch_tip_d = 1.6;

if (surface == "mount")
    aluminum_jig([120, 20], [[10, 10], [110, 10]], "28 MOUNT", [60, 10], punch_tip_d);
else if (surface == "clamp")
    aluminum_jig([110, 20], [[102.5, 10]], "28 CLAMP", [55, 10], punch_tip_d);
else
    aluminum_jig([120, 110], [[60, 55]], "28 Z EDGE", [60, 10], punch_tip_d);
