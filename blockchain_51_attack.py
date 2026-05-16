"""
A Simulation-Based Framework for Mitigating a 51% Attack on Blockchain Networks
Prototype Implementation - Functional Requirements 1 & 2

This module implements:
1. A blockchain with malicious miner capable of 51% attack (private chain)
2. Long Private Chain (LPC) defense mechanism

Updated to match Design Document specifications:
- Comprehensive logging system
- Event tracking for simulation analysis
- Data persistence capabilities
- Test case compliance
"""

import hashlib
import time
import random
import json
from datetime import datetime
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass, field   # removed: asdict (unused)
from enum import Enum
                                           # removed: import os (unused)

class MinerType(Enum):
    """Types of miners in the network"""
    HONEST = "honest"
    MALICIOUS = "malicious"


class EventType(Enum):
    """Types of events to log"""
    BLOCK_MINED = "block_mined"
    BLOCK_REJECTED = "block_rejected"
    ATTACK_STARTED = "attack_started"
    ATTACK_PUBLISHED = "attack_published"
    LPC_TRIGGERED = "lpc_triggered"
    UTXO_MISMATCH = "utxo_mismatch"
    CHAIN_REORGANIZATION = "chain_reorganization"
    DOUBLE_SPEND_DETECTED = "double_spend_detected"


@dataclass
class SimulationEvent:
    """Represents a logged event in the simulation"""
    timestamp: float
    event_type: EventType
    details: Dict[str, Any]
    block_height: int = 0

    def to_dict(self) -> Dict:
        """Convert event to dictionary for JSON serialization"""
        return {
            'timestamp': self.timestamp,
            'datetime': datetime.fromtimestamp(self.timestamp).isoformat(),
            'event_type': self.event_type.value,
            'block_height': self.block_height,
            'details': self.details
        }


class EventLogger:
    """
    Comprehensive event logging system for simulation analysis
    Matches Design Document requirements for data collection
    """

    def __init__(self):
        self.events: List[SimulationEvent] = []
        self.metrics: Dict[str, Any] = {
            'total_blocks_mined': 0,
            'blocks_by_miner': {},
            'lpc_rejections': 0,
            'attack_attempts': 0,
            'successful_attacks': 0,
            'utxo_mismatches': 0,
            'double_spend_attempts': 0
        }

    def log_event(self, event_type: EventType, details: Dict[str, Any], block_height: int = 0):
        """Log a simulation event"""
        event = SimulationEvent(
            timestamp=time.time(),
            event_type=event_type,
            details=details,
            block_height=block_height
        )
        self.events.append(event)
        self._update_metrics(event)

    def _update_metrics(self, event: SimulationEvent):
        """Update metrics based on event"""
        if event.event_type == EventType.BLOCK_MINED:
            self.metrics['total_blocks_mined'] += 1
            miner = event.details.get('miner_id', 'unknown')
            self.metrics['blocks_by_miner'][miner] = \
                self.metrics['blocks_by_miner'].get(miner, 0) + 1

        elif event.event_type == EventType.LPC_TRIGGERED:
            self.metrics['lpc_rejections'] += 1

        elif event.event_type == EventType.ATTACK_STARTED:
            self.metrics['attack_attempts'] += 1

        elif event.event_type == EventType.ATTACK_PUBLISHED:
            if event.details.get('success', False):
                self.metrics['successful_attacks'] += 1

        elif event.event_type == EventType.UTXO_MISMATCH:
            self.metrics['utxo_mismatches'] += 1

        elif event.event_type == EventType.DOUBLE_SPEND_DETECTED:
            self.metrics['double_spend_attempts'] += 1

    def save_to_file(self, filename: str = "simulation_log.json"):
        """Save simulation data to JSON file (Test Case: Save Data)"""
        data = {
            'simulation_metadata': {
                'total_events': len(self.events),
                'duration': self.events[-1].timestamp - self.events[0].timestamp if self.events else 0,
                'generated_at': datetime.now().isoformat()
            },
            'metrics': self.metrics,
            'events': [event.to_dict() for event in self.events]
        }

        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)

        return filename

    def get_summary(self) -> str:
        """Get a text summary of simulation metrics"""
        summary = f"\n{'='*60}\n"
        summary += "SIMULATION METRICS SUMMARY\n"
        summary += f"{'='*60}\n"
        summary += f"Total Events Logged: {len(self.events)}\n"
        summary += f"Total Blocks Mined: {self.metrics['total_blocks_mined']}\n"
        summary += f"LPC Rejections: {self.metrics['lpc_rejections']}\n"
        summary += f"Attack Attempts: {self.metrics['attack_attempts']}\n"
        summary += f"Successful Attacks: {self.metrics['successful_attacks']}\n"
        summary += f"UTXO Mismatches: {self.metrics['utxo_mismatches']}\n"
        summary += f"Double-Spend Attempts: {self.metrics['double_spend_attempts']}\n"

        if self.metrics['blocks_by_miner']:
            summary += "\nBlocks by Miner:\n"           # removed: unnecessary f prefix
            for miner, count in self.metrics['blocks_by_miner'].items():
                summary += f"  {miner}: {count} blocks\n"

        summary += f"{'='*60}\n"
        return summary


