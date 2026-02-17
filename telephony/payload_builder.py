"""
SI (Single Interface) webhook payload builder.

Constructs the SI API payload format from conversation transcripts:
{
    "id": "bot_...",
    "call_ref_id": "...",
    "customer_name": "Kia",
    "store_code": "UK401",
    "start_time": "2026-01-31 13:36:41",
    "end_time": "2026-01-31 13:38:00",
    "duration": 79,
    "completion_status": "partial",
    "response_data": [
        {"key_value": "name", "key_response": "Suman", ...},
        {"key_value": "model", "key_response": "EV9", ...},
    ]
}
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


def _parse_doctor_name(doctor_name: Optional[str]) -> Dict[str, str]:
    """
    Parse doctor name string into structured format:
    {
        "title": "Dr.",
        "first_name": "Amit",
        "middle_name": "",
        "last_name": "Kumar"
    }
    """
    if not doctor_name or not doctor_name.strip():
        return {
            "title": "",
            "first_name": "",
            "middle_name": "",
            "last_name": ""
        }
    
    name = doctor_name.strip()
    
    # Extract title (Dr., Dr, etc.)
    title = ""
    if name.lower().startswith("dr."):
        title = "Dr."
        name = name[3:].strip()
    elif name.lower().startswith("dr"):
        title = "Dr."
        name = name[2:].strip()
    
    # Split name into parts
    parts = name.split()
    
    if len(parts) == 0:
        return {"title": title, "first_name": "", "middle_name": "", "last_name": ""}
    elif len(parts) == 1:
        return {"title": title, "first_name": parts[0], "middle_name": "", "last_name": ""}
    elif len(parts) == 2:
        return {"title": title, "first_name": parts[0], "middle_name": "", "last_name": parts[1]}
    else:
        # 3+ parts: first, middle(s), last
        return {
            "title": title,
            "first_name": parts[0],
            "middle_name": " ".join(parts[1:-1]),
            "last_name": parts[-1]
        }


# Customer name mapping for agents
AGENT_CUSTOMER_NAMES = {
    "spotlight": "Kia",
    "kia": "Kia",
    "tata": "Tata",
    "skoda": "Skoda",
}

# Key patterns to extract from conversation
# Maps key_value to (label, regex patterns for extraction)
EXTRACTION_PATTERNS: Dict[str, Tuple[str, List[str]]] = {
    "name": (
        "What's your name",
        [
            r"(?:my name is|i am|this is|mera naam|naam)\s+([A-Za-z\u0900-\u097F]+)",
            r"(?:name|naam)[:\s]+([A-Za-z\u0900-\u097F]+)",
        ],
    ),
    "model": (
        "Which model you are looking for",
        [
            r"(?:interested in|looking for|want|chahiye|dekhna hai)\s+(?:the\s+)?([A-Za-z0-9\s]+?)(?:\s+(?:car|model|variant))?(?:\.|,|$)",
            r"(?:ev9|ev6|seltos|sonet|carens|syros|carnival)",
            r"(?:nexon|harrier|safari|punch|tiago|tigor|altroz|curvv)",
            r"(?:slavia|kushaq|superb|octavia|kodiaq)",
        ],
    ),
    "email": (
        "What is your email id",
        [
            r"([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})",
        ],
    ),
    "test_drive": (
        "Do you want to schedule a test drive",
        [
            r"(?:yes|sure|ok|definitely|haan|ji|हाँ|जी)",
            r"(?:no|not|nahi|nहीं|abhi nahi)",
        ],
    ),
    "phone": (
        "Phone number",
        [
            r"(?:\+91|91)?[6-9]\d{9}",
        ],
    ),
}


class SIPayloadBuilder:
    """Builds SI webhook payloads from conversation data."""

    def __init__(
        self,
        agent: str,
        call_id: str,
        customer_number: Optional[str] = None,
        store_code: Optional[str] = None,
    ):
        self.agent = agent.lower()
        self.call_id = call_id
        self.customer_number = customer_number
        self.store_code = store_code
        self.customer_name = AGENT_CUSTOMER_NAMES.get(self.agent, self.agent.title())

    def extract_response_data(
        self,
        conversation: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Extract key response data from conversation.

        Args:
            conversation: List of {timestamp, speaker, text} entries

        Returns:
            List of response_data items in SI format
        """
        response_data = []
        user_texts = [
            entry for entry in conversation if entry.get("speaker") == "user"
        ]

        # Combine all user text for pattern matching
        all_user_text = " ".join(entry.get("text", "") for entry in user_texts).lower()

        for key_value, (key_label, patterns) in EXTRACTION_PATTERNS.items():
            extracted = self._extract_value(all_user_text, patterns, key_value)

            if extracted:
                # Find timing from conversation
                timing = self._find_timing_for_key(conversation, extracted, key_value)

                response_data.append({
                    "key_label": key_label,
                    "key_value": key_value,
                    "key_response": extracted,
                    "attempts": 1,
                    "attempts_details": [timing] if timing else [],
                    "remarks": "verified" if extracted.strip() else "not_captured",
                })
            else:
                response_data.append({
                    "key_label": key_label,
                    "key_value": key_value,
                    "key_response": " ",
                    "attempts": 0,
                    "attempts_details": [],
                    "remarks": "not_captured",
                })

        return response_data

    def _extract_value(
        self,
        text: str,
        patterns: List[str],
        key_value: str,
    ) -> Optional[str]:
        """Extract value using patterns."""
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                # For patterns with capture groups, return the group
                if match.groups():
                    return match.group(1).strip().title()
                # For simple patterns (like car models), return the match
                raw_value = match.group(0).strip()
                if key_value == "test_drive":
                    return raw_value.capitalize()
                if key_value == "model":
                    return raw_value.upper()
                return raw_value
        return None

    def _format_timestamp(self, value: Any) -> Optional[str]:
        """Normalize timestamps to 'YYYY-MM-DD HH:MM:SS'."""
        if not value:
            return None
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(value, str):
            try:
                parsed = datetime.fromisoformat(value.replace("Z", ""))
                return parsed.strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                return value
        return None

    def _find_timing_for_key(
        self,
        conversation: List[Dict[str, Any]],
        value: str,
        key_value: str,
    ) -> Optional[Dict[str, Any]]:
        """Find approximate timing for when a value was captured."""
        value_lower = value.lower()
        for i, entry in enumerate(conversation):
            if entry.get("speaker") == "user" and value_lower in entry.get("text", "").lower():
                start_time = self._format_timestamp(entry.get("timestamp"))
                end_time = None
                if i + 1 < len(conversation):
                    end_time = self._format_timestamp(conversation[i + 1].get("timestamp"))
                if start_time:
                    if not end_time:
                        end_time = start_time
                    return {
                        "start_time": start_time,
                        "end_time": end_time,
                        "sequence": 1,
                    }
        return None

    def determine_completion_status(
        self,
        response_data: List[Dict[str, Any]],
    ) -> str:
        """Determine completion status based on captured data."""
        captured = sum(
            1 for item in response_data
            if item.get("remarks") == "verified" and item.get("key_response", "").strip()
        )
        total = len(response_data)

        if captured == 0:
            return "incomplete"
        elif captured >= total - 1:  # All or almost all captured
            return "complete"
        else:
            return "partial"

    @staticmethod
    def build_extracted_map(
        response_data: List[Dict[str, Any]],
    ) -> Dict[str, Optional[str]]:
        """Build a simple key->value map from response_data items."""
        extracted: Dict[str, Optional[str]] = {}
        for item in response_data:
            key = item.get("key_value")
            if not key:
                continue
            raw_value = (item.get("key_response") or "").strip()
            extracted[key] = raw_value or None
        return extracted

    def build_payload(
        self,
        conversation: List[Dict[str, Any]],
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        duration_sec: Optional[int] = None,
        dealer_routing: Optional[Dict[str, Any]] = None,
        language: Optional[Dict[str, str]] = None,
        include_transcript: bool = True,
    ) -> Dict[str, Any]:
        """
        Build complete SI webhook payload.

        Args:
            conversation: List of conversation entries
            start_time: Call start time
            end_time: Call end time
            duration_sec: Call duration in seconds
            dealer_routing: Dealer routing info
            language: Language configuration
            include_transcript: Whether to include raw transcript (for Admin UI)

        Returns:
            Complete SI payload dict
        """
        response_data = self.extract_response_data(conversation)
        completion_status = self.determine_completion_status(response_data)

        now = datetime.utcnow()
        start = start_time or now
        end = end_time or now
        duration = duration_sec or int((end - start).total_seconds())

        customer_number = self.customer_number or ""
        if isinstance(customer_number, str) and customer_number.isdigit():
            customer_number = int(customer_number)

        payload = {
            "id": f"bot_{self.call_id}",
            "agent_slug": self.agent,
            "customer_name": self.customer_name,
            "call_ref_id": self.call_id,
            "call_vendor": "Waybeo",
            "recording_url": "",
            "start_time": start.strftime("%Y-%m-%d %H:%M:%S"),
            "end_time": end.strftime("%Y-%m-%d %H:%M:%S"),
            "duration": duration,
            "store_code": self.store_code or "",
            "customer_number": customer_number,
            "language": language or {
                "welcome": "hindi",
                "conversational": "hindi",
            },
            "dealer_routing": dealer_routing or {
                "status": False,
                "reason": "User decided",
                "time": end.strftime("%Y-%m-%d %H:%M:%S"),
            },
            "dropoff": {
                "time": end.strftime("%Y-%m-%d %H:%M:%S"),
                "action": "email",
            },
            "completion_status": completion_status,
            "response_data": response_data,
        }

        # Include raw transcript for Admin UI to enable summary/sentiment analysis
        if include_transcript and conversation:
            payload["transcript"] = conversation

        return payload


