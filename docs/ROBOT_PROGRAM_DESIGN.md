# Errand robot program: system design, from CAD to a robot that shops, run by an AI-agent engineering team on AIOS

**Date:** 2026-11-01. **Status:** design document only. Nothing in it is built, bought or tested. Numbers marked *est.* are engineering estimates to be replaced by measurements. Building the AIOS tool adapters in §14 is a new milestone and waits for Ahmad's approval (see `CLAUDE.md`).
**Audience:** Ahmad, the AI agents who will work as the engineering team, and any human engineer who reviews their work.

---

## 0. The mission in one paragraph

A robot leaves a home and travels **2 km** of sidewalks and crossings to a grocery store. It buys about **$300** of listed items: it finds them on shelves, identifies each product by barcode and label, and picks ripe produce (bright red tomatoes without defects, avocados that yield to a gentle press). It pays through a flow a person approves, then carries about 15 kg back home. On the way it shares the space politely and equally with everyone: it yields, keeps its distance, asks staff for help, and never follows, profiles or targets anyone.

**Non-goals (hard limits):**
- no weapons;
- no physical force on people beyond incidental contact within ISO/TS 15066 limits;
- no face recognition of the public;
- no treating people differently by race, religion, ethnicity, nationality, gender or appearance;
- no age-restricted purchases (the robot cannot show ID);
- no unattended payment above a limit a person sets.

---

## 1. How the program is organized: AI agents as the engineering company

The program is run like a hardware company. Each department is an **AI agent role**. A **human owner** signs off at each gate, and AIOS is the operating system that schedules the agents, gives them tools, versions what they make and enforces permissions.

### 1.1 Roles (agent charters)

| # | Role (agent) | Produces (artifacts under version control) | Main tools | Human sign-off |
|---|---|---|---|---|
| 1 | **Program lead / systems engineer** | ConOps, requirements (IDs), ODD, budgets (mass, power, cost, compute), interface control documents (ICDs), risk register, schedule | SysML v2 text or YAML requirements, the design analyzer (§13) | every gate |
| 2 | **Mechanical CAD engineer** | Parametric CAD of chassis, suspension, torso, arm mounts, basket, covers; drawings with GD&T; BOM | FreeCAD (Python API) / Onshape / SolidWorks | PDR, CDR |
| 3 | **CAE engineer** | FEA (statics, fatigue, modal), tip-over and stability analysis, thermal of motors and battery bay, drop and impact | CalculiX/FreeCAD FEM, Ansys, MuJoCo for dynamics | CDR |
| 4 | **CAM / manufacturing engineer** | DFM/DFA review, CNC toolpaths, laser and bend files, 3D-print files, tolerance stack-ups, assembly instructions, test fixtures | FreeCAD Path / Fusion CAM, slicers | release to fab (tier 3) |
| 5 | **Electrical / PCB engineer** | Power architecture, schematics, PCB layouts (power distribution, safety MCU, sensor hub), harness drawings, connector pinouts | KiCad, SPICE | CDR, fab order (tier 3) |
| 6 | **Battery and power engineer** | Pack design (cells, BMS, fusing), charge dock, energy budget | pack calculators, BMS configurators | safety review |
| 7 | **Embedded firmware engineer** | Motor control (FOC), safety MCU firmware, sensor drivers, CAN/EtherCAT stacks, bootloader, signed OTA | Zephyr/FreeRTOS, micro-ROS, HIL rig | flashing real hardware (tier 3) |
| 8 | **Perception engineer** | Camera/LiDAR drivers, calibration, detection/segmentation, barcode/OCR, produce-quality models | ROS 2, OpenCV, PyTorch, TensorRT | data and model review |
| 9 | **Localization and navigation engineer** | Sensor fusion (EKF), maps, global and local planners, crossing logic | Nav2, robot_localization, SLAM toolbox | TRR |
| 10 | **Controls engineer** | Base and arm control loops, impedance control, gains, stability proofs, safety filters | MATLAB/Python control, ros2_control | CDR |
| 11 | **Manipulation engineer** | Grasp planning, pick-and-place skills, bagging | MoveIt 2, grasp libraries | TRR |
| 12 | **RL / ML engineer** | Learned skills (grasping, door push), sim-to-real pipeline, policy evaluation | Isaac Lab / MuJoCo, PyTorch | release gate per skill |
| 13 | **VLM / HRI engineer** | Shopping-list reasoning, shelf understanding, speech and screen dialogue, social navigation rules | on-device VLM, ASR/TTS | HRI review |
| 14 | **Simulation / digital-twin engineer** | URDF/MJCF/USD models from CAD, environment twins (route, store), scenario library, CI regression | Gazebo, Isaac Sim, MuJoCo | TRR |
| 15 | **Test engineers (interior and exterior)** | Test plans and reports: unit, SIL, HIL, lab, closed course, field pilot; environmental (IP, temperature, vibration) | pytest/gtest, HIL rig, data logging | every test gate |
| 16 | **Safety and compliance engineer** | HARA, FMEA, FTA, safety case (GSN), standards mapping, field-test permits | safety case tools | **mandatory at every gate** |
| 17 | **Security engineer** | Threat model, secure boot, signed updates, network isolation, data privacy (face blurring) | IEC 62443 practices | release |
| 18 | **Supply chain / procurement** | Vendor quotes, lead times, alternates, purchase requests | spreadsheets, vendor APIs | **every purchase (tier 3)** |
| 19 | **QA and documentation** | Review checklists, traceability reports, manuals, assembly and service guides | the design analyzer | release |

