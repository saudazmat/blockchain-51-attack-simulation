"""
Flask Web Application for Blockchain 51% Attack Simulation
Integrates the web interface with the Python backend
"""
import webbrowser
from threading import Timer
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import sys
import os

# Always resolve paths relative to this file's location
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, BASE_DIR)

from blockchain_51_attack import (
    Blockchain, Transaction, MinerType
)
from simulation_framework import (
    NetworkConfig, AttackerConfig, SimulationController
)

import threading
import time

app = Flask(__name__,
            static_folder=os.path.join(BASE_DIR, 'static'),
            template_folder=os.path.join(BASE_DIR, 'templates'))
CORS(app)

# Global simulation state
simulation = None
simulation_thread = None
is_running = False
current_stats = {
    'block_height': 0,
    'consecutive_blocks': 0,
    'attack_attempts': 0,
    'blocks_rejected': 0,
    'chain_data': [],
    'events': [],
    'attacker_hash_power': 0,
    'defense_enabled': True
}

@app.route('/')
def index():
    """Main dashboard page"""
    static_path = os.path.join(BASE_DIR, 'static')
    if not os.path.exists(os.path.join(static_path, 'dashboard.html')):
        return (
            "<h2>dashboard.html not found</h2>"
            f"<p>Place <b>dashboard.html</b> inside: <code>{static_path}</code></p>"
        ), 404
    return send_from_directory(static_path, 'dashboard.html')

@app.route('/attack-analysis')
def attack_analysis():
    """Attack analysis page"""
    static_path = os.path.join(BASE_DIR, 'static')
    if not os.path.exists(os.path.join(static_path, 'attack_analysis.html')):
        return (
            "<h2>attack_analysis.html not found</h2>"
            f"<p>Place <b>attack_analysis.html</b> inside: <code>{static_path}</code></p>"
        ), 404
    return send_from_directory(static_path, 'attack_analysis.html')

@app.route('/api/config', methods=['POST'])
def configure_simulation():
    global simulation
    data = request.json
    try:
        network_config = NetworkConfig(
            num_miners=int(data.get('num_miners', 10)),
            difficulty=2,
            simulation_duration=int(data.get('duration', 100))
        )
        attacker_config = None
        hash_power = int(data.get('hash_power', 0))
        if hash_power > 0:
            attacker_config = AttackerConfig(
                attacker_hash_power=hash_power / 100.0,
                behavior_model=data.get('attack_strategy', '51_attack'),
                attacker_id="Mallory"
            )
        enable_lpc = data.get('enable_lpc', True)
        simulation = SimulationController(
            network_config=network_config,
            attacker_config=attacker_config,
            enable_lpc_defense=enable_lpc
        )
        simulation.initialize_network()
        current_stats['defense_enabled'] = enable_lpc
        current_stats['attacker_hash_power'] = hash_power
        return jsonify({'success': True, 'message': 'Simulation configured successfully'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/start', methods=['POST'])
def start_simulation():
    global simulation, simulation_thread, is_running
    if simulation is None: 
        return jsonify({'success': False, 'error': 'Please simulation first'}), 400
    if is_running:
        return jsonify({'success': False, 'error': 'Simulation already running'}), 400
    is_running = True
    simulation_thread = threading.Thread(target=run_simulation)
    simulation_thread.daemon = True
    simulation_thread.start()
    return jsonify({'success': True, 'message': 'Simulation started'})

@app.route('/api/stop', methods=['POST'])
def stop_simulation():
    global is_running
    is_running = False
    return jsonify({'success': True, 'message': 'Simulation stopped'})

@app.route('/api/stats')
def get_stats():
    return jsonify(current_stats)

@app.route('/api/events')
def get_events():
    if simulation and simulation.logger:
        recent_events = simulation.logger.events[-20:]
        return jsonify({
            'events': [event.to_dict() for event in recent_events],
            'total': len(simulation.logger.events)
        })
    return jsonify({'events': [], 'total': 0})

@app.route('/api/results')
def get_results():
    if simulation and simulation.results:
        return jsonify(simulation.results)
    return jsonify({})

def run_simulation():
    global simulation, is_running, current_stats
    try:
        for i in range(10):
            if not is_running:
                break
            miner = simulation.miners[i % len(simulation.miners)]
            tx = Transaction(sender=miner, receiver="network", amount=50.0)
            simulation.blockchain.add_transaction(tx)
            block = simulation.blockchain.mine_pending_transactions(miner, MinerType.HONEST)
            if block:
                update_stats(simulation.blockchain)
            time.sleep(1)

        if simulation.attacker and is_running:
            simulation.attacker.start_attack(simulation.blockchain)
            for i in range(3):
                if not is_running:
                    break
                miner = simulation.miners[i % len(simulation.miners)]
                tx = Transaction(sender=miner, receiver="network", amount=50.0)
                simulation.blockchain.add_transaction(tx)
                simulation.blockchain.mine_pending_transactions(miner, MinerType.HONEST)
                update_stats(simulation.blockchain)
                time.sleep(1)
            if is_running:
                simulation.attacker.mine_on_private_chain(num_blocks=5)
            if is_running:
                simulation.attacker.publish_private_chain(simulation.blockchain)
                update_stats(simulation.blockchain)

        if is_running:
            simulation.analyze_results()

    except Exception as e:
        print(f"Simulation error: {e}")
        is_running = False

def update_stats(blockchain):
    global current_stats
    current_stats['block_height'] = len(blockchain.chain)
    current_stats['blocks_rejected'] = blockchain.logger.metrics.get('lpc_rejections', 0)
    current_stats['attack_attempts'] = blockchain.logger.metrics.get('attack_attempts', 0)
    recent_blocks = blockchain.chain[-10:] if len(blockchain.chain) > 10 else blockchain.chain
    current_stats['chain_data'] = [
        {
            'index': block.index,
            'miner': block.miner_id,
            'hash': block.hash[:25],
            'type': 'genesis' if block.index == 0 else (
                'malicious' if 'Mallory' in block.miner_id else 'honest'
            )
        }
        for block in recent_blocks
    ]
    if len(blockchain.chain) > 0:
        last_miner = blockchain.chain[-1].miner_id
        current_stats['consecutive_blocks'] = blockchain.check_consecutive_blocks(last_miner)

def open_dashboards():
    """Auto-open both dashboard pages in browser"""
    webbrowser.open_new("http://localhost:5000/")
    webbrowser.open_new_tab("http://localhost:5000/attack-analysis")


if __name__ == '__main__':
    os.makedirs(os.path.join(BASE_DIR, 'static'), exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, 'templates'), exist_ok=True)

    print("\n" + "="*70)
    print("BLOCKCHAIN 51% ATTACK SIMULATION - WEB SERVER")
    print("="*70)
    print(f"\nProject folder: {BASE_DIR}")
    print(f"Static folder:  {os.path.join(BASE_DIR, 'static')}")
    print("\nServer starting...")
    print("Dashboard:       http://localhost:5000")
    print("Attack Analysis: http://localhost:5000/attack-analysis")
    print("\nPress Ctrl+C to stop the server\n")

    # Auto-open browser after 2 seconds — works on Windows/Spyder
    Timer(1, open_dashboards).start()

    app.run(debug=False, host='0.0.0.0', port=5000)
