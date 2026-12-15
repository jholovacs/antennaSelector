// AT-14 Wi-Fi Controller enclosure (KJ5SKJ)
// Parametric split case for the 130 x 90 mm PCB.
//
// Open in OpenSCAD: File → Open → this file.
// Render: F6. Export STL for the part you need (set PART below).
//
// KiCad board frame: origin at SW corner, +X right, +Y toward USB/front.
// y=0  = antenna edge (J2 wire openings face off this edge)
// y=90 = USB/power edge (J1 power wires; USB stays inside)

/* [Which part] */
// 0=assembly preview, 1=base STL, 2=lid STL, 3=pcb ghost
PART = 0; // [0:assembly, 1:base, 2:lid, 3:pcb_ghost]

/* [Board] */
board_x = 130;
board_y = 90;
board_z = 1.6;
hole_d = 3.2;           // M3 clearance in PCB
hole_xy = [
    [3.5, 3.5],
    [126.5, 3.5],
    [3.5, 86.5],
    [126.5, 86.5]
];

/* [Enclosure shell] */
wall = 2.4;
floor_z = 2.4;
lid_z = 2.4;
side_clear = 2.0;       // air gap PCB edge ↔ inner wall (left/right)
front_wire = 20;        // wire chase beyond PCB front (USB edge) for J1
back_wire = 24;         // wire chase beyond PCB back (antenna) for J2
standoff_h = 6.0;       // PCB bottom above floor
standoff_od = 8.0;
standoff_id = 2.9;      // M3 thread-forming / heat-set insert pilot
boss_lid_id = 3.2;      // lid screw through-hole
component_clear = 22;   // above PCB top (relays ~19 mm + margin)
fit = 0.3;              // lid↔base clearance

/* [Connector openings — board coordinates] */
// J1 power (front / +Y): body ~x 6.5–18
j1_x0 = 4;
j1_x1 = 22;
j1_slot_h = 12;         // opening height from floor of chase
j1_slot_z0 = floor_z + standoff_h + 1;  // near PCB top face

// J2 AT-14 (back / −Y / y=0): body ~x 52–78
j2_x0 = 48;
j2_x1 = 82;
j2_slot_h = 14;
j2_slot_z0 = floor_z + standoff_h + 1;

/* [Derived — do not edit unless you know why] */
inner_x = board_x + 2 * side_clear;
inner_y = board_y + front_wire + back_wire;
inner_z = floor_z + standoff_h + board_z + component_clear;
outer_x = inner_x + 2 * wall;
outer_y = inner_y + 2 * wall;
outer_z = inner_z + lid_z;

// PCB origin inside enclosure cavity (inner coords, Z=0 at outer bottom)
pcb_ox = wall + side_clear;
pcb_oy = wall + back_wire;
pcb_oz = floor_z + standoff_h;

$fn = 48;

module rounded_rect(size, r) {
    x = size[0]; y = size[1];
    hull() {
        translate([r, r]) circle(r);
        translate([x - r, r]) circle(r);
        translate([r, y - r]) circle(r);
        translate([x - r, y - r]) circle(r);
    }
}

module shell_outer() {
    linear_extrude(height = outer_z)
        rounded_rect([outer_x, outer_y], 4);
}

module cavity() {
    translate([wall, wall, floor_z])
        linear_extrude(height = outer_z)
            rounded_rect([inner_x, inner_y], 2);
}

module standoff(x, y) {
    translate([pcb_ox + x, pcb_oy + y, floor_z])
        difference() {
            cylinder(h = standoff_h, d = standoff_od);
            translate([0, 0, -0.1])
                cylinder(h = standoff_h + 0.2, d = standoff_id);
        }
}

module j1_opening() {
    // Front wall (+Y): power wire + screwdriver access
    w = j1_x1 - j1_x0;
    translate([pcb_ox + j1_x0, outer_y - wall - 0.1, j1_slot_z0])
        cube([w, wall + 0.2, j1_slot_h]);
}

