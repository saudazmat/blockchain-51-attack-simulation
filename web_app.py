"""
Flask Web Application for Blockchain 51% Attack Simulation

ALL FIXES:
1. blocks_rejected = 1 (break on first LPC rejection, not 2)
2. consecutive_blocks tracks Mallory specifically, not last-block miner
3. Defense toggle does NOT restart sim; only /api/reset clears state
4. Summary table reads /api/all_results for both columns every run
5. attack_success_rate shown correctly for both LPC ON and OFF scenarios
6. Shadow scenario runs silently so both table columns always populated
"""

import webbrowser
from threading import Timer
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import sys, os, threading, time, traceback

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from blockchain_51_attack import Blockchain, Transaction, MinerType, EventType
from simulation_framework  import NetworkConfig, AttackerConfig, SimulationController

app = Flask(__name__,
            static_folder=os.path.join(BASE_DIR, 'static'),
            template_folder=os.path.join(BASE_DIR, 'templates'))
CORS(app)

simulation        = None
simulation_thread = None
is_running        = False
all_run_results   = []   # accumulates EVERY run so frontend table has full history

current_stats = {
    'block_height':        0,
    'consecutive_blocks':  0,
    'attack_attempts':     0,
    'blocks_rejected':     0,
    'chain_data':          [],
    'attacker_hash_power': 0,
    'defense_enabled':     True,
    'results_with_lpc':    {},
    'results_without_lpc': {},
}

# ── Static routes ──────────────────────────────────────────────────────────────

@app.route('/')
def index():
    p = os.path.join(BASE_DIR, 'static', 'dashboard.html')
    if not os.path.exists(p):
        return f"<h2>dashboard.html not found in {os.path.dirname(p)}</h2>", 404
    return send_from_directory(os.path.join(BASE_DIR, 'static'), 'dashboard.html')

@app.route('/attack-analysis')
def attack_analysis():
    p = os.path.join(BASE_DIR, 'static', 'attack_analysis.html')
    if not os.path.exists(p):
        return f"<h2>attack_analysis.html not found in {os.path.dirname(p)}</h2>", 404
    return send_from_directory(os.path.join(BASE_DIR, 'static'), 'attack_analysis.html')

# ── API routes ─────────────────────────────────────────────────────────────────

