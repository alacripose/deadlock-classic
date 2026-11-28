import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import __version__, catalog, config, csdk, package, payload, steam
from .errors import Refusal


def emit(body):
    print(json.dumps(body, indent=2, ensure_ascii=False, default=str))


def doctor(args):
    body = {
        "ok": True,
        "version": __version__,
        "config": str(config.config_path(args.config)) if config.config_path(args.config) else None,
        "steam_roots": [str(path) for path in steam.roots()],
        "libraries": [],
        "app": None,
        "game": None,
        "inventory": None,
        "csdk": None,
        "steamcmd": None,
        "refusals": [],
    }
    libraries = []
    for root in steam.roots():
        for library in steam.libraries(root):
            if library not in libraries:
                libraries.append(library)
    body["libraries"] = [str(path) for path in libraries]
    body["app"] = steam.app(libraries)
    game = Path(args.game) if args.game else Path(body["app"]["game"]) if body["app"] else None
    body["game"] = str(game) if game else None
    if game:
        try:
            body["inventory"] = steam.inventory(game)
        except Refusal as error:
            body["inventory"] = error.as_dict()
            body["refusals"].append(error.as_dict())
    else:
        body["refusals"].append({"code": "app-absent", "message": "Deadlock app 1422450 was not found"})
    try:
        found = csdk.find(args.csdk)
        body["csdk"] = {key: str(value) for key, value in found.items()}
    except Refusal as error:
        body["csdk"] = error.as_dict()
        body["refusals"].append(error.as_dict())
    found = steam.find_steamcmd()
    body["steamcmd"] = str(found) if found else None
    body["ok"] = not body["refusals"]
    emit(body)
    if args.strict and body["refusals"]:
        return 2
    return 0


def steam_command(args):
    if args.steam_command == "open":
        emit({"ok": True, "url": steam.open_install_page()})
        return 0
    if args.steam_command == "inventory":
        game = Path(args.game) if args.game else None
        if game is None:
            app = steam.app([path for root in steam.roots() for path in steam.libraries(root)])
            if not app:
                raise Refusal("app-absent", "Deadlock app 1422450 was not found")
            game = Path(app["game"])
        emit({"ok": True, "game": str(game), "inventory": steam.inventory(game)})
        return 0
    game = Path(args.game) if args.game else None
    if game is None:
        app = steam.app([path for root in steam.roots() for path in steam.libraries(root)])
        if not app:
            raise Refusal("app-absent", "Deadlock app 1422450 was not found")
        game = Path(app["game"])
    command = steam.plan(game, args.login, args.steamcmd)
    emit({
        "ok": True,
        "game": str(game),
        "plan": command,
        "install_url": steam.install_url(),
        "note": "SteamCMD asks for the password in its own console. The tool does not store it.",
    })
    return 0


def catalog_command(args):
    if args.catalog_command == "check":
        data = catalog.load(args.path, require_content=args.require_content)
        emit({
            "ok": True,
            "path": str(args.path),
            "heroes": len(data.get("heroes", [])),
            "items": len(data.get("items", [])),
            "balance": len(data.get("balance", {})),
            "lanes": data.get("lanes"),
            "fingerprint": catalog.fingerprint(data),
        })
        return 0
    if args.catalog_command == "fingerprint":
        data = catalog.load(args.path)
        emit({"ok": True, "path": str(args.path), "fingerprint": catalog.fingerprint(data)})
        return 0
    left = catalog.load(args.left)
    right = catalog.load(args.right)
    emit({"ok": True, "left": str(args.left), "right": str(args.right), "diff": catalog.diff(left, right)})
    return 0


def payload_command(args):
    data = payload.load(args.path, verify=not args.fast)
    emit({"ok": True, "payload": payload.summary(data)})
    return 0


def stage_command(args):
    data = payload.load(args.path)
    addon = args.addon or data["manifest"]["addon"]
    found = csdk.find(args.csdk)
    result = csdk.stage(found, addon, data, catalog_path=args.catalog, replace=args.replace)
    emit({"ok": True, "addon": addon, "csdk": str(found["root"]), "result": result})
    return 0


def compile_command(args):
    found = csdk.find(args.csdk)
    result = csdk.compile(found, args.addon, timeout=args.timeout)
    emit({"ok": True, "addon": args.addon, "csdk": str(found["root"]), "result": result})
    return 0


