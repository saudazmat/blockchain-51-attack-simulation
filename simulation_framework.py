"""
Comprehensive Simulation Framework
Matches Design Document Test Cases and Requirements

This module implements:
- Network configuration (Test Case: Configure Network)
- Attacker configuration (Test Case: Configure Attacker)
- Multiple simulation scenarios
- Data persistence (Test Case: Save Simulation Data)
- Performance analysis (Test Case: Analyze Performance)
"""
from typing import Tuple, Dict, Any, Optional   # removed: List (unused)
from blockchain_51_attack import (
    Blockchain, MaliciousMiner, Transaction,
    MinerType, EventLogger                       # removed: EventType (unused)
)
import json
from dataclasses import dataclass
                                                 # removed: import time (unused)


@dataclass
class NetworkConfig:
    num_miners: int = 10
    hash_power_distribution: Optional[Dict[str, float]] = None
    simulation_duration: int = 1000
    difficulty: int = 2

    def __post_init__(self):
        if self.hash_power_distribution is None:
            power_per_miner = 1.0 / self.num_miners
            self.hash_power_distribution = {
                f"Miner_{i}": power_per_miner
                for i in range(self.num_miners)
            }

    def validate(self) -> Tuple[bool, str]:
        if self.num_miners < 2:
            return False, "At least 2 miners required"
        if self.difficulty < 1:
            return False, "Difficulty must be at least 1"
        total_power = sum(self.hash_power_distribution.values())
        if abs(total_power - 1.0) > 0.01:
            return False, f"Hash power must sum to ~1.0, got {total_power}"
        return True, "Configuration valid"


@dataclass
class AttackerConfig:
    attacker_hash_power: float = 0.55
    behavior_model: str = "selfish_mining"
    attacker_id: str = "Mallory"

    def validate(self) -> Tuple[bool, str]:
        if self.attacker_hash_power <= 0.5:
            return True, "Warning: Attacker has ≤50% hash power"
        if self.attacker_hash_power > 1.0:
            return False, "Hash power cannot exceed 100%"
        if self.behavior_model not in ["selfish_mining", "51_attack"]:
            return False, f"Unknown behavior model: {self.behavior_model}"
        return True, "Attacker configuration valid"


