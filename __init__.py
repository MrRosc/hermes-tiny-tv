"""Hermes Tiny TV. No agent tools, outbound network client or Telegram credentials."""

import re
import threading
from hermes_sdk import CommandContext, HookContext, Plugin, SetupContext, gateway, tool, turn
from hermes_sdk.hooks import Inbound, RewriteText, ToolFinished, ToolStarted, TurnEnded, TurnInput
from hermes_sdk.services import Choice

from .hermes_tiny_tv.bell import _digest

from .hermes_tiny_tv.events import Activity, Output, allowed_senders

plugin = Plugin()
_lock = threading.Lock()
_outputs = {}


@plugin.setup
def setup(ctx: SetupContext):
    services = ctx.services
    if services.process_role != "gateway":
        return
    senders = services.settings.get("allowed_senders", [])
    if not allowed_senders(senders):
        return
    output = Output(services.data_dir, senders, services.profile_home)
    key = id(services)

    def cleanup():
        with _lock:
            _outputs.pop(key, None)
        output.close()

    ctx.on_cleanup(cleanup)
    with _lock:
        _outputs[key] = output


_DENIED = "TV bell commands are available only in the configured owner's Telegram DM."
_NO_CHANGE = "Nothing cleared. Reply to a pending report with /tvseen or try again when idle."
_PAGE = 5


def _owner(ctx):
    if ctx.platform != "telegram":
        return None
    try:
        origin = ctx.session.origin
    except RuntimeError:
        return None
    with _lock:
        output = _outputs.get(id(ctx.services))
    if (output is None or output.bell is None or origin is None or origin.platform != "telegram"
            or origin.chat_type != "dm" or str(origin.chat_id) != str(origin.user_id)
            or output.activity.senders != {str(origin.user_id)}):
        return None
    return output


@plugin.on(gateway.before_dispatch)
def route_reply(ctx: HookContext, event: Inbound) -> RewriteText | None:
    """Carry a target through command parsing. This hook runs BEFORE authorization.

    Never acknowledge, open a file, store input or post a response here. The
    reference identifies a message only. It grants no authority to act on it.
    """
    if event.reply_ref is None or not re.fullmatch(r"[1-9][0-9]{0,19}", str(event.reply_ref)):
        return None
    cmd = event.text.strip()
    if not re.fullmatch(r"/tvseen(?:@[A-Za-z0-9_]{1,32})?", cmd, re.ASCII | re.IGNORECASE):
        return None
    src = event.source_view
    user = str(src.get("user_id"))
    if (src.get("platform") != "telegram" or src.get("chat_type") != "dm"
            or str(src.get("chat_id")) != user):
        return None
    with _lock:
        output = _outputs.get(id(ctx.services))
    if output is None or output.bell is None or output.activity.senders != {user}:
        return None
    token = _digest(f"telegram:{user}:{event.reply_ref}")
    return RewriteText(f"{cmd} ref-{token}")


@plugin.command("tvbell", "Check or configure TV notifications",
                args_hint="[on|off]", busy_policy="dispatch")
def tvbell(ctx: CommandContext, raw_args: str) -> str:
    action = raw_args.strip().lower()
    if action not in ("", "on", "off"):
        return "Use /tvbell, /tvbell on or /tvbell off."
    output = _owner(ctx)
    return output.bell_command(action) if output else _DENIED


def _pick(ctx, output, items):
    # Freeze the order while the card is visible. Never reuse an ordinal to
    # resolve a selection against a later index.
    start = 0
    while output.idle_for_picker():
        page = items[start:start + _PAGE]
        options = [Choice(key, name) for key, name in page]
        if start:
            options.append(Choice("newer", "Newer messages"))
        if start + _PAGE < len(items):
            options.append(Choice("older", "Older messages"))
        options.append(Choice("cancel", "Cancel"))
        try:
            selected = ctx.ask_choice("Which report message have you read? Newest first. Times are in UTC.", options)
        except (RuntimeError, OSError):
            return _NO_CHANGE
        if not selected or selected == "cancel" or _owner(ctx) is not output:
            return _NO_CHANGE
        if selected == "older" and start + _PAGE < len(items):
            start += _PAGE
        elif selected == "newer" and start:
            start -= _PAGE
        elif any(selected == key for key, _ in page):
            return output.bell_command("one", selected)
        else:
            return _NO_CHANGE
    return _NO_CHANGE


@plugin.command("tvseen", "Choose one report or reply to it", busy_policy="dispatch")
def tvseen(ctx: CommandContext, raw_args: str) -> str:
    output = _owner(ctx)
    if output is None:
        return _DENIED
    args = raw_args.strip()
    if args:
        if not re.fullmatch(r"ref-[a-f0-9]{64}", args):
            return "Reply to a report with /tvseen or send /tvseen without arguments."
        return output.bell_command("one", args[4:])
    if not output.idle_for_picker() or not output.picker.acquire(blocking=False):
        return _NO_CHANGE
    try:
        items = output.bell.choices()
        if not items:
            return "No selectable messages. " + output.bell_command("")
        return _pick(ctx, output, items)
    finally:
        output.picker.release()


@plugin.command("tvseen_all", "Clear ALL tracked TV notifications", busy_policy="dispatch")
def tvseen_all(ctx: CommandContext, raw_args: str) -> str:
    if raw_args.strip():
        return "Use /tvseen_all with no arguments."
    output = _owner(ctx)
    return output.bell_command("all") if output else _DENIED


def _notify(ctx, callback, event, **options):
    # Each SDK activation binds its own Services instance to all calls.
    with _lock:
        output = _outputs.get(id(ctx.services))
    if output is not None:
        output.update(callback, event, **options)


@plugin.on(turn.before_start)
def begin(ctx: HookContext, event: TurnInput) -> None:
    _notify(ctx, Activity.begin, event)


@plugin.on(tool.started)
def started(ctx: HookContext, event: ToolStarted) -> None:
    _notify(ctx, Activity.tool, event, started=True)


@plugin.on(tool.finished)
def finished(ctx: HookContext, event: ToolFinished) -> None:
    _notify(ctx, Activity.tool, event, started=False)


@plugin.on(turn.end)
def end(ctx: HookContext, event: TurnEnded) -> None:
    _notify(ctx, Activity.end, event)