def install_command(args):
    found = csdk.find(args.csdk)
    result = csdk.install(found, args.strip, args.addon, replace=not args.no_replace)
    emit({"ok": True, "addon": args.addon, "strip": str(args.strip), "result": result})
    return 0


def package_command(args):
    if args.package_command == "tool":
        result = package.build_tool(args.dest)
        emit({"ok": True, "package": result})
        return 0
    data = payload.load(args.payload)
    if not args.catalog:
        raise Refusal("catalog-required", "an addon package needs a catalog")
    result = package.build_addon(args.dest, data, args.catalog)
    emit({"ok": True, "package": result})
    return 0


def ui_command(args):
    from .ui import run
    run(args.config)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="deadlock-classic")
    parser.add_argument("--config")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    doctor_parser = sub.add_parser("doctor")
    doctor_parser.add_argument("--game")
    doctor_parser.add_argument("--csdk")
    doctor_parser.add_argument("--strict", action="store_true")
    doctor_parser.set_defaults(func=doctor)

    steam_parser = sub.add_parser("steam")
    steam_sub = steam_parser.add_subparsers(dest="steam_command", required=True)
    plan_parser = steam_sub.add_parser("plan")
    plan_parser.add_argument("--game")
    plan_parser.add_argument("--login", required=True)
    plan_parser.add_argument("--steamcmd")
    plan_parser.set_defaults(func=steam_command)
    inventory_parser = steam_sub.add_parser("inventory")
    inventory_parser.add_argument("--game")
    inventory_parser.set_defaults(func=steam_command)
    open_parser = steam_sub.add_parser("open")
    open_parser.set_defaults(func=steam_command)

    catalog_parser = sub.add_parser("catalog")
    catalog_sub = catalog_parser.add_subparsers(dest="catalog_command", required=True)
    check_parser = catalog_sub.add_parser("check")
    check_parser.add_argument("path")
    check_parser.add_argument("--require-content", action="store_true")
    check_parser.set_defaults(func=catalog_command)
    fingerprint_parser = catalog_sub.add_parser("fingerprint")
    fingerprint_parser.add_argument("path")
    fingerprint_parser.set_defaults(func=catalog_command)
    diff_parser = catalog_sub.add_parser("diff")
    diff_parser.add_argument("left")
    diff_parser.add_argument("right")
    diff_parser.set_defaults(func=catalog_command)

    payload_parser = sub.add_parser("payload")
    payload_sub = payload_parser.add_subparsers(dest="payload_command", required=True)
    payload_check = payload_sub.add_parser("check")
    payload_check.add_argument("path")
    payload_check.add_argument("--fast", action="store_true")
    payload_check.set_defaults(func=payload_command)

    stage_parser = sub.add_parser("stage")
    stage_parser.add_argument("--payload", required=True)
    stage_parser.add_argument("--catalog")
    stage_parser.add_argument("--csdk")
    stage_parser.add_argument("--addon")
    stage_parser.add_argument("--replace", action="store_true")
    stage_parser.set_defaults(func=stage_command)

    compile_parser = sub.add_parser("compile")
    compile_parser.add_argument("--csdk")
    compile_parser.add_argument("--addon", default="deadlock_classic")
    compile_parser.add_argument("--timeout", type=int, default=900)
    compile_parser.set_defaults(func=compile_command)

    install_parser = sub.add_parser("install")
    install_parser.add_argument("--strip", required=True)
    install_parser.add_argument("--csdk")
    install_parser.add_argument("--addon", default="deadlock_classic")
    install_parser.add_argument("--no-replace", action="store_true")
    install_parser.set_defaults(func=install_command)

    package_parser = sub.add_parser("package")
    package_sub = package_parser.add_subparsers(dest="package_command", required=True)
    tool_parser = package_sub.add_parser("tool")
    tool_parser.add_argument("--dest", default="dist")
    tool_parser.set_defaults(func=package_command)
    addon_parser = package_sub.add_parser("addon")
    addon_parser.add_argument("--payload", required=True)
    addon_parser.add_argument("--catalog")
    addon_parser.add_argument("--dest", default="dist")
    addon_parser.set_defaults(func=package_command)

    ui_parser = sub.add_parser("ui")
    ui_parser.set_defaults(func=ui_command)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Refusal as error:
        emit({"ok": False, "refusal": error.as_dict()})
        return 2
    except subprocess.TimeoutExpired as error:
        emit({"ok": False, "error": "timeout", "message": str(error)})
        return 1
    except (OSError, ValueError) as error:
        emit({"ok": False, "error": type(error).__name__, "message": str(error)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
