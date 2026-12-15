"""기사 수집·정제·검증 (노트북 CELL 3~9). 다른 폴더에는 collect_articles()만 공개합니다."""
from .collect import collect_articles
from .config import RELATED_NEWS_CONFIG

__all__ = ["collect_articles", "RELATED_NEWS_CONFIG"]
