// Case for the smoke listener: ESP32-S3 N16R8 board + round INMP441 microphone.
// Units are mm. x = width, y = length (0 is inside the USB end), z = up from the wall.
//
// Render one piece:  openscad -D 'part="shell"' -o shell.stl case.scad
part = "assembly";  // shell | plate | fit_test | assembly | board | mic | screws

/* [Measure your parts] */
pcb_w = 28.0;       // board width
pcb_l = 57.2;       // board length, without the antenna that sticks out
pcb_t = 1.6;
antenna = 6.2;      // how far the antenna sticks out past the board
parts_h = 3.3;      // tallest part on the board (USB ports, metal can)
row_gap = 20.3;     // clear width between the two header strips, underneath
mic_d = 14.2;       // microphone board diameter
mic_t = 1.6;        // microphone board thickness
plug_w = 12.5;      // USB-C plug body
plug_h = 7.0;
usb_pitch = 12.3;   // distance between the two USB ports

/* [Case] */
wall = 2.4;
fit = 0.25;         // gap between printed parts
wire_room = 25.5;   // header strip 2.5 + Dupont plug 14 + 9 for the wire to bend
usb_gap = 1.0;      // lifts the board so a thick USB plug clears the wall
slide = 1.5;        // how far the plate slides to lock
insert_hole = 4.0;  // for M3 heat-set inserts; use the size the maker gives
                    // (4.0 suits M3x4x4.2, 4.2 mm wide; 2.6 = screw straight into plastic)
insert_deep = 9;    // insert plus room for the end of the screw
post_d = 8;
antenna_hole = 0;   // set to 6.5 to fit the external antenna

$fn = $preview ? 32 : 72;
eps = 0.01;

// The board lies on the back plate, parts side toward the wall, pins forward.
half_w = pcb_w / 2 + 2.4;
pcb_y = 0.4;
pcb_z = wall + usb_gap + parts_h;   // the side of the board with the parts
pin_z = pcb_z + pcb_t;              // the side with the pins
front_z = pin_z + wire_room;        // inside of the front face
height = front_z + wall;
usb_z = pcb_z - 1.65;
usb_w = usb_pitch + plug_w + 0.4;
cup_r = (mic_d + 0.5) / 2;
cup_wall = 1.6;
mic_stand = 1.5;    // room for solder joints between microphone board and front
mic_y = pcb_y + pcb_l + antenna + 0.9 + cup_r + cup_wall;
length = mic_y + cup_r + cup_wall + 1.0;
screw_x = half_w - 4.0;
screw_y = length - 4.0;

module rounded(w, l, h, r) {
  linear_extrude(h) offset(r) offset(-r) translate([-w / 2, 0]) square([w, l]);
}

module outside() {
  w = 2 * (half_w + wall);
  l = length + 2 * wall;
  translate([0, -wall, 0]) hull() {
    rounded(w, l, height - 1.2, 4);
    translate([0, 1.2, 0]) rounded(w - 2.4, l - 2.4, height, 3);
  }
}