class SimulationController:
    """
    Main simulation controller
    Test Cases: Run Simulation Scenario, Save Data, Analyze Performance
    """

    def __init__(self, network_config: NetworkConfig,
                 attacker_config: Optional[AttackerConfig] = None,
                 enable_lpc_defense: bool = True):
        self.network_config = network_config
        self.attacker_config = attacker_config
        self.enable_lpc_defense = enable_lpc_defense
        self.logger = EventLogger()
        self.blockchain = Blockchain(
            difficulty=network_config.difficulty,
            enable_lpc_defense=enable_lpc_defense,
            logger=self.logger
        )
        self.miners = list(network_config.hash_power_distribution.keys())
        self.attacker: Optional[MaliciousMiner] = None
        self.results: Dict[str, Any] = {}

    def initialize_network(self):
        """
        Initialize the blockchain network
        Test Case: Run Simulation Scenario
        """
        print(f"\n{'='*70}")
        print("INITIALIZING BLOCKCHAIN NETWORK")
        print(f"{'='*70}")
        print(f"Miners: {len(self.miners)}")
        print(f"Difficulty: {self.network_config.difficulty}")
        print(f"LPC Defense: {'ENABLED' if self.enable_lpc_defense else 'DISABLED'}")

        net_valid, net_msg = self.network_config.validate()
        if not net_valid:
            raise ValueError(f"Invalid network config: {net_msg}")

        if self.attacker_config:
            att_valid, att_msg = self.attacker_config.validate()
            print(f"\nAttacker Configuration:")
            print(f"  ID: {self.attacker_config.attacker_id}")
            print(f"  Hash Power: {self.attacker_config.attacker_hash_power * 100}%")
            print(f"  Behavior: {self.attacker_config.behavior_model}")
            print(f"  Status: {att_msg}")

            self.attacker = MaliciousMiner(
                miner_id=self.attacker_config.attacker_id,
                hash_power=self.attacker_config.attacker_hash_power,
                logger=self.logger
            )

        print(f"{'='*70}\n")

    def run_honest_mining_phase(self, num_blocks: int):
        """
        Run honest mining phase
        Test Case: Run Simulation Scenario
        """
        print(f"\n📊 HONEST MINING PHASE ({num_blocks} blocks)")
        print("-" * 70)

        for i in range(num_blocks):
            miner = self.miners[i % len(self.miners)]

            tx = Transaction(
                sender=miner,
                receiver="network",
                amount=50.0
            )
            self.blockchain.add_transaction(tx)
            self.blockchain.mine_pending_transactions(miner, MinerType.HONEST)

        print(f"✅ Honest mining complete: {len(self.blockchain.chain)} blocks\n")

    def execute_attack_scenario(self, private_blocks: int = 5):
        """
        Execute 51% attack scenario
        Test Cases: Build Private Chain, Launch Attack
        """
        if not self.attacker:
            print("⚠️  No attacker configured")
            return False

        print("\n📊 ATTACK EXECUTION PHASE")
        print("-" * 70)

        self.attacker.start_attack(self.blockchain)

        print("\n📊 Honest miners continue mining...")
        honest_blocks = max(1, private_blocks - 2)
        for i in range(honest_blocks):
            miner = self.miners[i % len(self.miners)]
            tx = Transaction(sender=miner, receiver="network", amount=50.0)
            self.blockchain.add_transaction(tx)
            self.blockchain.mine_pending_transactions(miner, MinerType.HONEST)

        print(f"\n📊 Attacker mining private chain ({private_blocks} blocks)...")
        self.attacker.mine_on_private_chain(num_blocks=private_blocks)

        print("\n📊 Attacker publishing private chain...")
        success, message, differences = self.attacker.publish_private_chain(self.blockchain)

        return success

    def run_lpc_defense_test(self):
        """
        Test LPC defense mechanism
        Test Cases: Enforce LPC Rule, Reject Block
        """
        print("\n📊 LPC DEFENSE TEST")
        print("-" * 70)
        print(f"Attempting to mine {self.blockchain.lpc_limit + 2} consecutive blocks...")

        attacker_id = "LPC_Tester"
        blocks_mined = 0

        for i in range(self.blockchain.lpc_limit + 2):
            tx = Transaction(
                sender=attacker_id,
                receiver=f"target_{i}",
                amount=100.0
            )
            self.blockchain.add_transaction(tx)

            result = self.blockchain.mine_pending_transactions(
                attacker_id,
                MinerType.MALICIOUS
            )

            if result is None:
                print(f"\n🛡️  LPC Defense blocked block at attempt #{i+1}")
                break
            else:
                blocks_mined += 1

        print(f"\n✅ LPC Test Complete: {blocks_mined} blocks mined (limit: {self.blockchain.lpc_limit})")
        return blocks_mined <= self.blockchain.lpc_limit

    def analyze_results(self) -> Dict[str, Any]:
        """
        Analyze simulation results
        Test Case: Analyze Performance
        """
        print(f"\n{'='*70}")
        print("ANALYZING SIMULATION RESULTS")
        print(f"{'='*70}")

        chain_length = len(self.blockchain.chain)
        metrics = self.logger.metrics

        attack_success_rate = 0.0
        if metrics['attack_attempts'] > 0:
            attack_success_rate = metrics['successful_attacks'] / metrics['attack_attempts']

        miner_distribution = {}
        for miner_id, count in metrics['blocks_by_miner'].items():
            percentage = (count / chain_length) * 100 if chain_length > 0 else 0
            miner_distribution[miner_id] = {
                'blocks': count,
                'percentage': percentage
            }

        self.results = {
            'chain_length': chain_length,
            'lpc_defense_enabled': self.enable_lpc_defense,
            'attack_success_rate': attack_success_rate,
            'lpc_rejections': metrics['lpc_rejections'],
            'total_attacks': metrics['attack_attempts'],
            'successful_attacks': metrics['successful_attacks'],
            'utxo_mismatches': metrics['utxo_mismatches'],
            'double_spend_attempts': metrics['double_spend_attempts'],
            'miner_distribution': miner_distribution,
            'total_events': len(self.logger.events)
        }

        print(f"Chain Length: {chain_length} blocks")
        print(f"LPC Defense: {'ENABLED' if self.enable_lpc_defense else 'DISABLED'}")
        print(f"Attack Success Rate: {attack_success_rate * 100:.1f}%")
        print(f"LPC Rejections: {metrics['lpc_rejections']}")
        print(f"UTXO Mismatches: {metrics['utxo_mismatches']}")
        print("\nMiner Distribution:")
        for miner, data in miner_distribution.items():
            print(f"  {miner}: {data['blocks']} blocks ({data['percentage']:.1f}%)")
        print(f"{'='*70}\n")

        return self.results

    def save_results(self, filename: str = "simulation_results.json"):
        """
        Save simulation results to file
        Test Case: Save Data, Save Simulation Data
        """
        print("\n💾 Saving simulation data...")

        log_file = self.logger.save_to_file(filename.replace('.json', '_log.json'))
        print(f"✅ Event log saved: {log_file}")

        results_data = {
            'network_config': {
                'num_miners': self.network_config.num_miners,
                'difficulty': self.network_config.difficulty,
                'simulation_duration': self.network_config.simulation_duration
            },
            'attacker_config': {
                'hash_power': self.attacker_config.attacker_hash_power if self.attacker_config else 0,
                'behavior': self.attacker_config.behavior_model if self.attacker_config else 'none'
            } if self.attacker_config else None,
            'lpc_defense_enabled': self.enable_lpc_defense,
            'results': self.results
        }

        with open(filename, 'w') as f:
            json.dump(results_data, f, indent=2)

        print(f"✅ Results saved: {filename}")

        return filename, log_file

    def generate_report(self) -> str:
        """
        Generate text report
        Test Case: Generate Reports
        """
        report = f"\n{'='*70}\n"
        report += "BLOCKCHAIN SECURITY SIMULATION REPORT\n"
        report += f"{'='*70}\n\n"

        report += "CONFIGURATION:\n"
        report += f"  Network Miners: {self.network_config.num_miners}\n"
        report += f"  Difficulty: {self.network_config.difficulty}\n"
        report += f"  LPC Defense: {'ENABLED' if self.enable_lpc_defense else 'DISABLED'}\n"

        if self.attacker_config:
            report += "\nATTACKER:\n"
            report += f"  ID: {self.attacker_config.attacker_id}\n"
            report += f"  Hash Power: {self.attacker_config.attacker_hash_power * 100}%\n"
            report += f"  Behavior: {self.attacker_config.behavior_model}\n"

        report += "\nRESULTS:\n"
        for key, value in self.results.items():
            if key != 'miner_distribution':
                report += f"  {key}: {value}\n"

        report += self.logger.get_summary()

        return report