**Working rule for agents (same as Voice OS):** an agent *proposes*, code *checks*, a human *approves* anything that spends money, touches real hardware, or puts the robot near people. Every claim needs an artifact as evidence: a simulation log, a test report, a measurement.

### 1.2 Lifecycle and gates (V-model)

```mermaid
flowchart LR
  C[0 Concept<br/>ConOps, ODD, requirements] --> SRR{SRR}
  SRR --> A[1 Architecture<br/>trade studies, budgets, ICDs] --> PDR{PDR}
  PDR --> D[2 Detailed design<br/>CAD, CAE, PCB, firmware, software] --> CDR{CDR}
  CDR --> S[3 Digital twin + SIL<br/>scenario regression] --> E[4 EVT build<br/>2 prototypes] --> H[5 Integration + HIL] --> TRR{TRR}
  TRR --> V[6 DVT<br/>environment, safety, reliability] --> F[7 Field pilot<br/>with store and city permission] --> PRR{PRR}
  PRR --> P[8 PVT / small series]
```

| Gate | Passes when | Evidence |
|---|---|---|
| SRR (system requirements) | every requirement has an ID, a verification method (test/analysis/inspection/demo) and an owner | requirements file + analyzer report |
| PDR (preliminary design) | architecture closes the mass, power, cost and compute budgets with 20 % margin | budget roll-ups from the BOM |
| CDR (critical design) | CAD frozen for EVT; FEA safety factors met; PCB DRC/ERC clean; firmware boots on dev boards; safety case draft | CAE reports, DRC logs, HIL smoke test |
| TRR (test readiness) | simulation passes the scenario suite at the target rate; HIL passes; safety functions are tested | CI dashboards, HIL reports |
| PRR (production readiness) | DVT passed; field pilot metrics met; manufacturing instructions and end-of-line tests ready | DVT and pilot reports |

---

## 2. Concept of operations and operating domain (ODD)

**Phases of one errand:**
1. Get the shopping list and approval for the budget.
2. Undock and leave home.
3. Travel 2 km on sidewalks and through crossings.
4. Enter the store.
5. Find items, pick them and check them.
6. Pay through the approved flow.
7. Exit and travel home.
8. Hand over the items and dock.

| ODD dimension | Version 1 envelope | Out of scope for version 1 |
|---|---|---|
| Surfaces | sidewalks, curb ramps (≤ 8.3 % grade, ADA 1:12), store floors | stairs, gravel, snow |
| Crossings | signalized crosswalks with pedestrian lights | unsignalized multi-lane crossings (call a remote operator) |
| Weather | dry or light rain, −5 to 35 °C, daylight and street-lit night | heavy rain, ice |
| People | crowds at walking density; children, pets, wheelchairs | events, protests (route around them, or abort) |
| Store | partner store that has agreed to the pilot; standard shelves, produce bins | stock rooms, deli counters |
| Law | local rules for personal delivery devices (speed, weight, sidewalk use); store permission; insurance | anywhere without permission |

