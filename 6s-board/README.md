# BattHub 6S board

[All versions](../README.md)

The compact, low-cost version: one 100 × 100 mm board that balance charges a 6S pack, isolates it, and makes the supplies a small machine needs.

![6S board, connector side](img/connector-side.jpg)

| Output | Supply | Limit |
| --- | --- | --- |
| 1 and 2 | 5 V on USB-C, set to 5.3 V to make up for the cable | 5 A each |
| 3 | 15 V | Planned for 3 A |
| 4 | 5 V, three pairs on one plug | 5 A in total |
| 5 | Pack voltage | 15 A |

Outputs 1 to 4 each have their own converter on the board.

## How it works

![Block diagram of the 6S board](img/block-diagram.png)

- **Charging:** from USB-C at 20 V or a 12 to 24 V supply, to at most 4.18 V per cell. A supply below pack voltage works too, because the charger steps it up.
- **Isolation:** the master switch breaks the battery path, and three relays open the balance leads. A second contact on the switch opens the relays even while the board is charging.
- **Switches:** each output runs only if its own switch is closed and the controller asks for it. An open switch always wins.
- **Extras:** data plugs for two single-board computers, a socket for a WiFi module, and a plug for lights and a buzzer.

## Board

421 parts on four layers. The connectors, fuses, relays and large capacitors are on one side, where they can be soldered by hand. The chips and small parts are on the other side (below), for machine assembly.

![6S board, chip side](img/chip-side.jpg)

![Copper layers of the 6S board](img/layout.jpg)

Figures are design values. The board pictures are renders.
