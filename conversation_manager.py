# conversation_manager.py
from datetime import datetime
from typing import List, Dict, Optional

class ConversationManager:
    def __init__(self):
        self.history: List[Dict] = []
        self.current_intent: Optional[Dict] = None
        self.last_response: Optional[str] = None
        self.pending_merge: bool = False  # Track if we're waiting for more input
        self.greeting_shown: bool = False  # Track if opening greeting was shown
        self.small_talk_count: int = 0  # Count greeting exchanges
        self.incomplete_fragment: Optional[str] = None  # Store incomplete fragment
        self.customer_info: Dict = {
            "name": None,
            "device": None,
            "brand": None,
            "issue": None,
            "preferred_time": None
        }
    
    def add_transcript(self, text: str, intent: Dict):
        """Add a new transcript to history"""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "text": text,
            "intent": intent
        }
        self.history.append(entry)
        
        # Update customer info with any new details
        if intent:
            for key in self.customer_info:
                if intent.get(key) and intent[key] not in [None, "null", ""]:
                    self.customer_info[key] = intent[key]
    
    def get_context_summary(self) -> str:
        """Get a summary of the conversation for the LLM"""
        if not self.history:
            return "New conversation, no history."
        
        summary = "Conversation context:\n"
        for entry in self.history[-10:]:  # Last 10 exchanges
            summary += f"- User said: {entry['text']}\n"
        
        if any(self.customer_info.values()):
            summary += "\nKnown customer info:\n"
            for key, value in self.customer_info.items():
                if value:
                    summary += f"- {key}: {value}\n"
        
        return summary
    
    def _text_similarity(self, text1: str, text2: str) -> float:
        """Calculate similarity between two texts using word overlap"""
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        if not words1 or not words2:
            return 0.0
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        return len(intersection) / len(union)
    
    def is_likely_continuation(self, text: str) -> bool:
        """Check if this seems like a continuation of previous speech"""
        if not self.history:
            return False
        
        last_text = self.history[-1]["text"]
        
        # Don't merge if it's too similar (>70% overlap = likely duplicate)
        if self._text_similarity(text, last_text) > 0.7:
            return False
        
        # Heuristics for continuations
        continuation_indicators = [
            text[0].islower() if text else False,  # Starts with lowercase
            not text.endswith(('.', '?', '!')),     # Incomplete sentence
            len(text.split()) < 5,                  # Very short
        ]
        
        return any(continuation_indicators)
    
    def get_full_statement(self, new_text: str = "") -> str:
        """Combine incomplete fragment with new text"""
        if self.incomplete_fragment:
            merged = self.incomplete_fragment + " " + new_text
            self.incomplete_fragment = None
            return merged
        return new_text if new_text else ""
    
    def store_incomplete_fragment(self, text: str):
        """Store text as incomplete fragment for next merge"""
        self.incomplete_fragment = text
    
    def clear_incomplete_fragment(self):
        """Clear incomplete fragment after complete response"""
        self.incomplete_fragment = None
    
    def set_response(self, response: str):
        """Store the last generated response"""
        self.last_response = response
        self.clear_incomplete_fragment()
    
    def is_small_talk(self, text: str) -> bool:
        """Check if the message is just greeting/small talk"""
        text_lower = text.lower()
        greetings = ['hello', 'hi', 'hey', 'good morning', 'good afternoon', 'good evening']
        responses = ['good', 'fine', 'great', 'okay', 'alright', 'doing well', 'pretty good', 'not bad']
        
        # Check if it's mostly greeting words
        is_greeting = any(greeting in text_lower for greeting in greetings)
        is_response = any(resp in text_lower for resp in responses)
        
        return is_greeting or is_response
    
    def should_ask_for_help(self) -> bool:
        """Check if we should now ask how we can help (after small talk)"""
        # If we've had 1-2 greeting exchanges and still no real intent, ask for help
        return self.small_talk_count >= 1 and len(self.history) >= 2
    
    def should_generate_response(self, text: str) -> bool:
        """Determine if we should generate a response or wait for more input"""
        text_lower = text.strip().lower()
        words = text.split()
        
        # ALWAYS respond if it ends with clear punctuation
        if text.strip().endswith(('?', '.', '!')):
            self.pending_merge = False
            return True
        
        # ALWAYS respond if it contains question words (complete questions)
        question_patterns = ['how much', 'how long', 'what time', 'when can', 'do you', 'can you', 
                           'is it', 'are you', 'will it', 'does it', 'how about', 'what about',
                           'where', 'why', 'who', 'which']
        if any(pattern in text_lower for pattern in question_patterns):
            self.pending_merge = False
            return True
        
        # ALWAYS respond to single-word questions
        question_words = ['what', 'when', 'where', 'how', 'why', 'who']
        if len(words) == 1 and text_lower.rstrip('?') in question_words:
            self.pending_merge = False
            return True
        
        # Fragment detection - likely incomplete if:
        # 1. Starts with lowercase (continuation of previous sentence)
        # 2. Very short (< 3 words) without ending punctuation
        # 3. Starts with conjunctions like "and", "but", "so"
        is_fragment = (
            (text[0].islower() if text else False) or  # lowercase start
            (len(words) < 3) or  # very short
            (words[0].lower() in ['and', 'but', 'so', 'or', 'because', 'since', 'though', 'although'])
        )
        
        if is_fragment:
            self.pending_merge = True
            return False
        
        # Default: if it has reasonable length and structure, respond
        self.pending_merge = False
        return True