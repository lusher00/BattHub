# BattHub

BattHub sits between a battery and everything it powers. It balance charges and protects the pack, switches and protects each output, and disconnects the battery completely when it is off, balance leads included.

There are three versions. Each has its own folder with pictures, a diagram and the details.

| | [6S board](6s-board/) | [3S-8S board](3s-8s-board/) | [Modular, 3S to 13S](modular-3s-13s/) |
| --- | --- | --- | --- |
| | [![6S board](6s-board/img/connector-side.jpg)](6s-board/) | [![3S-8S board](3s-8s-board/img/connector-side.jpg)](3s-8s-board/) | [![Modular battery core](modular-3s-13s/img/core.jpg)](modular-3s-13s/) |
| **In short** | The compact, low-cost one | One board for more pack sizes | A battery core with plug-in supply modules |
| **Pack** | 6S, 18 to 25.2 V | 3S to 8S, 9 to 33.6 V | 3S to 13S, 9 to 54.6 V |
| **Outputs** | 5: two 5 V USB-C, 15 V, 5 V, pack voltage | 6: two 5 V USB-C, four at pack voltage | Up to 6 modules: USB-C to 60 W, 5 V, 3.3 to 24 V, pack voltage, motor supply |
| **Charging** | USB-C (20 V) or a 12 to 24 V supply | USB-C (28 V) or a 12 to 28 V supply | USB-C (28 V) or a 12 to 28 V supply |
| **Size** | 100 × 100 mm | 120 × 110 mm | Core 150 × 100 mm, modules from 56 × 50 mm |

## What they share

- **Balance charging.** A cell monitor watches and balances every cell, and a separate chip stops the charger if a cell goes too high.
- **Real isolation.** The master switch physically breaks the battery path, and relays open the balance leads.
- **Protected outputs.** Each output has its own switch input and its own short-circuit protection.
- **Bench power.** An external supply can charge the pack and run the loads, with or without a battery.
- **Clean shutdown.** Single-board computers are asked to shut down before their power is cut.

Figures are design values. The board pictures are renders.
