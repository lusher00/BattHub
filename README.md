# BattHub

A battery core and a set of small power modules for 3S to 13S LiPo packs. The core balance charges the pack from USB-C or a 12 to 28 V supply, protects it, and has six identical module ports. The modules make USB-C PD, 5 V, an adjustable 3.3 to 24 V, and switched battery power, and all of them fit on one panel. A bench supply can also run everything with or without the pack.

This is a schematic draft. There is no board layout or firmware, and nothing has been built or tested. Only the supply modules’ control loops have been simulated, with simplified models.

![BattHub block diagram](docs/block-diagram.png)

| Path | What it is |
| --- | --- |
| `docs/requirements.md` | Requirements, limits and open checks |
| `docs/block-diagram.svg` | The block diagram above, as an editable drawing |
| `docs/panel.png` | How one set of boards could share a panel |
| `hw/BattHub-draft.pdf` | All schematic pages (A4), core first |
| `hw/core/` | Battery core |
| `hw/usbc/` | USB-C PD output module |
| `hw/lowvolt/` | 5 V module for a fan, a lidar and the screen |
| `hw/adjustable/` | Adjustable supply module, 3.3 to 24 V, about 60 W |
| `hw/passthrough/` | Pass-through module: battery voltage, switched and protected |
| `hw/motor/` | Adjustable motor supply module, optional |
| `hw/tools/` | Python generator for all schematics |

Each board is its own KiCad project. The generator writes them all and checks every net against the intended connections. It also checks the drawing rule: every pin gets its own wire, leaving in the direction of the pin, and no two pins touch. It overwrites edits made to the schematics in KiCad:

```
python3 hw/tools/gen_schematic.py hw
```

Some footprints named `BattHub:...` are not drawn yet.