def main():
    """
    Main simulation execution
    Demonstrates all test cases from Design Document
    """
    print("\n" + "🔐" * 35)
    print("COMPREHENSIVE BLOCKCHAIN SECURITY SIMULATION")
    print("Design Document Test Cases Implementation")
    print("🔐" * 35)

    print("\n" + "="*70)
    print("TEST CASE: Configure Network")
    print("="*70)
    network_config = NetworkConfig(
        num_miners=5,
        difficulty=2,
        simulation_duration=20
    )
    valid, msg = network_config.validate()
    print(f"Network Configuration: {msg}")

    print("\n" + "="*70)
    print("TEST CASE: Configure Attacker")
    print("="*70)
    attacker_config = AttackerConfig(
        attacker_hash_power=0.55,
        behavior_model="51_attack",
        attacker_id="Mallory"
    )
    valid, msg = attacker_config.validate()
    print(f"Attacker Configuration: {msg}")

    print("\n" + "="*70)
    print("SCENARIO 1: SIMULATION WITH LPC DEFENSE")
    print("="*70)

    sim1 = SimulationController(
        network_config=network_config,
        attacker_config=attacker_config,
        enable_lpc_defense=True
    )
    sim1.initialize_network()
    sim1.run_honest_mining_phase(5)
    sim1.run_lpc_defense_test()
    sim1.analyze_results()
    sim1.save_results("simulation_with_defense.json")
    print(sim1.generate_report())

    print("\n" + "="*70)
    print("SCENARIO 2: SIMULATION WITHOUT LPC DEFENSE")
    print("="*70)

    sim2 = SimulationController(
        network_config=network_config,
        attacker_config=attacker_config,
        enable_lpc_defense=False
    )
    sim2.initialize_network()
    sim2.run_honest_mining_phase(5)
    sim2.execute_attack_scenario(private_blocks=5)
    sim2.analyze_results()
    sim2.save_results("simulation_without_defense.json")
    print(sim2.generate_report())

    print("\n" + "="*70)
    print("COMPARATIVE ANALYSIS")
    print("="*70)
    print("With LPC Defense:")
    print(f"  LPC Rejections: {sim1.results.get('lpc_rejections', 0)}")
    print(f"  Attack Success Rate: {sim1.results.get('attack_success_rate', 0) * 100:.1f}%")
    print("\nWithout LPC Defense:")
    print(f"  LPC Rejections: {sim2.results.get('lpc_rejections', 0)}")
    print(f"  Attack Success Rate: {sim2.results.get('attack_success_rate', 0) * 100:.1f}%")
    print(f"\n✅ LPC Defense Effectiveness: "
          f"{((sim2.results.get('attack_success_rate', 0) - sim1.results.get('attack_success_rate', 0)) * 100):.1f}%"
          f" reduction in attack success")
    print("="*70 + "\n")


if __name__ == "__main__":
    main()
