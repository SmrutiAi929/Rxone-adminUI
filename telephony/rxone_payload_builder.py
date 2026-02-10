"""
RxOne webhook payload builder.

Constructs the RxOne API payload format from healthcare appointment booking conversations:
{
    "call_sid": "...",
    "user_id": "bf340db3-512a-456f-be1f-d1dbd3ca93a6",
    "agent_id": "6978b2ea64b7d02ee9042b25",
    "caller_name": "Kuna",
    "phone": "+919556091099",
    "email": null,
    "interaction_type": "call",
    "call_direction": "inbound",
    "call_purpose": "appointment_booking",
    "call_disposition": "completed",
    "call_outcome": "successful",
    "callback_required": false,
    "callback_date": null,
    "callback_time": null,
    "call_start_time": "2026-02-03T18:04:27+05:30",
    "call_end_time": "2026-02-03T18:05:38+05:30",
    "call_duration_seconds": 71,
    "transcript": {
        "summary": "...",
        "segments": [...]
    },
    "appointment_booking_details": {
        "patient_name": "Kuna",
        "age": 21,
        "gender": "male",
        "doc_id": "seema_dhir_01",
        "hos_id": "artemis_ggn_01",
        "doctor": {
            "title": "Dr.",
            "first_name": "Seema",
            "middle_name": null,
            "last_name": "Dhir"
        },
        "appointment_date": "2026-02-04",
        "appointment_time": "12:00",
        "additional_notes": "General consultation"
    },
    "meta": {
        "channel": "voice_ai",
        "source": "artemis_telephony",
        "language": "hi-IN",
        "raw_data": {...}
    }
}
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


# Agent to user_id/agent_id mapping (from VoiceAgent database)
RXONE_AGENT_CONFIG = {
    "artemis": {
        "user_id": "PLACEHOLDER_USER_ID",  # TODO: Replace with actual value
        "agent_id": "PLACEHOLDER_AGENT_ID",  # TODO: Replace with actual value
        "hospital_id": "artemis_ggn_01",
        "source": "artemis_telephony",
    },
    "artemis-demo": {
        "user_id": "bf340db3-512a-456f-be1f-d1dbd3ca93a6",
        "agent_id": "6978b2ea64b7d02ee9042b25",
        "hospital_id": "artemis_ggn_01",
        "source": "artemis_telephony",
    },
    "giva": {
        "user_id": "PLACEHOLDER_USER_ID",  # TODO: Replace with actual value
        "agent_id": "PLACEHOLDER_AGENT_ID",  # TODO: Replace with actual value
        "hospital_id": "giva_hospital_01",
        "source": "giva_telephony",
    },
    "gsdm": {
        "user_id": "PLACEHOLDER_USER_ID",  # TODO: Replace with actual value
        "agent_id": "PLACEHOLDER_AGENT_ID",  # TODO: Replace with actual value
        "hospital_id": "gsdm_hospital_01",
        "source": "gsdm_telephony",
    },
    "rova": {
        "user_id": "PLACEHOLDER_USER_ID",  # TODO: Replace with actual value
        "agent_id": "PLACEHOLDER_AGENT_ID",  # TODO: Replace with actual value
        "hospital_id": "rova_hospital_01",
        "source": "rova_telephony",
    },
}


class RxOnePayloadBuilder:
    """Builds RxOne webhook payloads from healthcare appointment booking conversations."""

    def __init__(
        self,
        agent: str,
        call_sid: str,
        caller_phone: Optional[str] = None,
        exotel_raw_data: Optional[Dict[str, Any]] = None,
    ):
        self.agent = agent.lower()
        self.call_sid = call_sid
        self.caller_phone = caller_phone
        self.exotel_raw_data = exotel_raw_data or {}
        
        # Get agent-specific configuration
        self.config = RXONE_AGENT_CONFIG.get(self.agent, {
            "user_id": "unknown",
            "agent_id": "unknown",
            "hospital_id": "unknown_hospital",
            "source": f"{self.agent}_telephony",
        })

    def parse_doctor_name(self, doctor_name: str) -> Dict[str, Optional[str]]:
        """
        Parse doctor name into title, first, middle, last name.
        
        Examples:
            "Dr. Seema Dhir" -> {"title": "Dr.", "first_name": "Seema", "middle_name": null, "last_name": "Dhir"}
            "Dr Arpit Jain" -> {"title": "Dr.", "first_name": "Arpit", "middle_name": null, "last_name": "Jain"}
            "Dr. Rajesh Kumar Sharma" -> {"title": "Dr.", "first_name": "Rajesh", "middle_name": "Kumar", "last_name": "Sharma"}
        """
        if not doctor_name:
            return {"title": None, "first_name": None, "middle_name": None, "last_name": None}
        
        # Remove extra whitespace
        name = " ".join(doctor_name.split())
        
        # Extract title (Dr., Dr, Doctor)
        title_match = re.match(r"^(Dr\.?|Doctor)\s+", name, re.IGNORECASE)
        title = title_match.group(1) if title_match else None
        if title:
            name = name[len(title):].strip()
            if not title.endswith('.'):
                title += '.'
        
        # Split remaining name parts
        parts = name.split()
        
        if len(parts) == 0:
            return {"title": title, "first_name": None, "middle_name": None, "last_name": None}
        elif len(parts) == 1:
            return {"title": title, "first_name": parts[0], "middle_name": None, "last_name": None}
        elif len(parts) == 2:
            return {"title": title, "first_name": parts[0], "middle_name": None, "last_name": parts[1]}
        else:
            # 3+ parts: first, middle(s), last
            return {
                "title": title,
                "first_name": parts[0],
                "middle_name": " ".join(parts[1:-1]),
                "last_name": parts[-1]
            }

    def generate_doctor_id(self, doctor_name: str) -> str:
        """
        Generate a doctor ID from the doctor name.
        
        Example: "Dr. Seema Dhir" -> "seema_dhir_01"
        """
        if not doctor_name:
            return "unknown_doctor_01"
        
        # Remove title and convert to lowercase
        name = re.sub(r"^(Dr\.?|Doctor)\s+", "", doctor_name, flags=re.IGNORECASE)
        name = name.lower().strip()
        
        # Replace spaces with underscores
        doc_id = "_".join(name.split())
        
        # Add suffix
        return f"{doc_id}_01"

    def build_transcript_summary(self, conversation: List[Dict[str, Any]]) -> str:
        """Generate a brief summary of the conversation."""
        # Extract key information
        patient_name = None
        doctor_name = None
        appointment_date = None
        appointment_time = None
        
        for entry in conversation:
            text = entry.get("text", "").lower()
            if "patient" in text or "name" in text:
                # Try to extract patient name
                pass
            if "dr" in text or "doctor" in text:
                # Try to extract doctor name
                pass
        
        return "Patient called to book an appointment."

    def build_payload(
        self,
        conversation: List[Dict[str, Any]],
        extracted_data: Optional[Dict[str, Any]] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        duration_sec: Optional[int] = None,
        caller_name: Optional[str] = None,
        email: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Build complete RxOne webhook payload.

        Args:
            conversation: List of conversation entries with {timestamp, speaker, text}
            extracted_data: Extracted appointment booking data from Gemini tool call
            start_time: Call start time
            end_time: Call end time
            duration_sec: Call duration in seconds
            caller_name: Name of the person calling
            email: Email address (optional)

        Returns:
            Complete RxOne payload dict
        """
        now = datetime.now(timezone.utc)
        start = start_time or now
        end = end_time or now
        duration = duration_sec or int((end - start).total_seconds())

        # Build transcript segments
        transcript_segments = []
        for entry in conversation:
            speaker = entry.get("speaker", "unknown")
            # Map internal speaker names to RxOne format
            if speaker == "assistant" or speaker == "agent":
                speaker = "agent"
            elif speaker == "user" or speaker == "customer":
                speaker = "customer"
            
            transcript_segments.append({
                "speaker": speaker,
                "text": entry.get("text", "")
            })

        # Build appointment booking details from extracted data
        appointment_details = None
        if extracted_data:
            doctor_name = extracted_data.get("doctor_name", "")
            doctor_parsed = self.parse_doctor_name(doctor_name)
            doc_id = self.generate_doctor_id(doctor_name)
            
            appointment_details = {
                "patient_name": extracted_data.get("patient_name", ""),
                "age": extracted_data.get("patient_age"),
                "gender": extracted_data.get("patient_gender", "").lower() if extracted_data.get("patient_gender") else None,
                "doc_id": doc_id,
                "hos_id": self.config["hospital_id"],
                "doctor": doctor_parsed,
                "appointment_date": extracted_data.get("appointment_date", ""),
                "appointment_time": extracted_data.get("appointment_time", ""),
                "additional_notes": extracted_data.get("reason_for_visit") or extracted_data.get("department") or "General consultation",
            }

        # Determine call outcome
        call_outcome = "successful" if appointment_details else "incomplete"
        call_disposition = "completed" if appointment_details else "abandoned"

        # Build main payload
        payload = {
            "call_sid": self.call_sid,
            "user_id": self.config["user_id"],
            "agent_id": self.config["agent_id"],
            "caller_name": caller_name or "",
            "phone": self.caller_phone or "",
            "email": email,
            "interaction_type": "call",
            "call_direction": "inbound",
            "call_purpose": "appointment_booking",
            "call_disposition": call_disposition,
            "call_outcome": call_outcome,
            "callback_required": False,
            "callback_date": None,
            "callback_time": None,
            "call_start_time": start.isoformat(),
            "call_end_time": end.isoformat(),
            "call_duration_seconds": duration,
            "transcript": {
                "summary": self.build_transcript_summary(conversation),
                "segments": transcript_segments,
            },
            "meta": {
                "channel": "voice_ai",
                "source": self.config["source"],
                "language": "hi-IN",  # Default to Hindi-India
                "raw_data": self.exotel_raw_data,
            },
        }

        # Add appointment booking details if available
        if appointment_details:
            payload["appointment_booking_details"] = appointment_details

        return payload
