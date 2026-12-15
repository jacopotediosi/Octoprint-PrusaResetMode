from __future__ import annotations

import re
import threading
import time
from typing import TYPE_CHECKING, NamedTuple

import octoprint.plugin
import serial
from flask import Response, jsonify
from octoprint.access.permissions import Permissions
from octoprint.util.version import is_octoprint_compatible

if TYPE_CHECKING:
    from octoprint.plugin.core import PluginManager
    from octoprint.printer import PrinterInterface

_SEND_LOG_PREFIX = ">>> " if is_octoprint_compatible(">=2") else "Send: "

_MEATPACK_COMMENT_PREFIX = b"\x8f"
_MEATPACK_LINE_END = b"\xcc"


class _SemicolonCommand(NamedTuple):
    """ATmega32U2 semicolon command."""

    label: str
    """Human-readable command name."""

    response: re.Pattern[str]
    """Command response pattern."""

    message: str = r"\g<0>"
    """Human-readable response template, in re.Match.expand syntax."""

    confirmation: str = ""
    """Confirmation prompt, possibly empty."""

    def format_response(self, response: str) -> str | None:
        """Return the human-readable response, or None if it doesn't match."""
        match = self.response.fullmatch(response)
        return match.expand(self.message) if match else None


_SEMICOLON_COMMAND_SECTIONS = {
    "Read FW Version and S/N from ATmega32U2": {
        ";C32u2_FWV": _SemicolonCommand(
            label="Read 32U2 FW Version",
            response=re.compile(r"\d+(?:\.\d+)+"),
            message=r"Firmware is: \g<0>",
        ),
        ";C32u2_SNR": _SemicolonCommand(
            label="Read Serial Number",
            response=re.compile(r"S/N is:\s*(.+)"),
            message=r"S/N is: \1",
        ),
    },
    "Enable/Disable Reset Mode": {
        ";C32u2_RMD": _SemicolonCommand(
            label="Disable Reset Mode",
            response=re.compile(r"Reset mode deactivated"),
            confirmation=(
                "Are you sure you want to disable the Reset Mode? "
                "You will need to re-enable it to be able to update the printer firmware."
            ),
        ),
        ";C32u2_RME": _SemicolonCommand(
            label="Enable Reset Mode",
            response=re.compile(r"Reset mode activated"),
            confirmation=(
                "Are you sure you want to enable the Reset Mode? "
                "Your printer will restart each time Octoprint is reconnected."
            ),
        ),
    },
    "Reset (reboot) Einsy Board": {
        ";C2560_RES": _SemicolonCommand(
            label="Reset (reboot) Einsy Board",
            response=re.compile(r"Reset 2560 triggered"),
            confirmation="Are you sure you want to reboot the Einsy Board? Any printing in progress will be stopped.",
        ),
    },
}
"""Allowed semicolon commands, grouped by section title."""

_SEMICOLON_COMMANDS = {
    semicolon_command: command
    for commands in _SEMICOLON_COMMAND_SECTIONS.values()
    for semicolon_command, command in commands.items()
}
"""Allowed semicolon commands."""

_RESPONSE_TIMEOUT = 5
"""Semicolon command response timeout, in seconds."""


