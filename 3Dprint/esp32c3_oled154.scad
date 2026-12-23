// =====================================================================
//  ESP32-C3 Super Mini + 1.54" 7-pin SPI OLED (SSD1309) desk case, wedge
//
//  Sized for the ESP32-C3 Super Mini: the display sits in the slanted front face,
//  which leans back like a monitor (face_angle = angle between table and
//  screen). The ESP32 lies flat on the bottom plate behind the display,
//  USB-C port through the back wall. Wired with Dupont jumper wires on
//  pin headers; the room they need is set by esp_plug_h and disp_plug_h.
//
//  Two parts:
//    BODY  - shell with the display mount and window (print upside down,
//            flat top on the bed; the window top edge is a ~40 mm bridge)
//    PLATE - bottom plate with the ESP32 holder, press-fits into the body
//
//  Two snap clips on the plate (left and right) click into grooves on the
//  inside of the body walls; to open the case, pull the plate off firmly
//  (the hooks are angled so they let go).
//
//  The Super Mini has no mounting holes: it clicks into a holder on the
//  plate. Two snap arms at the antenna end hook over the PCB edge, small
//  ribs in the side walls hold it tight, and it rests on pads between the
//  pin rows, so pin stubs and solder below the PCB stay free. To take it
//  out, push the snap arms forward. Once the case is closed, the top edge
//  of the USB-C opening in the back wall holds the connector down.
//
//  part = "print"    -> both parts laid out for printing
//  part = "assembly" -> assembled, with ghosted boards and plug space
//  part = "section"  -> assembly cut in half, to check the room inside
// =====================================================================

/* [Part to render] */
part = "print"; // [print, body, plate, assembly, section]

/* [Shape] */
face_angle = 125;   // angle between table and screen, 90 = upright, 125 = leaning back 35°
cable_gap  = 3;     // extra free space between display back and the ESP32 plugs

/* [General] */
wall      = 2.0;   // wall thickness (also the thickness in front of the display)
floor_t   = 2.0;   // bottom plate thickness
cl        = 1.2;   // clearance between display frame and inner walls
fit       = 0.1;   // plate-lip fit tolerance per side (increase if too tight)
lip_h     = 3.0;   // how high the plate lip reaches into the body
lip_t     = 1.2;   // lip thickness

/* [Snap clips] */
clips    = true;   // snap clips left and right that hold the plate in the body
clip_w   = 8;      // clip width (front to back)
clip_h   = 8;      // clip height above the plate
clip_t   = 1.2;    // clip thickness (thinner = easier to snap)
clip_nub = 0.6;    // how far the hook sticks out (more = holds tighter)
clip_pos = 0.55;   // clip position from the front, as a share of the inner depth

/* [ESP32-C3 Super Mini] */
esp_l = 22.6;      // PCB length (USB-C edge to antenna edge)
esp_w = 18.0;      // PCB width
esp_t = 1.0;       // PCB thickness
// true: header pins point out of the chip side, board lies chip side up; false: pins out of
// the bottom (soldered for a breadboard), board lies chip side down so the pins point up
chip_up = true;
pin_stub_h = 3.0;  // how far the pin stubs and solder stick out below the PCB
esp_plug_h = 17;   // pin header spacer + Dupont plug, measured from the PCB
usb_w = 9.0;       // USB-C connector width
usb_h = 3.3;       // USB-C connector height
usb_overhang = 1.2;    // how far the USB-C connector sticks out past the PCB
usb_cut = [12.5, 7.5]; // opening in the back wall (sized for the plug overmold)
usb_press = 0.2;   // how far the USB-C opening's top edge presses on the connector (0 = just touching)
esp_fit  = 0.2;    // gap around the PCB in the holder
holder_t = 1.2;    // holder wall thickness
ledge    = 1.5;    // size of the corner ledges the PCB rests on (only with chip_up = false)
esp_grip = 0.15;   // how far the ribs in the side walls press into the PCB edge (tighter = more)
snap_nub = 0.4;    // how far the snap hooks reach over the PCB edge (more = holds tighter)
snap_t   = 1.0;    // snap arm thickness (thinner = easier to click in)
snap_w   = 4.0;    // snap arm width

