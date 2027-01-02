class_name CycleController
extends Node
## Deterministic state machine for Walk -> Potty Pause -> Waste Capture -> Wash/Dry -> Odor Purge
## with hardware-style safety interlocks and simulated negative-pressure odor telemetry.

const PHASE_ORDER := [
	"WALK",
	"POTTY_PAUSE",
	"WASTE_CAPTURE",
	"WASH_AND_DRY",
	"ODOR_PURGE",
]

const PHASE_DURATIONS := {
	"WALK": 4.5,
	"POTTY_PAUSE": 3.5,
	"WASTE_CAPTURE": 3.0,
	"WASH_AND_DRY": 4.0,
	"ODOR_PURGE": 3.0,
}

## The dog is on the deck in every other phase, and its walk key is in the socket.
const CLEAR_DECK_PHASES := ["WASTE_CAPTURE", "WASH_AND_DRY", "ODOR_PURGE"]

## D02 scrapes and rinses its belt at this speed. The viewer uses it for D06 too.
const WASH_BELT_MPS := 0.45

const HISTORY_MAX := 120
const HISTORY_SAMPLE_PERIOD := 0.25

const START_REASON := "READY: Power is back. Press a phase or Auto Cycle to start"

var machine_data: Dictionary = {}
var sim_tuning: Dictionary = {}

var phase: String = "IDLE"
var auto_cycle: bool = false
var phase_timer: float = 0.0
var sim_time: float = 0.0

var target_walk_speed_mps: float = 1.1
var belt_speed_mps: float = 0.0
var dog_present: bool = true
var wash_active: bool = false
var scraper_active: bool = false
var gate_open: bool = false
var fan_running: bool = true
var fan_cfm_active: float = 45.0

var interlock_blocked: bool = false
var interlock_reason: String = ""
var passive_notice: String = ""

## What the wiring needs before power comes back, read from the catalog.
var manual_reset: bool = false  # KEST1 stays open after a trip until RST1 is pressed and let go
var clear_deck_reset: bool = false  # D06: KSAFE1 needs RST1 as well, once the tunnel is clear
var has_walk_key: bool = false  # KWALK1 feeds the belt motor while a dog is on it
var restart_dwell_s: float = 0.0  # KSAFE1 re-closes by itself after this long (0 = no modeled hold)
var wash_wait_s: float = 0.0  # A real machine then waits this long before it washes. The viewer only says so

## Relay states. KEST1 feeds the other two, so they open with it.
var estop_open: bool = false
var ksafe1_closed: bool = false
var kwalk1_closed: bool = false
## Why a healthy machine is waiting: for time, for RST1, or for someone to start it again.
var restart_held: bool = false
var reset_needed: bool = false
var start_needed: bool = false
var _relay_clear_s: float = 0.0
var _deck_reset_done: bool = false

var odor_index_ppm: float = 1.2
var power_draw_w: float = 0.0
var psu_rated_w: float = 288.0

var odor_history: Array[float] = []
var power_history: Array[float] = []
var interlock_history: Array[bool] = []
var _history_accum: float = 0.0

var faults := {
	"occupancy_override": false,
	"paw_guard_tripped": false,
	"power_loss": false,
	"odor_fan_off": false,
	"deck_stowed": false,
	"walk_key_out": false,
}


func configure_machine(data: Dictionary) -> void:
	machine_data = data
	sim_tuning = data.get("sim_tuning", {})
	var max_spd: float = float(data.get("max_belt_speed_mps", 1.6))
	target_walk_speed_mps = clampf(target_walk_speed_mps, 0.4, max_spd)
	odor_index_ppm = 1.2
	phase_timer = 0.0
	interlock_blocked = false
	interlock_reason = ""
	var pwr: Dictionary = data.get("power_profile_w", {})
	psu_rated_w = float(pwr.get("psu_rated_w", 0.0 if not bool(data.get("electronics_required", true)) else 288.0))
	restart_dwell_s = float(data.get("restart_dwell_s", 0.0))
	wash_wait_s = float(data.get("wash_wait_s", 0.0))
	manual_reset = bool(data.get("manual_reset", false))
	clear_deck_reset = bool(data.get("clear_deck_reset", false))
	has_walk_key = bool(data.get("walk_key", false))
	# A machine loads with its relays reset. A fault that is still on opens them again below.
	estop_open = false
	start_needed = false
	_deck_reset_done = false
	_relay_clear_s = 0.0
	odor_history.clear()
	power_history.clear()
	interlock_history.clear()
	_history_accum = 0.0
	if phase == "FAULT_STOP" and not _has_hard_stop_fault():
		phase = "IDLE"
	_recompute_outputs(0.0)
	_record_history_sample()


