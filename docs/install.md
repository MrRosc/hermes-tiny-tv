# Hermes Tiny TV · First installation

**Version 0.1.0-alpha.7** · For a new Hermes test profile

The **plugin** runs on the Hermes gateway computer. The **viewer** runs on the computer connected to the display. A desktop window can show the same frames without a TV.

| What you want to try | Where to start |
| --- | --- |
| The 18-second demo without Hermes | Open the folder containing `plugin.yaml` and `client/` and follow [Try the 18-second demo](../README.md#try-the-18-second-demo). |
| Install the plugin and check the configuration | Follow steps 1–3 on a Linux test system with Hermes Agent 1.1.1 and Git. |
| See a real Telegram request | Continue with steps 4–5 using your own test bot. |

The **alpha.7 R2** offline bundle passed installation in two fresh Linux profiles, one using `in_process` and one using `host`. Both tests used simulated Telegram events. See the [verification record](verification.md#alpha7-r2-results) for the separate live Telegram and display tests.

## 1. Create a test profile

Use a separate test installation or account with no production gateway running. A named profile can still read some default logins. If `tinytest` already exists, choose another name and substitute it throughout this guide.

```sh
hermes profile create tinytest --no-alias --no-credentials --no-skills
```

Keep `-p tinytest` on every subsequent Hermes command. You can complete the installation checks without a Telegram token.

## 2. Install from one source

**If you came from GitHub**, go to [option B](#option-b-from-github). The repository root contains `client/`, `plugin.yaml` and `INSTALL_FOR_AI.md`. The GitHub source ZIP uses the same layout. No offline kit is required.

**If you have the alpha.7 R2 offline kit**, use option A. Keep its `viewer/docs/install.md` open throughout. The copy inside the bundle was written before the final checksum and commit were available.

Both revisions contain identical plugin and viewer code. The GitHub revision includes five updated documentation files.

### Option A · Local Git bundle

Copy the **gateway** folder from the test kit to the Linux test computer. If you received only the bundle, put it in a new folder. Open a shell in the folder containing the bundle. Use a path without spaces or URL punctuation.

```sh
sha256sum Hermes-Tiny-TV-0.1.0-alpha.7.bundle
```

Continue only if the checksum is `acfb64dd9a8efbc2ff2ac13cf5513ab993da6263b86d29d2f4a1607e3054ba8d`.

```sh
git clone --branch main ./Hermes-Tiny-TV-0.1.0-alpha.7.bundle hermes-tiny-tv
hermes -p tinytest plugins install "file://$PWD/hermes-tiny-tv" --ref dec342632891dcb4a5f60270b740a082d11dacd0 --no-enable
```

Hermes may warn about the local file URL. Confirm the checkout is the one you just created. Keep that folder in place for the test. Skip option B.

### Option B from GitHub

Run this command on the Linux machine with Hermes and GitHub access. It selects the tested revision even if the default branch has moved. Keep credentials out of the command.

```sh
hermes -p tinytest plugins install MrRosc/hermes-tiny-tv --ref 09c8ecec963a778e19f0eaf4fbc06efe67f055a8 --no-enable
```

For either route, decline any offer to edit settings interactively and follow step 3. If the security scan blocks installation, stop and review the findings. The extracted viewer ZIP alone cannot serve as a Git source.

## 3. Enable the plugin and authorize one sender

For the default installation, go straight to the enable command. To test the separate plugin host instead, first run `hermes -p tinytest config set plugins.isolation host` in this disposable profile. That setting applies to every plugin in the profile.

```sh
hermes -p tinytest plugins enable hermes-tiny-tv
hermes -p tinytest plugins list --user --json
```

Find a row with name `hermes-tiny-tv`, version `0.1.0-alpha.7` and status `enabled`. With no allowed sender the plugin stays quiet. No status file is expected yet.

Replace `YOUR_NUMERIC_TELEGRAM_ID` with your own numeric Telegram user ID. Keep the brackets and quotes. This replaces the whole list in the test profile. The bot has its own separate access controls.

```sh
hermes -p tinytest config set plugins.entries.hermes-tiny-tv.settings.allowed_senders '["YOUR_NUMERIC_TELEGRAM_ID"]'
hermes -p tinytest config get plugins.entries.hermes-tiny-tv.settings.allowed_senders --json
```

Check that the result contains just your ID in a one-item list. Keep the result private. The literal placeholder leaves output disabled.

**Installation checkpoint** · If the plugin is enabled and the list is correct, the CLI setup is complete. The next steps check your actual gateway and viewer.

## 4. Start a separate Telegram test gateway

Use a dedicated bot token and a configured model. If needed, run `hermes -p tinytest setup` for the model and `hermes -p tinytest gateway setup` for messaging. Follow the [Telegram guide](https://hermesagent.com/docs/user-guide/messaging/telegram) and enter secrets only in setup prompts. Avoid using a bot token that another gateway already handles.

If setup already started this test gateway, leave it running. Otherwise start it in the foreground and keep this terminal open.

```sh
hermes -p tinytest gateway run
```

With the default profile layout, look for `~/.hermes/profiles/tinytest/plugin-data/hermes-tiny-tv/status.json`. For a custom Hermes root or container, use the path visible to the computer or SSH account reading it.

## 5. Check the viewer

Open a terminal in the folder containing `client` and `plugin.yaml` on the display computer. Use the repository root for a checkout or extracted source ZIP. In the offline kit, use the **viewer** folder. Use Python 3.11 or newer with Tk. Install the desktop requirements once.

```sh
python -m pip install -r client/requirements-preview.txt
python -m client --check
```

The offline check prints 12 rows. Start one of the following viewers.

**Same Linux computer and account as the gateway**

```sh
python -m client --status "$HOME/.hermes/profiles/tinytest/plugin-data/hermes-tiny-tv/status.json"
```

**Windows computer with an existing SSH connection**

Replace `my-server` with your trusted, noninteractive SSH alias. The remote account needs Python 3.10 or newer as `python3` and read access to the status file. Use the path visible to that account, starting with `/` or `~/` and ending with `/plugin-data/hermes-tiny-tv/status.json`. Quote a path starting with `~/` so the remote account resolves it.

```powershell
python -m client --ssh my-server --status '~/.hermes/profiles/tinytest/plugin-data/hermes-tiny-tv/status.json'
```

| What you see | What to check |
| --- | --- |
| **Live** in the window title and **STANDBY** on the display | The viewer is receiving a fresh status. In idle mode the writer refreshes about every four seconds. |
| **Offline** and **STANDBY** | The file is missing, invalid or at least 13 seconds old. Check the gateway, profile path, sender list, read permissions and clocks. |
| **Live** but no activity on a request | Send a request from the configured account to the correct test bot. Tool captions depend on what Hermes actually does. |

Try a normal request. Look for THINKING and a return to STANDBY. For the optional bell, follow **Check one scheduled report** in `docs/verification.md`. Opening Telegram leaves the count unchanged. Reply to one report with `/tvseen` or use `/tvseen_all` after reviewing all pending reports.

For an already configured USB display, close the desktop viewer and follow `docs/hardware.md`. Install `client/requirements.txt` and add `--port COM12` to the live viewer command, replacing COM12 with the actual port.

## Telegram command menu

In your private chat with the bot, open **Menu** and look for `/tvseen`. On an alpha.7 gateway, tap it while idle to choose one pending message. On alpha.6 or earlier the same command clears everything. Check the installed version first. To check the count without clearing it, use `/tvbell`.

Hermes Agent 1.1.1 lists up to 60 commands by default. If the menu fills up, pin the bot's reply to `/tvbell on` and tap the highlighted `/tvseen` there. This shortcut needs no configuration change.

The example leaves `/tvseen_all` out of the priority list to reduce the risk of an accidental full clear. If you manage the test bot, you can give the other two commands [priority in Hermes](https://hermesagent.com/docs/user-guide/messaging/telegram). Merge the following settings into the test profile's `config.yaml`. Keep existing keys and priority entries. If you already use a custom priority mode, review its ordering before changing it.

```yaml
platforms:
  telegram:
    extra:
      command_menu:
        priority_mode: prepend
        priority: [tvseen, tvbell]
```

Check **Menu** after the test gateway next starts with the plugin enabled. This changes the bot's menu for other users too and may push two commands out of view. The plugin still accepts bell commands only from the configured account in a private chat. To undo the menu change, restore the previous settings before the next planned start.

## Stop the test

Close the viewer. If you started a foreground test gateway, stop that process with Ctrl+C. To disable this plugin for future test runs, use the same test profile.

```sh
hermes -p tinytest plugins disable hermes-tiny-tv
```

This leaves the test profile and its files in place. Keep account details, credentials, personal pictures and local paths out of shared reports.

[Hermes profiles](https://hermesagent.com/docs/user-guide/profiles) · [Plugin installation](https://hermesagent.com/docs/user-guide/features/plugins) · [SDK guide](https://hermesagent.com/docs/developer-guide/plugins/sdk-guide)
