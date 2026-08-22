"""
Windows Services Provider
"""

import subprocess
from typing import Any, Dict, List, Optional
from app.platform.contracts import ServiceProvider


class WindowsServiceProvider(ServiceProvider):
    """Windows implementation for Windows Services (SCM)."""

    def get_service_info(
        self, query: Optional[str] = None, limit: int = 30
    ) -> List[Dict[str, Any]]:
        services = []
        cmd = [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            f"Get-Service | Select-Object -First {limit * 2} -Property Name, DisplayName, Status, StartType | ConvertTo-Json -Compress",
        ]

        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if res.returncode == 0 and res.stdout.strip():
                import json
                data = json.loads(res.stdout.strip())
                if isinstance(data, dict):
                    data = [data]

                status_map = {1: "Stopped", 4: "Running", 2: "StartPending", 3: "StopPending"}
                start_type_map = {2: "Automatic", 3: "Manual", 4: "Disabled"}

                for s in data:
                    name = str(s.get("Name", ""))
                    display_name = str(s.get("DisplayName", ""))

                    if query:
                        q = query.lower()
                        if q not in name.lower() and q not in display_name.lower():
                            continue

                    raw_status = s.get("Status")
                    status_str = status_map.get(raw_status, str(raw_status))
                    raw_start = s.get("StartType")
                    start_str = start_type_map.get(raw_start, str(raw_start))

                    services.append({
                        "name": name,
                        "display_name": display_name,
                        "status": status_str,
                        "start_type": start_str,
                    })

                    if len(services) >= limit:
                        break
        except Exception:
            pass

        return services

    def manage_service(self, name: str, action: str) -> Dict[str, Any]:
        action_lower = action.lower()
        if action_lower not in ("start", "stop", "restart"):
            raise ValueError(f"Unsupported action: '{action}'. Must be start, stop, or restart.")

        cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", f"{action_lower.capitalize()}-Service -Name '{name}' -PassThru | Select-Object Name, Status | ConvertTo-Json -Compress"]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            if res.returncode == 0:
                return {"success": True, "service": name, "action": action_lower, "output": res.stdout.strip()}
            return {"success": False, "service": name, "action": action_lower, "error": res.stderr.strip() or res.stdout.strip()}
        except Exception as e:
            return {"success": False, "service": name, "action": action_lower, "error": str(e)}
