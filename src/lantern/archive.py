"""Copy Durham's files out of the large police archives without downloading them whole."""
import io
import urllib.request
import zipfile

from .config import ARCHIVES, FORCE, HISTORY, HISTORY_FIRST, HISTORY_LAST
from .download import SITE
from .loader import file_month, month_range


class RemoteFile(io.RawIOBase):
    """A file on a web server, read in pieces with range requests."""

    def __init__(self, url):
        head = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60)
        self.url, self.size, self.pos = head.url, int(head.headers["Content-Length"]), 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=io.SEEK_SET):
        self.pos = offset + {io.SEEK_SET: 0, io.SEEK_CUR: self.pos, io.SEEK_END: self.size}[whence]
        return self.pos

    def readinto(self, buffer):
        if self.pos >= self.size:
            return 0
        last = min(self.pos + len(buffer), self.size) - 1
        request = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{last}"})
        with urllib.request.urlopen(request, timeout=60) as r:
            if r.status != 206:
                raise OSError("The server ignored the range request.")
            data = r.read()
        buffer[:len(data)] = data
        self.pos += len(data)
        return len(data)


def download_history(dest=HISTORY, first=HISTORY_FIRST, last=HISTORY_LAST, archives=ARCHIVES):
    """Save every wanted month, each from the newest archive that holds it."""
    wanted = {m for m in month_range(first, last) if not any(dest.glob(f"*/{m}-{FORCE}-street.csv"))}
    for name in archives:
        if not wanted:
            break
        print(f"Reading the {name} archive...")
        with zipfile.ZipFile(io.BufferedReader(RemoteFile(f"{SITE}/data/archive/{name}.zip"), 1 << 20)) as z:
            for item in z.namelist():
                month = file_month(item)
                if month in wanted:
                    folder = dest / f"archive_{name}"
                    folder.mkdir(parents=True, exist_ok=True)
                    out = folder / f"{month}-{FORCE}-street.csv"
                    part = out.with_suffix(".part")
                    part.write_bytes(z.read(item))
                    part.replace(out)  # an interrupted download never leaves a half-written CSV
                    wanted.remove(month)
    return sorted(wanted)
