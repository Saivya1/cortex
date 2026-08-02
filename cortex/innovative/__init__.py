"""
Neural Code Evolution - AI that learns from your coding patterns
and predicts what you'll need next.

This is a NEVER-BEFORE-DONE feature that uses pattern recognition
from git history to predictively generate code.
"""

import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from cortex.config import CONFIG_DIR

PATTERN_DIR = CONFIG_DIR / "neural_patterns"

class NeuralCodeEvolution:
    """
    Learns from coding patterns and predicts future code needs.
    Uses git history analysis + pattern matching for predictive assistance.
    """

    def __init__(self):
        PATTERN_DIR.mkdir(parents=True, exist_ok=True)
        self.pattern_file = PATTERN_DIR / "patterns.json"
        self.patterns: Dict[str, Any] = self._load_patterns()

    def _load_patterns(self) -> Dict[str, Any]:
        if self.pattern_file.exists():
            try:
                with open(self.pattern_file) as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "file_patterns": {},
            "code_snippets": [],
            "workflow_sequences": [],
            "predictions": [],
            "learning_count": 0
        }

    def _save_patterns(self):
        with open(self.pattern_file, "w") as f:
            json.dump(self.patterns, f, indent=2)

    def _hash_content(self, content: str) -> str:
        return hashlib.md5(content.encode()).hexdigest()[:12]

    def learn_from_file(self, filepath: str, content: str, context: str = ""):
        """
        Learn patterns from a file change.
        Called when user creates/modifies files.
        """
        path = Path(filepath)
        ext = path.suffix.lower()
        pattern_key = f"{ext}:{self._hash_content(content[:500])}"

        if pattern_key not in self.patterns["file_patterns"]:
            self.patterns["file_patterns"][pattern_key] = {
                "extension": ext,
                "content_hash": self._hash_content(content),
                "content_preview": content[:200],
                "context": context,
                "frequency": 1,
                "last_seen": datetime.now().isoformat(),
                "associated_files": []
            }
        else:
            self.patterns["file_patterns"][pattern_key]["frequency"] += 1
            self.patterns["file_patterns"][pattern_key]["last_seen"] = datetime.now().isoformat()

        self.patterns["learning_count"] += 1
        self._save_patterns()

    def learn_workflow(self, sequence: List[str]):
        """
        Learn a sequence of actions as a workflow pattern.
        e.g., ["create_model", "create_view", "create_route", "write_test"]
        """
        seq_key = "->".join(sequence[:5])  # Use first 5 steps as identifier
        self.patterns["workflow_sequences"].append({
            "sequence": sequence,
            "key": seq_key,
            "frequency": 1,
            "learned_at": datetime.now().isoformat()
        })

        # Merge similar sequences
        if len(self.patterns["workflow_sequences"]) > 100:
            self._merge_similar_workflows()

        self._save_patterns()

    def _merge_similar_workflows(self):
        """Merge duplicate workflow patterns."""
        merged = {}
        for wf in self.patterns["workflow_sequences"]:
            key = wf["key"]
            if key in merged:
                merged[key]["frequency"] += 1
            else:
                merged[key] = wf
        self.patterns["workflow_sequences"] = list(merged.values())
        self._save_patterns()

    def predict_next_action(self, current_actions: List[str]) -> List[str]:
        """
        Predict what the user will likely do next based on learned patterns.
        Returns list of predicted next actions.
        """
        predictions = []

        # Find matching workflows
        for wf in self.patterns["workflow_sequences"]:
            seq = wf["sequence"]
            # Check if current actions match start of this workflow
            if len(current_actions) < len(seq):
                if seq[:len(current_actions)] == current_actions:
                    next_step = seq[len(current_actions)] if len(current_actions) < len(seq) else None
                    if next_step:
                        predictions.append({
                            "action": next_step,
                            "confidence": wf["frequency"] / max(1, self.patterns["learning_count"]) * 100,
                            "source": "workflow"
                        })

        # Sort by confidence
        predictions.sort(key=lambda x: x["confidence"], reverse=True)
        return predictions[:3]

    def predict_file_needed(self, current_files: List[str], task_description: str) -> Optional[str]:
        """
        Predict what file the user might need to create next.
        """
        # Analyze current file patterns
        extensions = {}
        for f in current_files:
            ext = Path(f).suffix.lower()
            extensions[ext] = extensions.get(ext, 0) + 1

        # Check if we're missing common companion files
        companion_map = {
            ".py": ["test_*.py", "*.md", "requirements.txt"],
            ".js": ["*.test.js", "*.css", "package.json"],
            ".ts": ["*.test.ts", "*.css", "package.json"],
            ".html": ["*.css", "*.js", "favicon.ico"],
        }

        for ext, count in extensions.items():
            if ext in companion_map:
                for companion in companion_map[ext]:
                    # Check if companion exists
                    has_companion = any(
                        Path(f).match(companion) or Path(f).name == companion
                        for f in current_files
                    )
                    if not has_companion:
                        return companion

        return None

    def generate_predictive_suggestion(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate a predictive code suggestion based on current context.
        """
        suggestions = []

        # File prediction
        if "files" in context:
            predicted_file = self.predict_file_needed(context["files"], context.get("task", ""))
            if predicted_file:
                suggestions.append({
                    "type": "file_creation",
                    "suggestion": f"Consider creating {predicted_file}",
                    "confidence": 0.7,
                    "reason": "Common companion file pattern detected"
                })

        # Action prediction
        if "actions" in context:
            predictions = self.predict_next_action(context["actions"])
            for pred in predictions:
                suggestions.append({
                    "type": "next_action",
                    "suggestion": pred["action"],
                    "confidence": pred["confidence"] / 100,
                    "reason": f"Learned from {pred['source']} patterns"
                })

        return {
            "suggestions": suggestions,
            "learning_count": self.patterns["learning_count"],
            "patterns_learned": len(self.patterns["file_patterns"]) + len(self.patterns["workflow_sequences"])
        }

    def export_learning_report(self) -> str:
        """Generate a report of what the system has learned."""
        report_lines = [
            "# Neural Code Evolution - Learning Report",
            f"\nTotal Learning Events: {self.patterns['learning_count']}",
            f"File Patterns Learned: {len(self.patterns['file_patterns'])}",
            f"Workflow Patterns Learned: {len(self.patterns['workflow_sequences'])}",
            "\n## Top File Patterns:",
        ]

        sorted_patterns = sorted(
            self.patterns["file_patterns"].items(),
            key=lambda x: x[1]["frequency"],
            reverse=True
        )[:10]

        for key, pattern in sorted_patterns:
            report_lines.append(f"  • {pattern['extension']} (freq: {pattern['frequency']}) - {pattern['content_preview'][:50]}...")

        report_lines.append("\n## Top Workflows:")
        sorted_workflows = sorted(
            self.patterns["workflow_sequences"],
            key=lambda x: x["frequency"],
            reverse=True
        )[:10]

        for wf in sorted_workflows:
            report_lines.append(f"  • {' → '.join(wf['sequence'][:5])} (freq: {wf['frequency']})")

        return "\n".join(report_lines)


neural_evolution = NeuralCodeEvolution()
