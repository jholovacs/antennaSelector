import pcbnew

PCB = "at14-wifi-controller.kicad_pcb"
board = pcbnew.LoadBoard(PCB)
j2 = board.FindFootprintByReference("J2")
want = {"1": "GND", "2": "NO1", "3": "NO2", "4": "NO3", "5": "NO4"}
for p in j2.Pads():
    name = want.get(p.GetNumber())
    if not name:
        continue
    net = board.FindNet(name)
    if net is None:
        raise SystemExit(f"missing net {name}")
    p.SetNet(net)
    print("set", p.GetNumber(), p.GetNetname())
print("fp", j2.GetFPIDAsString(), "rot", j2.GetOrientationDegrees())
f = pcbnew.ZONE_FILLER(board)
f.Fill(board.Zones())
board.Save(PCB)
print("saved")