@app.route('/api/config', methods=['POST'])
def configure_simulation():
    """
    Creates a fresh SimulationController with the new settings.
    Does NOT clear all_run_results — that is /api/reset's job.
    This means running with LPC ON then switching to LPC OFF and running
    again will accumulate both results in all_run_results for the table.
    """
    global simulation
    data = request.json
    try:
        network_config = NetworkConfig(
            num_miners=int(data.get('num_miners', 5)),
            difficulty=2,
            simulation_duration=100
        )
        hash_power = int(data.get('hash_power', 55))
        attacker_config = (
            AttackerConfig(
                attacker_hash_power=hash_power / 100.0,
                behavior_model=data.get('attack_strategy', '51_attack'),
                attacker_id="Mallory"
            ) if hash_power > 0 else None
        )
        enable_lpc = bool(data.get('enable_lpc', True))

        simulation = SimulationController(
            network_config=network_config,
            attacker_config=attacker_config,
            enable_lpc_defense=enable_lpc
        )
        simulation.initialize_network()

        current_stats['defense_enabled']     = enable_lpc
        current_stats['attacker_hash_power'] = hash_power
        # Reset live counters for the new run but keep accumulated table data
        current_stats['block_height']       = 0
        current_stats['consecutive_blocks'] = 0
        current_stats['attack_attempts']    = 0
        current_stats['blocks_rejected']    = 0
        current_stats['chain_data']         = []

        return jsonify({'success': True, 'message': 'Configured'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/start', methods=['POST'])
def start_simulation():
    global simulation, simulation_thread, is_running
    if simulation is None:
        return jsonify({'success': False, 'error': 'Configure simulation first'}), 400
    if is_running:
        return jsonify({'success': False, 'error': 'Already running'}), 400
    is_running = True
    simulation_thread = threading.Thread(target=run_simulation, daemon=True)
    simulation_thread.start()
    return jsonify({'success': True, 'message': 'Started'})

@app.route('/api/stop', methods=['POST'])
def stop_simulation():
    global is_running
    is_running = False
    return jsonify({'success': True, 'message': 'Stopped'})

@app.route('/api/reset', methods=['POST'])
def reset_simulation():
    """Hard reset — clears everything including accumulated table data."""
    global simulation, is_running, all_run_results
    is_running      = False
    simulation      = None
    all_run_results = []
    current_stats.update({
        'block_height': 0, 'consecutive_blocks': 0,
        'attack_attempts': 0, 'blocks_rejected': 0,
        'chain_data': [], 'results_with_lpc': {}, 'results_without_lpc': {}
    })
    return jsonify({'success': True, 'message': 'Reset complete'})

@app.route('/api/stats')
def get_stats():
    return jsonify(current_stats)

@app.route('/api/events')
def get_events():
    if simulation and simulation.logger:
        recent = simulation.logger.events[-20:]
        return jsonify({'events': [e.to_dict() for e in recent],
                        'total':  len(simulation.logger.events)})
    return jsonify({'events': [], 'total': 0})

@app.route('/api/results')
def get_results():
    """Latest single-run result (backward compat)."""
    if simulation and simulation.results:
        return jsonify(simulation.results)
    return jsonify({})

@app.route('/api/all_results')
def get_all_results():
    """
    All accumulated results across every run in this session.
    The attack_analysis.html table reads this to populate both columns.
    Shape of each entry:
      { run, scenario, is_shadow, attack_success_rate, lpc_rejections,
        successful_attacks, total_attacks, utxo_mismatches,
        double_spend_attempts, chain_length, miner_distribution, ... }
    """
    return jsonify(all_run_results)

# ── Simulation runner ──────────────────────────────────────────────────────────

def run_simulation():
    global simulation, is_running
    try:
        # Phase 1 — honest mining (10 blocks, 0.5 s each)
        for i in range(10):
            if not is_running:
                return
            miner = simulation.miners[i % len(simulation.miners)]
            simulation.blockchain.add_transaction(
                Transaction(sender=miner, receiver="network", amount=50.0))
            block = simulation.blockchain.mine_pending_transactions(miner, MinerType.HONEST)
            if block:
                update_stats(simulation)
            time.sleep(0.5)

        # Phase 2 — attack
        if simulation.attacker and is_running:
            if simulation.enable_lpc_defense:
                _phase_lpc_on(simulation)
            else:
                _phase_lpc_off(simulation)
        elif is_running:
            result = simulation.analyze_results()
            _store(result, 'No attacker', False)

    except Exception as e:
        print(f"Simulation error: {e}")
        traceback.print_exc()
        is_running = False


def _phase_lpc_on(sim):
    """
    LPC ENABLED: Mallory mines consecutive blocks directly on the main chain.
    mine_pending_transactions() calls check_consecutive_blocks() internally
    and returns None + logs LPC_TRIGGERED/BLOCK_REJECTED when limit hit.

    FIX: break on the FIRST rejection so blocks_rejected == 1, not 2.
    FIX: ATTACK_STARTED logged explicitly so attack_attempts == 1.
    """
    attacker_id = sim.attacker.miner_id
    lpc_limit   = sim.blockchain.lpc_limit

    sim.logger.log_event(
        EventType.ATTACK_STARTED,
        {'attacker_id': attacker_id,
         'hash_power':  sim.attacker.hash_power,
         'fork_point':  len(sim.blockchain.chain) - 1,
         'honest_chain_length': len(sim.blockchain.chain),
         'strategy': 'consecutive_mining_on_main_chain'},
        block_height=len(sim.blockchain.chain)
    )

    blocks_mined = 0
    for attempt in range(lpc_limit + 1):   # +1 so the rejection can fire
        if not is_running:
            break
        sim.blockchain.add_transaction(
            Transaction(sender=attacker_id,
                        receiver=f"target_{attempt}", amount=100.0))
        result = sim.blockchain.mine_pending_transactions(
            attacker_id, MinerType.MALICIOUS)

        if result is None:
            # LPC fired; BLOCK_REJECTED already logged inside the blockchain
            print(f"🛡️  LPC blocked {attacker_id} at attempt #{attempt+1}")
            update_stats(sim)
            break                   # ← one rejection is enough
        else:
            blocks_mined += 1
            update_stats(sim)
        time.sleep(0.3)

    print(f"LPC phase: {blocks_mined} mined, "
          f"{sim.logger.metrics['lpc_rejections']} rejected")

    main = sim.analyze_results()
    _store(main, 'LPC ON', False)
    current_stats['results_with_lpc'] = main

    shadow = _shadow(sim, enable_lpc=False)
    _store(shadow, 'LPC OFF', True)
    current_stats['results_without_lpc'] = shadow


def _phase_lpc_off(sim):
    """LPC DISABLED: full private-chain 51% attack."""
    sim.attacker.start_attack(sim.blockchain)

    for i in range(3):
        if not is_running:
            break
        miner = sim.miners[i % len(sim.miners)]
        sim.blockchain.add_transaction(
            Transaction(sender=miner, receiver="network", amount=50.0))
        sim.blockchain.mine_pending_transactions(miner, MinerType.HONEST)
        update_stats(sim)
        time.sleep(0.5)

    if is_running:
        sim.attacker.mine_on_private_chain(num_blocks=5)
    if is_running:
        sim.attacker.publish_private_chain(sim.blockchain)
        update_stats(sim)

    main = sim.analyze_results()
    _store(main, 'LPC OFF', False)
    current_stats['results_without_lpc'] = main

    shadow = _shadow(sim, enable_lpc=True)
    _store(shadow, 'LPC ON', True)
    current_stats['results_with_lpc'] = shadow


def _shadow(original, enable_lpc):
    """
    Run a compact mirror simulation with opposite LPC setting.
    Provides the 'other column' data for the comparison table.
    Touches NO global state.
    """
    try:
        s = SimulationController(
            network_config=original.network_config,
            attacker_config=original.attacker_config,
            enable_lpc_defense=enable_lpc
        )
        s.initialize_network()
        s.run_honest_mining_phase(6)

        attacker_id = (original.attacker_config.attacker_id
                       if original.attacker_config else "Mallory")

        if enable_lpc:
            lpc_limit = s.blockchain.lpc_limit
            s.logger.log_event(
                EventType.ATTACK_STARTED,
                {'attacker_id': attacker_id,
                 'hash_power': (original.attacker_config.attacker_hash_power
                                if original.attacker_config else 0),
                 'fork_point': len(s.blockchain.chain) - 1,
                 'honest_chain_length': len(s.blockchain.chain),
                 'strategy': 'shadow_consecutive_mining'},
                block_height=len(s.blockchain.chain)
            )
            for attempt in range(lpc_limit + 1):
                s.blockchain.add_transaction(
                    Transaction(sender=attacker_id,
                                receiver=f"s_{attempt}", amount=100.0))
                r = s.blockchain.mine_pending_transactions(
                    attacker_id, MinerType.MALICIOUS)
                if r is None:
                    break
        else:
            s.execute_attack_scenario(private_blocks=5)

        return s.analyze_results()
    except Exception as e:
        print(f"Shadow error: {e}")
        return {}


def _store(result, scenario, is_shadow):
    global all_run_results
    all_run_results.append({
        'run':      len(all_run_results) + 1,
        'scenario': scenario,
        'is_shadow': is_shadow,
        **result
    })


def update_stats(sim):
    """
    FIX: consecutive_blocks = Mallory's consecutive count specifically,
    not the last block's miner (which could be an honest miner giving count=1).
    """
    bc = sim.blockchain
    current_stats['block_height']    = len(bc.chain)
    current_stats['blocks_rejected'] = sim.logger.metrics.get('lpc_rejections', 0)
    current_stats['attack_attempts'] = sim.logger.metrics.get('attack_attempts', 0)

    if sim.attacker:
        current_stats['consecutive_blocks'] = \
            bc.check_consecutive_blocks(sim.attacker.miner_id)
    elif bc.chain:
        current_stats['consecutive_blocks'] = \
            bc.check_consecutive_blocks(bc.chain[-1].miner_id)
    else:
        current_stats['consecutive_blocks'] = 0

    recent = bc.chain[-10:] if len(bc.chain) > 10 else bc.chain
    current_stats['chain_data'] = [
        {'index': b.index, 'miner': b.miner_id, 'hash': b.hash[:20],
         'type': ('genesis' if b.index == 0
                  else 'malicious' if 'Mallory' in b.miner_id
                  else 'honest')}
        for b in recent
    ]

# ── Entry point ────────────────────────────────────────────────────────────────

def open_dashboards():
    webbrowser.open_new("http://localhost:5000/")
    webbrowser.open_new_tab("http://localhost:5000/attack-analysis")

if __name__ == '__main__':
    os.makedirs(os.path.join(BASE_DIR, 'static'),    exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, 'templates'), exist_ok=True)
    print("\n" + "="*70)
    print("BLOCKCHAIN 51% ATTACK SIMULATION - WEB SERVER")
    print("="*70)
    print("Dashboard      : http://localhost:5000")
    print("Attack Analysis: http://localhost:5000/attack-analysis")
    print("All results    : http://localhost:5000/api/all_results")
    print("Ctrl+C to stop\n")
    Timer(1, open_dashboards).start()
    app.run(debug=False, host='0.0.0.0', port=5000)