@dataclass
class Transaction:
    """Represents a blockchain transaction"""
    sender: str
    receiver: str
    amount: float
    timestamp: float = field(default_factory=time.time)
    tx_id: str = field(init=False)

    def __post_init__(self):
        """Generate transaction ID after initialization"""
        self.tx_id = self._calculate_hash()

    def _calculate_hash(self) -> str:
        """Calculate transaction hash"""
        tx_string = f"{self.sender}{self.receiver}{self.amount}{self.timestamp}"
        return hashlib.sha256(tx_string.encode()).hexdigest()

    def __repr__(self):
        return f"Tx({self.sender[:8]}→{self.receiver[:8]}, {self.amount})"


@dataclass
class Block:
    """Represents a block in the blockchain"""
    index: int
    timestamp: float
    transactions: List[Transaction]
    previous_hash: str
    miner_id: str
    nonce: int = 0
    hash: str = field(init=False)

    def __post_init__(self):
        """Calculate block hash after initialization"""
        self.hash = self.calculate_hash()

    def calculate_hash(self) -> str:
        """Calculate block hash using SHA-256"""
        block_string = (
            f"{self.index}{self.timestamp}{self.previous_hash}"
            f"{self.miner_id}{self.nonce}"
            f"{''.join([tx.tx_id for tx in self.transactions])}"
        )
        return hashlib.sha256(block_string.encode()).hexdigest()

    def mine_block(self, difficulty: int) -> None:
        """Mine the block with given difficulty (Proof of Work)"""
        target = "0" * difficulty
        while self.hash[:difficulty] != target:
            self.nonce += 1
            self.hash = self.calculate_hash()

    def __repr__(self):
        return f"Block#{self.index}[{self.hash[:8]}... by {self.miner_id}]"


class UTXO:
    """Unspent Transaction Output management"""

    def __init__(self):
        self.utxo_set: Dict[str, List[Transaction]] = {}

    def add_transaction(self, tx: Transaction) -> None:
        """Add a transaction output to UTXO set"""
        if tx.receiver not in self.utxo_set:
            self.utxo_set[tx.receiver] = []
        self.utxo_set[tx.receiver].append(tx)

    def spend_transaction(self, tx: Transaction) -> bool:
        """Spend a transaction (remove from UTXO set)"""
        if tx.sender not in self.utxo_set:
            return False

        for utxo_tx in self.utxo_set[tx.sender]:
            if utxo_tx.amount >= tx.amount:
                self.utxo_set[tx.sender].remove(utxo_tx)
                if utxo_tx.amount > tx.amount:
                    change = Transaction(tx.receiver, tx.sender, utxo_tx.amount - tx.amount)
                    self.add_transaction(change)
                return True
        return False

    def get_balance(self, address: str) -> float:
        """Get balance for an address"""
        if address not in self.utxo_set:
            return 0.0
        return sum(tx.amount for tx in self.utxo_set[address])

    def copy(self) -> 'UTXO':
        """Create a deep copy of UTXO set"""
        new_utxo = UTXO()
        new_utxo.utxo_set = {
            addr: list(txs) for addr, txs in self.utxo_set.items()
        }
        return new_utxo

    def compare_with(self, other: 'UTXO') -> Tuple[bool, List[str]]:
        """Compare this UTXO set with another to detect double-spending"""
        differences = []

        for addr in self.utxo_set:
            if addr not in other.utxo_set:
                differences.append(f"Address {addr[:8]}... missing in compared UTXO")

        all_addresses = set(self.utxo_set.keys()) | set(other.utxo_set.keys())
        for addr in all_addresses:
            balance1 = self.get_balance(addr)
            balance2 = other.get_balance(addr)
            if abs(balance1 - balance2) > 0.0001:
                differences.append(
                    f"Balance mismatch for {addr[:8]}...: {balance1} vs {balance2}"
                )

        is_matching = len(differences) == 0
        return is_matching, differences


