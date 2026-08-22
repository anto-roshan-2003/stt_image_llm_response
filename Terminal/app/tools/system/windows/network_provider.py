"""
Windows Network Information Provider
"""

import subprocess
from typing import Any, Dict, List
from app.platform.contracts import NetworkInfoProvider


class WindowsNetworkInfoProvider(NetworkInfoProvider):
    """Windows implementation for network adapter and IP configuration."""

    def get_network_info(self) -> Dict[str, Any]:
        adapters: List[Dict[str, Any]] = []
        try:
            cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", "Get-NetIPConfiguration | Select-Object InterfaceAlias, InterfaceDescription, IPv4Address, IPv6Address, IPv4DefaultGateway, DNSServer | ConvertTo-Json -Compress"]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if res.returncode == 0 and res.stdout.strip():
                import json
                data = json.loads(res.stdout.strip())
                if isinstance(data, dict):
                    data = [data]

                for item in data:
                    ipv4 = item.get("IPv4Address")
                    if isinstance(ipv4, dict):
                        ipv4 = ipv4.get("IPAddress", "")
                    elif isinstance(ipv4, list):
                        ipv4 = ", ".join([str(x.get("IPAddress", x)) if isinstance(x, dict) else str(x) for x in ipv4])

                    gw = item.get("IPv4DefaultGateway")
                    if isinstance(gw, dict):
                        gw = gw.get("NextHop", "")

                    dns = item.get("DNSServer")
                    dns_servers = []
                    if isinstance(dns, list):
                        for d in dns:
                            if isinstance(d, dict) and "ServerAddresses" in d:
                                dns_servers.extend(d["ServerAddresses"])
                            elif isinstance(d, str):
                                dns_servers.append(d)
                    elif isinstance(dns, dict) and "ServerAddresses" in dns:
                        dns_servers = dns["ServerAddresses"]

                    adapters.append({
                        "alias": item.get("InterfaceAlias", "Unknown"),
                        "description": item.get("InterfaceDescription", "Unknown"),
                        "ipv4_address": str(ipv4 or "Not Configured"),
                        "gateway": str(gw or "None"),
                        "dns_servers": dns_servers,
                    })
        except Exception:
            pass

        return {
            "adapter_count": len(adapters),
            "adapters": adapters,
        }
