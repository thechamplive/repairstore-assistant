# store_data.py

STORE_INFO = {
    "name": "Xpress Cellular Repair",
    "address": "1234 Main Street, Houston, TX",
    "hours": {
        "mon_fri": "10 AM – 7 PM",
        "sat": "11 AM – 6 PM",
        "sun": "Closed"
    },
    "phone": "(713) 555-0199",
    "website": "https://www.xpresscelular.com"
}

# Typical appointment durations
REPAIR_TIMES = {
    "screen": "30–45 minutes",
    "battery": "20–30 minutes",
    "charging_port": "1–2 hours",
    "back_glass": "2–3 hours",
    "water_damage": "2–24 hours (depending on severity)",
    "diagnostic": "15–30 minutes",
}

# Price ranges (approx — this is what the model will use)
PRICE_RANGES = {
    "iphone": {
        "screen": "$89–$249",
        "battery": "$49–$99",
        "charging_port": "$69–$129",
        "back_glass": "$99–$179",
        "water_damage": "$49–$129"
    },
    "samsung": {
        "screen": "$129–$349",
        "battery": "$59–$119",
        "charging_port": "$79–$149",
        "back_glass": "$89–$169",
        "water_damage": "$49–$149"
    },
    "ipad": {
        "screen": "$89–$249",
        "battery": "$69–$129",
        "charging_port": "$79–$149"
    },
    "macbook": {
        "screen": "$249–$699",
        "battery": "$99–$199",
        "charging_port": "$149–$349",
        "diagnostic": "$49"
    }
}

# Optional: Appointment time slots
APPOINTMENT_SLOTS = [
    "10:00 AM",
    "11:00 AM",
    "12:00 PM",
    "1:00 PM",
    "2:00 PM",
    "3:00 PM",
    "4:00 PM",
    "5:00 PM",
    "6:00 PM"
]

# FAQ style responses
STORE_POLICIES = {
    "warranty": "All repairs come with a 60-day warranty on parts and labor.",
    "diagnostic_free": "We offer free diagnostic checks for all devices.",
    "walk_ins": "Walk-ins are welcome anytime during business hours.",
    "appointment": "Appointments guarantee faster turnaround time."
}