class Blockchain:
    """
    Blockchain implementation with LPC defense mechanism
    Enhanced with comprehensive logging per Design Document
    """

    def __init__(self, difficulty: int = 2, enable_lpc_defense: bool = True, logger: Optional[EventLogger] = None):
        self.chain: List[Block] = []
        self.difficulty = difficulty
        self.pending_transactions: List[Transaction] = []
        self.utxo = UTXO()
        self.enable_lpc_defense = enable_lpc_defense
        self.lpc_limit = 6
        self.logger = logger if logger else EventLogger()

        self._create_genesis_block()

    def _create_genesis_block(self) -> None:
        """Create the first block in the chain"""
        genesis_block = Block(
            index=0,
            timestamp=time.time(),
            transactions=[],
            previous_hash="0",
            miner_id="genesis"
        )
        genesis_block.mine_block(self.difficulty)
        self.chain.append(genesis_block)

    def get_latest_block(self) -> Block:
        """Get the most recent block"""
        return self.chain[-1]

    def add_transaction(self, transaction: Transaction) -> bool:
        """Add a transaction to pending transactions"""
        self.pending_transactions.append(transaction)
        return True

    def check_consecutive_blocks(self, miner_id: str) -> int:
        """
        Check how many consecutive blocks at the end of chain are from the same miner
        This is the core of LPC defense
        """
        if not self.chain:
            return 0

        count = 0
        for block in reversed(self.chain):
            if block.miner_id == miner_id:
                count += 1
            else:
                break
        return count

    def mine_pending_transactions(self, miner_id: str, miner_type: MinerType = MinerType.HONEST) -> Optional[Block]:
        """
        Mine pending transactions into a new block
        Returns None if LPC defense rejects the block
        """
        if self.enable_lpc_defense:
            consecutive_count = self.check_consecutive_blocks(miner_id)
            if consecutive_count >= self.lpc_limit:
                print(f"⚠️  LPC DEFENSE TRIGGERED: Rejecting block from {miner_id}")
                print(f"   Reason: {consecutive_count} consecutive blocks already mined by this miner")
                print(f"   Limit: {self.lpc_limit} consecutive blocks")

                self.logger.log_event(
                    EventType.LPC_TRIGGERED,
                    {
                        'miner_id': miner_id,
                        'consecutive_blocks': consecutive_count,
                        'limit': self.lpc_limit,
                        'reason': 'LPC limit exceeded'
                    },
                    block_height=len(self.chain)
                )

                self.logger.log_event(
                    EventType.BLOCK_REJECTED,
                    {
                        'miner_id': miner_id,
                        'reason': 'LPC_VIOLATION',
                        'consecutive_count': consecutive_count
                    },
                    block_height=len(self.chain)
                )

                return None

        block = Block(
            index=len(self.chain),
            timestamp=time.time(),
            transactions=self.pending_transactions.copy(),
            previous_hash=self.get_latest_block().hash,
            miner_id=miner_id
        )

        print(f"⛏️  Mining block #{block.index} by {miner_id} ({miner_type.value})...")
        mining_start = time.time()
        block.mine_block(self.difficulty)
        mining_duration = time.time() - mining_start

        self.chain.append(block)

        for tx in self.pending_transactions:
            self.utxo.spend_transaction(tx)
            self.utxo.add_transaction(tx)

        self.pending_transactions = []

        print(f"✅ Block #{block.index} mined: {block.hash[:16]}...")

        self.logger.log_event(
            EventType.BLOCK_MINED,
            {
                'block_index': block.index,
                'miner_id': miner_id,
                'miner_type': miner_type.value,
                'hash': block.hash,
                'transactions': len(block.transactions),
                'mining_duration': mining_duration,
                'difficulty': self.difficulty
            },
            block_height=block.index
        )

        return block

    def is_chain_valid(self) -> Tuple[bool, List[str]]:
        """Validate the entire blockchain"""
        errors = []

        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i - 1]

            if current_block.hash != current_block.calculate_hash():
                errors.append(f"Block {i}: Invalid hash")

            if current_block.previous_hash != previous_block.hash:
                errors.append(f"Block {i}: Previous hash mismatch")

            if not current_block.hash.startswith("0" * self.difficulty):
                errors.append(f"Block {i}: Invalid proof of work")

        return len(errors) == 0, errors

    def copy(self) -> 'Blockchain':
        """Create a deep copy of the blockchain"""
        new_chain = Blockchain(self.difficulty, self.enable_lpc_defense, self.logger)
        new_chain.chain = [block for block in self.chain]
        new_chain.utxo = self.utxo.copy()
        new_chain.pending_transactions = self.pending_transactions.copy()
        return new_chain


