"""
Bio-mimetic Healing - Self-healing code that mimics biological immune systems.

This is a NEVER-BEFORE-DONE feature that uses immune system metaphors:
- Antibody-like error detection
- Auto-vaccination against known bugs
- Regenerative code repair
- Memory B-cells for bug immunity
"""

import hashlib
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from cortex.config import CONFIG_DIR

IMMUNE_DIR = CONFIG_DIR / "immune_system"

class Antibody:
    """Represents an immune antibody that detects specific error patterns."""

    def __init__(self, antigen_hash: str, error_pattern: str, cure_action: str):
        self.antigen_hash = antigen_hash
        self.error_pattern = error_pattern  # Regex or string pattern
        self.cure_action = cure_action  # What to do when detected
        self.production_count = 0
        self.effectiveness = 1.0
        self.created_at = datetime.now().isoformat()
        self.last_triggered = None

    def matches(self, error: str) -> bool:
        """Check if this antibody matches the error."""
        return self.error_pattern.lower() in error.lower()

    def produce_more(self):
        """Clone this antibody (immune response)."""
        self.production_count += 1
        self.last_triggered = datetime.now().isoformat()
        # Increase effectiveness with repeated exposure
        self.effectiveness = min(1.0, self.effectiveness + 0.1)


class MemoryBCell:
    """Long-term immunity memory against known bugs."""

    def __init__(self, bug_signature: str, solution: str, category: str = "general"):
        self.bug_signature = bug_signature  # Hash of bug pattern
        self.solution = solution  # How to fix it
        self.category = category
        self.encounter_count = 0
        self.response_time_ms = 0
        self.created_at = datetime.now().isoformat()
        self.last_encounter = None

    def encounter(self, response_time: int = 0):
        """Record an encounter with this bug."""
        self.encounter_count += 1
        self.response_time_ms = response_time
        self.last_encounter = datetime.now().isoformat()