**Timeline estimate (est.):** 2 km at 1.2 m/s takes about 28 min each way. With about 45 min in the store and waits at crossings, plan **2.5 h** of mission time.

---

## 3. Top-level requirements (excerpt; full list in `requirements/` once the program starts)

| ID | Requirement | Verify by |
|---|---|---|
| SYS-001 | Complete a 4 km round trip plus 45 min in-store on one charge with ≥ 25 % energy reserve | test |
| SYS-002 | Carry ≥ 15 kg payload in a closed, food-safe basket | test |
| SYS-003 | Cruise at 1.2 m/s on sidewalks and ≤ 0.5 m/s within 1.5 m of any person | test |
| SYS-004 | Stop from cruise speed within 0.5 m on dry pavement; a hardware e-stop is reachable on the body; remote stop | test |
| SYS-005 | Never exceed ISO/TS 15066 body-region force limits in any contact | analysis + test |
| SYS-006 | Identify every listed product by barcode/label before it goes into the basket (≥ 99.5 % correct) | test |
| SYS-007 | Pick produce meeting the ripeness rule set (≥ 90 % agreement with a human grader) without damage (≤ 2 % bruised) | test |
| SYS-008 | Spend no more than the approved budget. Each payment needs a human approval (AIOS tier 3) | test + inspection |
| SYS-009 | Treat all people the same: no use of protected attributes in any decision; the public is not identified | inspection + audit |
| SYS-010 | Blur faces and licence plates in stored data; keep raw video only on request with consent | inspection |
| SYS-011 | Hand control to a remote operator when confidence is low (crossings, blocked paths) | test |
| SYS-012 | IP54 body; operate from −5 to 35 °C | test |

---

## 4. Platform architecture and trade study

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| **Wheeled mobile manipulator** (4-wheel base with suspension, torso lift, one 6–7-DoF arm, soft gripper, basket) | efficient, stable, simple to certify, mature software (Nav2, MoveIt 2) | needs curb ramps | **Version 1** |
| Legged base + arm | handles curbs and stairs | energy, cost, control complexity | Version 2 research |
| Humanoid | human-shaped spaces and tools | highest cost and risk; balance safety near people | long-term research |

### 4.1 Version 1 configuration (est.)

- **Size:** footprint 0.60 × 0.50 m; height 1.1 m (torso lift 0.8–1.4 m, so it can reach high shelves); mass 45 kg + 15 kg payload.
- **Base:** skid-steer or differential with casters. Four 200 mm wheels with pneumatic or foam tyres, independent suspension and in-wheel BLDC hub motors with encoders.
- **Arm:** 7-DoF, about 0.8 m reach, 2–3 kg payload, joint torque sensing (or a wrist force/torque sensor), harmonic-drive actuators.
- **Gripper:** a two-finger adaptive or soft gripper with fingertip tactile sensing and a suction cup for flat packages.
- **Basket:** removable, food-safe, lidded. A load cell under it checks weight against the expected item list.

---

## 5. Mechanical design, CAE and CAM

### 5.1 CAD structure

The assembly tree has **chassis → suspension → wheel modules → battery bay → electronics bay → torso lift → arm mount → head** (sensor mast, display, speaker, microphones) **→ basket → covers**. Rules:
- Every part is parametric, and its key dimensions are driven by a requirements file. Example: the basket volume comes from SYS-002.
- Files are versioned: STEP exports plus native files in git LFS, or Onshape's built-in versioning, mirrored to git for traceability.

### 5.2 Statics and stability (worked numbers, est.)

- **Tip-over (static):**
  - The tip angle is `θ_tip = atan(w / h)`, where `w` is the distance from the centre of mass to the support edge and `h` is the height of the centre of mass. With w = 0.25 m and h = 0.50 m, θ_tip = 26.6°, far above the 4.8° of an 8.3 % ramp.
  - Arm extended with a 1.5 kg item at 0.8 m: the centre of mass shifts Δx = 1.5 × 0.8 / 60 = 0.02 m. The planner keeps the zero-moment point inside the support polygon with a 5 cm margin.
