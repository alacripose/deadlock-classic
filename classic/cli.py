import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import __version__, botfleet, bots, catalog, civilian, comeback, config, csdk, data, devkit, diff, localization, match, matchstream, package, panorama, payload, session, signing, steam, vpk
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
    body = payload.load(args.path, check=not args.fast)
    emit({"ok": True, "payload": payload.summary(body)})
    return 0


def payload_verify_command(args):
    emit({"ok": True, "verify": payload.verify(args.path, vpk=args.vpk)})
    return 0


def data_command(args):
    result = data.migrate(args.kind, args.template, args.reference, args.out)
    emit({"ok": True, "data": result})
    return 0


def comeback_command(args):
    result = comeback.check(args.source, args.dll)
    emit({"ok": True, "comeback": result})
    return 0


def diff_command(args):
    result = diff.build(args.old, args.current, args.localization)
    target = Path(args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(diff.script(result["abilities"], result["items"], result.get("components")), encoding="utf-8")
    emit(
        {
            "ok": True,
            "diff": {
                "abilities": len(result["abilities"]),
                "items": len(result["items"]),
                "changed_values": result["changed_values"],
                "component_classes": len(result.get("components", {}).get("classes", {}).get("abilities", {}))
                + len(result.get("components", {}).get("classes", {}).get("items", {})),
                "target": str(target),
                "bytes": target.stat().st_size,
            },
        }
    )
    return 0


def localization_command(args):
    found = csdk.find(args.csdk)
    target = Path(found["root"]) / "game" / "citadel_addons" / args.addon / "resource" / "localization"
    if args.stock:
        result = localization.stage_targeted(args.reference, args.stock, target, args.target)
    else:
        result = localization.stage(args.reference, target)
    emit({"ok": True, "addon": args.addon, "localization": result})
    return 0


def panorama_command(args):
    found = csdk.find(args.csdk)
    result = panorama.inject(args.vpk, found["root"], args.addon, tool=args.s2v)
    emit({"ok": True, "panorama": result})
    return 0


def stage_command(args):
    body = payload.load(args.payload)
    addon = args.addon or body["manifest"]["addon"]
    found = csdk.find(args.csdk)
    result = csdk.stage(found, addon, body, catalog_path=args.catalog, replace=args.replace)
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


def install_vpk_command(args):
    result = vpk.install(args.vpk, args.game, name=args.name, replace=args.replace)
    emit({"ok": True, "result": result})
    return 0


def package_command(args):
    if args.package_command == "tool":
        result = package.build_tool(args.dest)
        emit({"ok": True, "package": result})
        return 0
    if args.package_command == "vpk":
        result = vpk.create(args.input, args.dest, name=args.name, tool=args.s2v, replace=args.replace)
        emit({"ok": True, "package": result})
        return 0
    data = payload.load(args.payload)
    if not args.catalog:
        raise Refusal("catalog-required", "an addon package needs a catalog")
    result = package.build_addon(args.dest, data, args.catalog)
    emit({"ok": True, "package": result})
    return 0


def civilian_command(args):
    root = args.root or botfleet.ROOT
    if args.civilian_command == "seed":
        emit({"ok": True, "civilian": civilian.seed(root, args.resident, args.hero, args.localization,
                                                       body_id=args.body, match_id=args.match, title=args.title)})
        return 0
    if args.civilian_command == "talk":
        emit({"ok": True, "civilian": civilian.learn(root, args.resident, args.speaker, args.text,
                                                       match_id=args.match)})
        return 0
    if args.civilian_command == "status":
        emit({"ok": True, "civilian": civilian.status(root, args.resident)})
        return 0
    if args.civilian_command == "recall":
        emit({"ok": True, "civilian": civilian.recall(root, args.resident, kind=args.kind,
                                                       query=args.query, limit=args.limit)})
        return 0
    if args.civilian_command == "reconcile":
        emit({"ok": True, "civilian": civilian.reconcile(root, args.resident,
                                                           reference=args.localization, apply=args.apply)})
        return 0
    return 1


def bots_command(args):
    if args.bots_command == "plan":
        root = args.root or args.csdk or args.strip
        emit({"ok": True, "plan": bots.plan(root, count=args.count, out=args.out, prefix=args.prefix,
                                             group=args.group, map_name=args.map, extra=args.arg,
                                             net_base=args.net_base)})
        return 0
    if args.bots_command == "up":
        root = args.root or args.csdk or args.strip
        emit({"ok": True, "fleet": bots.up(root, count=args.count, out=args.out, prefix=args.prefix,
                                            group=args.group, map_name=args.map, extra=args.arg,
                                            wait_s=args.wait, net_base=args.net_base, host=args.host,
                                            allow_local_dev=args.allow_local_dev)})
        return 0
    if args.bots_command == "request":
        emit({"ok": True, "match": bots.request(args.origin, args.manifest, args.trust, token=args.token)})
        return 0
    if args.bots_command == "host":
        report = botfleet.host_report(root=args.root, client=args.client)
        emit({"ok": report["ok"], "host": report})
        return 0 if report["ok"] else 2
    if args.bots_command == "assign":
        manifest = match.load(args.manifest)
        verified = match.verify(manifest, args.trust)
        body = botfleet.assignment(manifest, args.client, root=args.root, base_display=args.display,
                                   net_base=args.net_base or 28001)
        body["verified"] = verified
        body["materialised"] = botfleet.materialise(body["slots"], localization_reference=args.localization,
                                                    root=args.root, match_id=manifest.get("match_id"))
        emit({"ok": True, "assignment": body})
        return 0
    if args.bots_command in ("status", "report"):
        emit({"ok": True, "report": bots.report(args.out)})
        return 0
    if args.bots_command == "command":
        emit({"ok": True, "command": bots.command(args.bot, args.text, args.out)})
        return 0
    if args.bots_command == "down":
        emit({"ok": True, "stop": bots.down(args.bot, args.out)})
        return 0
    if args.bots_command == "serve":
        server, body = bots.serve(port=args.port, out=args.out, background=True,
                                   trust=args.trust, client=args.client, root=args.root,
                                   localization_reference=args.localization, receipts=args.out)
        tunnel = None
        if args.tunnel:
            tunnel = bots.tunnel(port=args.port, binary=args.tunnel_binary, out=args.out)
        emit({"ok": True, "serving": f"http://127.0.0.1:{args.port}/", "tunnel": tunnel,
              "match_endpoint": bool(args.trust and args.client), "report": body})
        try:
            bots.wait()
        finally:
            server.shutdown()
        return 0
    if args.bots_command == "tunnel":
        emit({"ok": True, "tunnel": bots.tunnel(port=args.port, binary=args.tunnel_binary,
                                                  timeout_s=args.timeout, out=args.out)})
        return 0
    if args.bots_command == "probe":
        result = bots.probe(port=args.port, out=args.out)
        emit(result)
        return 0 if result["ok"] else 1
    return 1


def session_command(args):
    if args.session_command == "host":
        session.host(port=args.port, out=args.out, store=args.store, localization=args.localization,
                     trust=args.trust, map_name=args.map, server_host=args.server_host,
                     server_port=args.server_port, tunnel=args.tunnel, cloudflared=args.cloudflared,
                     host_address=args.host_address, relay_port=args.relay_port)
        return 0
    if args.session_command == "join":
        dialogue = []
        for item in args.say or []:
            if "=" in item:
                speaker, text = item.split("=", 1)
            else:
                speaker, text = "player", item
            dialogue.append((speaker, text))
        result = session.join(args.origin, args.manifest, args.trust, args.game, out=args.out,
                              name=args.name, server_port=args.server_port, map_name=args.map,
                              dialogue=dialogue, connect_address=args.connect, relay_port=args.relay_port)
        emit({"ok": result["ok"], "join": result})
        return 0 if result["ok"] else 1
    if args.session_command == "serve":
        result = session.serve(args.game, port=args.server_port, map_name=args.map,
                               out=args.out, timeout_s=args.timeout)
        emit({"ok": True, "server": result})
        return 0
    if args.session_command == "connect":
        result = session.connect(args.origin, args.session, args.game, relay_port=args.relay_port,
                                 name=args.name, out=args.out, connect_timeout=args.timeout,
                                 dry_run=args.dry_run, client_netcon=args.client_netcon)
        emit({"ok": result["ok"], "connect": result})
        return 0 if result["ok"] else 1
    if args.session_command == "status":
        emit({"ok": True, "session": session.status(args.out)})
        return 0
    return 1


def match_command(args):
    if args.match_command == "keygen":
        emit({"ok": True, "key": signing.keygen(args.private, args.public)})
        return 0
    if args.match_command == "trust":
        signers = {}
        for item in args.signer:
            try:
                name, path = item.split("=", 1)
            except ValueError as error:
                raise Refusal("signer-format", f"expected name=path, got {item}") from error
            signers[name] = Path(path).read_text(encoding="utf-8")
        emit({"ok": True, "trust": signing.trust_write(args.out, signers)})
        return 0
    if args.match_command == "build":
        residents = []
        for item in args.resident:
            parts = dict(piece.split("=", 1) for piece in item.split(",") if "=" in piece)
            residents.append({"resident_id": parts.get("id"), "hero": parts.get("hero"),
                              "body_id": parts.get("body", "debian-wine"),
                              "persistent": parts.get("persistent", "true").lower() != "false"})
        manifest = match.build(args.id, {"name": args.addon}, {"role": "debian", "origin": args.origin},
                               residents, {"account_id": args.player}, ttl_s=args.ttl)
        emit({"ok": True, "manifest": manifest, "saved": match.save(manifest, args.out)})
        return 0
    if args.match_command == "sign":
        manifest = match.load(args.manifest)
        public = Path(args.public).read_text(encoding="utf-8")
        match.sign(manifest, args.signer, args.key, public)
        manifest["identity"] = match.identity(manifest)
        emit({"ok": True, "saved": match.save(manifest, args.manifest),
              "signers": [row["signer"] for row in manifest["signatures"]]})
        return 0
    if args.match_command == "verify":
        emit({"ok": True, "verify": match.verify(match.load(args.manifest), args.trust)})
        return 0
    return 1


def matchmaker_command(args):
    if args.matchmaker_command == "build":
        teams = []
        for item in args.team or []:
            name, _, size = item.partition("=")
            teams.append({"name": name.strip(),
                          "size": int(size) if size.strip().isdigit() else size.strip()})
        record = matchstream.build(args.id, args.name, host=args.game_host, port=args.game_port,
                                   map_name=args.map, mode=args.mode, format_name=args.format,
                                   teams=teams or None, players=args.players, tags=args.tag,
                                   addon=args.addon, version=args.version, region=args.region,
                                   intake=args.intake, connect=args.connect, state=args.state,
                                   ttl_s=args.ttl)
        emit({"ok": True, "record": record, "saved": matchstream.save(record, args.out)})
        return 0
    if args.matchmaker_command == "sign":
        record = matchstream.load(args.record)
        matchstream.sign(record, args.signer, args.key,
                         Path(args.public).read_text(encoding="utf-8"))
        record["identity"] = matchstream.identity(record)
        emit({"ok": True, "saved": matchstream.save(record, args.record),
              "signers": [row["signer"] for row in record["signatures"]]})
        return 0
    if args.matchmaker_command == "verify":
        emit({"ok": True, "verify": matchstream.verify(matchstream.load(args.record), args.trust)})
        return 0
    if args.matchmaker_command == "serve":
        return matchstream.serve(port=args.port, root=args.root, trust=args.trust,
                                 host=args.host, cert=args.cert, key=args.key,
                                 origin=args.origin)
    if args.matchmaker_command == "register":
        emit(matchstream.register(args.origin, args.record, args.trust))
        return 0
    if args.matchmaker_command == "status":
        body = matchstream.snapshot(args.origin)
        emit({"ok": True, "origin": body["origin"], "snapshot": body["snapshot"]})
        return 0
    if args.matchmaker_command == "events":
        emit(matchstream.events(args.origin, since=args.since, limit=args.limit))
        return 0
    return 1


def devkit_command(args):
    if args.devkit_command == "status":
        emit(devkit.status())
        return 0
    if args.devkit_command == "probe":
        emit(devkit.probe())
        return 0
    if args.devkit_command == "page":
        emit(devkit.page())
        return 0
    return 1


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
    payload_verify = payload_sub.add_parser("verify")
    payload_verify.add_argument("path")
    payload_verify.add_argument("--vpk")
    payload_verify.set_defaults(func=payload_verify_command)

    data_parser = sub.add_parser("data")
    data_sub = data_parser.add_subparsers(dest="data_command", required=True)
    data_migrate = data_sub.add_parser("migrate")
    data_migrate.add_argument("--kind", choices=("heroes", "abilities"), required=True)
    data_migrate.add_argument("--template", required=True)
    data_migrate.add_argument("--reference", required=True)
    data_migrate.add_argument("--out", required=True)
    data_migrate.set_defaults(func=data_command)
    data_diff = data_sub.add_parser("diff")
    data_diff.add_argument("--old", required=True)
    data_diff.add_argument("--current", required=True)
    data_diff.add_argument("--localization", required=True)
    data_diff.add_argument("--out", required=True)
    data_diff.set_defaults(func=diff_command)
    data_localization = data_sub.add_parser("localization")
    data_localization.add_argument("--reference", required=True)
    data_localization.add_argument("--csdk")
    data_localization.add_argument("--addon", default="deadlock_classic")
    data_localization.add_argument("--stock")
    data_localization.add_argument("--target", default="citadel_heroes/citadel_heroes_english.txt")
    data_localization.set_defaults(func=localization_command)

    comeback_parser = sub.add_parser("comeback")
    comeback_sub = comeback_parser.add_subparsers(dest="comeback_command", required=True)
    comeback_check = comeback_sub.add_parser("check")
    comeback_check.add_argument("--source")
    comeback_check.add_argument("--dll", required=True)
    comeback_check.set_defaults(func=comeback_command)

    panorama_parser = sub.add_parser("panorama")
    panorama_sub = panorama_parser.add_subparsers(dest="panorama_command", required=True)
    panorama_inject = panorama_sub.add_parser("inject")
    panorama_inject.add_argument("--vpk", required=True)
    panorama_inject.add_argument("--csdk")
    panorama_inject.add_argument("--addon", default="deadlock_classic")
    panorama_inject.add_argument("--s2v")
    panorama_inject.set_defaults(func=panorama_command)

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
    vpk_parser = package_sub.add_parser("vpk")
    vpk_parser.add_argument("--input", required=True)
    vpk_parser.add_argument("--dest", default="dist")
    vpk_parser.add_argument("--name")
    vpk_parser.add_argument("--s2v")
    vpk_parser.add_argument("--replace", action="store_true")
    vpk_parser.set_defaults(func=package_command)

    install_vpk_parser = sub.add_parser("install-vpk")
    install_vpk_parser.add_argument("--vpk", required=True)
    install_vpk_parser.add_argument("--game", required=True)
    install_vpk_parser.add_argument("--name", default="pak03")
    install_vpk_parser.add_argument("--replace", action="store_true")
    install_vpk_parser.set_defaults(func=install_vpk_command)

    bots_parser = sub.add_parser("bots")
    bots_sub = bots_parser.add_subparsers(dest="bots_command", required=True)
    bots_plan = bots_sub.add_parser("plan")
    bots_plan.set_defaults(func=bots_command)
    bots_up = bots_sub.add_parser("up")
    bots_up.set_defaults(func=bots_command)
    bots_status = bots_sub.add_parser("status")
    bots_status.add_argument("--out")
    bots_status.set_defaults(func=bots_command)
    bots_report = bots_sub.add_parser("report")
    bots_report.add_argument("--out")
    bots_report.set_defaults(func=bots_command)
    bots_command_parser = bots_sub.add_parser("command")
    bots_command_parser.add_argument("--out")
    bots_command_parser.add_argument("--bot", required=True)
    bots_command_parser.add_argument("--text", required=True)
    bots_command_parser.set_defaults(func=bots_command)
    bots_down = bots_sub.add_parser("down")
    bots_down.add_argument("--out")
    bots_down.add_argument("--bot")
    bots_down.set_defaults(func=bots_command)
    bots_serve = bots_sub.add_parser("serve")
    bots_serve.add_argument("--trust")
    bots_serve.add_argument("--client")
    bots_serve.add_argument("--localization")
    bots_serve.add_argument("--tunnel", action="store_true")
    bots_serve.add_argument("--tunnel-binary")
    bots_serve.set_defaults(func=bots_command)
    bots_tunnel = bots_sub.add_parser("tunnel")
    bots_tunnel.add_argument("--port", type=int, default=8797)
    bots_tunnel.add_argument("--tunnel-binary")
    bots_tunnel.add_argument("--timeout", type=int, default=45)
    bots_tunnel.add_argument("--out")
    bots_tunnel.set_defaults(func=bots_command)
    bots_probe = bots_sub.add_parser("probe")
    bots_probe.set_defaults(func=bots_command)
    for child in (bots_plan, bots_up, bots_serve, bots_probe):
        child.add_argument("--root")
        child.add_argument("--csdk")
        child.add_argument("--strip")
        child.add_argument("--out")
        child.add_argument("--count", type=int, default=1)
        child.add_argument("--prefix", default="civ")
        child.add_argument("--group", default="client")
        child.add_argument("--map")
        child.add_argument("--arg", action="append")
        child.add_argument("--port", type=int, default=8797)
    bots_up.add_argument("--wait", type=int, default=90)
    bots_up.add_argument("--net-base", type=int)
    bots_up.add_argument("--host", default="debian")
    bots_up.add_argument("--allow-local-dev", action="store_true")
    bots_plan.add_argument("--net-base", type=int)
    bots_request = bots_sub.add_parser("request")
    bots_request.add_argument("--origin", required=True)
    bots_request.add_argument("--manifest", required=True)
    bots_request.add_argument("--trust", required=True)
    bots_request.add_argument("--token")
    bots_request.set_defaults(func=bots_command)
    bots_assign = bots_sub.add_parser("assign")
    bots_assign.add_argument("--manifest", required=True)
    bots_assign.add_argument("--trust", required=True)
    bots_assign.add_argument("--client", required=True)
    bots_assign.add_argument("--root")
    bots_assign.add_argument("--localization")
    bots_assign.add_argument("--display", type=int, default=99)
    bots_assign.add_argument("--net-base", type=int)
    bots_assign.set_defaults(func=bots_command)
    bots_host = bots_sub.add_parser("host")
    bots_host.add_argument("--root")
    bots_host.add_argument("--client")
    bots_host.set_defaults(func=bots_command)

    civilian_parser = sub.add_parser("civilian")
    civilian_sub = civilian_parser.add_subparsers(dest="civilian_command", required=True)
    civilian_seed = civilian_sub.add_parser("seed")
    civilian_seed.add_argument("--root")
    civilian_seed.add_argument("--resident", required=True)
    civilian_seed.add_argument("--hero", required=True)
    civilian_seed.add_argument("--localization", required=True)
    civilian_seed.add_argument("--body", default="debian-wine")
    civilian_seed.add_argument("--title")
    civilian_seed.add_argument("--match")
    civilian_seed.set_defaults(func=civilian_command)
    civilian_talk = civilian_sub.add_parser("talk")
    civilian_talk.add_argument("--root")
    civilian_talk.add_argument("--resident", required=True)
    civilian_talk.add_argument("--speaker", required=True)
    civilian_talk.add_argument("--text", required=True)
    civilian_talk.add_argument("--match")
    civilian_talk.set_defaults(func=civilian_command)
    civilian_status = civilian_sub.add_parser("status")
    civilian_status.add_argument("--root")
    civilian_status.add_argument("--resident", required=True)
    civilian_status.set_defaults(func=civilian_command)
    civilian_recall = civilian_sub.add_parser("recall")
    civilian_recall.add_argument("--root")
    civilian_recall.add_argument("--resident", required=True)
    civilian_recall.add_argument("--kind", choices=("localization.fact", "chat", "civilian.self"))
    civilian_recall.add_argument("--query")
    civilian_recall.add_argument("--limit", type=int, default=20)
    civilian_recall.set_defaults(func=civilian_command)
    civilian_reconcile = civilian_sub.add_parser("reconcile")
    civilian_reconcile.add_argument("--root")
    civilian_reconcile.add_argument("--resident", required=True)
    civilian_reconcile.add_argument("--localization",
                                    help="drop facts these installed files do not define")
    civilian_reconcile.add_argument("--apply", action="store_true")
    civilian_reconcile.set_defaults(func=civilian_command)

    session_parser = sub.add_parser("session")
    session_sub = session_parser.add_subparsers(dest="session_command", required=True)
    session_host = session_sub.add_parser("host")
    session_host.add_argument("--port", type=int, default=8797)
    session_host.add_argument("--host-address", default="127.0.0.1")
    session_host.add_argument("--out", default="artifacts/session")
    session_host.add_argument("--store", default="/var/lib/deadlock-classic")
    session_host.add_argument("--localization", required=True)
    session_host.add_argument("--trust", required=True)
    session_host.add_argument("--map", default="dl_midtown")
    session_host.add_argument("--server-host", default="127.0.0.1")
    session_host.add_argument("--server-port", type=int, default=27115)
    session_host.add_argument("--tunnel", action="store_true")
    session_host.add_argument("--cloudflared")
    session_host.add_argument("--relay-port", type=int, default=8798)
    session_host.set_defaults(func=session_command)
    session_join = session_sub.add_parser("join")
    session_join.add_argument("--origin", required=True)
    session_join.add_argument("--manifest", required=True)
    session_join.add_argument("--trust", required=True)
    session_join.add_argument("--game", required=True)
    session_join.add_argument("--out", default="artifacts/session")
    session_join.add_argument("--name", default="player")
    session_join.add_argument("--server-port", type=int, default=27115)
    session_join.add_argument("--map")
    session_join.add_argument("--say", action="append")
    session_join.add_argument("--connect")
    session_join.add_argument("--relay-port", type=int, default=27116)
    session_join.set_defaults(func=session_command)
    session_serve = session_sub.add_parser("serve")
    session_serve.add_argument("--game", required=True)
    session_serve.add_argument("--server-port", type=int, default=27115)
    session_serve.add_argument("--map", default="dl_midtown")
    session_serve.add_argument("--out", default="artifacts/session")
    session_serve.add_argument("--timeout", type=int, default=300)
    session_serve.set_defaults(func=session_command)
    session_connect = session_sub.add_parser("connect")
    session_connect.add_argument("--origin", required=True)
    session_connect.add_argument("--session", required=True)
    session_connect.add_argument("--game", required=True)
    session_connect.add_argument("--relay-port", type=int, default=27116)
    session_connect.add_argument("--name", default="player")
    session_connect.add_argument("--out", default="artifacts/session")
    session_connect.add_argument("--timeout", type=int, default=180)
    session_connect.add_argument("--client-netcon", type=int,
                                 help="expose the live client console on this TCP port")
    session_connect.add_argument("--dry-run", action="store_true")
    session_connect.set_defaults(func=session_command)
    session_status = session_sub.add_parser("status")
    session_status.add_argument("--out", default="artifacts/session")
    session_status.set_defaults(func=session_command)

    match_parser = sub.add_parser("match")
    match_sub = match_parser.add_subparsers(dest="match_command", required=True)
    match_build = match_sub.add_parser("build")
    match_build.add_argument("--id", required=True)
    match_build.add_argument("--addon", required=True)
    match_build.add_argument("--origin", required=True)
    match_build.add_argument("--resident", action="append", required=True)
    match_build.add_argument("--player", required=True)
    match_build.add_argument("--ttl", type=int, default=3600)
    match_build.add_argument("--out", required=True)
    match_build.set_defaults(func=match_command)
    match_sign = match_sub.add_parser("sign")
    match_sign.add_argument("--manifest", required=True)
    match_sign.add_argument("--signer", required=True)
    match_sign.add_argument("--key", required=True)
    match_sign.add_argument("--public", required=True)
    match_sign.set_defaults(func=match_command)
    match_verify = match_sub.add_parser("verify")
    match_verify.add_argument("--manifest", required=True)
    match_verify.add_argument("--trust", required=True)
    match_verify.set_defaults(func=match_command)
    match_keygen = match_sub.add_parser("keygen")
    match_keygen.add_argument("--private", required=True)
    match_keygen.add_argument("--public", required=True)
    match_keygen.set_defaults(func=match_command)
    match_trust = match_sub.add_parser("trust")
    match_trust.add_argument("--out", required=True)
    match_trust.add_argument("--signer", action="append", required=True)
    match_trust.set_defaults(func=match_command)

    matchmaker_parser = sub.add_parser("matchmaker")
    matchmaker_sub = matchmaker_parser.add_subparsers(dest="matchmaker_command", required=True)
    matchmaker_build = matchmaker_sub.add_parser("build")
    matchmaker_build.add_argument("--id", required=True)
    matchmaker_build.add_argument("--name", required=True)
    matchmaker_build.add_argument("--game-host", default="127.0.0.1")
    matchmaker_build.add_argument("--game-port", type=int, default=27115)
    matchmaker_build.add_argument("--map", default="dl_midtown")
    matchmaker_build.add_argument("--mode", choices=("custom", "dedicated", "practice"), default="custom")
    matchmaker_build.add_argument("--format", default="4v4")
    matchmaker_build.add_argument("--team", action="append")
    matchmaker_build.add_argument("--players", type=int, default=0)
    matchmaker_build.add_argument("--tag", action="append")
    matchmaker_build.add_argument("--addon", default="deadlock_classic")
    matchmaker_build.add_argument("--version", default=__version__)
    matchmaker_build.add_argument("--region", default="local")
    matchmaker_build.add_argument("--intake")
    matchmaker_build.add_argument("--connect")
    matchmaker_build.add_argument("--state", choices=("open", "closed"), default="open")
    matchmaker_build.add_argument("--ttl", type=int, default=600)
    matchmaker_build.add_argument("--out", required=True)
    matchmaker_build.set_defaults(func=matchmaker_command)
    matchmaker_sign = matchmaker_sub.add_parser("sign")
    matchmaker_sign.add_argument("--record", required=True)
    matchmaker_sign.add_argument("--signer", required=True)
    matchmaker_sign.add_argument("--key", required=True)
    matchmaker_sign.add_argument("--public", required=True)
    matchmaker_sign.set_defaults(func=matchmaker_command)
    matchmaker_verify = matchmaker_sub.add_parser("verify")
    matchmaker_verify.add_argument("--record", required=True)
    matchmaker_verify.add_argument("--trust", required=True)
    matchmaker_verify.set_defaults(func=matchmaker_command)
    matchmaker_serve = matchmaker_sub.add_parser("serve")
    matchmaker_serve.add_argument("--port", type=int, default=8797)
    matchmaker_serve.add_argument("--root", default="var/matchmaker")
    matchmaker_serve.add_argument("--trust", required=True)
    matchmaker_serve.add_argument("--host", default="127.0.0.1")
    matchmaker_serve.add_argument("--cert")
    matchmaker_serve.add_argument("--key")
    matchmaker_serve.add_argument("--origin")
    matchmaker_serve.set_defaults(func=matchmaker_command)
    matchmaker_register = matchmaker_sub.add_parser("register")
    matchmaker_register.add_argument("--origin", required=True)
    matchmaker_register.add_argument("--record", required=True)
    matchmaker_register.add_argument("--trust", required=True)
    matchmaker_register.set_defaults(func=matchmaker_command)
    matchmaker_status = matchmaker_sub.add_parser("status")
    matchmaker_status.add_argument("--origin", required=True)
    matchmaker_status.set_defaults(func=matchmaker_command)
    matchmaker_events = matchmaker_sub.add_parser("events")
    matchmaker_events.add_argument("--origin", required=True)
    matchmaker_events.add_argument("--since", type=int, default=0)
    matchmaker_events.add_argument("--limit", type=int, default=200)
    matchmaker_events.set_defaults(func=matchmaker_command)

    devkit_parser = sub.add_parser("devkit")
    devkit_sub = devkit_parser.add_subparsers(dest="devkit_command", required=True)
    for name in ("status", "probe", "page"):
        child = devkit_sub.add_parser(name)
        child.set_defaults(func=devkit_command)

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