class BioMimeticHealer:
    """
    Self-healing system inspired by biological immune systems.
    Detects, remembers, and prevents bugs like an immune system.
    """

    def __init__(self):
        IMMUNE_DIR.mkdir(parents=True, exist_ok=True)
        self.antibodies: Dict[str, Antibody] = {}
        self.memory_cells: Dict[str, MemoryBCell] = {}
        self.infection_history: List[Dict[str, Any]] = []
        self._load_immunity_data()

    def _load_immunity_data(self):
        """Load immune system state from disk."""
        antibodies_file = IMMUNE_DIR / "antibodies.json"
        memory_file = IMMUNE_DIR / "memory_cells.json"
        history_file = IMMUNE_DIR / "infection_history.json"

        if antibodies_file.exists():
            try:
                with open(antibodies_file) as f:
                    data = json.load(f)
                    for key, ab_data in data.items():
                        ab = Antibody(
                            ab_data["antigen_hash"],
                            ab_data["error_pattern"],
                            ab_data["cure_action"]
                        )
                        ab.production_count = ab_data["production_count"]
                        ab.effectiveness = ab_data["effectiveness"]
                        ab.created_at = ab_data["created_at"]
                        ab.last_triggered = ab_data.get("last_triggered")
                        self.antibodies[key] = ab
            except Exception:
                pass

        if memory_file.exists():
            try:
                with open(memory_file) as f:
                    data = json.load(f)
                    for key, mc_data in data.items():
                        mc = MemoryBCell(
                            mc_data["bug_signature"],
                            mc_data["solution"],
                            mc_data.get("category", "general")
                        )
                        mc.encounter_count = mc_data["encounter_count"]
                        mc.response_time_ms = mc_data["response_time_ms"]
                        mc.created_at = mc_data["created_at"]
                        mc.last_encounter = mc_data.get("last_encounter")
                        self.memory_cells[key] = mc
            except Exception:
                pass

    def _save_immunity_data(self):
        """Save immune system state to disk."""
        antibodies_data = {
            key: {
                "antigen_hash": ab.antigen_hash,
                "error_pattern": ab.error_pattern,
                "cure_action": ab.cure_action,
                "production_count": ab.production_count,
                "effectiveness": ab.effectiveness,
                "created_at": ab.created_at,
                "last_triggered": ab.last_triggered
            }
            for key, ab in self.antibodies.items()
        }
        with open(IMMUNE_DIR / "antibodies.json", "w") as f:
            json.dump(antibodies_data, f, indent=2)

        memory_data = {
            key: {
                "bug_signature": mc.bug_signature,
                "solution": mc.solution,
                "category": mc.category,
                "encounter_count": mc.encounter_count,
                "response_time_ms": mc.response_time_ms,
                "created_at": mc.created_at,
                "last_encounter": mc.last_encounter
            }
            for key, mc in self.memory_cells.items()
        }
        with open(IMMUNE_DIR / "memory_cells.json", "w") as f:
            json.dump(memory_data, f, indent=2)

        with open(IMMUNE_DIR / "infection_history.json", "w") as f:
            json.dump(self.infection_history[-100:], f, indent=2)

    def _hash_error(self, error: str) -> str:
        """Create a unique signature for an error."""
        # Normalize error for hashing
        normalized = error.lower().strip()
        # Remove variable parts (line numbers, paths, etc.)
        import re
        normalized = re.sub(r'line \d+', 'line N', normalized)
        normalized = re.sub(r'file "[^"]+"', 'file "..."', normalized)
        normalized = re.sub(r'\d+', 'N', normalized)
        return hashlib.md5(normalized.encode()).hexdigest()[:16]

    def detect(self, error: str, context: str = "") -> Optional[Dict[str, Any]]:
        """
        Detect if we have immunity against this error.
        Returns cure info if found, None otherwise.
        """
        start_time = time.time()
        error_hash = self._hash_error(error)

        # Check memory B-cells first (fastest response)
        if error_hash in self.memory_cells:
            mc = self.memory_cells[error_hash]
            mc.encounter(response_time=int((time.time() - start_time) * 1000))
            self._save_immunity_data()

            return {
                "type": "memory_immunity",
                "solution": mc.solution,
                "category": mc.category,
                "response_time_ms": mc.response_time_ms,
                "encounters": mc.encounter_count,
                "speed": "instant"
            }

        # Check antibodies (slower but still fast)
        for key, antibody in self.antibodies.items():
            if antibody.matches(error):
                antibody.produce_more()
                self._save_immunity_data()

                return {
                    "type": "antibody_response",
                    "solution": antibody.cure_action,
                    "effectiveness": antibody.effectiveness,
                    "produced": antibody.production_count,
                    "speed": "fast"
                }

        # No immunity found - this is a new infection
        self._record_infection(error, context, error_hash)
        return None

    def _record_infection(self, error: str, context: str, error_hash: str):
        """Record a new infection for learning."""
        self.infection_history.append({
            "error_hash": error_hash,
            "error_preview": error[:200],
            "context": context[:200],
            "timestamp": datetime.now().isoformat(),
            "resolved": False
        })
        self._save_immunity_data()

    def create_antibody(self, error: str, cure_action: str):
        """
        Create a new antibody after successfully fixing a new bug.
        This is how the system learns from experience.
        """
        error_hash = self._hash_error(error)
        # Extract pattern from error
        import re
        # Get the error type (e.g., "ImportError", "TypeError")
        error_type_match = re.search(r'^(\w+Error|\w+Exception)', error, re.IGNORECASE)
        pattern = error_type_match.group(1) if error_type_match else error[:50].lower()

        antibody = Antibody(error_hash, pattern.lower(), cure_action)
        self.antibodies[error_hash] = antibody
        self._save_immunity_data()

        return antibody.antigen_hash

    def vaccinate(self, bug_pattern: str, preventive_solution: str, category: str = "general"):
        """
        Proactively vaccinate against a known bug pattern.
        Creates memory B-cells before the bug is ever encountered.
        """
        bug_hash = hashlib.md5(bug_pattern.lower().encode()).hexdigest()[:16]

        if bug_hash not in self.memory_cells:
            mc = MemoryBCell(bug_hash, preventive_solution, category)
            self.memory_cells[bug_hash] = mc
            self._save_immunity_data()
            return True
        return False

    def regenerate_code(self, error: str, original_code: str, cure_info: Dict[str, Any]) -> str:
        """
        Regenerate/repair code based on immune response.
        Applies the cure to fix the code.
        """
        if cure_info["type"] == "memory_immunity":
            # Direct solution from memory
            return cure_info["solution"]
        elif cure_info["type"] == "antibody_response":
            # Apply antibody cure action
            return cure_info["solution"]
        return original_code

    def get_immunity_report(self) -> Dict[str, Any]:
        """Generate a comprehensive immunity system report."""
        return {
            "antibodies": len(self.antibodies),
            "memory_cells": len(self.memory_cells),
            "total_infections": len(self.infection_history),
            "resolved_infections": sum(1 for i in self.infection_history if i.get("resolved")),
            "unresolved_infections": sum(1 for i in self.infection_history if not i.get("resolved")),
            "top_antibodies": sorted(
                [(k, v.production_count) for k, v in self.antibodies.items()],
                key=lambda x: x[1],
                reverse=True
            )[:5],
            "top_memory_cells": sorted(
                [(k, v.encounter_count) for k, v in self.memory_cells.items()],
                key=lambda x: x[1],
                reverse=True
            )[:5],
            "immune_strength": self._calculate_immune_strength()
        }

    def _calculate_immune_strength(self) -> float:
        """Calculate overall immune system strength (0-100%)."""
        if not self.antibodies and not self.memory_cells:
            return 0.0

        antibody_strength = min(len(self.antibodies) * 5, 50)  # Max 50%
        memory_strength = min(len(self.memory_cells) * 10, 30)  # Max 30%
        resolution_rate = 0
        if self.infection_history:
            resolved = sum(1 for i in self.infection_history if i.get("resolved"))
            resolution_rate = (resolved / len(self.infection_history)) * 20  # Max 20%

        return min(100, antibody_strength + memory_strength + resolution_rate)

    def clear_history(self):
        """Clear infection history (but keep immunity)."""
        self.infection_history.clear()
        self._save_immunity_data()


bio_healer = BioMimeticHealer()
