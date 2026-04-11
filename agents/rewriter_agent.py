"""
Rewriter Agent — Transform raw text into meaningful knowledge.

Converts:
- Raw scraped text -> structured explanations
- Fragmented content -> coherent knowledge
- Keyword dumps -> meaningful descriptions
"""

import re
from typing import Optional

from .base_agent import BaseAgent


class RewriterAgent(BaseAgent):
    """
    Rewriter Agent — Content enhancement and knowledge structuring.
    """

    def run(self, items: list[dict], domain: str) -> list[dict]:
        return self.rewrite(items, domain)

    def rewrite(self, items: list[dict], domain: str) -> list[dict]:
        self.emit("agent:started", {"agent": "rewriter", "domain": domain})
        self.log_step(f"Rewriting {len(items)} records...")

        rewritten = []
        for i, item in enumerate(items):
            enhanced = self._rewrite_content(item, domain)
            rewritten.append(enhanced)

            if (i + 1) % 200 == 0:
                self.log_step(f"Rewritten: {i + 1}/{len(items)} records")

        self.log_step(f"Rewriting complete: {len(rewritten)} records processed")

        self.emit("rewriting:completed", {
            "input": len(items),
            "output": len(rewritten)
        })

        return rewritten

    def _rewrite_content(self, item: dict, domain: str) -> dict:
        text = item.get("text", "")
        
        title = self._extract_title(text)
        
        explanation = self._create_explanation(text, domain)
        
        keywords = self._extract_keywords(text)
        
        item["title"] = title
        item["explanation"] = explanation
        item["keywords"] = keywords
        
        return item

    def _extract_title(self, text: str) -> str:
        if not text:
            return "Untitled Knowledge"

        sentences = re.split(r'[.!?]+', text)
        first_meaningful = None
        
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) > 20 and len(sentence.split()) > 4:
                first_meaningful = sentence
                break

        if not first_meaningful:
            first_meaningful = ' '.join(text.split()[:8])

        title = first_meaningful.strip()
        
        title = re.sub(r'^["\'(]+|[)"\']+$', '', title)
        
        if len(title) > 100:
            title = title[:97] + "..."

        return title.title()

    def _create_explanation(self, text: str, domain: str) -> str:
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        
        sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 10]
        
        if not sentences:
            return text.strip()

        if len(sentences) == 1:
            return sentences[0]

        paragraphs = []
        current_para = []
        
        for sentence in sentences:
            current_para.append(sentence)
            if len(' '.join(current_para)) > 300:
                paragraphs.append(' '.join(current_para))
                current_para = []

        if current_para:
            paragraphs.append(' '.join(current_para))

        structured_text = '\n\n'.join(paragraphs)

        return structured_text

    def _extract_keywords(self, text: str) -> list:
        text_lower = text.lower()
        
        words = re.findall(r'\b[a-z]{4,}\b', text_lower)
        
        stop_words = {
            'that', 'this', 'with', 'from', 'have', 'been', 'were', 'their',
            'which', 'will', 'would', 'could', 'should', 'about', 'into',
            'over', 'these', 'those', 'there', 'where', 'when', 'what',
            'where', 'which', 'while', 'who', 'whom', 'more', 'than',
            'then', 'also', 'only', 'such', 'some', 'other', 'into',
            'most', 'very', 'just', 'even', 'still', 'each', 'many',
            'much', 'want', 'need', 'make', 'take', 'give', 'know',
            'find', 'look', 'seem', 'feel', 'become', 'being', 'after',
            'before', 'between', 'through', 'during', 'without', 'within',
            'along', 'across', 'behind', 'beyond', 'toward', 'towards'
        }
        
        word_freq = {}
        for word in words:
            if word not in stop_words and len(word) > 3:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        
        top_keywords = [word for word, _ in sorted_words[:15]]
        
        return top_keywords if top_keywords else ["knowledge"]
