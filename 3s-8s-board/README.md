# BattHub 3S-8S board

[All versions](../README.md)

One 120 × 110 mm board for packs from 3S to 8S, with six switched outputs.

![3S-8S board, connector side](img/connector-side.jpg)

| Output | Supply | Limit |
| --- | --- | --- |
| 1 and 2 | 5 V on USB-C, from converters on the board | 5 A each |
| 3 to 5 | Pack voltage, with current reading. Add a converter module for other voltages | 5 A each |
| 6 | Pack voltage, for a motor driver or another heavy load. Locks out above 31.5 V | 15 A |

## How it works

![Block diagram of the 3S-8S board](img/block-diagram.png)

- **Charging:** from USB-C at 28 V or a 12 to 28 V supply. The cell count is set on the board.
- **Isolation:** the master switch breaks the battery path, and four relays open the balance leads. A second contact on the switch opens the relays even while a charger or supply runs the board.
- **Switches:** each output runs only if its own switch is closed and the controller asks for it. An open switch always wins.
- **Motor braking:** a plug for a brake resistor takes the energy when the pack can't. It acts at 30.4 V.
- **Extras:** data plugs for two single-board computers, a socket for a WiFi module, and a plug for lights and a buzzer.

## Board

537 parts. The connectors, fuses, relays and large capacitors are on one side, where they can be soldered by hand. The chips and small parts are on the other side (below), for machine assembly.

![3S-8S board, chip side](img/chip-side.jpg)

Figures are design values. The board pictures are renders.
