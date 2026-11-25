"""Serve the local documentation and retain legacy preview URLs.

Serves docs, retained reports and the user manual. Repository configuration,
environments and source datasets are outside the HTTP roots. Binds to loopback.
"""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit, urlunsplit

from project_paths import ROOT

OLD_DOCUMENTS = {
    'HEMS_Research_Landing_Final_Title_Updated.html': 'site/index.html',
    'PROJECT_BACKLOG.html': 'site/backlog.html',
    'PROJECT_BACKLOG.md': 'planning/PROJECT_BACKLOG.md',
    **{name: 'research/' + name for name in [
        'RESEARCH_SPECIFICATION.md', 'DEGRADATION_SPECIFICATION.md',
        'INFORMATION_ACCESS_SPECIFICATION.md', 'COMPONENT_CONTRACTS.md',
        'EVALUATION_SPECIFICATION.md', 'P0_IMPLEMENTATION_LITERATURE.md']},
}


class PreviewHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if not self.redirect_legacy():
            super().do_GET()

    def do_HEAD(self):
        if not self.redirect_legacy():
            super().do_HEAD()

    def redirect_legacy(self):
        parsed = urlsplit(self.path)
        path = parsed.path
        target = None
        if path in ('/', '/index.html'):
            target = '/site/index.html'
        elif path == '/literature' or path.startswith('/literature/'):
            target = '/site' + path
        elif path.lstrip('/') in OLD_DOCUMENTS:
            target = '/' + OLD_DOCUMENTS[path.lstrip('/')]
        if target:
            self.send_response(302)
            self.send_header('Location', urlunsplit(('', '', target, parsed.query, '')))
            self.send_header('Content-Length', '0')
            self.end_headers()
            return True
        return False

    def translate_path(self, path):
        clean = unquote(urlsplit(path).path)
        if clean == '/agent/USER_MANUAL.md':
            return str(ROOT / 'agent' / 'USER_MANUAL.md')
        if clean.startswith('/reports/'):
            parts = clean[len('/reports/'):].split('/')
            if any(p in ('.', '..') or '\\' in p or ':' in p for p in parts):
                return str(ROOT / 'reports' / '__invalid_path__')
            target = ROOT / 'reports' / Path(*parts)
            # Historical setup evidence URLs remain usable.
            if not target.exists() and len(parts) == 1:
                target = ROOT / 'reports/setup' / parts[0]
            if target.resolve().is_relative_to((ROOT / 'reports').resolve()):
                return str(target)
            return str(ROOT / 'reports' / '__invalid_path__')
        return super().translate_path(path)


def make_server(port=8768):
    return ThreadingHTTPServer(('127.0.0.1', port), partial(PreviewHandler, directory=str(ROOT / 'docs')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8768)
    args = parser.parse_args()
    with make_server(args.port) as server:
        print(f'Project: http://127.0.0.1:{server.server_port}/site/index.html', flush=True)
        server.serve_forever()


if __name__ == '__main__':
    main()