- **Braking without tipping:** the deceleration limit is `a < g · w / h = 9.81 × 0.25 / 0.5 = 4.9 m/s²`. SYS-004 needs about 1.44 m/s² (1.2 m/s to stop within 0.5 m), which leaves a large margin.
- **Frame:** aluminium 6061-T6 extrusion and sheet. Load case: 2.5 g vertical (curb drop) with 60 kg gives about 1470 N on the frame. Safety factor ≥ 2 on yield (276 MPa) and fatigue checked for 10⁶ cycles. Modal analysis keeps the first frame mode above 25 Hz, away from wheel excitation at walking speed.

### 5.3 Drivetrain sizing (est.)

- **Rolling resistance:** `F_rr = m g C_rr = 60 × 9.81 × 0.025 = 14.7 N`.
- **Ramp (8.3 %):** `F_g = m g sin θ ≈ 60 × 9.81 × 0.083 = 48.9 N`.
- **Acceleration (0.5 m/s²):** `F_a = 30 N`.
- **Peak traction force:** about 94 N. The wheel radius is 0.10 m, so ≈ 9.4 N·m in total, ≈ 2.4 N·m per wheel. Curb climbing and disturbances can need about 3× that, so size for **8 N·m peak per wheel**.
- **Mechanical power:** about 76 W on a ramp at 1.2 m/s and about 18 W on the flat, before efficiency (η ≈ 0.75).

### 5.4 Arm statics (est.)

- Static joint torques are `τ = Jᵀ(q) F + g(q)`.
- The worst case for the shoulder is the arm stretched horizontally: payload 1.5 kg × 9.81 × 0.8 m = 11.8 N·m, plus links of about 4 kg with their centre of mass at 0.4 m = 15.7 N·m. That is ≈ 27.5 N·m, so choose a **≥ 45 N·m continuous** shoulder actuator (margin 1.6).

### 5.5 Thermal and environment

- Battery bay: keep cells at 15–40 °C while charging and in use.
- Compute module: give it a heat-sink path to the shell and a fan with a filter.
- IP54: gasketed covers, drip loops on cable glands, and a breather vent.

### 5.6 Manufacturing (CAM, DFM/DFA)

- **EVT (2 units):** CNC aluminium brackets, laser-cut and bent sheet, 3D-printed covers (PETG/ASA), purchased arm and hub motors.
- **DVT (5–10 units):** sheet-metal suppliers, injection-moulding quotes for the covers, a harness supplier.
- **DFA rules:** fewer than 10 fastener types; every connector keyed and labelled; service access to the battery and compute without removing the arm.
- **Outputs per part:** drawing, toolpath or print profile, inspection plan, and a tolerance stack-up for critical interfaces (wheel alignment, arm mount, sensor mast).
- **End-of-line tests:**
  - wheel current at a fixed speed;
  - arm joint range and torque check;
  - sensor calibration;
  - e-stop chain timing;
  - battery isolation test.

---

## 6. Electrical, power and embedded hardware

### 6.1 Power budget and battery (est.)

| Load | Average (W) |
|---|---|
| Traction (mixed route) | 30 |
| Main compute (Jetson-Orin-class SoC) | 45 |
| Sensors (3D LiDAR, 4 cameras, IMU, GNSS, ToF bumpers) | 25 |
| Arm holding + picking (averaged over the mission) | 25 |
| Safety MCU, motor drivers idle, comms, display, audio | 25 |
| **Total** | **≈ 150 W** |

- **Energy:** 150 W × 2.5 h = 375 Wh. Add a 30 % reserve (SYS-001), then divide by 0.8 depth of discharge and 0.85 cold derating: about **720 Wh nominal**.
- **Pack:** 48 V class (13S Li-ion, 46.8 V nominal) at about 15.4 Ah, for example 13S5P of 3.5 Ah 18650 cells (≈ 820 Wh, ≈ 3.2 kg of cells).
- **BMS** with cell balancing, temperature sensing, pre-charge, a main contactor and a fuse. Certify to IEC 62133 and UN 38.3 for transport.

### 6.2 Electrical architecture