func set_auto_cycle(enabled: bool) -> void:
	auto_cycle = enabled and phase != "FAULT_STOP" and not reset_needed
	if not auto_cycle:
		return
	if phase == "IDLE":
		request_phase("WALK")
	elif start_needed:
		request_phase(phase)


func set_target_walk_speed(speed_mps: float) -> void:
	var max_spd: float = float(machine_data.get("max_belt_speed_mps", 1.6))
	target_walk_speed_mps = clampf(speed_mps, 0.2, max_spd)


func set_fault(fault_name: String, enabled: bool) -> void:
	if not faults.has(fault_name):
		return
	faults[fault_name] = enabled
	if _has_hard_stop_fault():
		phase = "FAULT_STOP"
		phase_timer = 0.0
	elif phase == "FAULT_STOP" and not estop_open:
		phase = "IDLE"
		phase_timer = 0.0
	_recompute_outputs(0.0)


func request_phase(target_phase: String) -> void:
	start_needed = false
	if estop_open or _has_hard_stop_fault():
		phase = "FAULT_STOP"
		_recompute_outputs(0.0)
		return
	phase = target_phase
	phase_timer = 0.0
	_recompute_outputs(0.0)


## One press and release of RST1. It closes one relay, and it never starts a phase.
func press_reset() -> void:
	if not reset_needed:
		return
	if estop_open:
		estop_open = false
		phase = "IDLE"
		phase_timer = 0.0
	else:
		_deck_reset_done = true
		start_needed = true
	_recompute_outputs(0.0)


## A static view pauses the live cycle, then puts it back as it was.
func save_state() -> Dictionary:
	return {
		"phase": phase,
		"auto_cycle": auto_cycle,
		"faults": faults.duplicate(),
		"estop_open": estop_open,
		"start_needed": start_needed,
		"deck_reset_done": _deck_reset_done,
	}


func restore_state(state: Dictionary) -> void:
	faults.merge(state["faults"], true)
	estop_open = bool(state["estop_open"]) and manual_reset
	# An open KEST1 or a fault that is still on brings FAULT_STOP back.
	request_phase("IDLE" if state["phase"] == "FAULT_STOP" else state["phase"])
	if not estop_open:
		_deck_reset_done = bool(state["deck_reset_done"]) and clear_deck_reset and phase in CLEAR_DECK_PHASES
		start_needed = bool(state["start_needed"]) and phase == state["phase"]
		_recompute_outputs(0.0)
	set_auto_cycle(state["auto_cycle"])


func _has_hard_stop_fault() -> bool:
	var needs_power: bool = bool(machine_data.get("electronics_required", true))
	return bool(faults["paw_guard_tripped"]) or (bool(faults["power_loss"]) and needs_power)


func step(dt: float) -> void:
	var safe_dt: float = maxf(dt, 0.0)
	sim_time += safe_dt
	_recompute_outputs(safe_dt)
	_history_accum += safe_dt
	if _history_accum >= HISTORY_SAMPLE_PERIOD:
		_history_accum = fmod(_history_accum, HISTORY_SAMPLE_PERIOD)
		_record_history_sample()

	if auto_cycle and not _has_hard_stop_fault() and not interlock_blocked:
		phase_timer += safe_dt
		var dur: float = float(PHASE_DURATIONS.get(phase, 3.0))
		if phase_timer >= dur:
			var idx: int = PHASE_ORDER.find(phase)
			var next_idx: int = (idx + 1) % PHASE_ORDER.size()
			phase = PHASE_ORDER[next_idx]
			phase_timer = 0.0
			_recompute_outputs(0.0)


