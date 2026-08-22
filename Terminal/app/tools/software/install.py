"""
Software Installation Tool via Windows Package Managers
"""

import subprocess
from typing import Any, Dict, Optional
from app.models.tools import PermissionLevel
from app.platform.detect import get_platform_info
from app.tools.base import BaseTool


class InstallSoftwareTool(BaseTool):
    """Tool to install software packages via winget, choco, pip, or npm."""

    name = "software_install"
    description = "Install a package or application using winget, choco, pip, or npm. Requires user approval."
    category = "software"
    permission_level = PermissionLevel.LEVEL_2_APPROVAL_REQUIRED
    timeout_seconds = 300  # 5 minutes for installer downloads

    def get_parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "package_name": {
                    "type": "string",
                    "description": "Package identifier or name (e.g. 'PostgreSQL.PostgreSQL', 'Git.Git', 'requests', 'typescript')",
                },
                "manager": {
                    "type": "string",
                    "description": "Package manager to use: 'winget', 'choco', 'pip', or 'npm'",
                    "enum": ["winget", "choco", "pip", "npm"],
                },
                "version": {
                    "type": "string",
                    "description": "Optional specific version to install",
                },
                "global_install": {
                    "type": "boolean",
                    "description": "Whether to install globally (for npm -g)",
                    "default": False,
                },
            },
            "required": ["package_name", "manager"],
            "additionalProperties": False,
        }

    def _build_command(
        self, manager: str, package_name: str, version: Optional[str], global_install: bool
    ) -> list[str]:
        mgr = manager.lower()
        if mgr == "winget":
            cmd = [
                "winget.exe",
                "install",
                "--id",
                package_name,
                "--exact",
                "--silent",
                "--accept-package-agreements",
                "--accept-source-agreements",
            ]
            if version:
                cmd.extend(["--version", version])
            return cmd

        elif mgr == "choco":
            cmd = ["choco.exe", "install", package_name, "-y"]
            if version:
                cmd.extend(["--version", version])
            return cmd

        elif mgr == "pip":
            pkg = f"{package_name}=={version}" if version else package_name
            bin_name = "pip.exe" if get_platform_info().os_family == "windows" else "pip"
            return [bin_name, "install", pkg]

        elif mgr == "npm":
            pkg = f"{package_name}@{version}" if version else package_name
            bin_name = "npm.cmd" if get_platform_info().os_family == "windows" else "npm"
            cmd = [bin_name, "install"]
            if global_install:
                cmd.append("-g")
            cmd.append(pkg)
            return cmd

        raise ValueError(f"Unsupported manager: {manager}")

    def _run(
        self,
        package_name: str,
        manager: str,
        version: Optional[str] = None,
        global_install: bool = False,
    ) -> Dict[str, Any]:
        cmd = self._build_command(manager, package_name, version, global_install)

        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
            )
            success = res.returncode in (0, 3010)  # 3010 is Windows ERROR_SUCCESS_REBOOT_REQUIRED

            return {
                "manager": manager,
                "package_name": package_name,
                "command": " ".join(cmd),
                "exit_code": res.returncode,
                "success": success,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "reboot_required": res.returncode == 3010,
            }
        except subprocess.TimeoutExpired:
            raise TimeoutError(f"Installation of '{package_name}' timed out after {self.timeout_seconds} seconds.")