module shell() {
  difference() {
    union() {
      difference() {
        outside();
        translate([0, 0, -eps]) rounded(2 * half_w, length, front_z + eps, 1.6);
      }
      intersection() {
        union() {
          // Screw posts, tied into the corners.
          for (s = [-1, 1]) hull() {
            translate([s * screw_x, screw_y, wall]) cylinder(d = post_d, h = front_z - wall + eps);
            translate([s * half_w, length, wall]) cylinder(d = 2, h = front_z - wall + eps);
          }
          // Ribs that stop the board lifting off the plate.
          translate([-4, -eps, pin_z + 0.3]) cube([8, 2.4, front_z - pin_z - 0.3 + eps]);
          translate([-5, 51.2, pin_z + 0.3]) cube([10, 1.6, front_z - pin_z - 0.3 + eps]);
          translate([-0.8, 47, pin_z + 0.3]) cube([1.6, 10, front_z - pin_z - 0.3 + eps]);
          // Cup for the microphone.
          translate([0, mic_y, front_z - mic_stand - mic_t - 1.4])
            difference() {
              cylinder(r = cup_r + cup_wall, h = mic_stand + mic_t + 1.4 + eps);
              translate([0, 0, -eps]) cylinder(r = cup_r, h = mic_t + 1.4 + eps);
              cylinder(r = cup_r - 1.0, h = 20);  // rim ledge; solder joints sit inside it
            }
          translate([0, mic_y, front_z - mic_stand]) cylinder(d = 5, h = mic_stand + eps);
        }
        translate([0, -wall, 0]) rounded(2 * (half_w + wall), length + 2 * wall, height, 4);
      }
    }
    // Back plate recess.
    translate([0, 0, -eps]) rounded(2 * half_w, length, wall, 1.6);
    // Sound hole: straight through to the microphone, flared outside.
    translate([0, mic_y, front_z - mic_stand - eps]) cylinder(d = 2.2, h = 10);
    translate([0, mic_y, height - 1.6]) cylinder(d1 = 2.2, d2 = 5.4, h = 1.6 + eps);
    translate([0, mic_y, height - 0.6]) difference() {
      cylinder(d = 17, h = 1);
      translate([0, 0, -eps]) cylinder(d = 15.4, h = 2);
    }
    // USB plugs, open at the wall. The board's corners rest on the wall left at
    // each side, so pulling a cable out cannot pull the board out.
    translate([-usb_w / 2, -2 * wall, -eps]) cube([usb_w, 3 * wall, usb_z + plug_h / 2 + 0.4]);
    // Pockets for the plate's tongues.
    for (s = [-1, 1]) translate([s * (usb_w / 2 + half_w - 0.1) / 2 - (half_w - 0.1 - usb_w / 2) / 2 - eps, -1.5, wall + 1.2])
      cube([half_w - 0.1 - usb_w / 2 + 2 * eps, 3, 2.2]);
    // Air slots.
    for (s = [-1, 1], i = [0:5])
      translate([s * (half_w + wall / 2), 14 + i * 5.5, 13]) cube([2 * wall, 2, 11], center = true);
    for (s = [-1, 1]) translate([s * screw_x, screw_y, wall - eps]) {
      cylinder(d = insert_hole, h = insert_deep + eps);
      cylinder(d1 = insert_hole + 0.8, d2 = insert_hole, h = 0.6);  // helps it start straight
    }
    if (antenna_hole > 0)
      translate([half_w - eps - 1, mic_y - 6, 12]) rotate([0, 90, 0]) cylinder(d = antenna_hole, h = 10);
  }
}

module plate() {
  difference() {
    union() {
      // Short at the top, so it can drop in and slide down to lock.
      translate([0, fit, 0]) rounded(2 * (half_w - fit), length - 2 * fit - slide, wall, 1.4);
      // Tongues either side of the USB ports, sloped to print without supports.
      for (s = [-1, 1]) translate([s * (usb_w / 2 + 1.75) - 1.35, 0, 0]) rotate([90, 0, 90]) linear_extrude(2.7)
        polygon([[0.4, wall - eps], [2.4, wall - eps], [2.4, wall + 3.15], [-1.2, wall + 3.15], [-1.2, wall + 2.55], [0, wall + 1.35], [0.4, wall + 1.35]]);
      // Pads: the USB ports and the metal can rest on these.
      translate([-11, 0.8, wall - eps]) cube([22, 5.5, usb_gap + eps]);
      translate([-7, pcb_y + pcb_l - 18, wall - eps]) cube([14, 14, usb_gap + eps]);
      // Rails that centre the board.
      for (s = [-1, 1], y = [8, 24, 42])
        translate([s * (pcb_w / 2 + 1.05) - 0.8, y, wall - eps]) cube([1.6, 9, pin_z - wall]);
      // Stops that take the push when a USB cable goes in.
      for (s = [-1, 1]) translate([s * 11.6 - 2, pcb_y + pcb_l + 0.2, wall - eps]) cube([4, 2, pin_z - wall]);
      // Cover over the wall screw, so it cannot touch the wiring.
      translate([-6, mic_y - 9, wall - eps]) cube([12, 17, 4.8]);
    }
    // Keyhole for one wall screw with a head up to 7.5 mm.
    translate([0, mic_y - 4, -eps]) cylinder(d = 8, h = wall + 3.6);
    hull() for (d = [0, 6]) translate([0, mic_y - 4 + d, -eps]) cylinder(d = 4.2, h = wall + 1);
    hull() for (d = [0, 6]) translate([0, mic_y - 4 + d, wall - 0.4]) cylinder(d = 8, h = 4);
    for (s = [-1, 1]) translate([s * screw_x, screw_y, -eps]) {
      cylinder(d = 3.4, h = 10);
      cylinder(d1 = 6.6, d2 = 3.4, h = 1.7);
    }
  }
}