```mermaid
flowchart TB
  BAT[48 V pack + BMS] --> CON[Main contactor + fuse] --> BUS[48 V bus]
  ESTOP[E-stop buttons + remote stop + bumper] --> SAFE[Safety MCU<br/>lockstep, SIL2/PL d target]
  SAFE -- STO enable --> MD[Motor drivers<br/>FOC, 4 × hub + 7 × arm]
  SAFE -- contactor --> CON
  BUS --> MD
  BUS --> DC1[DC-DC 24 V: arm, lift] & DC2[DC-DC 12 V: sensors] & DC3[DC-DC 5 V: logic]
  DC2 --> SEN[3D LiDAR, cameras, IMU, GNSS-RTK, ToF, mics]
  DC3 --> SOC[Main compute SoC<br/>ROS 2, perception, planning, VLM]
  SOC <-- CAN-FD --> MD
  SOC <-- CAN-FD --> SAFE
  SOC <-- Ethernet / USB3 / GMSL --> SEN
  SOC <-- LTE/5G + Wi-Fi --> CLOUD[Remote ops + fleet + AIOS]
```

- **Safety:**
  - The safety MCU owns Safe Torque Off (STO) for every motor driver. Stop category 0 (immediate) runs on the e-stop and category 1 (controlled, then STO) on software faults.
  - Watchdogs run between the SoC and the safety MCU. A lost heartbeat for more than 100 ms brings the robot to a controlled stop.
- **Buses:** CAN-FD for motors and safety (deterministic, robust), EtherCAT as an option for the arm's 1 kHz loops, and Ethernet for LiDAR and cameras.
- **Microcontrollers:** STM32-class MCUs for the motor drivers and sensor hubs, and a lockstep MCU (for example TI Hercules or an STM32 safety line) for the safety functions.

### 6.3 Sensors

| Sensor | Purpose | Notes |
|---|---|---|
| 3D LiDAR (360°) | obstacles, localization, curb detection | primary range sensor |
| 4 × RGB cameras + 1 stereo/RGB-D (head) | crossings (pedestrian lights), people, shelves, produce | wrist RGB-D for picking |
| IMU (9-axis) | orientation, slope, bumps | fused in the EKF |
| GNSS with RTK | outdoor localization | augmented by LiDAR maps |
| Wheel and joint encoders | odometry, arm state | |
| Wrist force/torque + fingertip tactile | gentle grasping, firmness test | |
| ToF/ultrasonic ring + bumper switches | near-field safety | goes straight to the safety MCU |
| Basket load cell | item weight check | |
| Microphones + speaker + display | speech with staff and passers-by | |

### 6.4 Firmware

- **RTOS** (Zephyr or FreeRTOS) on the MCUs.
- **Loop rates:** current loop 20 kHz, velocity 1 kHz, position 500 Hz, safety MCU monitoring at 1 kHz.
- **micro-ROS** bridges the MCUs to ROS 2.
- **Secure boot**, signed firmware images and A/B partitions for OTA updates. Flashing real hardware is tier 3 in AIOS.
- **HIL rig:** a real motor driver and safety MCU on a bench, connected to the simulated robot. Every firmware change runs the HIL suite in CI before it can be flashed.

---

## 7. Software architecture (robot side)

```mermaid
flowchart LR
  subgraph Perception
    CAM[Camera + LiDAR drivers] --> DET[People / obstacles / lights]
    CAM --> SHELF[Shelf + barcode + OCR]
    CAM --> PRODUCE[Produce quality]
  end
  subgraph Estimation
    ODO[Odometry + IMU + GNSS + LiDAR] --> EKF[EKF / factor-graph localization]
  end
  subgraph Planning
    TASK[Task planner<br/>behaviour tree + VLM proposals checked by code] --> NAV[Nav2: global + MPPI local]
    TASK --> MANIP[MoveIt 2 + grasp skills]
    TASK --> HRI[Dialogue + display]
  end
  subgraph Control
    BASE[Base controller] --> DRV[Motor drivers]
    ARM[Arm impedance controller] --> DRV
  end
  SAFETYF[Safety filter: speed and separation,<br/>CBF on commands] --> BASE & ARM
  DET & EKF --> NAV --> SAFETYF
  SHELF & PRODUCE --> TASK
  MANIP --> SAFETYF
  REMOTE[Remote operator] -.-> TASK
```

