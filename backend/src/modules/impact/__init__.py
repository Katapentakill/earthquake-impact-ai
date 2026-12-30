"""El impacto estimado de cada sismo, por país."""

from .contracts import AiModel, AiUnavailable
from .entities import Impact
from .module import ImpactModule
from .rules import QuakeFacts, summarize
from .service import ImpactService

__all__ = ["AiModel", "AiUnavailable", "Impact", "ImpactModule", "ImpactService", "QuakeFacts", "summarize"]
