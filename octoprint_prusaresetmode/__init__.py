from __future__ import annotations

from typing import TYPE_CHECKING

import octoprint.plugin
from flask import Response, jsonify
from octoprint.util.version import is_octoprint_compatible

if TYPE_CHECKING:
    from octoprint.printer import PrinterInterface

# OctoPrint 2.x uses ">>> " as log prefix, OctoPrint 1.x uses "Send: "
_SEND_LOG_PREFIX = ">>> " if is_octoprint_compatible(">=2") else "Send: "


class PrusaResetModePlugin(
    octoprint.plugin.AssetPlugin,
    octoprint.plugin.TemplatePlugin,
    octoprint.plugin.SimpleApiPlugin,
):
    # Injected by OctoPrint before initialize() runs
    _plugin_version: str
    _printer: PrinterInterface

    def get_assets(self) -> dict[str, list[str]]:
        """Return the plugin assets."""
        return {"js": ["js/PrusaResetMode.js"], "css": ["css/PrusaResetMode.css"], "less": ["less/PrusaResetMode.less"]}

    def is_template_autoescaped(self) -> bool:
        """Enable template autoescaping."""
        return True

    def get_api_commands(self) -> dict[str, list[str]]:
        """Return the API commands."""
        return {"sendSemicolonCommand": ["semicolonCommand"]}

    def on_api_command(self, command: str, data: dict[str, str]) -> tuple[Response, int] | None:
        """Handle an API command."""
        if command == "sendSemicolonCommand":
            semicolon_command = data["semicolonCommand"]

            if not self._printer.is_ready():
                return jsonify({"error": "Printer is not ready"}), 503

            if semicolon_command not in [";C32u2_FWV", ";C32u2_SNR", ";C32u2_RMD", ";C32u2_RME", ";C2560_RES"]:
                return jsonify({"error": "Semicolon command not allowed"}), 403

            transport = self._printer.get_transport()
            if transport is None:
                return jsonify(
                    {
                        "error": (
                            "Printer transport not available, "
                            "please check you are connected to your Prusa via a serial connection"
                        ),
                    },
                ), 503

            transport.write(semicolon_command.encode() + b"\n")
            self._printer.log_lines(_SEND_LOG_PREFIX + semicolon_command)
            return jsonify({"success": True}), 200

        return None

    def is_api_adminonly(self) -> bool:
        """Restrict the API to admins."""
        return True

    def is_api_protected(self) -> bool:
        """Require authentication for the API."""
        return True

    def get_update_information(self) -> dict[str, dict[str, str]]:
        """Return the update configuration."""
        return {
            "PrusaResetMode": {
                "displayName": "PrusaResetMode Plugin",
                "displayVersion": self._plugin_version,
                "type": "github_release",
                "current": self._plugin_version,
                "user": "jacopotediosi",
                "repo": "OctoPrint-PrusaResetMode",
                "pip": "https://github.com/jacopotediosi/OctoPrint-PrusaResetMode/archive/{target_version}.zip",
            },
        }


__plugin_name__ = "Prusa Reset Mode"
__plugin_pythoncompat__ = ">=3.7,<4"
__plugin_implementation__ = PrusaResetModePlugin()
__plugin_hooks__ = {"octoprint.plugin.softwareupdate.check_config": __plugin_implementation__.get_update_information}
