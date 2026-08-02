"""
Emotion-aware AI - Detects user frustration and adapts communication style.

This is a NEVER-BEFORE-DONE feature that uses sentiment analysis
to adapt the agent's tone, verbosity, and approach based on user emotion.
"""

import re
from typing import Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum


class EmotionType(Enum):
    NEUTRAL = "neutral"
    FRUSTRATED = "frustrated"
    HAPPY = "happy"
    CONFUSED = "confused"
    URGENT = "urgent"
    APPRECIATIVE = "appreciative"


@dataclass
class EmotionState:
    emotion: EmotionType
    intensity: float  # 0.0 to 1.0
    keywords: list
    confidence: float


class EmotionDetector:
    """Detects user emotion from text input."""

    # Frustration indicators
    FRUSTRATION_PATTERNS = [
        r'\b(not working|doesn\'t work|broken|fail|error|wrong|stupid|useless)\b',
        r'\b(again|still|always|never)\b.*\b(error|fail|broken)\b',
        r'[!]{2,}',  # Multiple exclamation marks
        r'\b(why|what the|seriously|come on)\b',
        r'\b(fix|fix it|damn|crap|ugh|hate)\b',
    ]

    # Happiness indicators
    HAPPINESS_PATTERNS = [
        r'\b(great|awesome|amazing|perfect|thanks|thank you|love|excellent)\b',
        r'\b(yes|yay|woohoo|nice|good job|well done)\b',
        r'[:;]-?\)?',  # Smileys
    ]

    # Confusion indicators
    CONFUSION_PATTERNS = [
        r'\b(how do|how to|what is|explain|don\'t understand|confused)\b',
        r'\b(why does|what does|can you|could you)\b',
        r'\?\s*\?',  # Double question marks
    ]

    # Urgency indicators
    URGENCY_PATTERNS = [
        r'\b(urgent|asap|immediately|now|quick|fast|hurry)\b',
        r'\b(need|must|have to|critical|emergency)\b',
    ]

    # Appreciation indicators
    APPRECIATION_PATTERNS = [
        r'\b(thank|thanks|appreciate|grateful|helpful|useful)\b',
        r'\b(good|great|awesome|perfect|love)\b.*\b(work|result|output)\b',
    ]

    def detect(self, text: str) -> EmotionState:
        """Detect emotion from user text."""
        text_lower = text.lower()
        scores = {
            EmotionType.FRUSTRATED: 0.0,
            EmotionType.HAPPY: 0.0,
            EmotionType.CONFUSED: 0.0,
            EmotionType.URGENT: 0.0,
            EmotionType.APPRECIATIVE: 0.0,
        }

        # Check frustration
        for pattern in self.FRUSTRATION_PATTERNS:
            matches = re.findall(pattern, text_lower)
            scores[EmotionType.FRUSTRATED] += len(matches) * 0.3

        # Check happiness
        for pattern in self.HAPPINESS_PATTERNS:
            matches = re.findall(pattern, text_lower)
            scores[EmotionType.HAPPY] += len(matches) * 0.3

        # Check confusion
        for pattern in self.CONFUSION_PATTERNS:
            matches = re.findall(pattern, text_lower)
            scores[EmotionType.CONFUSED] += len(matches) * 0.3

        # Check urgency
        for pattern in self.URGENCY_PATTERNS:
            matches = re.findall(pattern, text_lower)
            scores[EmotionType.URGENT] += len(matches) * 0.3

        # Check appreciation
        for pattern in self.APPRECIATION_PATTERNS:
            matches = re.findall(pattern, text_lower)
            scores[EmotionType.APPRECIATIVE] += len(matches) * 0.3

        # Determine dominant emotion
        if max(scores.values()) == 0:
            return EmotionState(
                emotion=EmotionType.NEUTRAL,
                intensity=0.0,
                keywords=[],
                confidence=1.0
            )

        dominant = max(scores, key=scores.get)
        intensity = min(1.0, scores[dominant])

        return EmotionState(
            emotion=dominant,
            intensity=intensity,
            keywords=[],
            confidence=min(1.0, intensity * 1.5)
        )