- **Middleware:** ROS 2 (current LTS) with real-time executors for the control nodes, and a PREEMPT_RT kernel on the SoC.
- **Task layer.** This is the same pattern as Voice OS autopilot:
  - A behaviour tree runs the errand.
  - A VLM may **propose** steps ("the oat milk is on the second shelf; pick it"). Only **skills from a registry** can run.
  - Each skill has a tier, preconditions, a timeout and a `verify()` (barcode matched, weight in the basket increased by the expected amount).
  - The VLM never commands motors directly.
- **Crossing logic:** rule-based. Cross only on the pedestrian green, with a clear view, within the crossing lines, and yield to everyone. Below a confidence threshold, a remote operator confirms. RL never decides street crossings.

---

## 8. Kinematics, dynamics and control theory

### 8.1 Base

- **Differential-drive kinematics:** `v = r (ω_R + ω_L) / 2`, `ω = r (ω_R − ω_L) / b`, where r is the wheel radius and b the track width.
- **Local control:** MPPI (model-predictive path integral) in Nav2. Its cost terms are path tracking, obstacle clearance, social distance (≥ 1.0 m from people, ≥ 0.6 m when passing in narrow places) and smoothness. Speed limits come from SYS-003.
- **Wheel loops:** PI velocity loops with feed-forward. Gains are tuned from system identification on the bench (step responses, frequency sweeps) for a phase margin ≥ 45°.

### 8.2 Arm

- **Rigid-body dynamics:** `M(q) q̈ + C(q, q̇) q̇ + g(q) = τ + Jᵀ F_ext`.
- **Free motion:** computed-torque control with gravity compensation.
- **Contact (picking, bagging): Cartesian impedance control** `F = K (x_d − x) + D (ẋ_d − ẋ)`, with low stiffness near produce. The commanded force is capped at the grasp-force limit for each item class.
- **Firmness test for avocados:** press with 0.5–1.0 cm of indentation at a controlled velocity, measure the force–displacement slope, and classify against thresholds **calibrated on a graded sample set** (literature values are only a starting point).
- **Stability:** impedance control with passivity-based tuning (energy tanks) stays stable in contact with unknown, soft objects.

### 8.3 State estimation

- **EKF state:** `[x, y, θ, v, ω, b_gyro]`.
- **Updates:** wheel odometry and IMU at 100 Hz, GNSS-RTK at 10 Hz, LiDAR scan-matching (NDT/ICP against the prebuilt map) at 10 Hz.
- **Health checks:** innovation gating rejects GNSS multipath near buildings. Covariance growth triggers a slowdown, then a stop, then remote assistance.

### 8.4 Safety filter

Every velocity command `u_nom` from a planner or a learned policy passes through a control-barrier-function QP:

```
u* = argmin ||u − u_nom||²   subject to   ḣ(x, u) + α h(x) ≥ 0
```

Here `h(x)` is the distance margin to people and obstacles. Speed and separation monitoring (ISO/TS 15066 style) runs on the safety MCU as an independent second layer.

---

## 9. Learning: reinforcement learning, imitation and foundation models

| Skill | Method | Where it is trained | Gate before real use |
|---|---|---|---|
| Grasping varied packages | RL with domain randomization (mass, friction, shape, lighting) plus a grasp-quality network | Isaac Lab / MuJoCo | ≥ 95 % success on 200 real objects, with zero damage on fragile ones |
| Produce picking and firmness | imitation learning from teleoperated demos (diffusion or ACT-style policies) plus classical impedance control | lab bench with real produce | agreement with a human grader ≥ 90 % |
| Bagging and packing | heuristic packing plan with learned placement refinement | sim, then bench | no crushed items in 100 trials |
| Door opening (push doors) | RL with a force-limited safety filter | sim, then test door | 50/50 in the lab |
| Street crossing | **not learned**: rules plus a remote operator | — | — |

**Vision-language(-action) models** (on device, quantized):
- read shelves and labels;
- match items to the shopping list ("organic", "1 litre", "no added sugar");
- answer staff ("I'm a delivery robot shopping for a customer; where is the oat milk?");
- explain to the remote operator what the robot sees.

Their outputs are JSON proposals validated against the skill registry. They are never trusted for safety. A cloud model is used only for hard questions, and only with images that have faces blurred.

**World models** (research track): learned predictive models of pedestrian motion and scene dynamics feed the local planner's cost maps and produce synthetic training scenarios. The classical planner stays primary until a world model beats it in the scenario suite **and** in field metrics.

