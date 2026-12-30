"""Runs an investigation in the background and yields its progress as lines.

The run continues and is saved even if the listener goes away.
"""

import json
import logging
from collections.abc import Iterator
from queue import Queue
from threading import Thread
from typing import Any

from supply_risk.access.models import UserContext
from supply_risk.investigation.models import Disruption, Mode
from supply_risk.investigation.service import InvestigationService
from supply_risk.llm.models import LlmError

logger = logging.getLogger(__name__)


def stream_investigation(
    service: InvestigationService,
    user: UserContext,
    disruption: Disruption,
    mode: Mode,
) -> Iterator[str]:
    """Yield one JSON line per step, ending with done or error."""
    events: Queue[dict[str, Any] | None] = Queue()

    def run() -> None:
        """Investigate and queue what happens."""
        try:
            item = service.start(user, disruption, mode, events.put)
            events.put({"type": "done", "id": item.id})
        except LlmError as error:
            events.put({"type": "error", "message": str(error)})
        except Exception:
            # Details go to the log, not to the screen.
            logger.exception("Investigation failed")
            events.put({"type": "error", "message": "The investigation failed"})
        finally:
            events.put(None)

    Thread(target=run, daemon=True).start()
    while (event := events.get()) is not None:
        yield json.dumps(event) + "\n"
