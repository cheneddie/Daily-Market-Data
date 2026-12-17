"""Bounded streaming sink, local temporary files, no network policy bypass."""
import hashlib,os,tempfile,time
from pathlib import Path
CHUNK=1024*1024
def spool(chunks,directory,limit,*,on_bytes=None,deadline=None,suffix=".part"):
    """Return (path, size, sha256). Caller owns returned temp file.
    Remove partial file on any exception. Count all delivered bytes, including
    a final rejected chunk. No content concatenation or decompression here.
    """
    if limit<=0:raise ValueError("positive byte cap required")
    total=0;sha=hashlib.sha256();path=None
    try:
        with tempfile.NamedTemporaryFile(dir=directory,suffix=suffix,delete=False) as fp:
            path=Path(fp.name)
            for chunk in chunks:
                if not chunk:continue
                total+=len(chunk)
                if on_bytes:on_bytes(total)
                if total>limit:raise ValueError("response size cap exceeded")
                if deadline is not None and time.monotonic()>deadline:raise TimeoutError("stream deadline exceeded")
                fp.write(chunk);sha.update(chunk)
            if deadline is not None and time.monotonic()>deadline:raise TimeoutError("stream deadline exceeded")
            if total==0:raise ValueError("empty response")
            fp.flush();os.fsync(fp.fileno())
        return path,total,sha.hexdigest()
    except BaseException:
        if path:path.unlink(missing_ok=True)
        raise