---

## 10. Digital twin and simulation

1. **Robot twin:**
   - Export CAD to URDF/MJCF/USD automatically on every CAD release, with masses and inertias from CAD.
   - Fit actuator models (torque–speed curves, friction, backlash) to bench data.
   - Calibrate sensor models (noise, latency, rolling shutter, LiDAR dropouts on glass) against recorded data.
2. **World twins:**
   - The route: OpenStreetMap plus a LiDAR survey of the 2 km path, with curb ramps, crossings and signal timing.
   - The store: a 3D scan with shelf layout and product placements from the partner store.
3. **Scenario library (≥ 500 scenarios before the field pilot):**
   - crowds and children running;
   - dogs on leashes;
   - wheelchair and stroller users (they get priority);
   - wet floors and blocked aisles;
   - a missing product, a damaged package;
   - a cashier asking a question;
   - GNSS loss, a sensor failure, low battery.
4. **CI:**
   - Every merge to the robot software's `main` runs the scenario suite headless.
   - Metrics: mission success, minimum distance to people, interventions, energy per km, items correct.
   - A regression blocks the merge (AIOS tier 2).
5. **Sim-to-real gap tracking:** run the same scenario in sim and on the closed course, compare the metrics, and refit the models when the gap exceeds its threshold.

---

## 11. Testing (interior and exterior)

| Level | What | Exit criterion |
|---|---|---|
| Unit | functions, drivers, controllers (in sim) | 100 % pass; coverage on safety code ≥ 90 % |
| SIL | full software stack in the digital twin | scenario suite ≥ 98 % success, zero safety violations |
| HIL | real MCUs and drivers with a simulated plant | all safety functions within their timing limits |
| Lab (interior) | arm picking, produce grading, bagging, e-stop chains, battery abuse tests (by a certified lab) | per-skill gates in §9; e-stop ≤ 0.5 m |
| Environmental | IP54 spray and dust, −5 to 35 °C, vibration on a shaker, drop tests | no failures |
| Closed course (exterior) | mock sidewalks, ramps, crossings with volunteers | 200 laps; zero contacts; interventions ≤ 1 per 5 km |
| Field pilot | the real route and partner store, with a safety walker following, permits and insurance | 50 errands; success ≥ 90 %; zero injuries; complaint log reviewed |

**Field metrics logged for every run:** distance, time, energy, interventions with reasons, minimum person distance, items correct/wrong/missing, produce graded acceptable, spend against budget, and incidents.

---

## 12. Safety, ethics and law

- **Hazard analysis (HARA/FMEA):**

  | Hazard | Mitigations |
  |---|---|
  | collision with a person, child or pet | speed limits, separation, bumpers, safety MCU, CBF filter, conspicuous lights and sounds |
  | fall from a curb | curb detection, wheel drop sensors |
  | traffic | crossing rules, remote operator |
  | pinching by the arm | arm stowed while moving, force limits |
  | battery fire | BMS, fusing, thermal monitoring, certified cells |
  | theft or vandalism | alarm, location tracking, lock on the basket |
  | food safety | food-grade basket, temperature-sensitive items last |
  | privacy | no face recognition, blurring on the robot, retention limits |
- **Standards to map:**
  - ISO 13482 (personal care robots);
  - ISO 10218 and ISO/TS 15066 (collaborative robots and contact limits);
  - ISO 13849 / IEC 61508 (functional safety);
  - UL 3300 (service, communication, information and entertainment robots);
  - IEC 62133 / UN 38.3 (batteries);
  - IEC 62443 (security);
  - local personal-delivery-device laws.
- **Equal treatment by design:** perception classifies *people* only as obstacles with motion and priority classes (for example "using a wheelchair", "child-sized"). It never infers race, religion, ethnicity or nationality, and no decision may use them. Audits check the logs for this.
- **Human in charge:**
  - A person approves every payment and every new route.
  - A remote operator can stop or take over at any time.
  - The robot announces itself as a robot.

---

## 13. The "system design analyzer" (AIOS service for the program)

A service that reads every artifact and checks that they agree with each other, the way Voice OS's planner checks that a plan covers every part of a request.

