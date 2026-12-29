# BattHub: requirements

Dec 29, 2026

A battery core balance charges a 3S to 13S LiPo and protects it. Small modules plug into the core and make the supplies: USB-C at up to 60 W, 5 V, an adjustable 3.3 to 24 V, and switched battery power. Once it is installed, nothing gets unplugged: each output has a switch input, and the pack stays connected. BusBar’s charger chip stays; its cell monitor has to change, because it stops at 10 cells.

## Drafted scope: replace the robot’s wiring

BattHub would replace the fuse, main switch, both USB-C modules and the 5 V feed from the Pi. The request is a 3S to 13S pack, a switched battery pass-through for the claw, an easy way to add regulator boards, and a design split into modules that share one panel. The adjustable motor supply is an optional module. The rest is a proposal, drawn in the draft schematic. The split into a core and modules is agreed. Every part is placed on its board and nothing is routed. The project is on hold since 2026-12-29 because of its cost.

| In the robot today | On BattHub | Change to the draft |
| --- | --- | --- |
| Fuse and main switch | A real disconnect switch that breaks the battery path, a small main switch for a clean shutdown, an electronic cutoff and a plug-in backup fuse | Pack path sized for about 23 A continuous and 38 A peak, up from 7 A. The worst case is a nearly empty 3S pack |
| Switch to the claw | Switched battery pass-through, 15 A, with a lockout above 31.5 V | Pass-through module. Regulated motor power is the optional motor module |
| Switch to the bone | Its own regulated 12 V, switched | Adjustable module with its 12 V jumper bridged, and a step-up/step-down converter straight from the battery |
| Switch to the Pi’s USB-C module | USB-C module | None |
| Switch to the router’s USB-C module | A second, identical USB-C module | None |
| 5 V rail fed from the Pi | 5 V, 8 A converter on the low-voltage module | New |
| Switches to the fan and lidar | Two switched 5 V outputs, about 1 A each | New |

All seven switches become small signal inputs. The main switch plugs into the core, and every other switch into the module it controls. The existing switches can stay but no longer carry load current.

**Size:** 150 x 100 mm for the core, and 56 x 50 to 64 x 54 mm for the modules. The optional motor module is 74 x 62 mm, plus its brake resistor. See Size and heat. BusBar is 184 cm². These are the sizes with every part placed on one side; routing may change them.

### Claw: switched battery pass-through

The claw is a RoboClaw 2x7A, confirmed. It is rated for 6 to 34 V, and for 7.5 A continuous and 15 A peak on each of its two channels. The motors listed in the balance-bot code match a goBILDA part that stalls at 9.2 A on 12 V, or 18.4 A for both at once.

The pass-through module feeds the claw with battery voltage through a protected switch: 15 A continuous and 30 A for a moment. A second one can switch any other load.

- **Voltage lockout:** the switch stays off above 31.5 V, without firmware, because the RoboClaw’s limit is 34 V. A full 7S pack is 29.4 V and a full 8S pack is 33.6 V, so the claw runs from the pack on 3S to 7S.
- **Other loads:** one solder jumper turns the lockout off, and one resistor changes its voltage. Firmware has a matching setting. With the lockout off, never connect the RoboClaw to 8S or more.
- **Braking:** the energy normally goes back into the pack. A brake resistor can plug into the pass-through module for when the pack cannot take it: a bench supply runs the loads, or the pack is full or cut off.
- **When the resistor acts:** at 30.4 V in hardware, just below the lockout. Firmware brakes earlier, 1.5 V above a bench supply or 1 V above a full pack. That earlier level needs the core and the module’s controller to be running.
- **Resistor:** 2.2 ohm, 50 W, the same as on the motor module. It takes up to 14 A (420 W) in short pulses, and no single pulse lasts longer than about 0.8 s. The plug can stay empty. It has three ways with the middle one unused, so it cannot be swapped with the claw’s.

The motors are 12 V, so the robot’s own software has to do two things:

| Setting | 3S | 4S | 7S |
| --- | --- | --- | --- |
| Highest motor duty, 12 V divided by the pack voltage | 95% when full | 71% when full | 41% when full |
| RoboClaw maximum battery voltage | 14.5 V | 18.5 V | 31 V |

The duty limit should follow the measured pack voltage. The RoboClaw has no such limit of its own.

### Core and modules

The core works alone as a balance charger and battery protector. It has six identical ports, and any module works in any of them.

| Board | What it does | Its switches |
| --- | --- | --- |
| Core | Fuse, master disconnect, cell monitor, balance relays, charger, USB-C charge port, bench supply, main controller, WiFi header, plug for the lights and buzzer | Main |
| USB-C module, two fitted | 5 to 20 V, up to 60 W. Data plug for the SBC (single-board computer, such as a Pi or a Bone) it feeds | One |
| Low-voltage module | 5 V for the fan, the lidar and the screen | Two |
| Adjustable module | 3.3 to 24 V, about 60 W, set by a solder jumper. 12 V for the Bone. The same data plug | One |
| Pass-through module | Battery voltage for the claw, with a brake resistor plug | One |
| Motor module, optional | 3.6 to 30 V for the motors, with a brake | One |

Every module lead has the same plug on both ends, a 4-way plug-in screw terminal with two power and two signal contacts:

| Contact | What it carries |
| --- | --- |
| Battery + and − | Pack voltage, 9 to 54.6 V, through that port’s own plug-in fuse |
| Data | One serial wire shared by all modules. The core asks, and one module answers at a time |
| Run | High while the main switch is on. When it drops, or the wire breaks, the module cuts its outputs in hardware |

