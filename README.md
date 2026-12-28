# BattHub


One board between a 3S to 13S LiPo pack and the supplies that run from it. It balance charges the pack from USB-C or a 12 to 28 V supply, which can also run everything with or without the pack. It gives two USB-C PD outputs, a protected battery pass-through, 12 V, 5 V and 3.3 V outputs, a WiFi module header, and a connection for add-on regulator boards.

This is a schematic draft. There is no board layout or firmware, and nothing has been built, simulated or tested.

![BattHub block diagram](docs/block-diagram.png)

| Path | What it is |
| --- | --- |
| `docs/requirements.md` | Requirements, limits and open checks |
| `docs/block-diagram.svg` | The block diagram above, as an editable drawing |
| `hw/BattHub-draft.pdf` | All schematic pages, main board first |
| `hw/main/` | KiCad project of the main board |
| `hw/motor/` | KiCad project of the first add-on, an adjustable motor supply |
| `hw/tools/` | Python generator for both schematics |

The generator writes both KiCad projects and checks every net against the intended connections. It also checks the drawing rule: every pin gets its own wire, leaving in the direction of the pin, and no two pins touch. It overwrites edits made to the schematics in KiCad:

```
python3 hw/tools/gen_schematic.py hw
```

Some footprints named `BattHub:...` are not drawn yet.
