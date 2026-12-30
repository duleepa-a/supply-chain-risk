"""Assembles the investigation service."""

from langgraph.checkpoint.base import BaseCheckpointSaver
from psycopg_pool import ConnectionPool

from supply_risk.graph.service import GraphService
from supply_risk.investigation.service import InvestigationService
from supply_risk.investigation.tools import Toolbox
from supply_risk.investigation.workflow import Nodes, build_workflow
from supply_risk.knowledge.search import SearchService
from supply_risk.llm.models import Tier
from supply_risk.llm.service import LanguageModel
from supply_risk.world.feeds import EventFeeds


def create_investigations(
    pool: ConnectionPool,
    graph: GraphService,
    search: SearchService,
    model: LanguageModel,
    checkpointer: BaseCheckpointSaver[str],
    critic_tier: Tier = Tier.SMALL,
    feeds: EventFeeds | None = None,
) -> InvestigationService:
    """Build the service with its workflow."""
    nodes = Nodes(model, Toolbox(pool, graph, search, feeds), critic_tier)
    return InvestigationService(pool, build_workflow(nodes, checkpointer))