- **A processor on every module:** the USB-C module needs one with USB-C PD hardware, about $7 at JLC. The others need a simple one, about $1.45.
- **Why one data wire:** it needs no bus chips. It suits short leads inside one robot, not long cables.
- **If the data wire fails:** the switches, the run wire and the short-circuit cutoffs still work.
- **A plain regulator without a processor** can use a port too. It then runs whenever the pack switch is on.
- **A short in a module lead** can trip the whole core before that port’s fuse blows. Everything then drops, and the core retries.

Rules for a module: accept 60 V in, make its own low-voltage supply, keep its loads off until the run wire is high, have at most about 100 µF at its input, protect its own outputs, and never feed energy back, except braking energy from the claw.

The basic set was estimated to fit on one panel of about 180 x 158 mm; with the parts placed it needs a larger one, not worked out yet. It holds the core, two USB-C, low voltage, adjustable and pass-through modules. JLC [charges assembly setup again for each extra design](https://jlcpcb.com/help/article/pcb-assembly-price), about $26 for boards with parts on one side, so roughly $100 more per order. Later orders can hold only the modules that change.

### Connectors

Every wire the installer connects goes into a plug-in screw terminal (Phoenix style), at the smallest pitch that carries the current. Both halves are in stock at JLC.

| Used for | Pitch | Rating | Wire |
| --- | --- | --- | --- |
| Switches, SBCs, 5 V outputs, pack temperature sensor, lights and buzzer | 2.54 mm | 4 A | 28 to 20 AWG |
| Adjustable output, 5 A | 3.5 mm | 8 A | 28 to 16 AWG |
| Module leads, claw, brake resistor, bench supply | 5.08 mm | 15 A by IEC, 10 A by UL | 24 to 12 AWG |

- **Not terminals:** the pack and the master disconnect each take an XT60 or two ring lugs on M4 bolts (10 to 14 AWG), in the same spot. Bare lugs are live while the pack is wired in, so they need a cover. The balance lead (JST XH), USB-C and the screen’s plug match what they connect to, and the WiFi and programming headers stay pin headers.
- **Module leads:** four wires, 1 to 1. The core’s pins are live, recessed in the housing. Unplug a lead only with the main switch off.
- **Vibration:** the plugs hold by friction, so tie the wires down close to them.

### Charge lights and buzzer

Four lights for the charge level and a low-battery buzzer sit off the core on a 6-wire lead, so they can go where they are seen and heard. They are ordinary panel parts wired to the plug: four LEDs without built-in resistors and a 3 V active buzzer, 30 mA or less. No extra board is needed. The core has the resistors and the protection, and runs normally with nothing plugged in.

### Motor module: adjustable motor supply

This optional board gives 3.6 to 30 V from any 3S to 13S pack, with a brake resistor instead of sending braking energy to the pack. With it, the claw’s lead moves from the pass-through module to this one, and the robot no longer needs the duty limit at 12 V. The output’s short-circuit cutoff needs at least 3.5 V to run, which sets the lower end. Below 6 V the output is for other loads, because the RoboClaw stops there. Its own controller runs it, and turns the motors off if the core goes silent for half a second.

The limit is about 200 W, and 15 A from the pack:

| Pack, nearly empty | At 12 V | At 24 V | At 30 V | Heat |
| --- | --- | --- | --- | --- |
| 3S, 9 V | 10.6 A | 5.3 A | 4.2 A | 9 to 11 W |
| 4S, 12 V | 14.1 A | 7.0 A | 5.6 A | 10 to 11 W |
| 5S to 8S | 15 A | 8.3 A | 6.7 A | 5 to 12 W |
| 13S, up to 54.6 V | 15 A | 8.3 A | 6.7 A | 5 to 16 W |

- **2 x 7 A at 12 V (168 W):** available from 4S up, and on 3S while the pack is above about 11.9 V.
- **Motor starts:** short peaks of about 18 A at 12 V, which is both motors stalled. On a nearly empty 3S pack this is right at the limit.
- **Who holds the limits:** firmware holds the 200 W and 15 A averages. Hardware limits the peak current, and the module’s controller switches it off if it overheats.

### Setting the motor voltage

There is no knob. Two solder jumpers on the board set a ceiling, and firmware can only go below it:

| Jumpers soldered | Ceiling |
| --- | --- |
| None (as built) | 12 V |
| First | 18 V |
| Second | 24 V |
| Both | 30 V |

With 12 V motors, leave both open. No firmware setting can then ask for more than 12 V. If the supply itself fails, firmware turns the output off when the voltage is too high, and a hardware cutoff acts at 33 V.

### Going above 200 W

| Limit | What it needs | Board area | Heat |
| --- | --- | --- | --- |
| 200 W (drawn) | 3S or more, reduced on an empty 3S or 4S | As drawn | up to 16 W |
| 300 W | 6S or more, and 20 to 30 V | About the same | up to 17 W |
| 450 W, 15 A at 30 V | 8S or more, and a two-phase converter | About 25 cm² more | 20 to 25 W |

Areas and heat are first-order estimates. The motor converter’s control loop still has to be simulated.

### Braking on the motor module

The supply only passes current one way, so braking energy never reaches the pack. A resistor on its own connector turns it into heat instead.

- **When it acts:** about 5% above the set voltage, at every setting. That is 12.6 V at 12 V and 31.6 V at 30 V.
- **At the 30 V setting:** the brake acts by 32.4 V in the worst case, a separate cutoff opens at 33.0 V, and the RoboClaw’s limit is 34 V. This is tight but holds on paper.
- **Resistor:** 2.2 ohm, 50 W, wirewound in an aluminium housing, bolted to the chassis. It takes 6 A (72 W) at 12.6 V and 14 A (450 W) at 31.6 V, in short pulses. Its pulse rating has to be checked for the part bought.
- **Its switch:** a 100 V transistor on the board. No single pulse lasts longer than about 0.8 s, even if the control circuit sticks.
- **RoboClaw setting:** maximum battery voltage 15 V for a 12 V output, and 33 V for a 30 V output.

| Resistor fault | What happens |
| --- | --- |
| Missing or a broken wire | Firmware sees it before the motors start and refuses to turn them on |
| Breaks while braking | Firmware turns the motor output off. The board cannot absorb the energy, so the RoboClaw’s maximum battery setting is the only protection left |
| Shorted, or its connector shorted | The motor output’s own cutoff opens in about 1.2 µs at the first brake pulse |
| Its return wire touches ground, or its switch fails on | The resistor heats all the time. Firmware sees it and turns the output off |

### Adjustable supply, set to 12 V for the Bone

One module makes any voltage from 3.3 to 24 V, at up to 5 A and about 60 W: 5 A up to 12 V, 3.3 A at 18 V, 2.5 A at 24 V. Six solder jumpers choose the voltage.

- **Jumpers:** 3.3, 5, 9, 12, 18 and 24 V. At least one has to be bridged. If several are, the lowest voltage wins. With none bridged, the output shuts itself off as it starts to rise, after a blip of a few volts at most (estimate).
- **Start voltage:** the jumper’s voltage, until a lower one is saved in the module’s own memory. After that it starts at the saved voltage. Adjusting without saving lasts until the next start.
- **Top of the range:** always the jumper’s voltage. Firmware can only go lower, down to 3.3 V. It is also what a connected load could see if the voltage control fails, so bridge the lowest jumper that covers what the load needs.
- **Moving the jumper:** a saved voltage counts only for the jumper it was saved with. After a change, the module starts at the new jumper’s voltage.

The Bone takes 9 to 18 V, so its module gets the 12 V jumper. The converter runs straight from the battery and steps up or down, so the output holds when the pack dips. The balance-bot log shows a 3S pack dipping from 10.5 to 7.6 V under motor load, which a step-down supply alone would pass on to the Bone. A fault on the 5 V supply does not reach it. BattHub’s own low-voltage cutoff needs a delay longer than those dips.

### Switched 5 V outputs

The fan, the lidar and the screen run from the low-voltage module. The currents are assumptions. The spare 5 V and 3.3 V outputs planned earlier are dropped, which saves about $14 in parts per set. A second adjustable module can make either voltage if one is needed later.

| Output | Count | Current each | Connector |
| --- | --- | --- | --- |
| 5 V: fan and lidar | 2 | About 1 A | 2-way plug-in terminal |
| 5 V for the screen | 1 | About 0.8 A | 4-pin, with the screen’s two signal wires |

- **Switches:** every output has its own switch input, except the screen, which follows the main switch.
- **5 V supply:** now 8 A instead of 4 A. The worst case adds up to 2.9 A. The converter is larger than needed because it is the same part as in the USB-C modules.
- **On a 3S or 4S pack:** everything at full load at once would pass the 23 A the pack path is sized for. Firmware lowers the motor power first.

### Switches and digital control

Decided: the master is a real disconnect, and every other switch turns its output off in hardware, without software. The controllers can also switch each output digitally, but only while that output’s switch is on. Everything works without a screen or a network.

- **Master disconnect:** a panel switch wired with two heavy wires, right behind the main fuse. When it is open, the core and every module are cut off from the battery, and relays open the balance leads too, so nothing can drain the pack. It has to be closed to charge the pack. It needs a DC switch rated for at least the fuse’s current at the pack’s full voltage; 32 V DC is enough up to 7S. The first robot needs no more than 10 A: fit a 15 A fuse (Littelfuse 0997015, same holder) and a 15 A or larger switch, and limit the total to 10 A in firmware. With the 30 A fuse, use a 30 A switch.
- **Balance leads:** each one runs through a small relay contact that opens by itself without power. A 4S pack needs 2 of the 7 relays, a 13S pack all of them. They use about 0.1 W each while the board runs. Below 13S, solder links join the unused inputs; never plug a bigger pack into a board with links.
- **Small main switch:** starts the off sequence: the claw goes off first, and the Pi and the Bone get time to shut down. Then the core drops the run wire and opens the pack switch, and all modules lose power. If the core’s controller is not running, the run wire drops by itself. Use this switch before opening the disconnect, which cuts everything at once.
- **Without a screen or network:** the saved power states and sequences decide what starts, and in what order. See Power states and sequences.
- **Digital control:** an SBC or a screen on the data link can also turn every output on and off while its switch is on. Nothing depends on it. An output turned off this way comes back by command, or when its switch is turned off and on. After a restart the digital “off” is forgotten, unless it was saved in the power state.
- **Off always wins:** an open switch, or a broken switch wire, holds its output off. No software can override it.
- **The Pi’s and the Bone’s switches are the exception:** they ask the SBC to shut down first and cut the power within 30 seconds, or at once if no SBC is plugged into the module’s data plug. A solder jumper makes them cut at once in hardware like the others.
- **No switch fitted:** bridge that output’s solder jumper, and it is controlled digitally only.
- **Changing the settings:** from a laptop on the charge port, or over the data link.
- **The screen:** a separate, general-purpose device. BattHub only gives it 5 V and an optional data link.

### The Pi and the Bone: clean shutdown, and each can switch the other off

The USB-C and adjustable modules have the same 5-way plug-in terminal for the SBC they power. It carries a 3.3 V serial link and two optional shutdown wires.

- **Clean shutdown:** the module asks the SBC to shut down, and cuts the power once it has halted, 30 seconds later at most. This happens when its switch or the main switch opens, when the pack is nearly empty, or when the other SBC asks.
- **Switching each other off:** the Pi can switch the Bone off and on, and the Bone can do the same to the Pi. If one hangs, the other can cut it at once and start it again.
- **Switches still win:** an SBC cannot turn on an output whose switch is open.
- **Starting again:** after a switch-off by request, ask from the other SBC, or turn that switch off and on.
- **Data:** pack voltage, current, cell voltages and faults are available to both SBCs over the same link.
- **Wiring:** three wires are enough, two for data and ground. Each SBC needs a small service program, which is not written yet. A Pi can use the two shutdown wires without one.
- **An SBC that is off gets no power from the plug,** because the module only pulls its lines low.

### Power states and sequences

Every installation has its own order, so the order is a table stored in the core, not code. The core runs it the same way every time, without a screen or network.

A **power state** names which outputs are on, and at what voltage. Off, Charging, Running, Low battery and Fault are built in, and more can be added, such as “Parked” with only the router on. Moving from one state to another runs a **sequence**, a list of steps:

| Part of a step | Choices |
| --- | --- |
| Do | Turn an output on or off, set a voltage, or ask an SBC to shut down |
| Then wait for | A fixed time, voltage reached, no fault, or an SBC reporting “ready” or “halted” |
| Time limit | From 1 ms to 5 minutes |
| If it takes too long | Carry on, try again, or back out to another state |

- **Tight timing:** the core loads each module with its steps in advance, then starts them all with one broadcast. Fixed times should land within about 1 ms of each other. That is a design target, not a measurement. A step that waits for a voltage or an SBC adds a few milliseconds.
- **Rigid:** nothing turns on before its step. Module outputs stay off until the core starts the sequence. A new table is checked before it is accepted, and it cannot change while a sequence runs.
- **Repeatable:** the same table gives the same order every time. The core logs the time and result of every step, so two runs can be compared.
- **Dependencies:** an output can need another one. If the Bone goes off for any reason, the claw can go off first or with it. If a needed output fails or its switch is off, the ones that depend on it stay off.
- **What always wins:** an open output switch, a short-circuit cutoff and the master disconnect act at once, whatever the sequence says.
- **Switching off in order:** when the main switch opens, the core keeps the run wire high until the off sequence is done, 60 s at most. If the core’s controller is not running, the run wire drops by itself after about 0.1 s.
- **What each module can see:** the USB-C, adjustable, pass-through and motor modules measure their output voltage. The outputs of the low-voltage module only report “no fault”.

The table can be changed from a laptop on the charge port or from an SBC on a data plug, and saved as a file to copy to another BattHub. This is the starting table for the first robot. The router is only needed out of WiFi range, so its own switch decides: with the switch off, the sequence skips it without waiting. Switched on later, it starts at once.

| Order | Switching on | Switching off |
| --- | --- | --- |
| 1 | Router, only if its switch is on, then wait 60 s for its WiFi | Claw, within a few milliseconds |
| 2 | Pi | Ask the Bone and the Pi to shut down |
| 3 | Fan and lidar, once the 5 V supply is good | Bone and Pi, each once it has halted, 30 s at most |
| 4 | Bone | Lidar, fan, and the router if it is on |
| 5 | Claw, once the Bone reports “ready” | |

- **Why the router goes first:** the Pi and the Bone prefer its WiFi. If it is missing when they boot, they join another network and stay there until they are told to change or reboot.
- **The 60 s is an estimate,** because the router does not report when it is ready. Measure it from power-on until its WiFi appears, and add a margin.
- **Router switched on later:** the core tells both SBCs over their data plugs once the wait is over, and their service program can move them to the router’s WiFi without a reboot.

### Bench supply: charge, run, or both

A second power input takes a bench supply, a power brick or a car socket: 12 to 28 V, up to about 10 A, on a plug-in terminal with its own plug-in fuse. It charges the pack and powers the whole system, with or without a battery.

| Situation | Who runs the loads | The pack |
| --- | --- | --- |
| Supply set above the pack voltage | The supply, directly | Charges at the same time, through the balance charger |
| Supply set below the pack voltage | The pack | The charger refills it. Loads above the charging power drain it slowly |
| No pack, or master disconnect open | The supply, directly | Stays isolated |
| Supply unplugged or sags | The pack takes over at once | Discharges as usual |

- **No uncontrolled charging:** while the supply runs the loads, a transistor blocks the path from the loads back to the pack. Only the balance charger can put current into it.
- **Protection:** a reversed lead does nothing, and the input turns off above about 30 V. A short on the load side opens at about 30 A, an overload at about 15 A.
- **Supply limit:** a saved setting tells the charger how much current it may take, 3 A as delivered. If the supply sags, charging slows down first.
- **Voltage without a battery:** the claw gets the supply’s voltage directly, so 12 to 16 V suits the 12 V motors.
- **Motor braking:** while the supply runs the loads, the pack cannot take braking energy. The brake resistor on the pass-through module takes it. Set the RoboClaw’s maximum battery voltage about 3 V above the supply. Without the resistor, the voltage rises until the RoboClaw’s own setting acts, so slow down gently.
- **USB-C:** a 28 V charger on the USB-C port can run the system the same way, within its 140 W. If both are plugged in, only one is used at a time.
- **Without a battery, a controller restart cuts the loads for a moment.** With a pack fitted, the pack takes over.

### WiFi header

An 8-pin header takes a WiFi module or dev board, such as an ESP32-S3. It has its own 3.3 V feed, about 1 A, and a serial link. The controller can restart the module and load new firmware into it. BattHub works the same without it: the module can ask for a change, but switches, limits and protection stay in the controller.

### Screen

The plan is to add an [Amazon screen](https://www.amazon.com/dp/B0FCXDVBVZ). A search result for that product number names it as an ESP32-2432S028R: 2.8 inch touch, with its own ESP32. The listing itself could not be opened. Versions differ: the one with two USB ports shows inverted colours until its firmware is set for it, and some batches wire CN1 differently, as noted below.

| Item | What the [pin list](https://github.com/witnessmenow/ESP32-Cheap-Yellow-Display/blob/main/PINS.md) and a [board guide](https://deepbluembedded.com/esp32-2432s028r-cheap-yellow-display-pinout-datasheet-schematic/) say |
| --- | --- |
| Supply | 5 V. About 115 mA typical, with peaks of a few hundred mA |
| Signals | 3.3 V, not 5 V tolerant |
| Connectors | Three 4-pin, 1.25 mm pitch: P1 (5 V, serial, ground), CN1 and P3 (free pins) |
| Free pins | IO22, IO27, and IO35 as an input only |

- **Wiring:** 5 V and ground go to P1, and the two signal wires go to IO22 and IO27 on CN1. P1’s own serial input is shared with the screen’s USB chip, which would fight BattHub for the line. Some batches leave IO22 unconnected on CN1; it is also on P3.
- **What it shows (proposed):** pack and cell voltages, charging, output states and faults.
- **What it can do (proposed):** turn an output off, and back on only while that output’s switch is on.
- **What it cannot do:** affect protection. BattHub works the same with the screen missing or crashed.

The screen’s own firmware is not part of this work yet.

### Short circuits

The rule: a short must not blow up the board. Every output now has its own cutoff that works without firmware. A short on one output should not drop the others. None of this has been tested on hardware.

| Where | What trips | How fast | How it recovers |
| --- | --- | --- | --- |
| USB-C outputs 1 and 2 | TCPP02-M18 opens the output at about 6 A; the converter also limits its own current | 3 to 8 µs | Controller resets it and retries |
| USB-C output if its converter fails shorted | Hardware cutoff, about 1.4 V above the set voltage | A few µs, calculated | Stays off; needs repair |
| 5 V converter fails shorted | Hardware cutoff above 5.8 V. The loads see a peak of about 6.5 V | 2 to 3 µs, calculated | The port’s fuse blows or the core turns off; replace the module |
| Claw or motor module output, dead short | TPS48111 opens the FET at about 60 A | 1.2 µs | Stays off until its switch is turned off and on |
| The same two, overload | TPS48111, above about 36 A for the claw, and 24 A on the motor module | About 15 ms | Same |
| Adjustable output | The converter limits the current to 5 A. If it fails and the output goes 22 % above the jumper’s voltage (14.8 V at 12 V), a TPS48111 cuts its input | About 1 µs for the input cutoff | Overload and short: retries by itself. Input cutoff: stays off until its switch is turned off and on |
| Fan and lidar | TPS2553 holds the current at about 1 A | 2 µs | Controller turns it off; switch off and on to retry |
| Screen supply | TPS2553-1 holds the current at about 0.8 A, then turns off | 2 µs to limit, about 7.5 ms to turn off | The controller resets it |
| Switch and data wires touching ground | Nothing needed; a switch wire reads as “on” |  | When the short is removed |
| Switch and data wires touching pack voltage, up to 54.6 V | Series resistors and clamps protect the controller, but not the SBC on the data plug | At once | When the fault is removed |
| Module lead or module input | The cell monitor opens the pack FETs at about 100 A, or that port’s fuse blows | Which comes first still has to be checked | The core retries. Remove the short, and replace the fuse if it blew |
| Any output whose own cutoff fails | Cell monitor opens the pack FETs at about 100 A | Set in firmware, above 50 µs | Everything drops; the controller stays on and retries |
| Pack connected backwards | The reverse-polarity FET stays off | At once | Connect it correctly |
| The board itself fails | 30 A plug-in fuse | Milliseconds | Replace the fuse |

Four limits remain:

- **Pack leads:** nothing on the board can protect the wires between the pack and the board. Keep a fuse in the lead at the pack.
- **Fuse rating:** the plug-in fuse is rated to break 1000 A at 58 V. A strong pack can deliver more, which is another reason for the fuse at the pack.
- **Balance and thermistor leads:** a short between two balance wires shorts a cell through thin wire, as with any balance lead. The thermistor input has no protection against pack voltage.
- **5 V supply:** it covers every 5 V output in overload at once.

Short tests for the first board. Start from a current-limited supply, then repeat with a fused pack at 3S, 7S and 13S. On 8S and up, check first that the claw output refuses to turn on. Step 7 is for the motor module, at 12 V and 30 V.

1. Reverse the pack input at a 0.1 A limit and check that almost nothing flows.
2. Turn each output on into a short.
3. Short each output while it runs at full load.
4. During each short, watch the pack bus and the other outputs, and check that the Pi output does not reset.
5. Hold each short for one minute and check the temperature.
6. Remove the short and check that the output recovers as in the table.
7. Push the motor output up from an outside supply. Check that the brake acts about 5% above the set voltage and that the cutoff opens near 33 V. Repeat with the brake resistor missing, broken mid-test and shorted. On the pass-through module, check that the brake acts near 30.4 V, below the lockout.
8. Touch each switch and data wire to ground, then to pack voltage through a 0.1 A limit.
9. Disable the motor cutoff on a sacrificial board and check that the cell monitor opens the pack FETs.

### Main switch

Turning the small main switch off runs the off sequence: motors first, within a few milliseconds, then the rest in order. The Pi and the Bone get up to 30 s to shut down. Charging still works with the main switch off.

### Assumptions to confirm

- **Bone current:** about 1 A at 12 V or less, with no motors or servos driven from the Bone. No measured figure was found.
- **Fan and lidar:** up to about 1 A each at 5 V.
- **Switch chip:** the TPS48111 replaces BusBar’s LM5060, which reacts too slowly to a dead short. JLC had 9,901 on 2026-12-28.

Sources: [RoboClaw 2x7A datasheet](https://core-electronics.com.au/attachments/localcontent/roboclaw_datasheet_2x7A_42292ec1521.pdf), [RoboClaw manual](https://www.superdroidrobots.com/docs/roboclaw_user_manual.pdf), [motor specification](https://www.gobilda.com/content/spec_sheets/5203-2402-0005_spec_sheet.pdf), [BeagleBone Blue specification](https://wiki.seeedstudio.com/BeagleBone_Blue/), [LM5060 datasheet](https://www.ti.com/lit/gpn/lm5060), and the robot’s own code and logs.

## Requirements

Rows marked Assumed are proposals. The rest was asked for or follows from BusBar’s design.

| Item | Requirement | Basis |
| --- | --- | --- |
| Pack | LiPo, 3S to 13S, 9.0 V to 54.6 V | Asked for |
| No unplugging | Once installed, the pack, the outputs and their loads stay connected. Everything is controlled by switching, with a real master disconnect | Asked for |
| Charge port | Its own USB-C port, used only for power in and firmware updates | Asked for; the updates are assumed |
| Modules | A battery core with six identical ports, and small modules made together on one panel | Asked for |
| USB-C outputs | Two identical USB-C modules, up to 60 W each | Asked for |
| Switch inputs | Main on the core. On the modules: one per USB-C output, claw, Bone, fan and lidar. Closed is on, open is off | Asked for; the polarity is assumed |
| Output voltages | 5, 9, 15 and 20 V at up to 3 A, and 5 V at 5 A | Assumed. Only 5 V at 5 A needs a 5 A cable; it is there for a Pi 5 |
| Outputs while charging | Both can stay on | Assumed |
| Charge input | USB-C: 28 V, 5 A (140 W). Bench supply: 12 to 28 V, up to about 10 A, which can also run the system with or without a pack | Same as BusBar |
| Charge current | Up to 5 A | Same as BusBar |
| Balancing | External bleed, 22 ohm per cell, about 190 mA | Same as BusBar |
| Cell protection | BusBar’s cell-count interlock and separate overvoltage protector | Same as BusBar |
| Output power on small packs | Throttled by cell count, as in the table below | Agreed, to save space |
| Other outputs | Switched battery pass-through for the claw, a free port for another module, an adjustable 3.3 to 24 V output at about 60 W (12 V for the Bone), two 5 V outputs (fan and lidar) and a screen connector. Optional module: adjustable motor output, 3.6 to 30 V, about 200 W | Pass-through, add-on boards and motor range asked for; the rest drafted from the robot’s wiring |

Power limits hold down to 3.0 V per cell, so they do not change as the pack drains:

| Pack | Each output, up to | Both outputs | Pack current when empty |
| --- | --- | --- | --- |
| 3S | 25 W (5 V, 5 A) | 50 W | about 6.0 A |
| 4S | 27 W (9 V, 3 A) | 54 W | about 4.8 A |
| 5S | 27 W (9 V, 3 A) | 54 W | about 3.9 A |
| 6S | 45 W (15 V, 3 A) | 90 W | about 5.4 A |
| 7S to 13S | 60 W (20 V, 3 A) | 120 W | about 6.1 A at 7S, 3.3 A at 13S |

The outputs only step down, so their highest voltage has to stay below an empty pack. These pack currents cover the two USB-C outputs alone, at 93 % efficiency. With the motors and the Bone, the pack side is sized for about 23 A continuous and 38 A peak.

At 140 W in and 95 % efficiency, the charge current is:

| Pack | Full voltage | Charge current |
| --- | --- | --- |
| 3S to 6S | 12.6 to 25.2 V | 5 A |
| 8S | 33.6 V | about 4.0 A |
| 10S | 42.0 V | about 3.2 A |
| 12S | 50.4 V | about 2.6 A |
| 13S | 54.6 V | about 2.4 A |

## Switching instead of unplugging

For storage, open the master disconnect: the board then draws nothing, and the pack only loses its own self-discharge. With the disconnect closed, the small main switch off and no charger, the board stays in standby at about 0.1 mA.

| Event | What the board does |
| --- | --- |
| Switch closed | Starts that output |
| Switch opened | Turns that output off and discharges it, so the load sees the same thing as a pulled cable. The modules of the Pi and the Bone first ask them to shut down, and wait up to 30 s |
| Charger plugged in, master disconnect closed | Wakes, checks the cells and charges. No button or other step |
| Charger removed | The outputs carry on. With the main switch off, it returns to standby |
| Pack reaches 3.0 V per cell | Turns the outputs off and drops to its lowest current |
| Empty pack is recharged | Outputs whose switch is still on come back by themselves |
| Overload or short on an output | Turns that output off and retries. Turning the switch off and on also clears it |
| Controller hangs | A watchdog restarts it |

The estimated drain on the pack with the master disconnect closed is:

| State | 4S | 13S |
| --- | --- | --- |
| Standby: main switch off, cells still watched | 50 to 75 µA | 65 to 90 µA |
| Pack empty: monitor shut down, controller asleep | about 22 µA | about 40 µA |

The 47 uF input capacitor could add up to 47 µA by a typical leakage rating. Even then standby takes about 100 mAh a month at most, or 2 % of a 5 Ah pack.

Three limits remain:

- **An empty pack still needs charging soon, unless the master disconnect is open.** Below 2.5 V per cell the charger refuses the pack, and it would have to come out. From 3.0 V that takes roughly two to six months on a 5 Ah pack.
- **A clean shutdown needs a cable to the Pi and one to the Bone.** A sudden cut can corrupt their storage. Without the cable, the power is simply cut.
- **The main fuse plugs in.** It is a 30 A MINI blade fuse rated for 58 V, Littelfuse 0997030, in a holder at the board edge. It should only blow if the board itself fails. An ordinary 32 V car fuse also fits, but is only safe up to 7S. The 10 A fuse at the charger stays soldered; it blows only if a faulty charger puts out too much voltage.

The always-on supply runs whenever the master disconnect is closed. On BusBar the cell monitor switches it, and that would leave the controller unable to see a charger or a switch after a shutdown. Keeping it on costs about 6 µA.

## Parts

The charger, second-level protector and controller family carry over. The cell monitor changes, and so does every 60 V part on the pack side.

| Job | BusBar | This board | Why |
| --- | --- | --- | --- |
| Charger | BQ25756 | [BQ25756](https://www.ti.com/lit/gpn/BQ25756) | 14 cells and 70 V |
| Charge port PD controller | HUSB238A | HUSB238A | Same 28 V, 5 A input |
| Cell monitor | BQ76942 | [BQ76952](https://www.ti.com/product/BQ76952) | The [BQ76942](https://www.ti.com/product/BQ76942) stops at 10 cells; TI calls this its drop-in replacement, for 3 to 16 |
| Second-level protector | BQ77216 | [BQ77216](https://ti.com/lit/gpn/bq77216) | 3 to 16 cells. The 06 suffix (4.275 V trip) is in stock |
| Output converters, two | none | [LM70880](https://www.ti.com/lit/pdf/SNVSCD3) | 80 V, 8 A buck with the FETs inside, in a 6 x 6 mm package. The 4 A LM70840 cannot give 5 A |
| Output PD control, two | none | Controller, with [TCPP02-M18](https://st.com/en/protections-and-emi-filters/tcpp02-m18.html) | The controller has the PD hardware built in |
| Controller, core and USB-C module | STM32G0B1, 64 pin | [STM32G0B1](https://www.st.com/resource/en/datasheet/stm32g0b1re.pdf), 48 pin | One part number for both. JLC had 1,918 of the STM32G0B1CBT6 on 2026-12-28, at about $7.20 |
| Controller, other modules | none | STM32G030F6P6, the same part on all of them | About $1.45, with 7,065 in stock |
| Always-on supply | LM5165 | [LM5165](https://www.ti.com/lit/gpn/LM5165) | Rated to 65 V |
| Power FETs | 60 V | 100 V: IPT015N10N5 in the pack path, BSC040N10NS5 in the claw and motor switches, BSC0805LS elsewhere | 54.6 V leaves too little margin on 60 V parts |

JLC stock on 2026-12-28: BQ25756 7,432; BQ76952 8,570; BQ7721606 4,909; LM70880 389; BSC0805LS 6,765; TCPP02-M18 73. At two TCPP02-M18 per board, that is enough for prototypes only.

## Size and heat

BattHub is a battery core plus modules, wired together inside the robot. The limit is the opening the boards have to pass through, 118 x 85 mm. There is more room inside, so length matters less than width.

| Board | Size | Area |
| --- | --- | --- |
| Core | 150 x 100 mm, about 20 mm tall | 150 cm² |
| USB-C module, each | 56 x 50 mm | 28 cm² |
| Low-voltage module | 56 x 50 mm | 28 cm² |
| Adjustable module | 64 x 54 mm | 35 cm² |
| Pass-through module | 56 x 50 mm | 28 cm² |
| Motor module, optional | 74 x 62 mm | 46 cm² |

The core goes in end first. The sizes come from a first placement with all parts on the top side; nothing is routed yet. Parts on both sides would make the boards smaller, but assembly costs more. The basic set adds up to about 296 cm², against 151 cm² for the earlier single board. The extra area is plugs, port fuses, and a supply and controller on every module.

Each output makes about 2.5 to 3.2 W of heat at 60 W.

Charging at 140 W makes about 5 W of heat. Bleeding all 13 cells at once would add about 10 W, so firmware should limit how many cells bleed together. Four at a time is about 3 W.

## Cost

About $1,150 for one assembled basic set delivered to the US, and about $350 more for a second. This is an estimate from 2026-12-29, not a quote: the likely range for two sets is $1,250 to $2,200.

| For two sets | Estimate |
| --- | --- |
| Parts | $500 |
| JLC assembly | $510 |
| Bare boards | $100 |
| US tariff, 35% assumed | $390 |
| Shipping | $40 |

- **Setup fees dominate a single set:** JLC charges about $1.53 for each of roughly 210 different parts and about $26 for each of the five board designs, however many sets are built.
- **What would lower it:** fewer different resistor and capacitor values, fewer board designs, or building only the core.
- **The tariff is the biggest unknown.** A real quote needs routed boards.

## First use: 4S robot

This board was chosen for a 4S robot that runs a Raspberry Pi and a 5 V pocket router, both built in. At 4S it can give the Pi 25 W and the router 15 W, which draws about 3.6 A from an empty pack. Both can run while the pack charges. This section assumes a Pi 5.

|  | BusBar | This board, 3S to 13S | A 4S-only board |
| --- | --- | --- | --- |
| Pi 5 at 5 V, 5 A | Yes on paper, from the 5 V output; its connector needs changing | One USB-C module | An output designed for it |
| Router at 5 V | Adjustable output set to 5.0 V, up to 3 A | The second USB-C module | Second output |
| Charge with both connected | Yes, it has its own charge port | Yes, it has its own charge port | Only with a separate charge port |
| Estimated board area | 184 cm² (230 x 80 mm) | About 296 cm² over six boards, with the claw pass-through, Bone, fan and lidar outputs | 40 to 55 cm², plus the charge port |

A Pi 5 [asks only for 5 V](https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-009856-WP-1-USB%20Power%20delivery%20on%20Raspberry%20Pi%205.pdf). If it is not offered 5 A, it still runs, but limits its USB ports to 600 mA in total instead of 1.6 A.

- **BusBar’s 5 V output:** the rail is 5 A, but its JST XH connector is [rated 3 A](https://pcb.mit.edu/labs/lab_01_KiCAD/eXH.pdf). The rail also feeds the 3.3 V output, so that must stay lightly loaded.
- **Pi on BusBar:** the 5 V output has no USB-C negotiation. Setting `PSU_MAX_CURRENT=5000` on the Pi tells it 5 A is available.
- **4S-only parts:** the [BQ25798](https://www.ti.com/product/BQ25798) charger handles 1 to 4 cells with its FETs inside, in a 4 x 4 mm package. That accounts for much of the size difference.

## Input spike protection

A 47 uF, 100 V capacitor at the pack input, a TVS and small filters keep every chip within its rating in simulation. Nothing has been measured yet.

| Full 13S pack, 54.6 V | Peak at pack input | Peak at chip supply pins |
| --- | --- | --- |
| Plugged in, no protection | about 101 V | about 57 V |
| Plugged in, TVS only | about 91 V | about 55 V |
| Plugged in, TVS and 47 uF | about 72 V | about 55 V |
| 30 A cut off suddenly, TVS and 47 uF | about 74 V | about 59 V |

The tightest chip limits are 68 V for the LM5165 and 85 V for the cell monitor and protector.

- **Input capacitor:** 47 uF, 100 V, with no more than 1 ohm of series resistance. At 3 ohm the input reaches about 84 V. It sits behind the reverse-polarity FET, so a reversed pack cannot damage it.
- **TVS:** SMDJ58A, across the pack input.
- **Filters:** 10 ohm and 1 uF for the cell monitor supply, 100 ohm and 0.22 uF on the cell inputs, 47 ohm and 2.2 uF for the LM5165.
- **Charger and output converters:** behind the pack FETs, which stay open until the bus has precharged, as on BusBar.

The simulation used 0.3 to 1.2 uH of lead inductance and 20 to 60 milliohm of resistance. A hard short on the board itself could reach several hundred amps and exceed these limits. The input fuse is the backstop for that. A short in the claw’s or motors’ wiring is also possible. Their own cutoffs open in about 1.2 µs, with the cell monitor behind it. The voltage spike from that cutoff still needs simulating against these limits.

## Alternatives considered

- **One output sharing the charger’s converter:** 5 to 7 cm² smaller, but that output has to be off whenever the pack charges.
- **Full output power from 3S:** needs step-up/step-down converters, which would add roughly 10 to 20 cm² of board per output.
- **14S maximum:** the charger allows it, but a full pack is 58.8 V. That leaves less room for voltage spikes and needs another balance tap.
- **BusBar’s LM51772 for the outputs:** not usable. Its [recommended maximum is 55 V](https://www.ti.com/lit/gpn/LM51772), against a 54.6 V pack.
- **TPS25740B for the outputs:** needs no firmware, but TI marks it [not recommended for new designs](https://www.ti.com/product/TPS25740B).

## Still to check

1. Overvoltage cutoff. If an output converter fails shorted, a hardware cutoff opens that output about 1.4 V above its set voltage. By calculation a 5 V port peaks near 8 V for a few microseconds; measure it on the bench. Input capacitor. Choose a 47 uF part with a stated series resistance of 1 ohm or less and low leakage, then measure a 13S plug-in on the first board.
2. Standby current. Measure it on the first board at 4S and 13S; the figures here are datasheet values plus estimates.
3. Balance adapters. Work out which header pins carry cells for each pack size below 13S.
4. Output firmware. ST’s PD software has to be ported to the USB-C module and be tested with real devices.
5. Bleed FETs. Choose a part that turns on fully at a gate voltage of 1.5 V.
6. Module plug. The 5.08 mm terminal is rated 15 A by IEC but 10 A by UL. Measure its temperature at the claw’s real current.
7. Port fuses. Check that a port’s fuse blows before the main fuse.
8. Data wire. Count errors with the motors running, and check that a module without power does not hold the wire low.

## Sources

Limits come from the TI and ST pages linked above. BusBar’s values come from its requirements.md and schematics. Stock figures and the TVS and BSC0805LS ratings come from [JLC’s parts library](https://jlcpcb.com/parts). Charge currents, heat and board area are calculated estimates.
