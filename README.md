# Omarchy Nextcloud Calendar

See your Nextcloud events in the Omarchy bar clock. The month grid marks event dates with a dot. Click a date to see its agenda, including all-day events and events that continue from the previous day. The clock keeps its position, time format, and calendar shortcut when it replaces the stock widget.

## Install

You need an Omarchy desktop with the Quickshell bar and the `omarchy plugin` command, a running Secret Service keyring such as GNOME Keyring, and a Nextcloud account with Calendar enabled. Your computer must trust the HTTPS certificate for your Nextcloud server.

1. Install the Arch packages for reading iCalendar, accessing the desktop keyring, and opening web links.

   ```sh
   sudo pacman -S --needed python-icalendar libsecret xdg-utils
   ```

2. Add the plugin. At the **enable** prompt, choose **No**. Enabling it separately in the next step lets Omarchy use the existing clock position.

   ```sh
   omarchy plugin add https://github.com/CallMeBakugo/omarchy-nextcloud-calendar.git
   ```

3. If you already use another clock replacement, disable that plugin first to restore the stock clock. Then enable this replacement and set your server address. Substitute the HTTPS address you use to open Nextcloud. Include any port or installation subdirectory, such as `https://cloud.example.org/nextcloud`. Omit the Calendar app path, CalDAV path, and login details.

   ```sh
   omarchy plugin enable community.nextcloud-calendar
   omarchy bar set community.nextcloud-calendar serverUrl 'https://cloud.example.org'
   ```

4. Click the bar clock, select **Connect Nextcloud**, and choose **Grant access** in your browser. Open the clock again after granting access. If the agenda still shows the sign-in prompt, click the refresh icon. Pairing and the open-calendar button use Brave Origin when installed and the system URL opener otherwise.

## Use

Click a dotted date to read its events. The arrow beside the agenda date opens Nextcloud Calendar for creating or editing events. The widget reads the visible six weeks whenever you open the popup, change the displayed date range, or click refresh. It displays times in the desktop’s local time zone.

Omarchy keeps the server address in your local widget settings. Nextcloud issues an app password during pairing. The plugin stores that password and the account login in your desktop keyring and keeps fetched events in memory.

## Update or remove

Update the installed checkout through Omarchy.

```sh
omarchy plugin update community.nextcloud-calendar
```

To return to the stock clock and uninstall the plugin, run the following commands.

```sh
omarchy plugin disable community.nextcloud-calendar
omarchy plugin remove community.nextcloud-calendar
```

To disconnect the account, revoke **Omarchy Nextcloud Calendar** under your Nextcloud **Personal settings → Security**. You can also delete the matching **Omarchy Nextcloud Calendar** entry from your desktop keyring.

## Troubleshooting

- **“Set the serverUrl widget setting”** — Run the `omarchy bar set` command above after enabling the plugin.
- **“Couldn’t reach Nextcloud”** — Open the configured address from the same desktop and check its certificate. For a private certificate authority, the Python client needs the CA in the system trust store.
- **“Unlock your desktop keyring”** — Unlock the Secret Service keyring in your desktop session, then click refresh.
- **“Couldn’t load calendar data”** — Check that the dependencies are available with `python3 -c 'import icalendar'` and `command -v secret-tool`. Verify the setting with `omarchy bar get community.nextcloud-calendar serverUrl`.

The clock and month grid are adapted from [Omarchy](https://github.com/omacom/omarchy). See the [MIT license](LICENSE).