def _sanitize_raw_data_for_webhook(raw_data: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Sanitize raw_data before sending to RxOne webhook.
    - Do NOT send ws_headers (Host, X-Real-IP, etc.) — internal/infra, privacy.
    - Optionally keep start_event for call context (from, to, call_sid, agent).
    """
    if not raw_data:
        return None
    out: Dict[str, Any] = {}
    if "start_event" in raw_data:
        out["start_event"] = raw_data["start_event"]
    # Omit ws_headers intentionally
    return out if out else None


class RxOnePayloadBuilder:
    """Builds RxOne healthcare interaction payloads."""

    def __init__(
        self,
        user_id: str,
        agent_id: str,
        call_id: str,
        phone: str,
        hos_id: str = "",
    ):
        self.user_id = user_id
        self.agent_id = agent_id
        self.call_id = call_id
        self.phone = phone
        self.hos_id = hos_id
        self.customer_name = "RxOne"

    def extract_appointment_details(self, transcript_segments: List[Dict[str, str]]) -> Dict[str, Any]:
        """
        Extract appointment details from transcript using regex fallback.
        This mirrors the logic in Artemis main.py.
        """
        full_text = " ".join([seg.get("text", "") for seg in transcript_segments]).lower()
        
        # 1. Extract Patient Name
        patient_name = ""
        name_patterns = [
            r"(?:for|patient|patient name is|name is)\s+([A-Za-z]+(?:\s+[A-Za-z]+)?)",
            r"(?:patient|booking for|naam)\s*[:\-\s]\s*([A-Za-z]+(?:\s+[A-Za-z]+)?)",
        ]
        for p in name_patterns:
            match = re.search(p, full_text)
            if match:
                patient_name = match.group(1).strip().title()
                break

        # 2. Extract Age (Look for 1-3 digit numbers followed by 'years' or 'age')
        age = None
        age_match = re.search(r"(\d{1,3})\s*(?:years|yr|age|saal)", full_text)
        if age_match:
            try:
                age = float(age_match.group(1))
            except:
                pass

        # 3. Extract Gender
        gender = None
        if re.search(r"\b(?:male|man|gentleman|ladka|purush)\b", full_text):
            gender = "male"
        elif re.search(r"\b(?:female|woman|lady|ladki|mahila)\b", full_text):
            gender = "female"

        # 4. Extract Date (YYYY-MM-DD)
        # Simplified: Look for month names and days
        appt_date = ""
        date_match = re.search(r"(\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*)", full_text)
        if date_match:
            appt_date = date_match.group(1).strip()

        # 5. Extract Time (HH:MM)
        appt_time = ""
        time_match = re.search(r"(\d{1,2}(?::\d{2})?\s*(?:am|pm|o'clock))", full_text)
        if time_match:
            appt_time = time_match.group(1).strip()

        # Capitalize gender if present
        if gender:
            gender = gender.capitalize()
        
        return {
            "patient_name": patient_name,
            "age": age,
            "gender": gender,
            "doc_id": "",
            "hos_id": self.hos_id,
            "doctor": {
                "title": "",
                "first_name": "",
                "middle_name": "",
                "last_name": ""
            },
            "appointment_date": appt_date,
            "appointment_time": appt_time,
            "additional_notes": ""
        }

    def extract_response_data(
        self,
        conversation: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Extract key response data for compatibility with SI interface.
        """
        details = self.extract_appointment_details(conversation)
        
        # Map healthcare fields to SI response_data format
        # This allows main.py fallback logic to work
        mapping = [
            ("patient_name", "name", "Patient Name"),
            ("age", "age", "Age"),
            ("gender", "gender", "Gender"),
            ("appointment_date", "date", "Appointment Date"),
            ("appointment_time", "time", "Appointment Time"),
        ]
        
        response_data = []
        for raw_key, si_key, label in mapping:
            val = details.get(raw_key)
            str_val = str(val).strip() if val is not None else ""
            response_data.append({
                "key_label": label,
                "key_value": si_key,
                "key_response": str_val or " ",
                "attempts": 1 if str_val else 0,
                "attempts_details": [],
                "remarks": "verified" if str_val else "not_captured",
            })
        return response_data

    @staticmethod
    def build_extracted_map(
        response_data: List[Dict[str, Any]],
    ) -> Dict[str, Optional[str]]:
        """Build a simple key->value map from response_data items."""
        extracted: Dict[str, Optional[str]] = {}
        for item in response_data:
            key = item.get("key_value")
            if not key:
                continue
            raw_value = (item.get("key_response") or "").strip()
            extracted[key] = raw_value or None
        return extracted

    def determine_completion_status(
        self,
        response_data: List[Dict[str, Any]],
    ) -> str:
        """Determine completion status based on captured data."""
        # For healthcare, we mainly care about name and date/time
        critical_keys = ["name", "date"]
        captured_critical = 0
        total_critical = 0
        
        for item in response_data:
            if item.get("key_value") in critical_keys:
                total_critical += 1
                if item.get("remarks") == "verified":
                    captured_critical += 1
        
        if captured_critical == 0:
            return "incomplete"
        if captured_critical == total_critical:
            return "complete"
        return "partial"

    def build_payload(
        self,
        transcript_segments: List[Dict[str, str]],
        summary: str = "",
        call_start_time: Optional[datetime] = None,
        call_end_time: Optional[datetime] = None,
        captured_booking: Optional[Dict[str, Any]] = None,
        language: str = "hi-IN",
        raw_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Build the full RxOne payload."""
        
        now = datetime.now()
        start = call_start_time or now
        end = call_end_time or now
        duration = int((end - start).total_seconds())

        # Determine purpose and outcome
        full_transcript = " ".join([seg.get("text", "") for seg in transcript_segments]).lower()
        
        call_purpose = "general_inquiry"
        if captured_booking or "appointment" in full_transcript or "booking" in full_transcript:
            call_purpose = "appointment_booking"

        call_outcome = "successful"
        if duration < 20: # Short calls might be abandoned
            call_outcome = "abandoned"

        # Booking details: from capture_booking_details tool (caller_name, patient_name, etc.) or regex fallback
        # appointment_booking_details should only have patient_name (not caller_name)
        if captured_booking:
            # Tool provides: caller_name, patient_name, patient_age, patient_gender, appointment_date,
            # appointment_time, doctor_name, department, reason_for_visit (optional)
            # Caller = person on phone (asked after greeting). Patient = person appointment is for (may be same or different).
            doctor_name_str = (captured_booking.get("doctor_name") or "").strip() or None
            patient_gender = (captured_booking.get("patient_gender") or "").strip() or None
            # Capitalize gender: male -> Male, female -> Female
            if patient_gender:
                patient_gender = patient_gender.capitalize()
            
            booking_details = {
                "patient_name": (captured_booking.get("patient_name") or "").strip() or None,
                "age": captured_booking.get("patient_age"),
                "gender": patient_gender,
                "doc_id": "",
                "hos_id": self.hos_id,
                "doctor": _parse_doctor_name(doctor_name_str) if doctor_name_str else {
                    "title": "",
                    "first_name": "",
                    "middle_name": "",
                    "last_name": ""
                },
                "appointment_date": (captured_booking.get("appointment_date") or "").strip() or None,
                "appointment_time": (captured_booking.get("appointment_time") or "").strip() or None,
                "additional_notes": (captured_booking.get("reason_for_visit") or "").strip() or "",
            }
            # Store caller_name separately for top-level payload
            caller_name_from_booking = (captured_booking.get("caller_name") or "").strip() or None
        else:
            booking_details = self.extract_appointment_details(transcript_segments)
            # Regex fallback has no caller_name; will use patient_name for top-level caller_name
            caller_name_from_booking = None

        # Top-level: only caller_name (person on phone)
        # Use caller_name from captured_booking if available, otherwise fallback to patient_name
        caller_name = caller_name_from_booking if caller_name_from_booking else (booking_details.get("patient_name") or "User")

        # Don't send ws_headers to webhook (internal/infra details; privacy).
        # Keep start_event only if present (call context: from, to, call_sid, agent).
        sanitized_raw = _sanitize_raw_data_for_webhook(raw_data)

        payload = {
            "user_id": self.user_id,
            "agent_id": self.agent_id,
            "call_sid": self.call_id,
            "caller_name": caller_name,
            "phone": self.phone,
            "email": None,
            "interaction_type": "call",
            "call_direction": "inbound",
            "call_purpose": call_purpose,
            "call_disposition": "completed",
            "call_outcome": call_outcome,
            "callback_required": False,
            "callback_date": None,
            "callback_time": None,
            "call_start_time": start.isoformat(),
            "call_end_time": end.isoformat(),
            "call_duration_seconds": duration,
            "transcript": {
                "summary": summary,
                "segments": transcript_segments
            },
            "appointment_booking_details": booking_details,
            "meta": {
                "channel": "voice_ai",
                "source": "rxone_telephony",
                "language": language,
                "raw_data": sanitized_raw
            }
        }
        return payload
