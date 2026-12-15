from __future__ import annotations

from typing import TYPE_CHECKING

import octoprint.plugin
import serial
from flask import Response, jsonify
from octoprint.util.version import is_octoprint_compatible

if TYPE_CHECKING:
    from octoprint.printer import PrinterInterface

# OctoPrint 2.x uses ">>> " as log prefix, OctoPrint 1.x uses "Send: "
_SEND_LOG_PREFIX = ">>> " if is_octoprint_compatible(">=2") else "Send: "

_MEATPACK_COMMENT_PREFIX = b"\x8f"
_MEATPACK_LINE_END = b"\xcc"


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

            line = semicolon_command.encode() + b"\n"

            # Unwrap transport proxies, e.g. OctoPrint's BufferedReadlineWrapper
            raw_transport = getattr(transport, "__wrapped__", transport)

            if isinstance(raw_transport, serial.Serial):
                # With MeatPack compression active, make the ATmega2560 (which also receives the line) ignore it,
                # so that it doesn't swallow the next G-code command
                if getattr(raw_transport, "packing_enabled", False):
                    line = _MEATPACK_COMMENT_PREFIX + line + _MEATPACK_LINE_END

                # Bypass write() overrides of serial.Serial subclasses returned by other plugins' serial factory hooks,
                # e.g. MeatPack's PackingSerial, which drops lines starting with ";"
                serial.Serial.write(raw_transport, line)
            else:
                transport.write(line)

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