func _recompute_outputs(dt: float) -> void:
	var has_fan: bool = bool(sim_tuning.get("has_powered_fan", true))
	var rated_cfm: float = float(machine_data.get("negative_pressure_fan_cfm", 0.0))
	var purge_rate: float = float(sim_tuning.get("fan_purge_rate_ppm_s", 3.5))
	var seal_leak: float = float(sim_tuning.get("seal_leak_rate_ppm_s", 0.4))
	var unsealed_leak: float = float(sim_tuning.get("unsealed_leak_rate_ppm_s", 3.0))

	interlock_blocked = false
	interlock_reason = ""
	restart_held = false
	reset_needed = false
	passive_notice = ""
	wash_active = false
	scraper_active = false
	gate_open = false
	belt_speed_mps = 0.0

	var needs_power: bool = bool(machine_data.get("electronics_required", true))
	var occupied_override: bool = bool(faults["occupancy_override"])
	var power_lost: bool = bool(faults["power_loss"])
	var paw_tripped: bool = bool(faults["paw_guard_tripped"])
	var fan_fault: bool = bool(faults["odor_fan_off"])
	var deck_stowed: bool = bool(faults["deck_stowed"]) and bool(sim_tuning.get("foldable_deck", false))

	if power_lost and not needs_power:
		passive_notice = "0 W PASSIVE UNIT: Unaffected by mains power loss"

	var tripped: bool = _has_hard_stop_fault()
	estop_open = manual_reset and (estop_open or tripped)
	var key_in: bool = has_walk_key and phase not in CLEAR_DECK_PHASES and not bool(faults["walk_key_out"])
	kwalk1_closed = key_in and not (tripped or estop_open)
	# Any open input opens KSAFE1 and starts its recovery again.
	if occupied_override or phase not in CLEAR_DECK_PHASES or tripped or estop_open or deck_stowed:
		_relay_clear_s = 0.0
		_deck_reset_done = false
		ksafe1_closed = false
	else:
		_relay_clear_s += dt
		ksafe1_closed = _deck_reset_done if clear_deck_reset else _relay_clear_s >= restart_dwell_s

	fan_running = has_fan and (not power_lost) and (not fan_fault)
	fan_cfm_active = rated_cfm if fan_running else 0.0

	if tripped or estop_open:
		phase = "FAULT_STOP"
		dog_present = true if occupied_override else dog_present
		interlock_blocked = true
		start_needed = false
		auto_cycle = false
		if power_lost and needs_power:
			interlock_reason = "POWER LOSS: Belt brake engaged, wash valves closed, damper safe-state"
		elif paw_tripped:
			interlock_reason = "PAW / TAIL GUARD TRIP: Immediate zero-speed belt halt"
		else:
			reset_needed = true
			interlock_reason = "RESET NEEDED: KEST1 is open. Check the deck, then press Reset"
		_update_odor(dt, seal_leak, unsealed_leak, purge_rate, false)
		_update_power()
		return

	if deck_stowed:
		# Folding ends the cycle, so lowering the deck starts nothing.
		phase = "IDLE"
		auto_cycle = false
		dog_present = false
		belt_speed_mps = 0.0
		wash_active = false
		scraper_active = false
		gate_open = false
		interlock_blocked = true
		interlock_reason = "STOW1 FOLD INTERLOCK: Deck stowed (+88 deg; 280 mm cabinet / 757 mm base) — KSAFE1 open, actuators 0 W"
		_update_odor(dt, seal_leak * 0.25, 0.0, purge_rate, false)
		_update_power()
		return

	match phase:
		"IDLE":
			dog_present = true
			belt_speed_mps = 0.0
			_update_odor(dt, seal_leak * 0.2, 0.0, purge_rate, false)
		"WALK":
			dog_present = true
			if has_walk_key and not kwalk1_closed:
				start_needed = true
				_block("WALK KEY OUT: KWALK1 is open and the belt has stopped")
			elif start_needed:
				_block(START_REASON)
			else:
				belt_speed_mps = target_walk_speed_mps
			_update_odor(dt, seal_leak * 0.15, 0.0, purge_rate, false)
		"POTTY_PAUSE":
			# Belt strictly locked at 0 m/s during canine urination/defecation
			dog_present = true
			belt_speed_mps = 0.0
			_update_odor(dt, seal_leak, unsealed_leak, purge_rate * 0.55, true)
		"WASTE_CAPTURE":
			dog_present = occupied_override
			if _load_blocked("OCCUPANCY INTERLOCK: Dog on deck — rotary gate & scraper locked"):
				_update_odor(dt, seal_leak, unsealed_leak * 0.7, purge_rate * 0.5, true)
			else:
				gate_open = true
				scraper_active = true
				belt_speed_mps = WASH_BELT_MPS if has_walk_key else 0.0
				_update_odor(dt, seal_leak, unsealed_leak * 0.45, purge_rate * 0.9, true)
		"WASH_AND_DRY":
			dog_present = occupied_override
			if _load_blocked("OCCUPANCY INTERLOCK: Dog on deck — rinse manifold & belt wash blocked"):
				_update_odor(dt, seal_leak, unsealed_leak * 0.3, purge_rate * 0.6, false)
			else:
				wash_active = true  # Never with the scraper. On D02 the two would overload the supply
				belt_speed_mps = WASH_BELT_MPS if has_walk_key else 0.0
				_update_odor(dt, seal_leak * 0.5, 0.0, purge_rate, false)
		"ODOR_PURGE":
			dog_present = occupied_override
			belt_speed_mps = 0.0
			_update_odor(dt, seal_leak * 0.2, 0.0, purge_rate * 1.25, false)
		_:
			dog_present = true
			belt_speed_mps = 0.0

	# Only a person can start the machine again after it has waited for one.
	if reset_needed or start_needed:
		auto_cycle = false
	_update_power()


