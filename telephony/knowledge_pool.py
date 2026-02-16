"""
Knowledge Pool integration for telephony.

Fetches human-labeled corrections from the Admin UI and uses them to
augment system instructions for difficult-to-capture terms (names, etc.).
"""

from __future__ import annotations

import json
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional


class KnowledgePool:
    """Fetches and caches human corrections from Admin UI for prompt augmentation."""

    def __init__(self, admin_url: str, agent_slug: str):
        self.admin_url = admin_url.rstrip("/")
        self.agent_slug = agent_slug
        self._cache: Optional[Dict[str, Any]] = None
        self._cache_timestamp: Optional[datetime] = None
        self._cache_ttl = timedelta(minutes=15)

    def fetch_knowledge(self, force_refresh: bool = False) -> Dict[str, Any]:
        if (
            not force_refresh
            and self._cache
            and self._cache_timestamp
            and datetime.now() - self._cache_timestamp < self._cache_ttl
        ):
            return self._cache

        try:
            url = f"{self.admin_url}/api/knowledge-pool?voiceAgentSlug={self.agent_slug}&onlyCorrections=true&limit=100"
            req = urllib.request.Request(url, method="GET")
            req.add_header("Accept", "application/json")
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    self._cache = data
                    self._cache_timestamp = datetime.now()
                    from log_util import log_telephony
                    log_telephony(f"Fetched {data.get('totalCount', 0)} corrections for {self.agent_slug}")
                    return data
                return {"knowledgePool": [], "groupedByField": {}, "totalCount": 0}
        except Exception as e:
            from log_util import log_telephony
            log_telephony(f"Error fetching knowledge: {e}")
            return {"knowledgePool": [], "groupedByField": {}, "totalCount": 0}

    def get_field_corrections(self, field_name: str) -> List[Dict[str, Any]]:
        data = self.fetch_knowledge()
        grouped = data.get("groupedByField", {})
        return grouped.get(field_name, [])

    def build_context_prompt(self, field_name: str, max_examples: int = 5) -> str:
        corrections = self.get_field_corrections(field_name)
        if not corrections:
            return ""

        corrections = sorted(corrections, key=lambda x: x.get("labeledAt", ""), reverse=True)
        corrections = corrections[:max_examples]
        examples = []
        for c in corrections:
            original = (c.get("originalValue") or "").strip()
            corrected = (c.get("correctedValue") or "").strip()
            reason = c.get("correctionReason", "")
            utterance = c.get("userUtterance", "")
            if not corrected:
                continue
            parts = []
            if original and original != corrected:
                parts.append(f'Incorrectly heard as "{original}"')
                parts.append(f'Correct value: "{corrected}"')
            if reason:
                parts.append(f"({reason})")
            if utterance:
                parts.append(f'User said: "{utterance}"')
            examples.append(" - " + ", ".join(parts))

        if not examples:
            return ""

        labels = {
            "name": "customer names",
            "model": "car models",
            "email": "email addresses",
            "test_drive": "test drive responses",
        }
        label = labels.get(field_name, field_name)
        out = f"\n\n**Common Mistakes for {label.title()}:**\n"
        out += "\n".join(examples)
        out += f"\n\nPay special attention to these terms when extracting {label}."
        return out

    def augment_system_instructions(
        self,
        base_instructions: str,
        fields: Optional[List[str]] = None,
    ) -> str:
        if fields is None:
            fields = ["name", "model", "email", "test_drive"]
        data = self.fetch_knowledge()
        total = data.get("totalCount", 0)
        if total == 0:
            return base_instructions

        augmentation = "\n\n---\n**KNOWLEDGE POOL - Learn from Past Corrections**\n"
        augmentation += f"Based on {total} human-verified corrections:\n"
        for field in fields:
            context = self.build_context_prompt(field, max_examples=3)
            if context:
                augmentation += context
        return base_instructions + augmentation

    def get_stats(self) -> Dict[str, Any]:
        data = self.fetch_knowledge()
        grouped = data.get("groupedByField", {})
        stats = {"total_corrections": data.get("totalCount", 0), "by_field": {}}
        for field, corrections in grouped.items():
            stats["by_field"][field] = {
                "count": len(corrections),
                "recent": corrections[0].get("labeledAt") if corrections else None,
            }
        return stats
