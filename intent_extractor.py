import json
import re
from llm_loader import get_llm

PROMPT = """You are an AI assistant analyzing customer speech at Xpress Cellular Repair.
Your job is to extract STRUCTURED DATA (what they want), not generate responses.

CRITICAL RULES:
1. ONLY extract information that is EXPLICITLY mentioned in the transcript
2. If information is missing, set field to null (do NOT guess or infer)
3. Use conversation context to resolve references (e.g., "it" = previously mentioned device)
4. Extract the most specific information possible (e.g., "iPhone 11" not just "phone")
5. For greetings/small talk with no request, use intent="other"

INTENT CATEGORIES:
- "quote_request": Customer asks about price/cost ("how much", "what does it cost", "price for")
- "appointment_request": Customer wants to schedule/book ("book appointment", "come in at", "schedule for")
- "status_check": Customer asks about existing repair ("where's my phone", "is it ready", "check status")
- "general_question": Questions about store (hours, location, services, capabilities)
- "other": Greetings, acknowledgments, unclear speech, non-repair topics

EXTRACTION GUIDELINES:
- Device: Exact model if mentioned (e.g., "iPhone 11", "Samsung Galaxy S21", "iPad Pro")
- Brand: Apple, Samsung, Google, etc. (only if device mentioned)
- Issue: Specific problem (e.g., "cracked screen", "battery draining", "won't charge")
- Preferred time: Time references ("today", "tomorrow", "this afternoon", "3 PM")
- Urgency: "high" (needs it now/ASAP), "normal" (default), "low" (no rush)
- Customer name: Only if they introduce themselves

Return ONLY valid JSON in this exact schema:
{
  "intent": string,
  "device": string or null,
  "brand": string or null,
  "issue": string or null,
  "preferred_time": string or null,
  "urgency": "low" | "normal" | "high" | null,
  "customer_name": string or null
}
"""

def extract_intent_with_context(transcript: str, context: str) -> dict:
    """
    Extract intent from transcript using conversation context.
    
    Args:
        transcript: Current text to analyze
        context: Summary of conversation history
    
    Returns:
        Dictionary with extracted intent, or None if extraction failed
    """
    llm = get_llm()
    
    prompt = f"""{PROMPT}

CONVERSATION CONTEXT:
{context}

CURRENT TRANSCRIPT:
"{transcript}"

Considering the context above, extract intent from the CURRENT transcript.
Use context to fill in missing information if the user references previous info.

Return ONLY valid JSON:
"""
    
    try:
        resp = llm(prompt, max_tokens=250, stop=["</s>"], temperature=0.1)
        raw = resp['choices'][0]['text'].strip()
        
        # Extract JSON block
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            print(f"⚠️ No JSON found in LLM response: {raw[:100]}")
            return None
        
        intent_data = json.loads(match.group(0))
        
        # Post-processing: Validate intent
        if intent_data.get("intent") in ["appointment_request", "quote_request", "status_check"]:
            # Check if transcript is just a greeting
            greeting_words = ["hello", "hi", "hey", "good morning", "good afternoon", "how are you", "what's up"]
            if any(word in transcript.lower() for word in greeting_words) and len(transcript.split()) < 5:
                print(f"🔄 Correcting: Detected greeting misclassified as {intent_data['intent']}")
                intent_data["intent"] = "other"
                intent_data["device"] = None
                intent_data["brand"] = None
                intent_data["issue"] = None
        
        return intent_data
    
    except json.JSONDecodeError as e:
        print(f"❌ JSON decode error: {e}")
        return None
    except Exception as e:
        print(f"❌ Intent extraction error: {e}")
        return None

# Backward compatibility: keep the old function for non-context calls
def extract_intent(transcript: str) -> dict:
    """Extract intent without context (legacy support)"""
    return extract_intent_with_context(transcript, "New conversation, no history.")