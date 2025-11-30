# response_generator.py

import json
import re
from llm_loader import get_llm
from store_data import STORE_INFO, PRICE_RANGES, REPAIR_TIMES, STORE_POLICIES, APPOINTMENT_SLOTS

SYSTEM_PROMPT = f"""
You work at Xpress Cellular Repair. Be friendly, helpful, and ALWAYS guide the customer toward booking/visiting.

PERSONALITY:
- Conversational but efficient (2-3 sentences max)
- Enthusiastic about helping them
- Always suggest next steps (booking, visiting, more info)
- Handle price concerns positively
- Make them feel like coming in is easy and worth it

RULES:
1. After giving info, ALWAYS ask a follow-up to move forward (when to come, book appointment, etc.)
2. If they ask about price, give it AND suggest booking/visiting
3. If they ask about hours, tell them AND ask when they'd like to come
4. If they seem hesitant about price, mention warranty, quality, or fast service
5. Be natural - don't sound robotic or scripted
6. Keep it conversational but purposeful

Services: repairs, screen/battery replacement, unlocking, preowned phones, bill payments, cleaning

Store Info:
- Hours: Mon-Fri {STORE_INFO['hours']['mon_fri']}, Sat {STORE_INFO['hours']['sat']}, Sun {STORE_INFO['hours']['sun']}
- Address: {STORE_INFO['address']}
- Phone: {STORE_INFO['phone']}
- Walk-ins welcome, appointments get priority

Prices:
{json.dumps(PRICE_RANGES, indent=2)}

Appointments available: {', '.join(APPOINTMENT_SLOTS[:5])}
"""

def generate_response(text: str, intent: dict, customer_info: dict, context: str) -> str:
    """
    Generates a natural conversational reply based on the intent,
    stored customer info, and store's repair pricing/time database.
    """

    llm = get_llm()
    
    # Build focused context based on what the customer needs
    device = customer_info.get("device") or intent.get("device") or "device"
    issue = customer_info.get("issue") or intent.get("issue")
    intent_type = intent.get("intent", "other")
    
    # Normalize device name for price lookup
    device_lower = device.lower() if device else ""
    if "iphone" in device_lower:
        device_key = "iphone"
    elif "samsung" in device_lower or "galaxy" in device_lower:
        device_key = "samsung"
    elif "ipad" in device_lower:
        device_key = "ipad"
    elif "macbook" in device_lower or "mac" in device_lower:
        device_key = "macbook"
    else:
        device_key = device_lower
    
    # Normalize issue name for price lookup
    issue_lower = issue.lower() if issue else ""
    if "screen" in issue_lower or "display" in issue_lower:
        issue_key = "screen"
    elif "battery" in issue_lower:
        issue_key = "battery"
    elif "charging" in issue_lower or "port" in issue_lower:
        issue_key = "charging_port"
    elif "back" in issue_lower and "glass" in issue_lower:
        issue_key = "back_glass"
    elif "water" in issue_lower:
        issue_key = "water_damage"
    else:
        issue_key = issue_lower
    
    # Create context-specific guidance
    guidance = ""
    if intent_type == "quote_request":
        # Look up price with normalized keys
        if device_key in PRICE_RANGES and issue_key in PRICE_RANGES[device_key]:
            price_info = PRICE_RANGES[device_key][issue_key]
            repair_time = REPAIR_TIMES.get(issue_key, "30-45 minutes")
            guidance = f"Give price: {price_info} for {device} {issue}. Mention it takes about {repair_time}. Then ask when they'd like to come in or if they want to book a time slot."
        else:
            guidance = f"Ask what's wrong with their {device} - be specific (screen cracked? battery issues?). Keep it natural and helpful."
    
    elif intent_type == "appointment_request":
        preferred_time = intent.get("preferred_time") or customer_info.get("preferred_time")
        customer_name = customer_info.get("name")
        
        if preferred_time and customer_name:
            # Have everything - confirm booking
            guidance = f"Perfect! Confirm booking: {customer_name} at {preferred_time} for {device} {issue if issue else 'repair'}. Give them a confirmation message."
        elif preferred_time:
            # Have time, need name
            guidance = f"Great! They want {preferred_time}. Confirm that time works and ask for their name to finalize the booking."
        elif customer_name:
            # Have name, need time
            guidance = f"They want to book (name: {customer_name}). Show times: {', '.join(APPOINTMENT_SLOTS[:5])} and ask which works."
        else:
            # Need both time and name
            guidance = f"They want to book. Show times: {', '.join(APPOINTMENT_SLOTS[:5])} and ask which works best."
    
    elif intent_type == "status_check":
        guidance = "Ask for their name or phone number to look up their repair."
    
    elif intent_type == "general_question":
        # If asking about hours/location, also suggest booking
        text_lower = text.lower()
        if "when" in text_lower or "close" in text_lower or "open" in text_lower or "hour" in text_lower:
            guidance = f"Give store hours. Then ask when they'd like to come in for their {device if device != 'device' else 'repair'}."
        elif "where" in text_lower or "location" in text_lower or "address" in text_lower:
            guidance = f"Give address: {STORE_INFO['address']}. Mention walk-ins welcome."
        else:
            guidance = "Answer their question helpfully. If relevant, guide them toward visiting or booking."
    
    elif intent_type == "other":
        guidance = "Respond naturally and friendly. If they seem ready, ask what brings them in today."
    
    else:
        guidance = "Answer their question and guide them toward next steps (booking, visiting, etc.)."

    prompt = f"""You're helping a customer at Xpress Cellular Repair.

Conversation so far:
{context}

Customer just said: "{text}"

Your task: {guidance}

Be friendly, helpful, and conversational (2-3 sentences max). Always guide toward booking or visiting when appropriate.

Reply:"""

    response = llm(
        prompt, 
        max_tokens=100,            # Allow for more conversational responses
        temperature=0.0,          # Deterministic
        stop=["\n\n", "\nCustomer:", "\n[", "Response 2:", "Option"]  # Stop tokens
    )
    
    reply_text = response["choices"][0]["text"].strip()
    
    # Clean up any formatting artifacts
    reply_text = reply_text.strip('"\'`')
    
    # Remove numbered lists, bullet points, or bracketed numbers
    reply_text = re.sub(r'^\s*\[?\d+[\].)]\s*', '', reply_text)  # [1], 1., 1)
    reply_text = re.sub(r'^\s*[-•*]\s*', '', reply_text)         # -, •, *
    reply_text = re.sub(r'^REPLIES?:\s*', '', reply_text, flags=re.IGNORECASE)
    
    # If multiple lines, take only the first non-empty one
    lines = [line.strip() for line in reply_text.split('\n') if line.strip()]
    if lines:
        reply_text = lines[0]
    
    # Remove "Response:" prefix if present
    reply_text = re.sub(r'^Response:\s*', '', reply_text, flags=re.IGNORECASE)
    
    return reply_text
