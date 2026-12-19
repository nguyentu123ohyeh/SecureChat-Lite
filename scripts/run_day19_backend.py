"""Run the disposable load backend and support a cooperative stop on Windows and POSIX."""

import sys
from pathlib import Path

import uvicorn


class LoadServer(uvicorn.Server):
    def __init__(self, config, stop_file):
        super().__init__(config)
        self.stop_file = stop_file

    async def on_tick(self, counter):
        return self.stop_file.exists() or await super().on_tick(counter)


if __name__ == '__main__':
    port, stop_file = sys.argv[1:]
    server = LoadServer(uvicorn.Config(
        'app.main:create_app', factory=True, host='127.0.0.1', port=int(port),
        ws='websockets-sansio', access_log=False, timeout_graceful_shutdown=10,
    ), Path(stop_file))
    server.run()
    if not server.started or server.server_state.connections or server.server_state.tasks:
        raise SystemExit('Load backend did not start and stop cleanly')
    print('Load backend released all connections and request tasks.', flush=True)