/* [Display] */
disp_w = 42.5;    // display PCB width  (horizontal)
disp_d = 37.3;    // display PCB height (along the slant)
disp_t = 1.6;     // display PCB thickness
disp_total_t = 5.4;   // whole module incl. glass and parts on the back
disp_plug_h = 16.5;   // pin header spacer + Dupont plug on the display back
disp_hdr_y  = 2.5;    // display pin header distance from the top PCB edge
glass_w = 42.5;   // OLED glass panel size
glass_d = 27.3;
glass_h = 1.7;    // glass thickness (glass rests against the front wall)
glass_off  = [0, 0];  // glass centre offset from PCB centre (+y = towards top of PCB)
active_w = 36;        // visible area width
active_d = 18;        // visible area height
active_left = 3.0;    // visible area distance from the left glass edge
active_top  = 2.5;    // visible area distance from the top glass edge
// visible area centre offset from glass centre
active_off = [active_left + active_w/2 - glass_w/2,
              glass_d/2 - active_top - active_d/2];
window_margin = 0.0;  // extra window size around the visible area
glass_gap = 0.3;           // gap between the glass edge and the support ledges
disp_fit = 0.3;            // gap around display PCB in the locating frame
frame_t  = 1.2;            // locating frame wall

/* [Print tuning] */
ef   = 0.4;    // bottom-edge chamfer on the plate (elephant's foot)
lead = 0.6;    // lead-in chamfer on top of the plate lip

/* [Hidden] */
$fn = 48;
eps = 0.01;
lean = face_angle - 90;       // lean-back angle from vertical
pin_clear = 3.5;              // strip along the long PCB edges kept free for the pin stubs
snap_fit  = 0.1;              // gap between the PCB end and the snap arms
snap_skin = 0.4;              // floor left under the snap arms (the pocket around them lengthens them)

frame_h = glass_h + disp_t;
frame_d = disp_d + 2*(disp_fit + frame_t);      // frame size along the slant
frame_w = disp_w + 2*(disp_fit + frame_t);

IL = max(esp_w + 2*(esp_fit + holder_t), frame_w) + 2*cl;   // inner width (x)

s0  = lip_h / cos(lean) + 3;                        // slant position of frame bottom
s_c = s0 + frame_d / 2;                          // display centre along the slant
slant_len   = s0 + frame_d + frame_h + cl;               // inner slant length (incl. rib chamfer)
IH  = slant_len * cos(lean);                                // inner height

// ESP32: the PCB rests on pads above the parts on its underside
under_h = chip_up ? pin_stub_h : usb_h + 0.3;    // pin stubs or chip side below the PCB
pcb_bot = under_h;
pcb_top = pcb_bot + esp_t;
plug_top = pcb_top + esp_plug_h;                 // top of the Dupont plugs
usb_z = chip_up ? pcb_top + usb_h/2 : pcb_bot - usb_h/2;

// ESP32 front edge kept behind the display back (at plug height) + cable gap,
// USB-C edge at the back wall
y_ef  = plug_top * tan(lean) + disp_total_t / cos(lean) + cable_gap;
D_bot = y_ef + esp_l + usb_overhang - 0.9;       // connector reaches 0.9 mm into the wall
D_top = D_bot - IH * tan(lean);                     // inner depth at the top
esp_x = (IL - esp_w) / 2;                        // PCB left edge (x)
clip_y  = D_bot * clip_pos;                      // clip centre (y)
nub_z0  = clip_h - 3;                            // the hook starts here

dcx = IL / 2;                                    // display centre (x)
dx0 = dcx - disp_w / 2;                          // display PCB corner (face coords)
dy0 = s_c - disp_d / 2;

glass_bot_y = (disp_d - glass_d) / 2 + glass_off[1];
glass_top_y = glass_bot_y + glass_d;
ledge_bot = glass_bot_y - glass_gap;             // support ledge widths (PCB strips
ledge_top = disp_d - glass_top_y - glass_gap;    // below / above the glass)

// End of the display plugs (they point back and down, perpendicular to the face)
hdr_s = dy0 + disp_d - disp_hdr_y;
hdr_d = frame_h + disp_plug_h;
hdr_end = [hdr_s * sin(lean) + hdr_d * cos(lean), hdr_s * cos(lean) - hdr_d * sin(lean)];   // [y, z]

assert(lean >= 0 && lean <= 40, "face_angle should be between 90 and 130");
assert(min(ledge_bot, ledge_top) > 1.5, "glass_off leaves too little board for the support ledges");
assert(D_top > 5, "top of the case would be too shallow - increase cable_gap");
assert(hdr_end[0] < D_bot - 1, "display plugs hit the back wall - increase cable_gap");