class MaliciousMiner:
    """
    Malicious miner capable of 51% attack via private chain
    Functional Requirement 1
    """

    def __init__(self, miner_id: str, hash_power: float = 0.51, logger: Optional[EventLogger] = None):
        self.miner_id = miner_id
        self.hash_power = hash_power
        self.private_chain: Optional[Blockchain] = None
        self.fork_point: int = 0
        self.is_attacking = False
        self.logger = logger if logger else EventLogger()

    def start_attack(self, honest_chain: Blockchain) -> None:
        """
        Start a 51% attack by forking the chain
        Test Case: Build Private Chain
        """
        print(f"\n🚨 ATTACK INITIATED by {self.miner_id}")
        print(f"   Hash Power: {self.hash_power * 100}%")

        self.private_chain = honest_chain.copy()
        self.private_chain.enable_lpc_defense = False
        self.private_chain.logger = self.logger
        self.fork_point = len(honest_chain.chain) - 1
        self.is_attacking = True

        print(f"   Fork Point: Block #{self.fork_point}")
        print("   Private chain created")      # removed: unnecessary f prefix and \n

        self.logger.log_event(
            EventType.ATTACK_STARTED,
            {
                'attacker_id': self.miner_id,
                'hash_power': self.hash_power,
                'fork_point': self.fork_point,
                'honest_chain_length': len(honest_chain.chain)
            },
            block_height=self.fork_point
        )

    def mine_on_private_chain(self, num_blocks: int = 1) -> None:
        """Mine blocks on the private chain"""
        if not self.is_attacking or not self.private_chain:
            print("❌ No active attack - call start_attack() first")
            return

        for i in range(num_blocks):
            tx = Transaction(
                sender=self.miner_id,
                receiver=f"receiver_{i}",
                amount=random.uniform(1, 100)
            )
            self.private_chain.add_transaction(tx)

            # removed: unused variable 'block ='
            self.private_chain.mine_pending_transactions(
                self.miner_id,
                MinerType.MALICIOUS
            )

    def publish_private_chain(self, honest_chain: Blockchain) -> Tuple[bool, str, List[str]]:
        """
        Attempt to publish private chain and replace honest chain
        Test Case: Launch Attack, Detect Fraudulent Chain, Reject Private Chain
        """
        if not self.is_attacking or not self.private_chain:
            return False, "No active attack", []

        print(f"\n📢 {self.miner_id} attempting to publish private chain...")
        print(f"   Private chain length: {len(self.private_chain.chain)}")
        print(f"   Honest chain length: {len(honest_chain.chain)}")

        if len(self.private_chain.chain) <= len(honest_chain.chain):
            self.logger.log_event(
                EventType.ATTACK_PUBLISHED,
                {
                    'attacker_id': self.miner_id,
                    'success': False,
                    'reason': 'Chain not longer',
                    'private_length': len(self.private_chain.chain),
                    'honest_length': len(honest_chain.chain)
                },
                block_height=len(honest_chain.chain)
            )
            return False, "Private chain not longer than honest chain", []

        is_matching, differences = honest_chain.utxo.compare_with(self.private_chain.utxo)

        if not is_matching:
            print(f"\n⚠️  UTXO MISMATCH DETECTED - Potential Double-Spending!")
            print(f"   Differences found: {len(differences)}")
            for diff in differences[:5]:
                print(f"   - {diff}")

            self.logger.log_event(
                EventType.UTXO_MISMATCH,
                {
                    'attacker_id': self.miner_id,
                    'differences_count': len(differences),
                    'differences': differences[:10]
                },
                block_height=len(honest_chain.chain)
            )

            self.logger.log_event(
                EventType.DOUBLE_SPEND_DETECTED,
                {
                    'attacker_id': self.miner_id,
                    'utxo_mismatches': len(differences)
                },
                block_height=len(honest_chain.chain)
            )

        is_valid, errors = self.private_chain.is_chain_valid()
        if not is_valid:
            self.logger.log_event(
                EventType.ATTACK_PUBLISHED,
                {
                    'attacker_id': self.miner_id,
                    'success': False,
                    'reason': 'Invalid chain',
                    'errors': errors
                },
                block_height=len(honest_chain.chain)
            )
            return False, f"Private chain invalid: {errors}", differences

        print("\n✅ Private chain is longer and valid")
        print("   Attack successful - chain reorganization would occur")

        self.logger.log_event(
            EventType.ATTACK_PUBLISHED,
            {
                'attacker_id': self.miner_id,
                'success': True,
                'private_length': len(self.private_chain.chain),
                'honest_length': len(honest_chain.chain),
                'blocks_ahead': len(self.private_chain.chain) - len(honest_chain.chain),
                'utxo_mismatches': len(differences)
            },
            block_height=len(self.private_chain.chain)
        )

        self.logger.log_event(
            EventType.CHAIN_REORGANIZATION,
            {
                'old_length': len(honest_chain.chain),
                'new_length': len(self.private_chain.chain),
                'attacker_id': self.miner_id
            },
            block_height=len(self.private_chain.chain)
        )

        return True, "Attack successful", differences


if __name__ == "__main__":
    print("\n" + "="*60)
    print("BLOCKCHAIN 51% ATTACK SIMULATION - PROTOTYPE")
    print("Functional Requirements 1 & 2 Implementation")
    print("="*60)
