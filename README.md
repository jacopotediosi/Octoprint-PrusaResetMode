# OctoPrint-PrusaResetMode

This is a simple plugin to prevent your Prusa printer (MK2, MK2S, MK3, MK3S, MK3S+) from resetting when OctoPrint connects.

When OctoPrint connects to Prusa printers, it restarts them causing any ongoing prints to fail.
This is a necessary feature to update the printer firmware, but it makes the power panic useless.

There are numerous threads online referring to this problem, e.g.:
- [GitHub: MK3 When connecting to the printer with Octoprint the MK3 printer reboots every time](https://github.com/prusa3d/Prusa-Firmware/issues/1572)
- [GitHub: Connecting Repetier Server to USB port kills running print from SD card](https://github.com/prusa3d/Prusa-Firmware/issues/2374)
- [GitHub: Plugging USB destructively restarts printer](https://github.com/prusa3d/Prusa-Firmware/issues/1253)
- [Prusa Forum: Octoprint Resetting Printer + Power panics](https://forum.prusa3d.com/forum/original-prusa-i3-mk3s-mk3-user-mods-octoprint-enclosures-nozzles/octoprint-reseting-printer-power-panics/)

The easiest workaround is to send "hidden" commands to the ATmega32U2 printer's serial controller, which allow you to enable and disable the Reset Mode: `;C32u2_RMD` and `;C32u2_RME`.

Unfortunately, these commands cannot be sent directly through the OctoPrint terminal because they begin with the character `;` and are interpreted as comments.

This plugin adds a tab to OctoPrint with buttons that allow you to conveniently enable and disable the Reset Mode.

Remember to reactivate the Reset Mode before upgrading your printer firmware, or the update will fail as it needs a reboot.


## Is it safe to use this plugin?
This plugin does nothing by itself. Commands are sent to the ATmega32U2 chip only when you press the buttons on the Prusa Reset Mode tab.

The ATmega32U2 Reset Mode can be deactivated and reactivated several times, taking into account that each change writes to the ATmega32U2 EEPROM and the [datasheet](https://ww1.microchip.com/downloads/en/DeviceDoc/doc7799.pdf) rates it for 100,000 writing cycles.


## Screenshots
![screenshot](screenshot.png)


## Setup
Install via the bundled [Plugin Manager](https://docs.octoprint.org/en/master/bundledplugins/pluginmanager.html)
or manually using this URL:

    https://github.com/jacopotediosi/OctoPrint-PrusaResetMode/archive/main.zip


## Tested On
I have only tested this plugin with OctoPrint 2.0.3 and my Prusa MK3S+ printer, but it should work with any printer using an ATmega32U2 as USB-serial chip (Prusa MK2, MK2S, MK3, MK3S, MK3S+...).


## Please consider donating ❤️
Over the past few years I've spent countless hours in front of my laptop making your experience better. Curious about what that looks like? [Read the story of my journey contributing to OctoPrint](https://medium.com/@jacopotediosi/1001-ways-to-contribute-to-open-source-my-journey-with-octoprint-db29faa07f53).

I've submitted hundreds of PRs to the OctoPrint core and to other plugins, and I regularly maintain widely used OctoPrint plugins such as [OctoPrint-Telegram](https://github.com/jacopotediosi/OctoPrint-Telegram) and [OctoPrint-PrettyGCode](https://github.com/jacopotediosi/OctoPrint-PrettyGCode).

All of this is for free, because I enjoy contributing to open source and being socially useful, but I have bills to pay too.

If you like what you see, if you find one of the plugins I've developed handy, if you sometimes catch yourself thinking "wow, this feature is clean", please consider supporting me with a donation.

<a href="https://github.com/sponsors/jacopotediosi"><img src="https://img.shields.io/badge/GitHub%20Sponsors-EA4AAA?style=for-the-badge&logo=githubsponsors&logoColor=white" alt="Sponsor on GitHub"></a>
<a href="https://ko-fi.com/jacopotediosi"><img src="https://img.shields.io/badge/Ko--fi-FF5E5B?style=for-the-badge&logo=kofi&logoColor=white" alt="Support on Ko-fi"></a>
<a href="https://paypal.me/jacopotediosi"><img src="https://img.shields.io/badge/PayPal-00457C?style=for-the-badge&logo=paypal&logoColor=white" alt="Donate with PayPal"></a>