echo(str("Outer size: ", IL + 2*wall, " wide x ", D_bot + 2*wall, " deep x ",
         floor_t + IH + wall, " high (mm)"));
echo(str("Room between display plugs and ESP32 plugs: ", hdr_end[1] - plug_top, " mm"));

// extrude a 2D (y,z) profile along x
module xextrude(x0, len) {
    multmatrix([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0]]) linear_extrude(len) children();
}

// local frame of the slanted face: x = across, y = up the slant,
// z = outward normal; z = 0 is the inner surface of the front wall
module face_frame() {
    multmatrix([[1, 0, 0, 0],
                [0, sin(lean), -cos(lean), 0],
                [0, cos(lean),  sin(lean), 0]]) children();
}

// local frame of the ESP32: x = along the board (USB-C at x = esp_l),
// y = across, z = up; PCB corner at the origin, z = 0 is the plate top
module esp_frame() {
    translate([esp_x + esp_w, D_bot + 0.9 - usb_overhang - esp_l, 0]) rotate(90) children();
}

module inner_profile(ext = 0) {
    polygon([[-ext*tan(lean), -ext], [IH*tan(lean), IH], [D_bot, IH], [D_bot, -ext]]);
}

module slot_y(width, height, len, radius = 1.5) {   // rounded slot along +y, centred in x/z
    rr = min(radius, height/2 - eps, width/2 - eps);
    hull() for (sx = [-1, 1], sz = [-1, 1])
        translate([sx*(width/2 - rr), 0, sz*(height/2 - rr)])
            rotate([-90, 0, 0]) cylinder(r = rr, h = len);
}

// display mount, in face coordinates
module display_adds() {
    fw = disp_w + 2*disp_fit;
    fd = disp_d + 2*disp_fit;
    // locating frame with wire / clip gaps in the middle of each side
    s_out = s_c + fd/2 + frame_t;   // outer face of the top rib
    translate([0, 0, -frame_h])
        difference() {
            union() {
                translate([dcx - fw/2 - frame_t, s_c - fd/2 - frame_t, 0])
                    cube([fw + 2*frame_t, fd + 2*frame_t, frame_h + eps]);
                // 45° chamfer under the top rib: it faces down when the body is
                // printed upside down, so it must not be a flat ledge
                xextrude(dcx - fw/2 - frame_t, fw + 2*frame_t)
                    polygon([[s_out - eps, 0], [s_out - eps, frame_h + eps],
                             [s_out + frame_h, frame_h + eps]]);
            }
            translate([dcx - fw/2, s_c - fd/2, -1]) cube([fw, fd, frame_h + 2]);
            translate([dcx - 6, s_c - 50, -1]) cube([12, 100, frame_h + 1]);
            translate([dcx - 60, s_c - 6, -1]) cube([120, 12, frame_h + 1]);
        }
    // support ledges in the corners of the bare PCB strips below and above the glass, half
    // the display width in all; the glass rests against the wall between them
    translate([0, 0, -glass_h])
        difference() {
            for (r = [[s_c - fd/2, dy0 + ledge_bot], [dy0 + disp_d - ledge_top, s_c + fd/2]],
                 left = [dcx - fw/2 - eps, dcx + fw/4])
                translate([left, r[0] - eps, 0])
                    cube([fw/4 + eps, r[1] - r[0] + 2*eps, glass_h + eps]);
            translate([dcx - 6, s_c - 50, -1]) cube([12, 100, glass_h + 3]);
        }
}

module display_cuts() {
    aw = active_w + 2*window_margin;
    ad = active_d + 2*window_margin;
    acx = dcx + glass_off[0] + active_off[0];
    acy = s_c + glass_off[1] + active_off[1];
    // chamfered viewing window
    hull() {
        translate([acx - aw/2, acy - ad/2, -eps]) cube([aw, ad, eps]);
        translate([acx - aw/2 - wall, acy - ad/2 - wall, wall]) cube([aw + 2*wall, ad + 2*wall, eps]);
    }
}

