"""Open the current local app, including when started a second time."""
from urllib.request import build_opener, ProxyHandler
from urllib.error import URLError
import webbrowser

def main():
    url="http://127.0.0.1:8766/"
    try:
        with build_opener(ProxyHandler({})).open(url, timeout=2) as page:
            if b"<title>ApplyPilot 2 | Career workspace</title>" in page.read(2048):
                print("ApplyPilot is already running at",url)
                webbrowser.open(url)
                return
    except (URLError,OSError):
        pass
    from app import serve
    serve()

if __name__=="__main__":
    main()
