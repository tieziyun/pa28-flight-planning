"""Put a version number on every script and style link in tools/*.html, so a browser never runs a new page with old saved scripts.
Run after changing any .js or .css file in tools/:   python3 tests/stamp_version.py
The version comes from the contents of those files. run_tests.py fails if it is out of date."""
import hashlib, pathlib, re
TOOLS = pathlib.Path(__file__).resolve().parent.parent / 'tools'
LINK = re.compile(r'((?:src|href)="[\w-]+\.(?:js|css))(?:\?v=\w*)?"')
def version(): return hashlib.sha256(b''.join(p.name.encode() + p.read_bytes().replace(b'\r\n', b'\n') for p in sorted(TOOLS.iterdir()) if p.suffix in ('.js', '.css'))).hexdigest()[:8]
def stamped(text): return LINK.sub(rf'\1?v={version()}"', text)
if __name__ == '__main__':
    for p in sorted(TOOLS.glob('*.html')): p.write_text(stamped(p.read_text()))
    print('version', version())