// ESP32 holder, in ESP32 coordinates
module esp_holder() {
    holder_h = pcb_top + 0.8;
    wx = -snap_fit - snap_t;   // front face of the antenna end
    // side walls, open towards the back wall
    for (y = [-esp_fit - holder_t, esp_w + esp_fit])
        translate([1, y, -eps]) cube([esp_l - 2, holder_t, holder_h + eps]);
    // ribs that press into the PCB edges, tapered on top as a lead-in
    for (side = [0, 1], x = [esp_l * 0.3, esp_l * 0.7])
        translate([x, side ? esp_w : 0, 0]) mirror([0, side, 0])
            hull() {
                translate([-0.75, -esp_fit - eps, -eps]) cube([1.5, esp_fit + esp_grip + eps, pcb_top - 0.2]);
                translate([-0.75, -esp_fit - eps, holder_h - eps]) cube([1.5, eps, eps]);
            }
    // end stop between the snap arms
    translate([wx, snap_w - esp_fit + 0.6, -eps])
        cube([snap_t, esp_w + 2*esp_fit - 2*snap_w - 1.2, holder_h + eps]);
    if (chip_up) {
        // support pads between the pin rows
        for (x = [0.8, esp_l/2 - 2])
            translate([x, pin_clear, -eps]) cube([4, esp_w - 2*pin_clear, pcb_bot + eps]);
    } else {
        // chip side down: corner ledges at the antenna end; the reset and boot
        // buttons sit next to the USB-C connector, so that end rests on the connector
        for (y = [-esp_fit, esp_w - ledge])
            translate([0.5, y, -eps]) cube([ledge, ledge + esp_fit, pcb_bot + eps]);
        translate([esp_l - 6, esp_w/2 - 3, -eps]) cube([6, 6, usb_z - usb_h/2 + eps]);
    }
}

module snap_sides() {   // the two snap arm positions along the antenna end
    for (y = [-esp_fit, esp_w + esp_fit - snap_w]) translate([0, y, 0]) children();
}

// snap arms with a hook over the PCB edge and a sloped lead-in on top
module snap_arms() {
    catch_z = pcb_top + 0.1;
    top_z = catch_z + 0.3 + 1.5 * (snap_nub + snap_fit);
    snap_sides() yextrude(0, snap_w)
        polygon([[-snap_fit - snap_t, -floor_t + snap_skin], [-snap_fit, -floor_t + snap_skin],
                 [-snap_fit, catch_z], [snap_nub, catch_z], [snap_nub, catch_z + 0.3],
                 [-snap_fit, top_z], [-snap_fit - snap_t, top_z]]);
}

// pockets in the floor around the snap arms
module snap_pockets() {
    snap_sides() translate([-snap_fit - snap_t - 0.6, -0.6, -floor_t + snap_skin])
        cube([snap_t + 1.1, snap_w + 1.2, floor_t - snap_skin + 1]);
}

// snap clips, in world coordinates
module both_sides() {
    children();
    translate([IL, 0, 0]) mirror([1, 0, 0]) children();
}

// extrude a 2D (x,z) profile along y
module yextrude(y0, len) {
    multmatrix([[1, 0, 0, 0], [0, 0, 1, y0], [0, 1, 0, 0]]) linear_extrude(len) children();
}

module clip_arm() {   // left side, on the plate
    translate([fit, clip_y - clip_w/2, -eps]) cube([clip_t, clip_w, clip_h + eps]);
    // hook: steep catch below, gentle lead-in above
    yextrude(clip_y - clip_w/2, clip_w)
        polygon([[fit + clip_t/2, nub_z0], [fit, nub_z0], [fit - clip_nub, nub_z0 + 1],
                 [fit - clip_nub, nub_z0 + 1.5], [fit, clip_h], [fit + clip_t/2, clip_h]]);
}

module clip_gap() {   // left side, frees the clip from the lip
    translate([fit - 1, clip_y - clip_w/2 - 0.6, -eps]) cube([lip_t + 2, clip_w + 1.2, lip_h + 1]);
}

module clip_groove() {   // left side, in the body wall
    translate([-clip_nub - 0.2, clip_y - clip_w/2 - 0.5, nub_z0 - 0.3])
        cube([clip_nub + 0.2 + eps, clip_w + 1, clip_h - nub_z0 + 0.6]);
}

// port cutout, in world coordinates
module port_cuts() {
    translate([esp_x + esp_w/2, D_bot - 1.5, usb_z]) slot_y(usb_cut[0], usb_cut[1], wall + 2.5);
}

// the body's port opening: a pocket for the plug overmold from the connector end outwards,
// then an opening the size of the connector whose top edge holds the connector down
module body_port_cuts() {
    hole_bot = usb_z - usb_h/2 - 0.5;
    hole_top = usb_z + usb_h/2 - usb_press;
    translate([esp_x + esp_w/2, D_bot + 0.9, usb_z]) slot_y(usb_cut[0], usb_cut[1], wall + 1);
    translate([esp_x + esp_w/2, D_bot - 1.5, (hole_bot + hole_top) / 2])
        slot_y(usb_w + 0.6, hole_top - hole_bot, wall + 2.5, 0.8);
}

