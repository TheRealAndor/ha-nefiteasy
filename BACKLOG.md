# Backlog

Ideas and open work for upcoming versions. Tick an item when it ships and mention it in the release notes.

## Overview

**✨ Features**

- [ ] Repair issue during a long outage
- [x] Options flow: poll interval and timeouts
- [ ] Dutch translation and translatable entity names
- [x] Gas usage per day, split into hot water and heating
- [ ] Gas usage for LPG and the full history
- [x] Holiday mode that does not switch off after a minute
- [ ] Action to read or write any endpoint
- [ ] Icons for the Manual and Clock presets
- [ ] Hot water off while sleeping and after leaving
- [ ] Self-learning switch
- [ ] Temporary temperature for a set time
- [ ] Summer switch-off temperature
- [ ] Short tapping sensor

**🧪 Quality**

- [ ] Verify the 20 s request timeout in a real installation
- [x] Verify the hot water switch
- [ ] Automated tests for the reconnect logic
- [ ] Silver tier of the quality scale
- [x] Use the request timeout constant in the climate entity
- [x] Remove unused imports

**🧹 Housekeeping**

- [ ] Submit to the HACS default repositories
- [ ] Keep up with upstream
- [ ] Offer the connection fixes upstream
- [ ] Mention in ksya#479 that this fork fixed it
- [x] Delete the suppress-legacy-xmpp-warning branch
- [x] Share the hot water findings in ksya#44

## ✨ Features

### Repair issue during a long outage

The `Bosch cloud connection` sensor shows an outage, but only people who look at it or build an automation notice it.

- Create a repair issue in **Settings → Repairs** when the connection has been down for a set time (for example 30 minutes), with the last error and the time it started
- Remove the issue automatically when the connection is back
- Keep it informational: most outages are on the Bosch side and the user cannot fix them

### Options flow: poll interval and timeouts