module j2_opening() {
    // Back wall (−Y): AT-14 control cable
    w = j2_x1 - j2_x0;
    translate([pcb_ox + j2_x0, -0.1, j2_slot_z0])
        cube([w, wall + 0.2, j2_slot_h]);
}

module lid_lip() {
    // Inner lip seats into base
    translate([wall + fit, wall + fit, inner_z - 1.2])
        difference() {
            linear_extrude(height = 1.2 + lid_z)
                rounded_rect([inner_x - 2 * fit, inner_y - 2 * fit], 1.6);
            translate([wall * 0.4, wall * 0.4, -0.1])
                linear_extrude(height = 1.2 + lid_z + 0.2)
                    rounded_rect([
                        inner_x - 2 * fit - 0.8 * wall,
                        inner_y - 2 * fit - 0.8 * wall
                    ], 1.2);
        }
}

module base() {
    difference() {
        shell_outer();
        cavity();
        // Cut lid volume off the top of the base print
        translate([-1, -1, inner_z])
            cube([outer_x + 2, outer_y + 2, lid_z + 5]);
        j1_opening();
        j2_opening();
        // Countersink / access under bosses (optional drain)
        for (h = hole_xy)
            translate([pcb_ox + h[0], pcb_oy + h[1], -0.1])
                cylinder(h = floor_z + 0.2, d = 3.5);
    }
    for (h = hole_xy)
        standoff(h[0], h[1]);
}

module lid() {
    difference() {
        union() {
            translate([0, 0, inner_z])
                linear_extrude(height = lid_z)
                    rounded_rect([outer_x, outer_y], 4);
            lid_lip();
        }
        // Lid screw holes aligned to standoffs
        for (h = hole_xy)
            translate([pcb_ox + h[0], pcb_oy + h[1], inner_z - 2])
                cylinder(h = lid_z + 4, d = boss_lid_id);
        // Light vents over relay bank (optional, above PCB mid)
        for (i = [0:3])
            translate([
                pcb_ox + 18 + i * 22,
                pcb_oy + 28,
                inner_z - 0.1
            ])
                cube([10, 3, lid_z + 0.2]);
    }
}

module pcb_ghost() {
    color("ForestGreen", 0.45)
        translate([pcb_ox, pcb_oy, pcb_oz])
            cube([board_x, board_y, board_z]);
    color("Silver", 0.6)
        for (h = hole_xy)
            translate([pcb_ox + h[0], pcb_oy + h[1], pcb_oz - 0.1])
                cylinder(h = board_z + 0.2, d = hole_d);
    // Connector ghosts for opening checks
    color("DarkGreen", 0.7)
        translate([pcb_ox + 6.5, pcb_oy + 77.5, pcb_oz + board_z])
            cube([11.5, 9, 12]); // J1
    color("DarkGreen", 0.7)
        translate([pcb_ox + 52, pcb_oy - 3, pcb_oz + board_z])
            cube([26.5, 11, 14]); // J2
}

module assembly() {
    color("SteelBlue", 0.85) base();
    color("LightSteelBlue", 0.55) lid();
    pcb_ghost();
}

if (PART == 1)
    base();
else if (PART == 2)
    // Flat on bed for printing
    translate([0, 0, -inner_z])
        lid();
else if (PART == 3)
    pcb_ghost();
else
    assembly();

// Echo useful sizes when previewing
echo(str("Outer mm: ", outer_x, " x ", outer_y, " x ", outer_z));
echo(str("Inner cavity mm: ", inner_x, " x ", inner_y, " x ", inner_z - floor_z));
echo(str("PCB origin in case (ox,oy,oz): ", pcb_ox, ", ", pcb_oy, ", ", pcb_oz));
echo(str("Wire chase back/front mm: ", back_wire, " / ", front_wire));