class PrusaResetModePlugin(
    octoprint.plugin.AssetPlugin,
    octoprint.plugin.TemplatePlugin,
    octoprint.plugin.SimpleApiPlugin,
):
    # Injected by OctoPrint before initialize() runs
    _identifier: str
    _plugin_manager: PluginManager
    _plugin_version: str
    _printer: PrinterInterface

    _awaited_responses: dict[str, float]
    """Semicolon commands awaiting a response, with their deadline."""
    _awaited_responses_lock: threading.Lock
    """Lock guarding _awaited_responses."""

    def initialize(self) -> None:
        """Initialize the plugin."""
        self._awaited_responses = {}
        self._awaited_responses_lock = threading.Lock()

    ##~~ AssetPlugin mixin

    def get_assets(self) -> dict[str, list[str]]:
        """Return the plugin assets."""
        return {
            "js": ["js/PrusaResetMode.js"],
            "css": ["css/PrusaResetMode.css"],
            "less": ["less/PrusaResetMode.less"],
        }

    ##~~ TemplatePlugin mixin

    def is_template_autoescaped(self) -> bool:
        """Enable template autoescaping."""
        return True

    def get_template_vars(self) -> dict[str, object]:
        """Return the template variables."""
        return {
            "semicolon_command_sections": _SEMICOLON_COMMAND_SECTIONS,
            "response_timeout": _RESPONSE_TIMEOUT,
        }

    ##~~ SimpleApiPlugin mixin

    def get_api_commands(self) -> dict[str, list[str]]:
        """Return the API commands."""
        return {
            "sendSemicolonCommand": ["semicolonCommand"],
        }

    def on_api_command(self, command: str, data: dict[str, str]) -> tuple[Response, int] | None:
        """Handle an API command."""
        # Send a semicolon command
        if command == "sendSemicolonCommand":
            # Get the semicolon command
            semicolon_command = data["semicolonCommand"]

            # Allow known commands only
            if semicolon_command not in _SEMICOLON_COMMANDS:
                return jsonify({"error": "Semicolon command not allowed"}), 403

            # Require an idle printer
            if not self._printer.is_ready():
                return jsonify({"error": "Printer is not ready"}), 503

            # Require a transport
            transport = self._printer.get_transport()
            if transport is None:
                return jsonify(
                    {
                        "error": (
                            "Printer transport not available, "
                            "please check you are connected to your Prusa printer via a serial connection"
                        ),
                    },
                ), 503

            # Await the response
            with self._awaited_responses_lock:
                self._awaited_responses[semicolon_command] = time.monotonic() + _RESPONSE_TIMEOUT

            # Build the line
            line = semicolon_command.encode() + b"\n"

            # Unwrap transport proxies
            raw_transport = getattr(transport, "__wrapped__", transport)

            # Write the line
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

            # Log to the terminal and report success
            self._printer.log_lines(_SEND_LOG_PREFIX + semicolon_command)
            return jsonify({"success": True}), 200

        # Ignore unknown API commands
        return None

    def is_api_adminonly(self) -> bool:
        """Restrict the API to admins."""
        return True

    def is_api_protected(self) -> bool:
        """Require authentication for the API."""
        return True

    ##~~ Received G-code hook

    def on_gcode_received(self, _comm: object, line: str, *_args: object, **_kwargs: object) -> str:
        """Send awaited semicolon command responses to the UI."""
        # Skip when nothing is awaited
        if not self._awaited_responses:
            return line

        # Match the line against the awaited responses
        response = line.strip()
        messages = {}
        with self._awaited_responses_lock:
            now = time.monotonic()
            for semicolon_command, deadline in list(self._awaited_responses.items()):
                # Drop expired ones
                if now > deadline:
                    del self._awaited_responses[semicolon_command]
                    continue

                # Collect the answered ones
                message = _SEMICOLON_COMMANDS[semicolon_command].format_response(response)
                if message is not None:
                    del self._awaited_responses[semicolon_command]
                    messages[semicolon_command] = message

        # Send their messages to admins
        for semicolon_command, message in messages.items():
            self._plugin_manager.send_plugin_message(
                self._identifier,
                {"semicolonCommand": semicolon_command, "message": message},
                permissions=[Permissions.ADMIN],
            )

        # Leave the line unchanged
        return line

    ##~~ Softwareupdate hook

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
__plugin_hooks__ = {
    "octoprint.comm.protocol.gcode.received": __plugin_implementation__.on_gcode_received,
    "octoprint.plugin.softwareupdate.check_config": __plugin_implementation__.get_update_information,
}
