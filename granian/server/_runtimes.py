import threading


def _wrap_runtime_hook(server, method):
    def _wrapper():
        return method(server)

    return _wrapper


def _tonio_runtime_hook_pre(server):
    import tonio.colored as tonio

    ev = tonio.Event()
    ready = threading.Event()

    def _thread():
        async def _run():
            ready.set()
            await ev.wait()

        tonio.run(_run(), threads=server.pyruntime_threads, context=True)

    server._pyruntime_event = ev
    th = threading.Thread(target=_thread)
    th.start()
    ready.wait()


def _tonio_runtime_hook_post(server):
    server._pyruntime_event.set()


def _trio_run(shutdown_event, init, serve, fini):
    import trio

    async def _main():
        token = trio.lowlevel.current_trio_token()
        evp = trio.Event()

        def shutdown_glue():
            token.run_sync_soon(evp.set)

        shutdown_event.add_cb(shutdown_glue)

        await trio.to_thread.run_sync(init)
        serve()
        await evp.wait()
        await trio.to_thread.run_sync(fini)

    trio.run(_main)
