"""
Rewriter Agent — Title cleaning, keyword extraction, content structuring.

Rules:
1. Title: Remove noise, max 120 chars, meaningful
2. Keywords: 8-15 meaningful terms, no stopwords
3. Content: Structured, readable
"""

import re
from typing import List, Set

from .base_agent import BaseAgent


class RewriterAgent(BaseAgent):
    """
    Rewriter Agent — Content structuring with strict quality rules.
    """

    TITLE_NOISE = [
        r'^(view|read|learn|click)\s+(more|here)',
        r'^top\s+\d+',
        r'^\d+\s+(best|top|ways)',
        r'^(\||[-=]){3,}$',
        r'^(share|like|follow|subscribe)',
        r'^\s*(Sponsored|Ad|Advertisement)\s*$',
    ]

    STOPWORDS: Set[str] = {
        'the', 'and', 'is', 'in', 'to', 'of', 'a', 'for', 'on', 'with',
        'by', 'at', 'from', 'or', 'an', 'as', 'are', 'was', 'be', 'this',
        'that', 'it', 'not', 'have', 'has', 'had', 'but', 'will', 'can',
        'your', 'you', 'all', 'may', 'more', 'been', 'than', 'they', 'which',
        'what', 'when', 'where', 'who', 'how', 'been', 'being', 'being',
        'each', 'other', 'some', 'such', 'only', 'very', 'just', 'even',
        'still', 'also', 'now', 'here', 'there', 'then', 'once', 'same'
    }

    def run(self, items: list[dict], domain: str) -> list[dict]:
        return self.rewrite(items, domain)

    def rewrite(self, items: list[dict], domain: str) -> list[dict]:
        self.emit("agent:started", {"agent": "rewriter", "domain": domain})
        self.log_step(f"Rewriting {len(items)} records...")

        rewritten = []
        for i, item in enumerate(items):
            enhanced = self._rewrite_item(item, domain)
            rewritten.append(enhanced)

            if (i + 1) % 200 == 0:
                self.log_step(f"Rewritten: {i + 1}/{len(items)} records")

        self.log_step(f"Rewriting complete: {len(rewritten)} records")

        return rewritten

    def _rewrite_item(self, item: dict, domain: str) -> dict:
        text = item.get("text", "")
        
        title = self._clean_title(text)
        keywords = self._extract_keywords(text, domain)
        content = self._structure_content(text)
        
        item["title"] = title
        item["explanation"] = content
        item["keywords"] = keywords
        
        return item

    def _clean_title(self, text: str) -> str:
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        
        first_sentence = ""
        for s in sentences:
            s = s.strip()
            if len(s) > 20:
                first_sentence = s
                break

        if not first_sentence:
            words = text.split()[:10]
            first_sentence = ' '.join(words)

        title = first_sentence.strip()

        for pattern in self.TITLE_NOISE:
            title = re.sub(pattern, '', title, flags=re.IGNORECASE).strip()

        title = re.sub(r'^["\'\(\[\s]+|["\'\)\]\s]+$', '', title)

        words = title.split()
        cleaned_words = []
        prev_word = ""
        for word in words:
            if word.lower() != prev_word.lower():
                cleaned_words.append(word)
                prev_word = word
        title = ' '.join(cleaned_words)

        if len(title) > 120:
            title = title[:117].rsplit(' ', 1)[0] + "..."

        if title and not title[0].isupper():
            title = title[0].upper() + title[1:]

        return title if title else "Untitled"

    def _extract_keywords(self, text: str, domain: str) -> List[str]:
        text_lower = text.lower()
        
        words = re.findall(r'\b[a-z]{4,}\b', text_lower)
        
        word_freq = {}
        for word in words:
            if word not in self.STOPWORDS and len(word) > 3:
                word_freq[word] = word_freq.get(word, 0) + 1

        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        
        top_keywords = [word for word, _ in sorted_words[:15]]
        
        domain_keywords = self._get_domain_keywords(domain)
        for kw in domain_keywords:
            if kw not in top_keywords and len(top_keywords) < 12:
                top_keywords.append(kw)
        
        return top_keywords[:12] if top_keywords else ["knowledge"]

    def _get_domain_keywords(self, domain: str) -> List[str]:
        domain_keywords = {
            "medical": ["health", "medical", "treatment", "patient", "disease"],
            "technology": ["technology", "software", "system", "data", "digital"],
            "finance": ["financial", "investment", "market", "economy", "business"],
            "science": ["scientific", "research", "study", "analysis", "experiment"],
            "education": ["education", "learning", "teaching", "student", "academic"]
        }
        return domain_keywords.get(domain.lower(), [])

    def _structure_content(self, text: str) -> str:
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 10]

        if not sentences:
            return text.strip()

        paragraphs = []
        current_para = []
        current_length = 0

        for sentence in sentences:
            sentence_length = len(sentence)
            if current_length + sentence_length > 400 and current_para:
                paragraphs.append(' '.join(current_para))
                current_para = [sentence]
                current_length = sentence_length
            else:
                current_para.append(sentence)
                current_length += sentence_length

        if current_para:
            paragraphs.append(' '.join(current_para))

        return '\n\n'.join(paragraphs)
