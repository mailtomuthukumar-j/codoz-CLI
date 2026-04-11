"""
Training Data Formatter — Converts records to ML training-ready format.

PURPOSE:
CODOZ is NOT a chatbot or assistant.
It ONLY generates HIGH-QUALITY TRAINING DATA for:
- Machine Learning models
- LLM fine-tuning
- RAG systems
- AI agents

OUTPUT STRUCTURE:
{
  "meta": {
    "user_id": "U123",
    "dataset_id": "D456",
    "timestamp": "2026-04-11",
    "source": "..."
  },
  "instruction": "Evaluate diabetes management protocols",
  "context": {
    "domain": "medical",
    "subdomain": "diabetes",
    "intent": "diabetes_management",
    "type": "factual_knowledge",
    "quality_score": 95
  },
  "response": {
    "content": "Factual, structured content for training...",
    "facts": ["fact1", "fact2"],
    "concepts": ["concept1"]
  }
}

FILTER RULES:
- NO conversational tone
- NO personal assistant language
- NO "here is your answer"
- NO human-friendly summaries
- YES to factual, structured data
- YES to training-ready samples
"""

import re
import uuid
import hashlib
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass

from .base_agent import BaseAgent


@dataclass
class TrainingRecord:
    meta: Dict
    instruction: str
    context: Dict
    response: Dict