class AdaptiveResponder:
    """Adapts AI response style based on detected emotion."""

    # Response adaptations for each emotion
    ADAPTATIONS = {
        EmotionType.FRUSTRATED: {
            "tone": "empathetic",
            "verbosity": "concise",
            "approach": "solution-focused",
            "prefix": "I understand this is frustrating. Let me fix this for you.",
            "style": "direct and action-oriented",
            "avoid": ["long explanations", "technical jargon", "asking clarifying questions"]
        },
        EmotionType.HAPPY: {
            "tone": "warm",
            "verbosity": "normal",
            "approach": "collaborative",
            "prefix": "Glad it's working! Here's what I found:",
            "style": "friendly and detailed",
            "avoid": []
        },
        EmotionType.CONFUSED: {
            "tone": "patient",
            "verbosity": "detailed",
            "approach": "educational",
            "prefix": "Let me explain this step by step:",
            "style": "clear and educational with examples",
            "avoid": ["assumptions", "skipping steps", "abbreviations"]
        },
        EmotionType.URGENT: {
            "tone": "efficient",
            "verbosity": "minimal",
            "approach": "immediate-action",
            "prefix": "On it. Here's the fix:",
            "style": "brief, direct, action-first",
            "avoid": ["explanations", "options", "alternatives"]
        },
        EmotionType.APPRECIATIVE: {
            "tone": "humble",
            "verbosity": "normal",
            "approach": "continuing",
            "prefix": "You're welcome! Is there anything else?",
            "style": "warm and helpful",
            "avoid": []
        },
        EmotionType.NEUTRAL: {
            "tone": "professional",
            "verbosity": "normal",
            "approach": "standard",
            "prefix": "",
            "style": "balanced and informative",
            "avoid": []
        }
    }

    def adapt_response(self, base_response: str, emotion: EmotionState) -> str:
        """Adapt a response based on detected emotion."""
        if emotion.emotion == EmotionType.NEUTRAL:
            return base_response

        adaptation = self.ADAPTATIONS.get(emotion.emotion, self.ADAPTATIONS[EmotionType.NEUTRAL])

        adapted = base_response

        # Add prefix if intensity is high
        if emotion.intensity > 0.5 and adaptation["prefix"]:
            adapted = f"{adaptation['prefix']}\n\n{adapted}"

        # Adjust verbosity
        if adaptation["verbosity"] == "concise" and emotion.intensity > 0.3:
            # Truncate to key points
            lines = adapted.split("\n")
            if len(lines) > 5:
                adapted = "\n".join(lines[:5]) + "\n\n... (truncated for brevity)"

        elif adaptation["verbosity"] == "minimal":
            # Only keep the most essential
            lines = adapted.split("\n")
            if len(lines) > 3:
                adapted = "\n".join(lines[:3])

        elif adaptation["verbosity"] == "detailed" and emotion.intensity > 0.3:
            # Add more explanation
            adapted += "\n\n---\n*Let me know if you need more clarification on any step.*"

        return adapted

    def get_adaptation_info(self, emotion: EmotionState) -> Dict[str, Any]:
        """Get information about current adaptation."""
        adaptation = self.ADAPTATIONS.get(
            emotion.emotion,
            self.ADAPTATIONS[EmotionType.NEUTRAL]
        )
        return {
            "detected_emotion": emotion.emotion.value,
            "intensity": emotion.intensity,
            "confidence": emotion.confidence,
            "tone": adaptation["tone"],
            "verbosity": adaptation["verbosity"],
            "approach": adaptation["approach"],
            "style": adaptation["style"]
        }


# Global instances
emotion_detector = EmotionDetector()
adaptive_responder = AdaptiveResponder()


def analyze_and_adapt(user_text: str, ai_response: str) -> Dict[str, Any]:
    """
    Main entry point: analyze user emotion and adapt AI response.
    Returns the adapted response and metadata.
    """
    emotion = emotion_detector.detect(user_text)
    adapted = adaptive_responder.adapt_response(ai_response, emotion)
    info = adaptive_responder.get_adaptation_info(emotion)

    return {
        "original_response": ai_response,
        "adapted_response": adapted,
        "emotion": info,
        "was_adapted": emotion.emotion != EmotionType.NEUTRAL
    }
