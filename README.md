# BattHub

A battery core and a set of small power modules for 3S to 13S LiPo packs. The core balance charges the pack from USB-C or a 12 to 28 V supply, protects it, and has six identical module ports. The modules make USB-C PD, 5 V, an adjustable 3.3 to 24 V, and switched battery power, and all of them fit on one panel. A bench supply can also run everything with or without the pack.

This is a draft, and it is on hold: one assembled set was estimated at about $1,150 (see Cost in `docs/requirements.md`). The schematics are drawn and every part is placed on its board, but nothing is routed. There is no firmware, and nothing has been built or tested. Only the supply modules’ control loops have been simulated, with simplified models.

![BattHub block diagram](docs/block-diagram.png)

| Path | What it is |
| --- | --- |
| `docs/requirements.md` | Requirements, limits and open checks |
| `docs/block-diagram.svg` | The block diagram above, as an editable drawing |
| `docs/panel.png` | How one set of boards could share a panel |
| `hw/BattHub-draft.pdf` | All schematic pages (A3), core first |
| `hw/core/` | Battery core |
| `hw/usbc/` | USB-C PD output module |
| `hw/lowvolt/` | 5 V module for a fan, a lidar and the screen |
| `hw/adjustable/` | Adjustable supply module, 3.3 to 24 V, about 60 W |
| `hw/passthrough/` | Pass-through module: battery voltage, switched and protected |
| `hw/motor/` | Adjustable motor supply module, optional |
| `hw/BattHub.pretty/`, `hw/BattHub.3dshapes/` | Footprints and simple 3D shapes that KiCad’s libraries do not have |
| `hw/BattHub.kicad_wks` | Drawing sheet with a large title block |
| `hw/tools/` | Python generators for the schematics, footprints, 3D shapes and boards |

Each board is its own KiCad project. The generator writes them all, A3 pages divided into framed blocks, and checks every net against the intended connections. It also checks the drawing rule: every pin gets its own wire, leaving in the direction of the pin, no two pins touch, and no text overlaps. It overwrites edits made to the schematics in KiCad:

```
python3 hw/tools/gen_schematic.py hw
```

The boards come from `hw/tools/placement.json`, which holds the place of every part. A board file that exists is left alone unless `--force` is given:

```
python3 hw/tools/gen_footprints.py hw/BattHub.pretty
python3 hw/tools/gen_models.py hw/BattHub.3dshapes
python3 hw/tools/gen_board.py hw <folder with KiCad 7's footprint libraries>
```

`hw/tools/place.c` is the program that searched for the placement.
