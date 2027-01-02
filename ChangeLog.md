Change Log
==========

All notable changes to the project are documented in this file.


[UNRELEASED][]
--------------

### Features

- Log in to Aruba Central guest portals that only ask to accept the
  terms (`*.cloudguest.central.arubanetworks.com`)
- Log in to Weblib Smart WiFi portals that only ask to accept the terms
  (`*.smartwifi.fr`, `wifi.shell.com`), not verified on a real network yet
- Try again when the portal's host name temporarily fails to resolve


[v1.0.0][] - 2026-12-01
-----------------------

First release.  Logs in to known Wi-Fi captive portals without a
browser, so train Wi-Fi works as soon as the laptop connects.

### Features

- Find the portal by fetching a connectivity-check URL and reading the
  redirect, the same way NetworkManager detects one
- Log in to Icomera portals (`*.on.icomera.com`, `www.ombord.info`),
  tested on the newer Tåg i Bergslagen trains
- Log in to Oxyfi portals (`*.internet--access.net`), tested on the
  older Tåg i Bergslagen trains
- NetworkManager dispatcher hook that runs the login when connectivity
  changes to portal, logs to syslog, and asks NetworkManager to recheck
  so the desktop drops its sign-in prompt
- `make check` runs the tool against a fake of both portals on localhost

[UNRELEASED]: https://github.com/troglobit/captive-portal/compare/v1.0.0...HEAD
[v1.0.0]: https://github.com/troglobit/captive-portal/releases/tag/v1.0.0