| Check | Inputs | Output |
|---|---|---|
| Traceability | requirements, design artifacts, tests | graph from requirement to design to test. Flags requirements without a test and tests without a requirement |
| Budgets | BOM (mass, cost, power per item), duty cycles | mass, power, energy and cost roll-ups against the targets, with margins |
| Interfaces (ICDs) | KiCad netlists, connector tables, CAN ID tables, ROS 2 topic lists | mismatches: voltage levels, pinouts, duplicate CAN IDs, a topic with no publisher |
| CAD consistency | STEP assemblies | clashes, missing fasteners, parts not in the BOM |
| Safety case | HARA, FMEA, test reports | hazards without mitigations, mitigations without verification |
| Change impact | a git diff of any artifact | what else must be re-analyzed or re-tested (for example, an arm-mount change triggers FEA, tip-over and URDF re-export) |

Version control for everything:
- code, requirements and ICDs in git;
- CAD (native and STEP), PCB files and meshes in git LFS (or the PLM, mirrored to git);
- datasets and models versioned with content hashes (for example DVC), with the training config and metrics stored next to each model.

---

## 14. What AIOS needs to run this program (next steps; gated, new milestone)

Voice OS today runs one person's desktop with tiers, verification and audit. To run an engineering organization of agents, it needs the following.

| Phase | Build | Done when |
|---|---|---|
| R1 Agent registry | roles from §1.1 as data: tools allowed, artifacts owned, approvers | an agent can be started with its charter, and it is refused tools outside it |
| R2 Engineering tiers | tier 0 read/analyze; tier 1 drafts on branches and simulations; tier 2 merge to baseline or release to review; **tier 3 purchases, fabrication orders, flashing real hardware, tests near people**; tier 4 disabling safety functions, weapons | the policy tests cover each class |
| R3 Tool adapters as capabilities | FreeCAD (Python), KiCad CLI (ERC/DRC, BOM), CalculiX, Gazebo/Isaac headless, ROS 2 launch and test, each with `run()` and `verify()` | e.g. FEA verify = the result file exists and the min safety factor ≥ target; DRC verify = 0 errors |
| R4 Design analyzer (§13) | traceability, budgets, ICD checks, change impact | the analyzer report runs in CI on every artifact change |
| R5 Review gates | SRR/PDR/CDR/TRR/PRR checklists in the window; a human signs off by voice ("approve CDR") | a gate cannot pass with open red items |
| R6 Procurement | quotes and purchase requests with budget limits | every purchase needs tier 3 and is logged |
| R7 Twin CI | the scenario suite runs on every robot-software merge | regressions block merges |

**First concrete slice** (once Ahmad approves):
1. Requirements in YAML with IDs.
2. FreeCAD parametric chassis driven by those requirements.
3. URDF export.
4. Gazebo tip-over and ramp scenarios.
5. Analyzer report: mass budget, tip angle, ramp torque against requirements.

This proves the loop *requirement → CAD → simulation → verified evidence* on one laptop before any hardware is bought.

---

## 15. Rough budget and schedule (est., to be replaced by quotes)

| Item (per EVT prototype) | Estimate (USD) |
|---|---|
| Base, suspension, hub motors, frame | 4,000–8,000 |
| 7-DoF arm (purchased cobot arm) or custom arm | 8,000–25,000 |
| Gripper with tactile sensing | 1,500–5,000 |
| Compute (Orin-class) | 1,500–2,500 |
| Sensors (3D LiDAR, cameras, IMU, GNSS-RTK, F/T) | 4,000–10,000 |
| Battery pack + BMS + charger dock | 1,500–3,000 |
| PCBs, harness, enclosure, fasteners | 2,000–4,000 |
| **Total per prototype** | **≈ 22,000–57,000** |

**Schedule (small team of agents with 2–3 human owners), months:**

| Months | Work |
|---|---|
| 0–2 | concept and SRR |
| 2–5 | architecture and PDR |
| 4–10 | detailed design and digital twin, CDR |
| 9–12 | EVT build and HIL, TRR |
| 12–16 | DVT |
| 16–20 | field pilot |
| 20+ | PRR and small series |

Scaling manufacturing from there is a supply-chain and capital problem. The design-for-manufacture work in §5.6 is what makes it possible.