module body() {
    difference() {
        union() {
            difference() {
                intersection() {
                    xextrude(-wall, IL + 2*wall) offset(r = wall) inner_profile(0);
                    translate([-500, -500, 0]) cube(1000);
                }
                xextrude(0, IL) inner_profile(1);
            }
            face_frame() display_adds();
        }
        face_frame() display_cuts();
        body_port_cuts();
        if (clips) both_sides() clip_groove();
    }
}

module plate() {
    difference() {
        union() {
            // floor, with a small bottom chamfer against elephant's foot
            hull() {
                translate([-wall + ef, -wall + ef, -floor_t])
                    cube([IL + 2*wall - 2*ef, D_bot + 2*wall - 2*ef, eps]);
                translate([-wall, -wall, -floor_t + ef])
                    cube([IL + 2*wall, D_bot + 2*wall, floor_t - ef]);
            }
            // lip, front side follows the slant of the face, chamfered top edge
            // as a lead-in so the body slides on easily
            difference() {
                hull() {
                    xextrude(fit, IL - 2*fit)
                        polygon([[fit, 0], [fit + (lip_h - lead)*tan(lean), lip_h - lead],
                                 [D_bot - fit, lip_h - lead], [D_bot - fit, 0]]);
                    xextrude(fit + lead, IL - 2*fit - 2*lead)
                        polygon([[fit + lip_h*tan(lean) + lead, lip_h - eps], [fit + lip_h*tan(lean) + lead, lip_h],
                                 [D_bot - fit - lead, lip_h], [D_bot - fit - lead, lip_h - eps]]);
                }
                xextrude(fit + lip_t, IL - 2*fit - 2*lip_t)
                    polygon([[fit + lip_t - tan(lean), -1], [fit + lip_t + (lip_h + 1)*tan(lean), lip_h + 1],
                             [D_bot - fit - lip_t, lip_h + 1], [D_bot - fit - lip_t, -1]]);
                if (clips) both_sides() clip_gap();
            }
            if (clips) both_sides() clip_arm();
            esp_frame() esp_holder();
        }
        port_cuts();   // keeps the lip out of the plug opening
        esp_frame() snap_pockets();
    }
    esp_frame() snap_arms();
}

module ghosts() {
    // ESP32 with the space its plugs take
    %esp_frame() {
        translate([0, 0, pcb_bot]) cube([esp_l, esp_w, esp_t]);
        translate([esp_l - 7.5, (esp_w - usb_w)/2, chip_up ? pcb_top : pcb_bot - usb_h])
            cube([7.5 + usb_overhang, usb_w, usb_h]);
        for (y = [0, esp_w - 2.6]) {
            translate([1.1, y, pcb_top]) cube([esp_l - 2.2, 2.6, esp_plug_h]);
            // pin stubs and solder on the other side
            translate([1.1, y + 0.5, chip_up ? 0.5 : pcb_bot - usb_h])
                cube([esp_l - 2.2, 1.6, chip_up ? pcb_bot - 0.5 : usb_h]);
        }
    }
    %face_frame() {
        translate([dx0, dy0, -frame_h]) cube([disp_w, disp_d, disp_t]);
        translate([dcx + glass_off[0] - glass_w/2, s_c + glass_off[1] - glass_d/2, -glass_h])
            cube([glass_w, glass_d, glass_h]);
        // display plugs
        translate([dcx - 9, dy0 + disp_d - disp_hdr_y - 1.3, -hdr_d]) cube([18, 2.6, disp_plug_h]);
    }
}

module body_print() { translate([0, D_bot, IH + wall]) rotate([180, 0, 0]) body(); }
module plate_print() { translate([0, 0, floor_t]) plate(); }

if (part == "body") {
    body_print();
} else if (part == "plate") {
    plate_print();
} else if (part == "assembly") {
    color("SteelBlue") plate();
    color("LightGray", 0.6) body();
    ghosts();
} else if (part == "section") {
    difference() {
        union() { color("SteelBlue") plate(); color("LightGray") body(); }
        translate([IL/2, -50, -50]) cube(200);
    }
    ghosts();
} else {
    plate_print();
    translate([IL + 2*wall + 10, 0, 0]) body_print();
}
