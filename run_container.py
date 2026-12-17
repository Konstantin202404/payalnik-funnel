"""Запуск сервиса «Паяльник» v2 в контейнере на 0.0.0.0."""
import sys
import server

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8795
srv = server.make_server("0.0.0.0", PORT, "/app/runtime")
print(f"Паяльник v2 (контейнер): http://127.0.0.1:{PORT}", flush=True)
try:
    srv.serve_forever()
except KeyboardInterrupt:
    pass
finally:
    srv.server_close()