## True while KSAFE1 keeps power off the gate, scraper and wash, or while they wait for a new start.
func _load_blocked(occupied_reason: String) -> bool:
	if dog_present:
		_block(occupied_reason)
	elif not ksafe1_closed and clear_deck_reset:
		reset_needed = true
		var wait_note: String = " (a real machine then waits %.0f s to wash)" % wash_wait_s if wash_wait_s > 0.0 else ""
		_block("RESET NEEDED: KSAFE1 is open. Check the tunnel is clear, then press Reset" + wait_note)
	elif not ksafe1_closed:
		restart_held = true
		_block("RESTART HOLD: KSAFE1 re-closes after %.0f s with the deck clear. A real machine then waits %.0f s more to wash" % [restart_dwell_s, wash_wait_s])
	elif start_needed:
		_block(START_REASON)
	return interlock_blocked


func _block(reason: String) -> void:
	interlock_blocked = true
	interlock_reason = reason


## True when nothing is wrong and the machine waits for time or for a person.
func is_waiting() -> bool:
	return restart_held or reset_needed or (start_needed and (ksafe1_closed or kwalk1_closed))


## Relay contacts for the telemetry panel. D05 has no relays.
func relay_summary() -> String:
	if not bool(machine_data.get("electronics_required", true)):
		return ""
	var states: Array[String] = []
	if manual_reset:
		states.append("KEST1 " + ("open" if estop_open else "closed"))
	states.append("KSAFE1 " + ("closed" if ksafe1_closed else "open"))
	if has_walk_key:
		states.append("KWALK1 " + ("closed" if kwalk1_closed else "open"))
	return " | ".join(states)


func _update_power() -> void:
	var needs_power: bool = bool(machine_data.get("electronics_required", true))
	var power_lost: bool = bool(faults["power_loss"])
	if (not needs_power) or power_lost:
		power_draw_w = 0.0
		return
	var pwr: Dictionary = machine_data.get("power_profile_w", {})
	var standby_w: float = float(pwr.get("standby_w", 6.0))
	var fan_w: float = float(pwr.get("fan_w", 24.0)) if fan_running else 0.0
	var act_w: float = 0.0
	if not interlock_blocked and phase != "FAULT_STOP":
		match phase:
			"WALK":
				var max_spd: float = maxf(float(machine_data.get("max_belt_speed_mps", 1.6)), 0.1)
				var speed_frac: float = clampf(belt_speed_mps / max_spd, 0.0, 1.0)
				act_w = float(pwr.get("walk_max_w", 0.0)) * speed_frac
				if belt_speed_mps > 0.0:
					act_w += float(pwr.get("belt_brake_w", 0.0))  # A held-open brake draws the same at any speed.
			"WASTE_CAPTURE":
				act_w = float(pwr.get("waste_capture_w", 40.0))
			"WASH_AND_DRY":
				act_w = float(pwr.get("wash_and_dry_w", 150.0))
			_:
				act_w = 0.0
	power_draw_w = standby_w + fan_w + act_w


func _record_history_sample() -> void:
	odor_history.append(odor_index_ppm)
	power_history.append(power_draw_w)
	interlock_history.append(interlock_blocked or phase == "FAULT_STOP")
	while odor_history.size() > HISTORY_MAX:
		odor_history.pop_front()
		power_history.pop_front()
		interlock_history.pop_front()


func _update_odor(
	dt: float,
	sealed_leak: float,
	open_source: float,
	purge_rate: float,
	waste_exposed: bool,
) -> void:
	if dt <= 0.0:
		return
	var source: float = (open_source if waste_exposed else sealed_leak)
	var delta: float = 0.0
	if fan_running:
		delta = (source * 0.25 - purge_rate) * dt
	else:
		# For passive 0 W charcoal units (has_powered_fan=false), use configured passive decay rate
		var has_fan: bool = bool(sim_tuning.get("has_powered_fan", true))
		var passive_decay: float = (purge_rate if not has_fan else 0.22) if not waste_exposed else 0.05
		delta = (source - passive_decay) * dt
	odor_index_ppm = clampf(odor_index_ppm + delta, 0.4, 40.0)
