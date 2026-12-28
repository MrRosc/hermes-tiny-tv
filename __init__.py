"""Hermes Tiny TV. Local status only. No agent tools, message edits or network access."""

import threading
from hermes_sdk import CommandContext, HookContext, Plugin, SetupContext, tool, turn
from hermes_sdk.hooks import ToolFinished, ToolStarted, TurnEnded, TurnInput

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


def _bell(ctx: CommandContext, action: str) -> str:
    denied = "TV bell commands are available only in the configured owner's Telegram DM."
    if ctx.platform != "telegram":
        return denied
    try:
        origin = ctx.session.origin
    except RuntimeError:
        return denied
    with _lock:
        output = _outputs.get(id(ctx.services))
    if (output is None or origin is None or origin.platform != "telegram"
            or origin.chat_type != "dm" or str(origin.chat_id) != str(origin.user_id)
            or output.activity.senders != {str(origin.user_id)}):
        return denied
    return output.bell_command(action)


@plugin.command("tvbell", "Show or toggle scheduled report alerts on the TV",
                args_hint="[on|off]", busy_policy="dispatch")
def tvbell(ctx: CommandContext, raw_args: str) -> str:
    action = raw_args.strip().lower()
    if action not in ("", "on", "off"):
        return "Use /tvbell, /tvbell on or /tvbell off."
    return _bell(ctx, action)


@plugin.command("tvseen", "Clear the TV bell for reports already observed", busy_policy="dispatch")
def tvseen(ctx: CommandContext, raw_args: str) -> str:
    if raw_args.strip():
        return "Use /tvseen with no arguments."
    return _bell(ctx, "seen")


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