// A 15-minute print that checks the sizes that matter before the real one.
module fit_test() {
  intersection() {
    translate([0, 0, height]) rotate([0, 180, 0]) shell();
    translate([-50, mic_y - 10, -1]) cube([100, 60, 9]);
  }
  // A screw post to practise fitting an insert.
  translate([0, 27, 0]) difference() {
    cylinder(d = post_d, h = insert_deep + 1);
    translate([0, 0, 1]) cylinder(d = insert_hole, h = insert_deep + eps);
    translate([0, 0, insert_deep + 0.4]) cylinder(d1 = insert_hole, d2 = insert_hole + 0.8, h = 0.6 + eps);
  }
  translate([0, 30, 0]) difference() {
    translate([-half_w - 1, 0, 0]) cube([2 * half_w + 2, 14, 2.4]);
    translate([-pcb_w / 2 - 0.2, 2, 0.8]) cube([pcb_w + 0.4, 20, 5]);
    // Grooves for the header strips, either side of the stand's width.
    for (s = [-1, 1])
      translate([s * ((row_gap - 0.7) / 2 + 2.2) - 2.2, 2, -1]) cube([4.4, 20, 5]);
  }
}

/* ---- Stand-in parts, for checking the fit and for pictures ---- */
module board(piece = "all") {
  translate([0, pcb_y, pin_z]) rotate([0, 180, 0]) {
    if (piece == "all" || piece == "pcb") translate([-pcb_w / 2, 0, 0]) cube([pcb_w, pcb_l, pcb_t]);
    if (piece == "all" || piece == "metal") {
      translate([-8, pcb_l - 19.5, pcb_t]) cube([16, 18, 3.1]);
      for (s = [-1, 1]) translate([s * usb_pitch / 2 - 4.5, 0, pcb_t]) cube([9, 7.3, 3.2]);
    }
    if (piece == "all" || piece == "black") {
      translate([-9, pcb_l - 19.5, pcb_t]) cube([18, 19.5 + antenna, 0.8]);
      for (s = [-1, 1]) translate([s * 12.7 - 1.27, 0.8, -2.5]) cube([2.54, 55.8, 2.5]);
      // Dupont plugs on 3V3 and GPIO4-6 (one row) and two GNDs (the other).
      for (n = [1, 4, 5, 6]) translate([-13.95, 56.6 - 2.54 * n, -16.5]) cube([2.5, 2.5, 14]);
      for (n = [1, 22]) translate([11.45, 56.6 - 2.54 * n, -16.5]) cube([2.5, 2.5, 14]);
    }
  }
}

module mic(piece = "all") {
  translate([0, mic_y, front_z - mic_stand - mic_t]) {
    if (piece == "all" || piece == "pcb") difference() {
      translate([0, 0, 0.02]) cylinder(d = mic_d, h = mic_t - 0.04);
      cylinder(d = 1, h = 10);
    }
    if (piece == "all" || piece == "metal") {
      translate([-2.4, -1.9, -1]) cube([4.7, 3.8, 1]);
      for (s = [-1, 1], y = [-2.54, 0, 2.54]) translate([s * 3.81, y, mic_t - 0.1]) cylinder(d1 = 1.8, d2 = 0.8, h = 1.2);
    }
    if (piece == "all" || piece == "black")
      for (s = [-1, 1]) translate([s * 3.81 - 1.25, -3.8, -16.5]) cube([2.5, 7.6, 16.4]);
  }
}

module screws() {
  for (s = [-1, 1]) translate([s * screw_x, screw_y, 0.1]) {
    cylinder(d1 = 5.6, d2 = 2.5, h = 1.6);
    cylinder(d = 2.5, h = 10);
  }
}

piece = "all";
if (part == "shell") shell();
else if (part == "shell_print") translate([0, 0, height]) rotate([0, 180, 0]) shell();
else if (part == "plate") plate();
else if (part == "fit_test") fit_test();
else if (part == "board") board(piece);
else if (part == "mic") mic(piece);
else if (part == "screws") screws();
else {
  color("white") shell();
  color("silver") plate();
  color("black") board();
  color("green") mic();
}
