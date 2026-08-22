"""
System Background Services Information Tool
"""

from typing import Any, Dict, List, Optional
from app.models.tools import PermissionLevel
from app.tools.base import BaseTool
from app.tools.system.factory import SystemProviderFactory


class GetServiceInfoTool(BaseTool):
    """Tool to inspect system background services and statuses."""

    name = "get_service_info"
    description = "List system background services, display names, execution statuses, and startup types."
    category = "system"
    permission_level = PermissionLevel.LEVEL_0_READ_ONLY

    def get_parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Optional search string to filter services by name or display name",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of services to return (default: 30)",
                    "default": 30,
                },
            },
            "additionalProperties": False,
        }

    def _run(
        self, query: Optional[str] = None, limit: int = 30
    ) -> List[Dict[str, Any]]:
        return SystemProviderFactory.get_service_provider().get_service_info(
            query=query, limit=limit
        )