class TrainingFormatterAgent(BaseAgent):
    """
    Training Data Formatter — Converts records to ML training format.

    Strictly generates training data, NOT human-readable content.
    """

    CONVERSATIONAL_PATTERNS = [
        r"^here\s+(is|are|what)",
        r"^sure[,\s]+",
        r"^of\s+course[,\s]+",
        r"^absolutely[,\s]+",
        r"^certainly[,\s]+",
        r"^i\s+(can|could|would|will)\s+",
        r"^let\s+me\s+",
        r"^as\s+an\s+ai[,\s]+",
        r"^i'?m\s+(happy|glad)\s+to",
        r"^thanks?\s+for\s+asking",
        r"^you\s+(can|should|need\s+to)",
        r"^follow\s+these\s+steps?:",
        r"^step\s+\d+[:\s]",
        r"^first(?:ly)?[,\s]+",
        r"^second(?:ly)?[,\s]+",
        r"^finally[,\s]+",
        r"^in\s+conclusion",
        r"^to\s+sum\s+up",
        r"^in\s+summary",
        r"^hope\s+this\s+helps",
        r"^let\s+'?s\s+get\s+started",
        r"^welcome\s+back",
    ]

    TRAINING_TYPES = {
        "factual_knowledge": "Factual information for knowledge extraction",
        "definition": "Concept definition and explanation",
        "procedure": "Step-by-step process or protocol",
        "classification": "Category labeling and identification",
        "comparison": "Comparison of entities or concepts",
        "causation": "Cause-effect relationships",
        "description": "Entity or concept description"
    }

    def __init__(self, name: str, domain: str, job_id: str, memory, registry, bus):
        super().__init__(name, domain, job_id, memory, registry, bus)
        self.stats = {
            "total_processed": 0,
            "training_ready": 0,
            "filtered_conversational": 0,
            "low_quality": 0
        }

    def run(self, records: List[dict], config: dict, intent_config: dict) -> dict:
        return self.format(records, config, intent_config)

    def format(self, records: List[dict], config: dict, intent_config: dict) -> dict:
        self.emit("agent:started", {"agent": "training_formatter"})
        self.log_step(f"Formatting {len(records)} records for ML training...")

        dataset_id = self._generate_dataset_id(config.get("jobId", "unknown"))
        user_id = config.get("userId", f"U{hashlib.md5(str(datetime.now()).encode()).hexdigest()[:8].upper()}")

        training_records = []
        filtered_count = 0

        for record in records:
            result = self._convert_to_training_format(record, dataset_id, user_id, intent_config)

            if result is None:
                filtered_count += 1
                self.stats["filtered_conversational"] += 1
                continue

            training_records.append(result)
            self.stats["training_ready"] += 1

        self.stats["total_processed"] = len(records)

        self.log_step(f"Training data: {len(training_records)} records (filtered: {filtered_count})")

        self.emit("training:completed", {
            "total": len(records),
            "training_ready": len(training_records),
            "filtered": filtered_count
        })

        return {
            "training_records": training_records,
            "dataset_id": dataset_id,
            "stats": self.stats,
            "meta": {
                "format_version": "1.0",
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "intent": intent_config.get("intent", intent_config.get("sub_domain", "unknown")),
                "domain": intent_config.get("primary_domain", "general"),
                "subdomain": intent_config.get("sub_domain", "general")
            }
        }

    def _convert_to_training_format(self, record: dict, dataset_id: str, user_id: str, intent_config: dict) -> Optional[Dict]:
        content = record.get("content", "") or record.get("explanation", "")
        title = record.get("title", "")

        if self._is_conversational(content, title):
            return None

        instruction = self._generate_instruction(intent_config, record)
        context = self._build_context(record, intent_config)
        response = self._build_response(content, record)

        return {
            "meta": {
                "id": record.get("id", str(uuid.uuid4())[:8]),
                "dataset_id": dataset_id,
                "user_id": user_id,
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "source": record.get("source", "unknown")
            },
            "instruction": instruction,
            "context": context,
            "response": response
        }

    def _is_conversational(self, content: str, title: str) -> bool:
        text = f"{title} {content}".lower()

        for pattern in self.CONVERSATIONAL_PATTERNS:
            if re.search(pattern, text):
                return True

        conversational_words = [
            "i hope", "i think", "in my opinion", "personally",
            "feel free to", "don't hesitate", "let me know",
            "if you have any", "please let me", "you're welcome"
        ]

        for phrase in conversational_words:
            if phrase in text:
                return True

        first_person_count = len(re.findall(r'\b(i|me|my|we|our)\b', text.lower()))
        if first_person_count > 3:
            return True

        return False

    def _generate_instruction(self, intent_config: dict, record: dict) -> str:
        domain = intent_config.get("primary_domain", "general")
        subdomain = intent_config.get("sub_domain", intent_config.get("intent", ""))
        record_type = record.get("type", "information")

        intent_templates = {
            "diabetes_management": "Explain diabetes management protocols including blood glucose monitoring, insulin administration, and lifestyle modifications.",
            "cardiovascular_health": "Describe cardiovascular health parameters and their clinical significance.",
            "programming_development": "Explain programming concepts and implementation patterns.",
            "ai_ml_implementation": "Describe AI and machine learning methodologies and applications.",
            "financial_analysis": "Explain financial analysis methods and investment strategies.",
        }

        default_template = f"Provide factual information about {subdomain} in the {domain} domain."

        return intent_templates.get(subdomain, default_template)

    def _build_context(self, record: dict, intent_config: dict) -> Dict:
        return {
            "domain": intent_config.get("primary_domain", "general"),
            "subdomain": intent_config.get("sub_domain", "general"),
            "intent": intent_config.get("intent", intent_config.get("sub_domain", "")),
            "type": record.get("type", "factual_knowledge"),
            "quality_score": record.get("quality_score", 80),
            "language": record.get("language", "en"),
            "training_type": self._determine_training_type(record)
        }

    def _determine_training_type(self, record: dict) -> str:
        content = (record.get("content", "") or "").lower()
        record_type = record.get("type", "")

        type_mapping = {
            "treatment_info": "procedure",
            "symptom_info": "classification",
            "drug_info": "factual_knowledge",
            "medical_article": "factual_knowledge",
            "information": "factual_knowledge",
            "guide": "procedure",
            "tutorial": "procedure",
            "explanation": "definition",
            "comparison": "comparison",
        }

        return type_mapping.get(record_type, "factual_knowledge")

    def _build_response(self, content: str, record: dict) -> Dict:
        facts = self._extract_facts(content)
        concepts = self._extract_concepts(content, record)

        cleaned_content = self._clean_for_training(content)

        return {
            "content": cleaned_content,
            "facts": facts,
            "concepts": concepts,
            "summary": None
        }

    def _extract_facts(self, content: str) -> List[str]:
        facts = []

        stat_patterns = [
            r'(\d+%)\s+([^.!?]+)',
            r'(\d+\s+(?:mg|dL|mol|L))\s+([^.!?]+)',
            r'(?:approximately|about|around)\s+(\d+)\s+([^.!?]+)',
        ]

        for pattern in stat_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                if len(match) == 2:
                    fact = f"{match[0]} {match[1]}".strip()
                    if len(fact) > 10:
                        facts.append(fact[:100])

        return facts[:5]

    def _extract_concepts(self, content: str, record: dict) -> List[str]:
        keywords = record.get("keywords", [])

        concepts = []
        for kw in keywords[:5]:
            if len(kw) > 4 and kw.lower() not in ["about", "which", "these", "those"]:
                concepts.append(kw)

        return concepts

    def _clean_for_training(self, content: str) -> str:
        content = re.sub(r'\n+', '. ', content)

        content = re.sub(r'\s+', ' ', content)

        content = re.sub(r'\.{3,}', '.', content)

        content = re.sub(r'\s+\.', '.', content)

        content = content.strip()

        if content and not content[-1] in '.!?':
            content += '.'

        return content

    def _generate_dataset_id(self, job_id: str) -> str:
        timestamp = datetime.now().strftime("%Y%m%d")
        job_hash = hashlib.md5(job_id.encode()).hexdigest()[:6].upper()
        return f"DS{timestamp}{job_hash}"

    def get_stats(self) -> Dict:
        return self.stats
