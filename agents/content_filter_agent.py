"""
Content Filter Agent — Strict filtering for AI-ready datasets.

ALLOWED content types:
- medical_explanation
- clinical_reference
- educational_article
- tutorial
- guide
- information
- reference
- explanation

REJECTED content types:
- forum_post
- community_post
- advertisement
- advertisement_content
- social_media
- comment
- review (unless authoritative)
- blog (unless informational)

REJECTED sources:
- reddit.com
- quora.com
- stackexchange.com (except superuser for tech)
- discourse.org
- phpbb
- vbulletin
- discuz
- twitter.com
- facebook.com
- instagram.com
- tiktok.com
- youtube.com (except transcripts)
- wikipedia (low priority)
- auction sites
- marketplace sites
"""

import re
from typing import Dict, List, Tuple


class ContentFilterAgent:
    """
    Strict content filter for production-grade datasets.
    """

    ALLOWED_TYPES = {
        "medical_explanation",
        "clinical_reference",
        "educational_article",
        "tutorial",
        "guide",
        "information",
        "reference",
        "explanation",
        "condition_overview",
        "symptom_info",
        "treatment_info",
        "medication_info",
        "diagnosis_info",
        "prevention_info",
        "drug_info",
        "medical_article",
        "health_info",
        "disease_info",
    }

    REJECTED_TYPES = {
        "forum_post",
        "community_post",
        "advertisement",
        "advertisement_content",
        "social_media",
        "comment",
        "forum",
        "community",
        "qa_forum",
        "discussion",
    }

    REJECTED_SOURCES = {
        "reddit.com",
        "reddit.io",
        "old.reddit.com",
        "quora.com",
        "stackoverflow.com/answer",
        "stackexchange.com",
        "stackexchange.io",
        "discourse.org",
        "phpbb.com",
        "vbulletin.com",
        "discuz.com",
        "twitter.com",
        "x.com",
        "facebook.com",
        "instagram.com",
        "tiktok.com",
        "youtube.com",
        "youtu.be",
        "ebay.com",
        "craigslist.org",
        "amazon.com/product",
        "aliexpress.com",
        "etsy.com",
    }

    LOW_PRIORITY_SOURCES = {
        "wikipedia.org",
        "wikimedia.org",
        "wiktionary.org",
        "fandom.com",
        "medium.com",
        "substack.com",
    }

    AD_KEYWORDS = {
        "buy now", "click here", "subscribe now", "limited time",
        "order now", "get started", "sign up free", "free trial",
        "special offer", "discount code", "promo code", "sale ends",
        "act now", "only today", "best price", "money back guarantee",
        "as seen on", "featured in", "endorsed by", "testimonial",
        "review bonus", "affiliate", "sponsored", "advertisement",
        "shop now", "add to cart", "checkout", "price match",
    }

    FORUM_INDICATORS = {
        "reply", "replied", "upvote", "downvote", "karma", "points",
        "subscriber", "follower", "post count", "lurker", "newbie",
        "experts only", " moderators", "sticky", "pinned",
        "i am not a doctor", "this is not medical advice",
        "my opinion", "in my experience", "ymmv", "disclaimer",
        "edit:", "update:", "sorry for", "thanks for",
    }

    def __init__(self, min_quality_score: int = 70):
        self.min_quality_score = min_quality_score
        self.stats = {
            "total_checked": 0,
            "allowed": 0,
            "rejected_type": 0,
            "rejected_source": 0,
            "rejected_ad": 0,
            "rejected_quality": 0,
            "rejected_forum": 0,
        }

    def filter_record(self, record: dict) -> Tuple[dict, str]:
        """
        Filter a single record.
        Returns (filtered_record, rejection_reason).
        If reason is empty, record is allowed.
        """
        self.stats["total_checked"] += 1

        reason = self._check_type(record)
        if reason:
            return self._mark_rejected(record, reason), reason

        reason = self._check_source(record)
        if reason:
            return self._mark_rejected(record, reason), reason

        reason = self._check_ad_content(record)
        if reason:
            return self._mark_rejected(record, reason), reason

        reason = self._check_forum_indicators(record)
        if reason:
            return self._mark_rejected(record, reason), reason

        reason = self._check_quality(record)
        if reason:
            return self._mark_rejected(record, reason), reason

        self.stats["allowed"] += 1
        record["filter_status"] = "allowed"
        return record, ""

    def filter_batch(self, records: List[dict]) -> Tuple[List[dict], List[dict]]:
        """
        Filter a batch of records.
        Returns (allowed_records, rejected_records_with_reason).
        """
        allowed = []
        rejected = []

        for record in records:
            filtered, reason = self.filter_record(record)
            if reason:
                rejected.append({"record": filtered, "reason": reason})
            else:
                allowed.append(filtered)

        return allowed, rejected

    def _check_type(self, record: dict) -> str:
        content_type = record.get("type", "").lower()
        category = record.get("category", "").lower()

        if content_type in self.REJECTED_TYPES:
            return f"rejected_type:{content_type}"
        if category in self.REJECTED_TYPES:
            return f"rejected_category:{category}"

        if content_type and content_type not in self.ALLOWED_TYPES:
            return f"unallowed_type:{content_type}"

        return ""

    def _check_source(self, record: dict) -> str:
        source = record.get("source", "").lower()

        for rejected in self.REJECTED_SOURCES:
            if rejected in source:
                return f"rejected_source:{rejected}"

        return ""

    def _check_ad_content(self, record: dict) -> str:
        content = record.get("content", record.get("explanation", record.get("text", ""))) or ""
        title = record.get("title", "") or ""
        text = (content + " " + title).lower()

        for keyword in self.AD_KEYWORDS:
            if keyword in text:
                return f"ad_content:{keyword}"

        ad_patterns = [
            r'\b\d+%?\s*off\b',
            r'\bbuy\s*(one|it|now)\b',
            r'\bclick\s*(here|below|now)\b',
            r'\bsubscribe\s*(today|now|free)\b',
            r'\blimited\s*(time|offer)\b',
            r'\bfree\s*(shipping|trial|gift)\b',
        ]

        for pattern in ad_patterns:
            if re.search(pattern, text):
                return "ad_pattern_match"

        return ""

    def _check_forum_indicators(self, record: dict) -> str:
        content = record.get("content", record.get("explanation", record.get("text", ""))) or ""
        text = content.lower()

        matches = 0
        for indicator in self.FORUM_INDICATORS:
            if indicator in text:
                matches += 1

        if matches >= 3:
            return f"forum_indicators:{matches}"

        return ""

    def _check_quality(self, record: dict) -> str:
        quality_score = record.get("quality_score", 0)
        if quality_score > 1:
            quality_score = quality_score

        if quality_score < self.min_quality_score:
            return f"low_quality:{quality_score}"

        return ""

    def _mark_rejected(self, record: dict, reason: str) -> dict:
        record["filter_status"] = "rejected"
        record["rejection_reason"] = reason
        return record

    def get_stats(self) -> Dict:
        total = self.stats["total_checked"]
        allowed = self.stats["allowed"]
        rejection_rate = ((total - allowed) / total * 100) if total > 0 else 0

        return {
            **self.stats,
            "rejection_rate": round(rejection_rate, 1),
            "pass_rate": round(100 - rejection_rate, 1),
        }