The poll interval is fixed at 60 seconds (`update_interval` in `__init__.py`). People with floor heating change the code to 15 seconds to follow the boiler status faster (ksya#213, ksya#192, ksya#47).

- Add the poll interval to the existing options step, with a sensible minimum (for example 15 s) so the Bosch cloud is not hammered
- Optionally the request timeout, now fixed at 20 s (`REQUEST_TIMEOUT`)
- Mention in the description that a short interval means more requests and that the status still depends on how fast the cloud answers

Done in 0.5.0b3: a real options flow (*Configure*) with the temperature limits from the setup, the poll interval (15–3600 s, default 60) and the request timeout (5–60 s, default 20). The entry reloads after saving. Entries from before keep their temperatures in `entry.data` until the options are saved once.

### Dutch translation and translatable entity names

Most users are Dutch, but there is only `translations/en.json`. Entity names are hard-coded in `const.py`, which also causes odd names (ksya#214, "Sensor name does not make sense").

- Switch entities to `has_entity_name` and `translation_key`, with the names in `strings.json`
- Add `translations/nl.json` for the config flow, options, entity names and status texts
- Check the effect on existing entity IDs: they must stay the same for current installations

### Gas usage per day, split into hot water and heating

The most requested feature (ksya#194). The thermostat keeps a gas usage history per day, split into hot water and central heating. The endpoint is described in the [Nefit Easy protocol notes by marcelrv](https://github.com/marcelrv/nefit_easy_protocol/blob/master/gasusage.md).

- Read the history pages and expose today's and yesterday's usage for hot water and heating as sensors usable in the Energy dashboard
- Optionally import the history as long-term statistics
- Useful for mindergas.nl (cooking and hot water versus heating)

Done in 0.5.0b3. Measured on the test thermostat (23 November 2026):

- `gasusagePointer` is the number of the next, empty record (4438); the newest record is `pointer - 1`, on page `(pointer - 2) // 32 + 1` (139). Page 1 starts on the day the thermostat was installed (2014)
- The answer to `gasusage?page=N` has the id `/ecus/rrc/recordings/gasusage`, without the query
- Records: `d` (dd-mm-yyyy), `hw` and `ch` in kWh, `T` average outdoor temperature in tenths of a degree. Empty records: `255-256-65535` and 6553.5
- A day is added after it has ended; today is not in the history
- The sum of 2026 up to yesterday was 4542.7 kWh, `yearTotal` 4563.8: the year total is in kWh too and includes today. 365 days in a row, no gaps

Built as two external statistics (`nefiteasy:<serial>_gas_hot_water` and `_gas_heating`, m³, one row per day at local midnight), first about 12 pages, then only the newest page once a day. Plus two sensors for yesterday. A sensor for today is not possible from the history.

### Gas usage for LPG and the full history

- The conversion to m³ uses the factor for natural gas (0.12307692). For LPG the thermostat uses 0.040742416; an option for the gas type would fix `year_total` and the statistics for LPG users
- The first import reads about a year (12 pages). An action to import the full history (139 pages on the test thermostat, back to 2014) would be possible, at a few seconds per page

### Holiday mode that does not switch off after a minute

Turning on `holiday_mode` from Home Assistant switches it off again after about a minute (ksya#173). The switch only sets the status; without an end date in the future the thermostat ends the holiday right away. Users work around it by setting a far-away end date in the app.

- When turning on, also write a start and end date, for example from now until a configurable number of days ahead, or until it is turned off
- Expose the end date (`/heatingCircuits/hc1/holidayMode/end`, datetime) and the holiday temperature (`holidayMode/temperature`, number, 10.0 °C on the test thermostat)
- Check the holiday mode endpoints and date format first (protocol notes or a capture of the app)

Done in 0.6.0b1. Measured against the app and with test writes on 23 November 2026 (clock user mode):

- `/heatingCircuits/hc1/holidayMode/` has `activated`, `status`, `start`, `end` (local time, `YYYY-MM-DDTHH:MM:00`) and `temperature` (5–30 °C)
- The app writes `start` (now), `end`, `activated` `on` and `status` `on`. The thermostat then sets uiStatus `HMD` to `on` and `TSP` to the holiday temperature (after about 10 s)
- `activated` is the switch: writing only `activated` turns `status` and `HMD` on by itself. Writing only `status` ended the holiday after 20–30 s, also with valid dates
- With an end date in the past the thermostat sets `activated` back to `off` right away
- At the end date the thermostat turns `activated`, `status` and `HMD` off and goes back to the program
- Turning off in the app writes `activated` and `status` `off` and keeps the dates
- End dates of +90 days, +1 year and 2099-12-31 are accepted; back-to-back writes of start, end and activated work
- The app shows the holiday only in the clock user mode; the manual mode was not tested

Built as: the `holiday_mode` switch on `activated` (start now; end 2099-12-31 unless `holiday_end` is in the future; unavailable in the manual mode), a `holiday_end` datetime and a `holiday_temperature` number.

### Action to read or write any endpoint

An action such as `nefiteasy.get_endpoint` and `nefiteasy.set_endpoint` (ksya#46) for advanced users and to explore endpoints that have no entity yet.

- Return the answer as a response
- Keep writes behind a clear warning in the description

### Icons for the Manual and Clock presets

The thermostat card shows the presets without icons (ksya#341), because `Manual` and `Clock` are not Home Assistant's standard presets. Upstream wants to keep the names in line with the Nefit app.

- Keep the names and add icons through `icons.json` (climate `preset_mode` state attribute icons), for example `mdi:hand-back-right` for Manual and `mdi:clock-outline` for Clock
- Needs a `translation_key` on the climate entity (see *Dutch translation*)

### Hot water off while sleeping and after leaving

The Nefit Easy app has **Off while sleeping** and **Off after leaving** under *Hot water*. The thermostat reports them as `/dhwCircuits/dhwA/dhwOffDuringNight` and `dhwOffDuringAbsence` (`true`/`false`).

- Two switches, disabled by default, with the values `true` and `false`
- Test once that the thermostat accepts a write (write, read back, restore) before building them

### Self-learning switch

`/ecus/rrc/selflearning/state` (`On`/`Off`) is the self-learning setting of the app, which adjusts the clock program to when people are at home.

- A switch with the values `On` and `Off`; test a write first
- `selflearning/mode` (`Basic`) and `administration` could become attributes

### Temporary temperature for a set time

`/heatingCircuits/hc1/manualTempOverride/status`, `temperature` and `duration` set a temperature for a number of minutes, after which the program continues.

- An action `nefiteasy.set_temporary_temperature` with a temperature and a duration, or a number plus a duration number
- Check the unit of `duration` and the order of the writes with a test

### Summer switch-off temperature

`/ecus/rrc/weatherDependent/summerSwitchOff` (16 °C on the test thermostat): above this outdoor temperature the boiler does not heat. Only meaningful with weather compensation (`weather_dependent` switch).

- A number, disabled by default, with a warning to ask the installer
- Not planned: the other installer settings (`minSupply`, `maxSupply`, `basePointSupply`, `endPointSupply`) and thermal disinfection (`thermaldesinfect/*`, meant for a boiler with a tank). A wrong value there can affect the installation.

### Short tapping sensor

`/ecus/rrc/pm/shorttapping/status` (`true`/`false`) is a maintenance message like the existing `refill_needed` and `system_leaking` sensors.

- A binary sensor, disabled by default, with the same pattern; read only

## 🧪 Quality

### Verify the 20 s request timeout in a real installation

v0.4.10.5 raised the request timeout from 9 s to 20 s, based on measurements by wrburton in ksya#462.

- After a few days, check `reconnects` and `last_error` on the `Bosch cloud connection` sensor and compare with the number of outages before
- Check that updates during a slow Bosch cloud don't take so long that they overlap
- Write the result down in ksya#462

### Verify the hot water switch

ksya was not sure whether the `hot_water` switch ever worked (ksya#44). It writes to an endpoint that depends on clock or manual mode, but the state is read from `uiStatus`.

Done in 0.5.0b2. Measured on a combi boiler (19 and 21 November 2026), with the app next to it:

- **Snel warm water** writes `dhwOperationManualMode` in the manual and `dhwOperationClockMode` in the clock user mode; the thermostat keeps both
- **Volgens programma** writes `dhwOperationMode`: `eco` when on, `comfort` when off
- With `comfort`, `dhwOperationState` and uiStatus `DHW` are always `on`; with `eco` they follow the setting of the current user mode within seconds
- In the clock mode the program turns `dhwOperationClockMode` on at the start of a hot water period (21 November, 17:00)
- The old switch sprang back because it read `DHW`, which stayed `on` under `comfort`
- At the end of a period (23:00 on 19 and 21 November) nothing changed: `dhwOperationClockMode`, `dhwOperationState` and `DHW` stayed `on`, with `dhwOffDuringNight` `true`. Whether the boiler stops keeping warm without reporting it is unknown

### Automated tests for the reconnect logic

The tests cover entities, diagnostics and the connection sensor, but not the main changes of this fork.

- Retry once, then reconnect within the same update
- Stale transport closed and leftover keepalive removed before reconnecting
- A session that comes up after the connect timeout is reused
- A slow optional endpoint keeps its previous value
- `session_end` during our own reconnect is ignored

### Silver tier of the quality scale

v0.5.0 meets Bronze; `quality_scale.yaml` lists the state of every rule. Still open for Silver:

- `parallel-updates`: set `PARALLEL_UPDATES` in each platform (probably 1, the Bosch cloud handles one request at a time)
- `test-coverage`: above 95 % for all modules; the reconnect logic is the main gap (see *Automated tests for the reconnect logic*)
- ~~`docs-configuration-parameters`~~: done in 0.5.0b3, the options are in the README

### Use the request timeout constant in the climate entity

`climate.py` still waits a fixed 9 s after setting the preset or temperature (`timeout=9`). Use `REQUEST_TIMEOUT` so a slow Bosch cloud does not cause an error there either.

### Remove unused imports

flake8 7 reports `EVENT_HOMEASSISTANT_STOP` in `__init__.py` and `ConfigType` in `config_flow.py` as unused (from upstream). CI passes because it uses an older flake8.

## 🧹 Housekeeping

### Submit to the HACS default repositories

The repository passes all HACS checks (v0.4.10.4 and later): brand icon, topics, releases, hassfest.

- Optionally let RobBie1221 know, since the domain is the same as ksya/ha-nefiteasy (which is not in HACS default)
- Fork `hacs/default`, add `TheRealAndor/ha-nefiteasy` alphabetically to the `integration` file on a new branch
- Open the PR from a personal account and fill in the template completely
- After merge: update the README installation section and the HACS badge

Review can take months.

### Keep up with upstream

Upstream `dev` is still active. Checked on 23 November 2026:

- Taken over in 0.5.0: pylint 4.1.3 (ksya#475) and pytest-homeassistant-custom-component 0.13.375 (ksya#478). The Python 3.14 workflow change (ksya#483) was already in this fork
- Not taken over: `c10a487` Fetch data before setting up the platforms (ksya#484). This fork refreshes after the platforms are set up, because the entities register the endpoints to poll when they are added. The climate entity now returns no temperature until the first status arrives, which fixes the same flaky test
- Open: ksya#480 (split the connection and coordinator out of `__init__.py`), ksya#481 (recover from drops and outages), ksya#482 (presence lookup failure). These overlap with this fork's connection changes; compare and take over what is better

Check `git log dev..upstream/dev` now and then.

### Offer the connection fixes upstream

The comment in ksya#462 offers PRs against upstream `dev`. If RobBie1221 or wrburton are interested, split the changes into small PRs that fit alongside wrburton's work, so all users benefit.

### Mention in ksya#479 that this fork fixed it

ksya#479 reports the deprecated `CONN_CLASS_CLOUD_POLL` constant. This fork removed `CONNECTION_CLASS` in v0.4.10.3. A short comment can point users there.

### Share the hot water findings in ksya#44

ksya#44 ("Hot water switch not working") is open since 2021. A short comment with the measurements (see *Verify the hot water switch*) and a pointer to this fork helps others with the same question.

Done on 23 November 2026: [comment](https://github.com/ksya/ha-nefiteasy/issues/44#issuecomment-7099240835) with the mapping, the cause and an offer of a PR to RobBie1221.

### Delete the suppress-legacy-xmpp-warning branch

The branch is merged into `dev` (v0.4.10.3) and can be deleted on GitHub.

Done on 23 November 2026. Its only commit was in `dev` with another hash (`54846c2`).
