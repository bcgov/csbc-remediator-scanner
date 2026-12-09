"""Command line: run a task to the end, show a stored one, or serve the local operator page."""

import argparse
import logging
import os
from pathlib import Path
import sys

from .cli_record_proxy import _proxy_binary_path, _run_proxy_binary, record_proxy  # noqa: F401
from .cli_run import create_task, run, run_to_completion  # noqa: F401  (create_task: used by runtime.ui)
from .cli_show import parent_map, show, tree  # noqa: F401  (parent_map: used by runtime.ui)
from .contracts import FIXTURES, PLANNERS, RuntimeFault
from .store import Store


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m runtime",
                                     description="CSBC synthetic-only dual-graph runtime")
    commands = parser.add_subparsers(dest="command", required=True)
    default_dir = Path(__file__).resolve().parents[1] / "ops" / "runtime"
    run_parser = commands.add_parser("run", help="create a task and run it to the end")
    run_parser.add_argument("--goal", required=True)
    run_parser.add_argument("--planner", choices=PLANNERS, default="demo")
    run_parser.add_argument("--consent-copilot", action="store_true",
                            help="allow the goal and graph to be sent to GitHub Copilot")
    run_parser.add_argument("--fixture", choices=FIXTURES, default="access-control-gap")
    run_parser.add_argument("--lab-container", default=None, metavar="NAME",
                            help="attach scan_nmap/scan_zap to this synthetic lab container, "
                                 "instead of running the fixture tools")
    show_parser = commands.add_parser("show", help="print a stored task")
    show_parser.add_argument("--task")
    serve_parser = commands.add_parser(
        "serve", help="serve the local operator page (127.0.0.1 only, token-protected)")
    serve_parser.add_argument("--port", type=int, default=0, help="TCP port, or 0 for a random free port")
    serve_parser.add_argument("--dev", action="store_true",
                              help="enable the /api/dev/ routes behind the 99 DEV tab")
    record_proxy_parser = commands.add_parser(
        "record-proxy", help="record HTTP exchanges between the toolbox proxy and the synthetic lab")
    record_proxy_parser.add_argument(
        "--lab-container", required=True, metavar="NAME",
        help="label for the output directory; the proxy target stays pinned to the synthetic "
             "lab host and port, never this value")
    record_proxy_parser.add_argument("--port", type=int, default=0,
                                     help="TCP port to bind, or 0 for a random free port")
    record_proxy_parser.add_argument("--max-seconds", type=int, default=600,
                                     help="stop recording after this many seconds, or on SIGINT/Ctrl-C")
    for sub in (run_parser, show_parser, serve_parser, record_proxy_parser):
        sub.add_argument("--data-dir", type=Path, default=default_dir)
    args = parser.parse_args(argv)
    if os.name != "posix":
        parser.error("Run inside WSL or Linux; private POSIX storage is required.")
    if args.command == "run" and args.planner == "copilot" and not args.consent_copilot:
        parser.error("The copilot planner sends task data to GitHub Copilot; add --consent-copilot.")
    if args.command == "serve":
        from .ui import serve  # imported lazily: the CLI run/show path never needs the server.
        return serve(args.data_dir, args.port, args.dev)
    if args.command == "record-proxy":
        return record_proxy(args)
    try:
        store = Store(args.data_dir)
    except RuntimeFault as error:
        parser.exit(2, f"error: {error}\n")
    try:
        if args.command == "run":
            return run(store, args)
        tasks = [store.task(args.task)] if args.task else store.tasks()
        if not tasks:
            print("No tasks in this data directory.")
            return 1
        show(store, tasks[0]["id"])
        return 0
    except RuntimeFault as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    finally:
        store.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    sys.exit(main())
