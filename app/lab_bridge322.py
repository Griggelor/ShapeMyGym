"""Adapter zwischen Server und Spielwelt. Nur im Laborprofil importieren."""


def game(db, ctx, backend):
    from .sim_engine import Game
    return Game(db, ctx, backend)


def dispatch(db, ctx, op, data):
    from . import simulator
    if op.startswith("sim."):
        return simulator.handle(db,ctx,op[4:],data)
    return simulator.manager_action(db,ctx,op[7:],data)


def gateway(path):
    from .lab import Gateway
    return Gateway(path)


def start(srv, split, isolated_test):
    service = srv.service
    if split:
        return service.start(srv.server_port,srv.secret)
    if isolated_test:
        from . import providers, sim_engine
        service.backend = providers.Backend()
        return sim_engine.Driver(service.path,service.backend)
    return service.start()


def feed(service, token, events):
    from .twin import feed as receive
    return receive(service,token,events)
